"""Wave B routes: calendar (Nylas: one chosen calendar, read-only) and the reminder settings."""
import json
import os
from datetime import datetime

from handlers import calendar_store, nylas, remind
from handlers.api import _error, _reply
from handlers.identity import account, current_user

NEEDS_ACCOUNT = "Sign in to connect your calendar"
NOT_SET_UP = "Calendar isn't set up yet"
MAX_LEADS = 5


def _body(event) -> dict | None:
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return None
    return body if isinstance(body, dict) else None


def _allowed(uri) -> bool:
    return isinstance(uri, str) and uri in [u.strip() for u in os.environ.get("APP_URLS", "").split(",") if u.strip()]


def _view(st: dict, calendars: list[dict], error: str | None = None) -> dict:
    """What the browser may see: never the grant id."""
    return {"available": nylas.configured(), "connected": bool(st["grant_id"]), "provider": st["provider"], "email": st["email"],
            "expired": st["expired"], "calendars": calendars, "error": error,
            "settings": {"calendarId": st["calendar_id"], "calendarName": st["calendar_name"], "leadDays": st["lead_days"],
                         "festivals": st["festivals"], "emailOptIn": st["email_opt_in"],
                         "emailActive": None if not st["email_opt_in"] else st["email_status"] != "inactive"}}


def _connect(event, store):
    user, body = account(event), _body(event)
    if not user:
        return _error(401, NEEDS_ACCOUNT)
    if not nylas.configured():
        return _error(503, NOT_SET_UP)
    if body is None or body.get("provider") not in nylas.SCOPES:
        return _error(400, "provider must be google or microsoft")
    if not _allowed(body.get("redirectUri")):
        return _error(400, "That return address is not allowed")
    state = calendar_store.new_state(store, user["id"], body["redirectUri"], body["provider"])
    return _reply(200, {"url": nylas.auth_url(body["provider"], body["redirectUri"], state)})


def _callback(event, store):
    user, body = account(event), _body(event)
    if not user:
        return _error(401, NEEDS_ACCOUNT)
    if not nylas.configured():
        return _error(503, NOT_SET_UP)
    code, state = (body or {}).get("code"), (body or {}).get("state")
    if not isinstance(code, str) or not isinstance(state, str) or not code:
        return _error(400, "code and state are needed")
    taken = calendar_store.take_state(store, user["id"], state)
    if not taken:
        return _error(400, "That sign-in link has run out. Connect your calendar again.")
    try:
        got = nylas.exchange(code, taken[0])
    except nylas.NylasError as e:
        return _error(e.status, str(e))
    old = calendar_store.get(store, user["id"])["grant_id"]
    if old and old != got["grant_id"]:
        try:
            nylas.revoke(old)
        except nylas.NylasError:
            pass
    calendar_store.save(store, user["id"], grant_id=got["grant_id"], email=got["email"], provider=taken[1], expired=False,
                        calendar_id=None, calendar_name=None)
    return _reply(200, _view(calendar_store.get(store, user["id"]), []))


def _list(event, store):
    user = account(event)
    if not user:
        return _error(401, NEEDS_ACCOUNT)
    st, calendars, error = calendar_store.get(store, user["id"]), [], None
    if st["grant_id"] and not st["expired"] and nylas.configured():
        try:
            calendars = nylas.calendars(st["grant_id"])
        except nylas.NylasError as e:
            if e.reconnect:
                calendar_store.save(store, user["id"], expired=True)
                st["expired"] = True
            else:
                error = str(e)
    return _reply(200, _view(st, calendars, error))


def _settings(event, store):
    user, body = account(event), _body(event)
    if not user:
        return _error(401, NEEDS_ACCOUNT)
    if body is None:
        return _error(400, "Body must be JSON")
    changes: dict = {}
    st = calendar_store.get(store, user["id"])
    if "leadDays" in body:
        leads = body["leadDays"]
        if not (isinstance(leads, list) and 1 <= len(leads) <= MAX_LEADS
                and all(type(d) is int and 0 <= d <= 30 for d in leads)):
            return _error(400, f"leadDays must be 1 to {MAX_LEADS} whole numbers of days, 0 to 30")
        changes["lead_days"] = sorted(set(leads), reverse=True)
    for field, column in (("festivals", "festivals"), ("emailOptIn", "email_opt_in")):
        if field in body:
            if not isinstance(body[field], bool):
                return _error(400, f"{field} must be true or false")
            changes[column] = body[field]
    if body.get("emailOptIn") is True:   # only ever to the account's own address
        changes.update(email_to=user["email"], email_status="ok")
    if "calendarId" in body:
        cid = body["calendarId"]
        if cid in (None, ""):
            changes.update(calendar_id=None, calendar_name=None)
        else:
            if not st["grant_id"] or st["expired"]:
                return _error(409, "Reconnect your calendar" if st["grant_id"] else "Connect a calendar first")
            try:
                match = next((c for c in nylas.calendars(st["grant_id"]) if c["id"] == cid), None)
            except nylas.NylasError as e:
                return _error(e.status, str(e))
            if not match:
                return _error(400, "That is not one of your calendars")
            changes.update(calendar_id=match["id"], calendar_name=match["name"])
    calendar_store.save(store, user["id"], **changes)
    return _reply(200, _view(calendar_store.get(store, user["id"]), []))


def _upcoming(event, store):
    user = current_user(event)
    uid = user["id"] if user and not user["guest"] else None   # guests and strangers: festivals only
    today = datetime.now(nylas.IST).date()
    return _reply(200, remind.upcoming(store, uid, today))


def _disconnect(event, store):
    user = account(event)
    if not user:
        return _error(401, NEEDS_ACCOUNT)
    grant = calendar_store.get(store, user["id"])["grant_id"]
    if grant and nylas.configured():
        try:
            nylas.revoke(grant)
        except nylas.NylasError as e:
            if not e.reconnect:   # already gone at Nylas is fine; a real failure keeps the data so they can retry
                return _error(e.status, str(e))
    # everything about the calendar goes; their reminder choices (festivals off, email) stay
    calendar_store.save(store, user["id"], grant_id=None, email=None, provider=None, calendar_id=None, calendar_name=None, expired=False)
    return _reply(200, _view(calendar_store.get(store, user["id"]), []))


def _check(event, store):
    """Run the reminder job now, for the caller only."""
    user = account(event)
    if not user:
        return _error(401, NEEDS_ACCOUNT)
    sent = remind.run_user(store, user["id"], datetime.now(nylas.IST).date())
    return _reply(200, {"sent": sent})


RECIPE: dict = {}
OTHER: dict = {"POST /calendar/connect": _connect, "POST /calendar/callback": _callback, "GET /calendar/list": _list,
               "PATCH /calendar/settings": _settings, "GET /calendar/upcoming": _upcoming,
               "DELETE /calendar/connection": _disconnect, "POST /calendar/check": _check}
KEYLESS: set = set()
