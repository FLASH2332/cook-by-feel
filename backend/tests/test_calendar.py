"""Calendar over a fake Nylas: connecting, one chosen calendar, isolation, reminders, email and the daily job."""
import io
import json
import time
import urllib.error
import urllib.parse
from datetime import date, datetime, timezone

import pytest

pytest.importorskip("moto")
from notefix import store  # noqa: E402,F401

from handlers import calendar_store, mailer, nylas, notify_store, remind  # noqa: E402
from handlers.api import handler  # noqa: E402

A, B = "dev:a@example.com", "dev:b@example.com"
APP = "https://app.example.com/"
UID_A = "dev-a@example.com"
GUEST = "c" * 32


class FakeNylas:
    """Answers the few Nylas calls; remembers every request."""
    def __init__(self):
        self.calls, self.events_json, self.grant_ok = [], [], True
        self.cals = [{"id": "cal-1", "name": "Family", "is_primary": False}, {"id": "cal-2", "name": "Work", "is_primary": True}]

    def __call__(self, req, timeout=0):
        url = urllib.parse.urlparse(req.full_url)
        q = dict(urllib.parse.parse_qsl(url.query))
        self.calls.append((req.get_method(), url.path, q, json.loads(req.data) if req.data else None))
        auth = req.get_header("Authorization")
        assert auth == "Bearer key"
        if "/grants/" in url.path and not self.grant_ok:
            raise urllib.error.HTTPError(req.full_url, 401, "no", {}, io.BytesIO(b"{}"))
        if url.path == "/v3/connect/token":
            data = {"grant_id": "g-" + self.calls[-1][3]["code"], "email": "a@example.com"}
        elif url.path.endswith("/calendars"):
            data = {"data": self.cals}
        elif url.path.endswith("/events"):
            data = {"data": [e for e in self.events_json if e["calendar_id"] == q["calendar_id"]]}
        else:
            data = {}
        return io.BytesIO(json.dumps(data).encode()) if False else _Resp(data)


class _Resp:
    def __init__(self, data): self.b = json.dumps(data).encode()
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return self.b


@pytest.fixture
def fake(monkeypatch):
    f = FakeNylas()
    monkeypatch.setattr(nylas, "_open", f)
    for k, v in {"NYLAS_API_KEY": "key", "NYLAS_CLIENT_ID": "cid", "APP_URLS": f"{APP},http://localhost:5173/"}.items():
        monkeypatch.setenv(k, v)
    return f


def call(store, route, body=None, user=A):
    headers = {"authorization": f"Bearer {user}"} if user.startswith("dev:") else {"x-guest-id": user} if user else {}
    r = handler({"routeKey": route, "headers": headers, "body": json.dumps(body) if body is not None else None}, None, store=store)
    return r["statusCode"], json.loads(r["body"])


def connect(store, user=A, provider="google", code="c1"):
    state = urllib.parse.parse_qs(urllib.parse.urlparse(call(store, "POST /calendar/connect", {"provider": provider, "redirectUri": APP}, user)[1]["url"]).query)["state"][0]
    return state, call(store, "POST /calendar/callback", {"code": code, "state": state}, user)


def test_connect_needs_an_account_a_known_redirect_and_a_key(store, fake, monkeypatch):
    assert call(store, "POST /calendar/connect", {"provider": "google", "redirectUri": APP}, GUEST)[0] == 401
    assert call(store, "POST /calendar/connect", {"provider": "google", "redirectUri": "https://evil.example/"})[0] == 400
    assert call(store, "POST /calendar/connect", {"provider": "yahoo", "redirectUri": APP})[0] == 400
    status, body = call(store, "POST /calendar/connect", {"provider": "microsoft", "redirectUri": APP})
    q = urllib.parse.parse_qs(urllib.parse.urlparse(body["url"]).query)
    assert status == 200 and q["scope"] == ["Calendars.Read"] and q["state"][0].startswith("nylas.") and "access_type" not in q
    assert call(store, "POST /calendar/connect", {"provider": "google", "redirectUri": APP})[1]["url"].count("calendar.readonly") == 1
    monkeypatch.delenv("NYLAS_API_KEY")
    assert call(store, "POST /calendar/connect", {"provider": "google", "redirectUri": APP}) == (503, {"error": "Calendar isn't set up yet"})
    assert call(store, "GET /calendar/upcoming", user=GUEST)[0] == 200   # festivals need no connection


