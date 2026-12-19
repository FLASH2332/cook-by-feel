"""What is coming up for one user (festivals and the chosen calendar's events) and the daily reminder job.
Also the scheduled Lambda: handlers.remind.handler, started by EventBridge every morning."""
from datetime import date, datetime, timedelta

from andaaz import festivals, suggest
from handlers import calendar_store, mailer, nylas, notify_store

HORIZON = 30


def _library(store, uid):
    return store.recipes(uid) if uid else store.recipes(None)


def upcoming(store, uid: str | None, today: date, settings: dict | None = None) -> dict:
    """{items, expired, error}: festivals and events in the next 30 days, each with up to 3 dish suggestions."""
    st = settings or (calendar_store.get(store, uid) if uid else {**calendar_store.DEFAULTS, "grant_id": None})
    raw, expired, error = [], bool(st.get("expired")), None
    for f in festivals.upcoming(today):
        days = (date.fromisoformat(f["date"]) - today).days
        if f["id"] != "sunday-lunch" and days <= HORIZON:
            raw.append({"id": f["id"], "kind": "festival", "name": f["name"], "date": date.fromisoformat(f["date"]),
                        "servings": f["defaultServings"], "dishes": f["dishes"], "festivalId": f["id"]})
    if st.get("grant_id") and st.get("calendar_id") and not expired and nylas.configured():
        try:
            for e in nylas.events(st["grant_id"], st["calendar_id"], today, today + timedelta(days=HORIZON + 1)):
                c = suggest.classify(e["title"])
                if c and e["date"] >= today:
                    raw.append({"id": f"event#{e['id']}", "kind": "event", "name": c["name"], "date": e["date"],
                                "servings": c["servings"], "dishes": c["dishes"], "festivalId": None})
        except nylas.NylasError as e:
            if e.reconnect:
                expired = True
                calendar_store.save(store, uid, expired=True)
            else:
                error = str(e)
    library = _library(store, uid)
    prep = lambda rid: ((store.get(rid) or {}).get("recipe") or {}).get("prep_ahead", [])
    items = []
    for r in sorted(raw, key=lambda r: r["date"]):
        sugg = suggest.suggestions(r["dishes"], library, prep)
        first = next((s for s in sugg if s["recipeId"]), None)
        items.append({"id": r["id"], "kind": r["kind"], "name": r["name"], "date": r["date"].isoformat(),
                      "daysUntil": (r["date"] - today).days, "servings": r["servings"],
                      "suggestions": [{**s, "link": suggest.plan_link(s["recipeId"], r["date"], r["servings"], r["festivalId"])} for s in sugg],
                      "link": suggest.plan_link(first and first["recipeId"], r["date"], r["servings"], r["festivalId"]) if first else "/calendar"})
    return {"items": items, "expired": expired, "error": error}


def run_user(store, uid: str, today: date) -> int:
    """Send this user's due reminders (each event and lead time once). Returns how many new notifications."""
    st = calendar_store.get(store, uid)
    sent = 0
    for item in upcoming(store, uid, today, st)["items"]:
        if item["kind"] == "festival" and not st["festivals"]:
            continue
        lead = suggest.lead_due(item["daysUntil"], st["lead_days"])
        if lead is None:
            continue
        day = date.fromisoformat(item["date"])
        title, body = suggest.words(item["name"], day, item["daysUntil"], item["suggestions"])
        if notify_store.add(store, uid, "calendar", title, body, item["link"], key=f"cal#{item['id']}#{item['date']}#{lead}"):
            sent += 1
            if st["email_opt_in"] and st["email_to"]:
                ok = mailer.send(st["email_to"], title, f"{body}\n\nOpen in Andaaz: {mailer.app_url()}#{item['link']}")
                if (st["email_status"] == "ok") != ok:
                    calendar_store.save(store, uid, email_status="ok" if ok else "inactive")
    return sent


def run_all(store, today: date | None = None) -> dict:
    """The daily job: every user with settings, one failure never stops the rest."""
    today = today or datetime.now(nylas.IST).date()
    done = failed = sent = 0
    for uid in calendar_store.users(store):
        try:
            sent += run_user(store, uid, today)
            done += 1
        except Exception as e:
            failed += 1
            print(f"reminders failed for one user: {e!r}")
    print(f"reminders: {done} users, {failed} failed, {sent} sent")
    return {"users": done, "failed": failed, "sent": sent}


def handler(event, context):
    from handlers.store import Store
    return run_all(Store())
