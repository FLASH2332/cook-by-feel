"""Notifications: idempotent keys, per-user isolation, guests, links, routes and one notice per pipeline outcome."""
import json
import time

import pytest

pytest.importorskip("moto")
from notefix import store  # noqa: E402,F401

from handlers import ask, notify_store, pipeline  # noqa: E402
from handlers.api import handler  # noqa: E402

GUEST = f"guest:{'a' * 32}"


def call(store, route, body=None, user="dev:a@example.com"):
    headers = {"authorization": f"Bearer {user}"} if user.startswith("dev:") else {"x-guest-id": user}
    r = handler({"routeKey": route, "headers": headers, "body": json.dumps(body) if body is not None else None}, None, store=store)
    return r["statusCode"], json.loads(r["body"])


def test_key_makes_it_idempotent_and_users_are_separate(store):
    assert notify_store.add(store, "u1", "k", "Hi", "b", "/x", key="e1#7")
    assert notify_store.add(store, "u1", "k", "Hi", "b", "/x", key="e1#7") is None
    assert notify_store.add(store, "u2", "k", "Hi", "b", "/x", key="e1#7")
    assert notify_store.add(store, "u1", "k", "Hi", "b", "/x", key="e1#1")
    assert len(notify_store.recent(store, "u1")["notifications"]) == 2
    assert notify_store.recent(store, "u3") == {"notifications": [], "unread": 0}


@pytest.mark.parametrize("link", ["https://evil.example", "//evil.example", "javascript:alert(1)", "recipe/1", "/a\\b", ""])
def test_links_stay_inside_the_app(store, link):
    with pytest.raises(ValueError):
        notify_store.add(store, "u1", "k", "t", "b", link)


def test_text_is_plain_and_short_and_ttl_differs_for_guests(store):
    notify_store.add(store, "u1", "k", "<b>Hi</b>\n" + "x" * 500, "b", "/x")
    notify_store.add(store, GUEST, "k", "t", "b", "/x")
    n = notify_store.recent(store, "u1")["notifications"][0]
    assert "<" not in n["title"] and "\n" not in n["title"] and len(n["title"]) <= 120
    ttl = lambda u: float(store.table.query(KeyConditionExpression="pk = :p", ExpressionAttributeValues={":p": f"USER#{u}"})["Items"][0]["expires"])
    assert ttl("u1") - time.time() > 50 * 86400 and ttl(GUEST) - time.time() < 8 * 86400


def test_routes_list_and_mark_read_for_guests_and_accounts(store):
    notify_store.add(store, GUEST, "k", "One", "b", "/x")
    notify_store.add(store, GUEST, "k", "Two", "b", "/y")
    status, body = call(store, "GET /notifications", user="a" * 32)
    assert status == 200 and body["unread"] == 2 and body["notifications"][0]["title"] == "Two"   # newest first
    one = body["notifications"][0]["id"]
    assert call(store, "POST /notifications/read", {"ids": [one]}, user="a" * 32)[1]["unread"] == 1
    assert call(store, "POST /notifications/read", {"all": True}, user="a" * 32)[1]["unread"] == 0
    assert call(store, "POST /notifications/read", {}, user="a" * 32)[0] == 400
    assert call(store, "GET /notifications")[1] == {"notifications": [], "unread": 0}   # another user sees none
    assert call(store, "POST /notifications/read", {"ids": [one]})[1]["unread"] == 0   # and cannot touch others'


def test_stranger_gets_401(store):
    r = handler({"routeKey": "GET /notifications", "headers": {}}, None, store=store)
    assert r["statusCode"] == 401


def _recipe(store, rid="r1", owner="u1", title="Pongal"):
    store.create(rid, "source.mp4", owner)
    return {**store.get(rid), "recipe": {"title": title}}


def test_one_notice_per_outcome_even_with_retries_and_the_ask_loop(store):
    item = _recipe(store)
    for asking in (True, True):   # a retried merge
        notify_store.recipe_outcome(store, "r1", item, True, asking)
    ask.done({"id": "r1"}, store)   # READY after Paati's questions: not a second notice
    notes = notify_store.recent(store, "u1")["notifications"]
    assert len(notes) == 1 and notes[0]["link"] == "/recipe/r1" and "questions" in notes[0]["body"]
    notify_store.recipe_outcome(store, "r1", None, False)
    notify_store.recipe_outcome(store, "r1", None, False)
    assert [n["kind"] for n in notify_store.recent(store, "u1")["notifications"]] == ["recipe_failed", "recipe_ready"]


def test_fail_notifies_the_owner_and_a_broken_notice_never_breaks_it(store, monkeypatch):
    _recipe(store, owner=GUEST)
    monkeypatch.setattr(pipeline, "_store", lambda: store)
    pipeline.fail({"id": "r1", "error": {"Error": "X", "Cause": "boom"}}, None)
    assert notify_store.recent(store, GUEST)["notifications"][0]["kind"] == "recipe_failed"

    def boom(*a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(notify_store, "add", boom)
    _recipe(store, "r2")
    pipeline.fail({"id": "r2"}, None)   # does not raise
    assert store.get("r2")["status"] == "FAILED"


def test_cached_video_reuse_notifies_once(store, monkeypatch):
    from test_api import GOOD, FakeStore  # noqa: F401
    seen = []
    monkeypatch.setattr(notify_store, "recipe_outcome", lambda *a, **k: seen.append(a[1]))

    class S(FakeStore):
        pass
    s = S()
    s.cache["e"] = {"title": "t"}
    rid = handler({"routeKey": "POST /recipes", "headers": {"x-andaaz-key": "k"}, "body": json.dumps(GOOD)}, None, store=s)
    rid = json.loads(rid["body"])["id"]
    s.objects[s.recipes[rid]["upload_key"]] = {"size": 5, "etag": "e"}
    assert handler({"routeKey": "POST /recipes/{id}/process", "headers": {"x-andaaz-key": "k"},
                    "pathParameters": {"id": rid}}, None, store=s)["statusCode"] == 202
    assert seen == [rid]