def test_state_is_one_time_and_tied_to_the_user_and_expires(store, fake):
    state = urllib.parse.parse_qs(urllib.parse.urlparse(call(store, "POST /calendar/connect", {"provider": "google", "redirectUri": APP})[1]["url"]).query)["state"][0]
    assert call(store, "POST /calendar/callback", {"code": "x", "state": state}, B)[0] == 400   # someone else's state
    assert call(store, "POST /calendar/callback", {"code": "x", "state": "nylas.nope"})[0] == 400
    status, body = call(store, "POST /calendar/callback", {"code": "x", "state": state})
    assert status == 200 and "g-x" not in json.dumps(body) and body["connected"]   # the grant id stays on the server
    assert fake.calls[-1][3]["redirect_uri"] == APP
    assert call(store, "POST /calendar/callback", {"code": "x", "state": state})[0] == 400   # one time
    old = urllib.parse.parse_qs(urllib.parse.urlparse(call(store, "POST /calendar/connect", {"provider": "google", "redirectUri": APP})[1]["url"]).query)["state"][0]
    store.table.update_item(Key={"pk": f"USER#{UID_A}", "sk": f"CALSTATE#{old}"}, UpdateExpression="SET #u = :t",
                            ExpressionAttributeNames={"#u": "until"}, ExpressionAttributeValues={":t": int(time.time()) - 1})
    assert call(store, "POST /calendar/callback", {"code": "y", "state": old})[0] == 400   # ten minutes passed


def event(cid, title, when, eid="e1", status="confirmed"):
    return {"id": eid, "calendar_id": cid, "title": title, "when": when, "status": status}


def test_only_the_chosen_calendar_is_read_and_users_are_separate(store, fake):
    connect(store)
    connect(store, B, code="c2")
    assert call(store, "PATCH /calendar/settings", {"calendarId": "not-mine"})[0] == 400
    assert call(store, "PATCH /calendar/settings", {"calendarId": "cal-1"})[1]["settings"]["calendarName"] == "Family"
    fake.calls.clear()
    call(store, "GET /calendar/upcoming")
    reads = [c for c in fake.calls if c[1].endswith("/events")]
    assert [c[2]["calendar_id"] for c in reads] == ["cal-1"] and "g-c1" in reads[0][1]
    fake.calls.clear()
    call(store, "GET /calendar/upcoming", user=B)   # B chose no calendar: nothing of anyone's is read
    assert not [c for c in fake.calls if c[1].endswith("/events")]
    assert call(store, "GET /calendar/list", user=B)[1]["settings"]["calendarId"] is None


def today_plus(n, today=date(2026, 12, 18)):
    return date.fromordinal(today.toordinal() + n)


def test_events_are_classified_and_dates_use_india_time(store, fake):
    connect(store)
    call(store, "PATCH /calendar/settings", {"calendarId": "cal-1"})
    # 2026-12-20 20:00 UTC is 21 Dec 01:30 in India
    ts = int(datetime(2026, 12, 20, 20, 0, tzinfo=timezone.utc).timestamp())
    fake.events_json = [
        event("cal-1", "Asha's birthday dinner", {"object": "timespan", "start_time": ts, "end_time": ts + 3600}, "e1"),
        event("cal-1", "Team meeting", {"object": "timespan", "start_time": ts, "end_time": ts + 3600}, "e2"),
        event("cal-1", "Puja at home", {"object": "datespan", "start_date": "2026-12-22", "end_date": "2026-12-23"}, "e3"),
        event("cal-1", "Dinner with guests", {"object": "date", "date": "2026-12-23"}, "e4", status="cancelled"),
        event("cal-2", "Other calendar party", {"object": "date", "date": "2026-12-23"}, "e5")]
    got = remind.upcoming(store, UID_A, date(2026, 12, 18))["items"]
    by = {i["id"]: i for i in got}
    assert by["event#e1"]["date"] == "2026-12-21" and by["event#e1"]["daysUntil"] == 3
    assert by["event#e3"]["date"] == "2026-12-22" and "event#e2" not in by and "event#e4" not in by and "event#e5" not in by
    assert all(len(i["name"]) <= 80 and "<" not in i["name"] for i in got)


def test_reminders_once_per_event_and_lead_and_not_for_festivals_when_off(store, fake):
    call(store, "PATCH /calendar/settings", {"festivals": True})   # settings without a connection: festivals work alone
    day = date(2026, 12, 18)   # Christmas is in 7 days
    assert remind.run_user(store, UID_A, day) == 1
    assert remind.run_user(store, UID_A, day) == 0   # the job ran twice: no duplicate
    assert remind.run_user(store, UID_A, date(2026, 12, 22)) == 0   # 3 days out: the 7-day reminder was sent
    assert remind.run_user(store, UID_A, date(2026, 12, 24)) == 1   # the 1-day one
    notes = notify_store.recent(store, UID_A)["notifications"]
    assert len(notes) == 2 and "Christmas" in notes[0]["title"] and notes[0]["title"].endswith("tomorrow")
    assert notes[0]["link"] == "/calendar" and "plum cake" in notes[0]["body"]   # no recipe of that name: the dish name
    call(store, "PATCH /calendar/settings", {"festivals": False}, B)
    assert remind.run_user(store, "dev-b@example.com", day) == 0


