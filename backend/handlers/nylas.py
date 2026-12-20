"""Nylas v3 over plain HTTPS (no SDK): hosted sign-in, one calendar's events, revoking a grant. Read-only scopes only."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
SCOPES = {"google": "https://www.googleapis.com/auth/calendar.readonly", "microsoft": "Calendars.Read"}
_open = urllib.request.urlopen   # tests replace this


class NylasError(Exception):
    def __init__(self, message: str, status: int = 502, reconnect: bool = False):
        super().__init__(message)
        self.status, self.reconnect = status, reconnect


def configured() -> bool:
    return bool(os.environ.get("NYLAS_API_KEY") and os.environ.get("NYLAS_CLIENT_ID"))


def _base() -> str:
    return os.environ.get("NYLAS_API_URI", "https://api.us.nylas.com").rstrip("/")


def _call(method: str, path: str, query: dict | None = None, body: dict | None = None, grant: bool = False) -> dict:
    url = _base() + path + (f"?{urllib.parse.urlencode(query)}" if query else "")
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {os.environ['NYLAS_API_KEY']}", "Accept": "application/json",
                                          "Content-Type": "application/json"})
    try:
        with _open(req, timeout=20) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        print(f"[nylas] {method} {path.split('/grants/')[0]} returned {e.code}: {e.read()[:300]!r}")
        # A grant that is gone, revoked or expired: the person has to connect again.
        if grant and e.code in (401, 403, 404):
            raise NylasError("Reconnect your calendar", 409, True) from None
        if e.code in (401, 403):   # our own key, not the person's calendar
            raise NylasError("The calendar is not set up correctly: its service refused this app's key.") from None
        raise NylasError("The calendar service had a problem. Try again in a moment.") from None
    except (urllib.error.URLError, TimeoutError, ValueError):
        raise NylasError("The calendar service could not be reached. Try again in a moment.") from None


def auth_url(provider: str, redirect_uri: str, state: str) -> str:
    q = {"client_id": os.environ["NYLAS_CLIENT_ID"], "redirect_uri": redirect_uri, "response_type": "code",
         "provider": provider, "scope": SCOPES[provider], "state": state}
    return f"{_base()}/v3/connect/auth?{urllib.parse.urlencode(q)}"


def exchange(code: str, redirect_uri: str) -> dict:
    """{grant_id, email} for a one-time code. The grant id never leaves the backend."""
    r = _call("POST", "/v3/connect/token", body={"client_id": os.environ["NYLAS_CLIENT_ID"], "client_secret": os.environ["NYLAS_API_KEY"],
                                                 "grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri})
    if not r.get("grant_id"):
        raise NylasError("Could not connect your calendar. Try again.")
    return {"grant_id": r["grant_id"], "email": str(r.get("email") or "")[:200]}


def calendars(grant_id: str) -> list[dict]:
    data = _call("GET", f"/v3/grants/{urllib.parse.quote(grant_id, safe='')}/calendars", {"limit": 50}, grant=True).get("data", [])
    return [{"id": str(c["id"]), "name": str(c.get("name") or "Calendar")[:80], "primary": bool(c.get("is_primary"))} for c in data if c.get("id")]


def _day(when: dict) -> tuple[date, bool] | None:
    """The event's first day (in India time for timed events) and whether it is an all-day event."""
    try:
        if when.get("object") == "timespan":
            return datetime.fromtimestamp(int(when["start_time"]), IST).date(), False
        if when.get("object") == "datespan":
            return date.fromisoformat(when["start_date"]), True   # (end_date is the day after the last day)
        if when.get("object") == "date":
            return date.fromisoformat(when["date"]), True
    except (KeyError, ValueError, TypeError, OverflowError):
        pass
    return None


def events(grant_id: str, calendar_id: str, start: date, end: date) -> list[dict]:
    """[{id, title, date, allDay}] of ONE calendar from start to end (days, India time)."""
    lo = int(datetime.combine(start, datetime.min.time(), IST).timestamp())
    hi = int(datetime.combine(end, datetime.min.time(), IST).timestamp())
    out, token = [], None
    for _ in range(5):   # shortcut: five pages of 200 is plenty for a month of one calendar
        q = {"calendar_id": calendar_id, "start": lo, "end": hi, "limit": 200, **({"page_token": token} if token else {})}
        page = _call("GET", f"/v3/grants/{urllib.parse.quote(grant_id, safe='')}/events", q, grant=True)
        for e in page.get("data", []):
            day = _day(e.get("when") or {})
            if day and e.get("status") != "cancelled" and e.get("calendar_id", calendar_id) == calendar_id:
                out.append({"id": str(e.get("id") or ""), "title": str(e.get("title") or ""), "date": day[0], "allDay": day[1]})
        token = page.get("next_cursor")
        if not token:
            break
    return out


def revoke(grant_id: str) -> None:
    _call("DELETE", f"/v3/grants/{urllib.parse.quote(grant_id, safe='')}")
