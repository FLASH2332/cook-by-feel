import copy
import time
import json

import pytest

from andaaz import live
from handlers.api import handler
from test_api import FakeStore


class LiveStore(FakeStore):
    def __init__(self):
        super().__init__()
        self.invoked = []

    def create_live(self, rid, owner):
        self.recipes[rid] = {"status": "LIVE", "stage": "", "mode": "live", "recipe": None, "live": "{}"}

    def mutate_live(self, rid, change):
        state = json.loads(self.recipes[rid]["live"])
        result = change(state)
        self.recipes[rid]["live"] = json.dumps(state)
        return result, copy.deepcopy(state)

    def upload_url(self, key):
        return f"https://upload.example/{key}"

    def invoke(self, name, payload):
        self.invoked.append((name, payload))

    def claim(self, rid, old="UPLOADING"):
        if self.recipes[rid]["status"] != old:
            return False
        self.recipes[rid]["status"] = "PROCESSING"
        return True

    def update(self, rid, **fields):
        self.recipes[rid].update(fields)

    def start(self, rid, etag=None):
        self.started.append((rid, etag))


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("APP_KEY", "secret")
    monkeypatch.setenv("LIVE_WORKER", "seg-fn")
    monkeypatch.setenv("ANSWER_WORKER", "ans-fn")


def call(store, route, rid=None, body=None, **params):
    event = {"routeKey": route, "headers": {"x-andaaz-key": "secret"}, "body": json.dumps(body) if body else None,
             "pathParameters": {"id": rid, **params} if rid else None}
    r = handler(event, None, store=store)
    return r["statusCode"], json.loads(r["body"])


def session():
    store = LiveStore()
    rid = call(store, "POST /live", body={"consent": True})[1]["id"]
    return store, rid


def test_consent_is_needed():
    assert call(LiveStore(), "POST /live", body={"consent": False})[0] == 400


def test_segment_upload_then_done_starts_one_worker():
    store, rid = session()
    status, body = call(store, "POST /live/{id}/segments", rid, {"index": 2, "type": "video/webm;codecs=vp9"})
    assert status == 200 and body["uploadUrl"].endswith(f"live/{rid}/seg-002.webm")
    assert call(store, "POST /live/{id}/segments/{index}/done", rid, index="2")[0] == 409   # not uploaded yet
    store.objects[f"live/{rid}/seg-002.webm"] = {"size": 1, "etag": "e"}
    assert call(store, "POST /live/{id}/segments/{index}/done", rid, index="2")[0] == 202
    assert call(store, "POST /live/{id}/segments/{index}/done", rid, index="2")[0] == 202
    assert store.invoked == [("seg-fn", {"id": rid, "index": 2, "name": "seg-002.webm"})]
    assert call(store, "GET /live/{id}", rid)[1]["segmentsTotal"] == 1


def test_one_question_is_shown_and_answered():
    store, rid = session()
    store.mutate_live(rid, lambda s: live.add(s, [{"kind": "amount", "ingredient": "salt", "text_en": "Salt?"},
                                                  {"kind": "amount", "ingredient": "ghee", "text_en": "Ghee?"}], time.time()))
    state = call(store, "GET /live/{id}", rid)[1]
    assert state["question"]["text_en"] == "Salt?" and state["queued"] == 1
    assert call(store, "POST /live/{id}/answer", rid, {"questionId": "lq1", "text": "konjam"})[0] == 202
    assert call(store, "POST /live/{id}/answer", rid, {"questionId": "lq1", "text": "konjam"})[0] == 409
    assert store.invoked[-1] == ("ans-fn", {"action": "live_answer", "id": rid, "questionId": "lq1",
                                            "text": "konjam", "audioKey": None})
    state = call(store, "GET /live/{id}", rid)[1]
    assert state["question"] is None and state["answered"] == 1   # cooldown


def test_finish_starts_the_live_workflow_once():
    store, rid = session()
    assert call(store, "POST /live/{id}/finish", rid)[0] == 409   # nothing recorded
    store.mutate_live(rid, lambda s: s.update(uploaded=[0]))
    assert call(store, "POST /live/{id}/finish", rid)[0] == 202
    assert call(store, "POST /live/{id}/finish", rid)[0] == 409
    assert store.started == [(rid, None)]