def test_suggestion_links_to_the_plan_page_prefilled(store, fake):
    store.create("r1", "s.mp4", UID_A)
    store.update("r1", status="READY", recipe={"prep_ahead": [{"text_en": "Soak the rice", "lead_min": 720}]})
    store.list_recipe(UID_A, "r1", {"title": "Plum Cake", "servings": 4, "demo": False, "ingredients": [{"name": "flour", "canonical": "flour"}]})
    call(store, "PATCH /calendar/settings", {"leadDays": [7]})
    remind.run_user(store, UID_A, date(2026, 12, 18))
    n = notify_store.recent(store, UID_A)["notifications"][0]
    assert n["link"] == "/recipe/r1/plan?date=2026-12-25&servings=8&festival=christmas-2026"
    assert "Start ahead: Soak the rice (about 12 hours before)" in n["body"]


def test_a_failing_user_does_not_stop_the_job_and_users_page(store, fake, monkeypatch):
    for u in ("u1", "u2", "u3"):
        calendar_store.save(store, u, festivals=True)
    real = remind.run_user
    def flaky(s, uid, today):
        if uid == "u2":
            raise RuntimeError("boom")
        return real(s, uid, today)
    monkeypatch.setattr(remind, "run_user", flaky)
    assert remind.run_all(store, date(2026, 12, 18)) == {"users": 2, "failed": 1, "sent": 2}
    assert sorted(calendar_store.users(store)) == ["u1", "u2", "u3"]


def test_email_goes_only_to_the_accounts_own_address_and_a_refused_send_is_in_app_only(store, fake, monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "send", lambda to, subject, text, client=None: sent.append(to) or False)
    call(store, "PATCH /calendar/settings", {"emailOptIn": True, "email_to": "other@example.com"})
    assert remind.run_user(store, UID_A, date(2026, 12, 18)) == 1
    assert sent == ["a@example.com"]   # never the address in the request
    view = call(store, "GET /calendar/list")[1]
    assert view["settings"]["emailActive"] is False and len(notify_store.recent(store, UID_A)["notifications"]) == 1


def test_mailer_text_only_with_unsubscribe_note_and_never_raises(monkeypatch):
    monkeypatch.setenv("MAIL_FROM", "me@example.com")
    monkeypatch.setenv("APP_URLS", APP)

    class Ses:
        def send_email(self, **kw): self.kw = kw
    ses = Ses()
    assert mailer.send("a@example.com", "Hi", "Body", client=ses)
    assert ses.kw["FromEmailAddress"] == "me@example.com" and "#/calendar" in ses.kw["Content"]["Simple"]["Body"]["Text"]["Data"]

    class Sandbox:
        def send_email(self, **kw): raise RuntimeError("not verified")
    assert mailer.send("a@example.com", "Hi", "Body", client=Sandbox()) is False
    monkeypatch.delenv("MAIL_FROM")
    assert mailer.send("a@example.com", "Hi", "Body", client=ses) is False


def test_expired_connection_says_reconnect_and_festivals_still_work(store, fake):
    connect(store)
    call(store, "PATCH /calendar/settings", {"calendarId": "cal-1"})
    fake.grant_ok = False
    up = call(store, "GET /calendar/upcoming")[1]
    assert up["expired"] and any(i["kind"] == "festival" for i in up["items"])
    assert call(store, "GET /calendar/list")[1]["expired"] is True
    assert call(store, "PATCH /calendar/settings", {"calendarId": "cal-2"}) == (409, {"error": "Reconnect your calendar"})


def test_disconnect_revokes_at_nylas_and_deletes_stored_data(store, fake):
    connect(store)
    status, body = call(store, "DELETE /calendar/connection")
    assert status == 200 and body["connected"] is False
    assert ("DELETE", "/v3/grants/g-c1", {}, None) in fake.calls
    st = calendar_store.get(store, UID_A)
    assert st["grant_id"] is None and st["email"] is None and st["calendar_id"] is None
    assert UID_A in list(calendar_store.users(store))   # festival reminders and their choices stay
    assert call(store, "DELETE /calendar/connection", user=GUEST)[0] == 401


def test_lead_day_rules():
    from andaaz import suggest
    assert [suggest.lead_due(d, [7, 1]) for d in (8, 7, 5, 2, 1, 0, -1)] == [None, 7, 7, 7, 1, 1, None]
    assert suggest.lead_due(3, []) is None


def test_signing_in_once_is_enough_for_festival_reminders(store):
    from handlers.account_routes import _hello
    assert _hello({"_user": {"id": "guest:x", "email": None, "guest": True}}, store)["statusCode"] == 401
    assert _hello({"_user": {"id": "newbie", "email": "n@x", "guest": False}}, store)["statusCode"] == 200
    assert "newbie" in list(calendar_store.users(store))
    assert remind.run_user(store, "newbie", date(2027, 1, 8)) >= 1   # Pongal is a week away
