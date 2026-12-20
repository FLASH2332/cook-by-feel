"""The whole workflow on fake AWS (moto): the real API, Store, pipeline tasks, Ask and live workers, driven by
scripts/local.py's run_pipeline (the same states as statemachine/pipeline.asl.json). Only ffmpeg and the model are
faked, so every failure can be injected: each must end in a readable FAILED message or a degraded recipe, never a
recipe left in PROCESSING, and never a stack trace shown to the cook."""
import json
import os
import sys
import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("moto")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import local  # noqa: E402
from moto import mock_aws  # noqa: E402

from andaaz import live as session  # noqa: E402
from handlers import api, ask, illustrate, live, pipeline  # noqa: E402
from tests.test_api_edges import RAW  # noqa: E402

KEY = "local-dev-key-0000"
MERGED = {**RAW, "ingredients": RAW["ingredients"] + [{"id": "salt", "name": "salt", "category": "salt", "amount": {"phrase_key": "to_taste"}}]}


class Model:
    """Answers each Andaaz prompt by its opening words; `merge` may be replaced with any text or exception."""

    def __init__(self):
        self.merge, self.parse = json.dumps(MERGED), '{"understood": true, "min": 2, "max": 2, "unit": "tbsp"}'
        self.questions = '{"questions": [{"kind": "amount", "ingredient": "ghee", "text_en": "How much ghee?"}]}'

    def converse(self, modelId, messages, inferenceConfig, **_):
        prompt = messages[-1]["content"][-1]["text"]
        reply = (self.merge if prompt.startswith("You are writing a recipe") else
                 self.parse if prompt.startswith("A grandmother answered") else
                 self.questions if prompt.startswith("A grandmother is cooking") else "{}")
        if isinstance(reply, Exception):
            raise reply
        return {"stopReason": "end_turn", "output": {"message": {"role": "assistant", "content": [{"text": reply}]}}}


@pytest.fixture
def rig(monkeypatch):
    saved = dict(os.environ)
    monkeypatch.setenv("ANDAAZ_APP_KEY", KEY)   # not the real one from a .env on this computer
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("SPEECH_PROVIDER", "none")
    monkeypatch.setenv("ASK_TIMEOUT_S", "30")
    local._settings()
    import handlers.store as store_module
    monkeypatch.setattr(store_module.Store, "__init__", store_module.Store.__init__)
    monkeypatch.setattr(store_module.Store, "invoke", store_module.Store.invoke)
    model = Model()
    for module in (pipeline, ask, live):
        monkeypatch.setattr(module, "_model_client", lambda: model)
    monkeypatch.setattr(pipeline, "prepare", fake_prepare)
    monkeypatch.setattr(pipeline, "cut", fake_cut)
    monkeypatch.setattr(pipeline, "join", lambda event, context: {})
    monkeypatch.setattr(pipeline, "observe", lambda client, video, start, end, tmp: ([{"start_s": start, "end_s": end, "what": "x"}], False))
    monkeypatch.setattr(illustrate, "handler", lambda event, context: {})
    monkeypatch.setattr(local.time, "sleep", lambda s: None)   # Retry waits; the tests poll with Event().wait
    with mock_aws():
        local._resources()
        local._patch_store()
        yield Rig(model)
        for slot in list(local.LocalSfn.waiting.values()):   # let a pipeline still waiting for Paati finish before AWS goes away
            slot["event"].set()
        local.LocalSfn.waiting.clear()
        threading.Event().wait(0.4)
    os.environ.clear()
    os.environ.update(saved)


CHUNKS = 3


def fake_prepare(event, context):
    store = pipeline._store()
    store.update(event["id"], stage="Listening and watching", chunks_total=3 * CHUNKS, chunks_done=0)
    return {**event, "duration_s": 90.0 * CHUNKS, "chunks": [
        {"index": n, "start_s": 90.0 * n, "end_s": 90.0 * (n + 1), "has_audio": True, "source_key": "x"} for n in range(CHUNKS)]}


def fake_cut(event, context):
    store, chunk = pipeline._store(), event["chunk"]
    store.put_bytes(f"work/{event['id']}/chunk-{chunk['index']:02}.mp4", b"v", "video/mp4")
    store.add(event["id"], chunks_done=1)
    return {"id": event["id"], "chunk": {**chunk, "video_key": f"work/{event['id']}/chunk-{chunk['index']:02}.mp4",
                                         "audio_key": f"work/{event['id']}/chunk-{chunk['index']:02}.wav", "playback_key": "p"}}


def request(route, body=None, key=KEY, **params):
    r = api.handler({"routeKey": route, "headers": {"x-andaaz-key": key}, "body": json.dumps(body) if body is not None else None,
                     "pathParameters": params or None}, None)
    return r["statusCode"], json.loads(r["body"])


class Rig:
    def __init__(self, model):
        self.model = model

    def upload(self, content=b"video"):
        status, body = request("POST /recipes", {"consent": True, "filename": "a.mp4", "size": max(len(content), 1)})
        assert status == 201
        store = pipeline._store()
        store.s3.put_object(Bucket=os.environ["BUCKET"], Key=store.get(body["id"])["upload_key"], Body=content)
        return body["id"]

    def process(self, rid):
        return request("POST /recipes/{id}/process", {}, id=rid)

    def item(self, rid):
        return pipeline._store().get(rid)

    def wait(self, rid, *statuses, seconds=15):
        end = time.time() + seconds
        while time.time() < end:
            if self.item(rid)["status"] in statuses:
                return self.item(rid)
            threading.Event().wait(0.02)
        raise AssertionError(f"{rid} stayed {self.item(rid)['status']} ({self.item(rid)['stage']})")

    def answer_each(self, rid, body, seconds=15):
        """Answer every question Paati is asked, one link at a time, until the recipe is READY; returns the links."""
        links, end = [], time.time() + seconds
        while self.item(rid)["status"] != "READY" and time.time() < end:
            item = self.item(rid)
            link = (item.get("ask_links") or [{}])[0]
            if item["status"] == "ASKING" and link and link not in links:
                links.append(link)
                assert request("POST /ask/{token}", body(link) if callable(body) else body, key="", token=link["token"])[0] == 202
            threading.Event().wait(0.02)
        return links

    def run(self, **kw):
        rid = self.upload(**kw)
        assert self.process(rid)[0] == 202
        return rid


def readable(item):
    assert item["status"] == "FAILED" and item["stage"].startswith("We could not read this video")
    assert "Traceback" not in item["stage"] and 'File "' not in item["stage"] and len(item["stage"]) < 400
    return item["stage"]


class Boom(Exception):
    pass


def raising(error, after=0):
    calls = []

    def fn(*args, **kw):
        calls.append(1)
        if len(calls) > after:
            raise error
        return [] if fn.returns is None else fn.returns
    fn.returns = None
    return fn


# --- the upload path ---------------------------------------------------------------------------------------------

def test_the_happy_path_ends_asking_then_ready_with_her_answer(rig):
    rid = rig.run()
    item, end = rig.wait(rid, "ASKING"), time.time() + 15
    while not item.get("ask_links") and time.time() < end:   # the first link is made just after the status changes
        threading.Event().wait(0.02)
        item = rig.item(rid)
    assert item["recipe"]["title"] == "Pongal" and item["ask_links"] and not item["recipe"]["steps"][0]["flags"]
    link = item["ask_links"][0]
    assert request("GET /ask/{token}", token=link["token"])[0] == 200
    links = rig.answer_each(rid, {"text": "2 tablespoons"})
    done = rig.wait(rid, "READY")
    ghee = next(i for i in done["recipe"]["ingredients"] if i["id"] == "ghee")["amount"]
    assert len(links) == 2 and (ghee["min"], ghee["unit"], ghee["confirmed"]) == (2, "tbsp", True) and done["ask_links"] == []
    assert request("POST /ask/{token}", {"text": "again"}, key="", token=link["token"])[0] == 409   # a second answer


def test_nobody_answers_in_time_the_question_is_skipped_and_a_late_answer_is_409(rig, monkeypatch):
    monkeypatch.setenv("ASK_TIMEOUT_S", "0.2")
    rid = rig.run()
    done = rig.wait(rid, "READY")
    assert [q["status"] for q in done["recipe"]["questions"]] == ["skipped", "skipped"] and done["ask_links"] == []
    tokens = [i["pk"][4:] for i in pipeline._store().table.scan()["Items"] if i["pk"].startswith("ASK#")]
    assert tokens and all(request("POST /ask/{token}", {"text": "late"}, key="", token=t)[0] == 409 for t in tokens)


def test_an_answer_to_an_unknown_link_is_404(rig):
    assert request("POST /ask/{token}", {"text": "x"}, key="", token="nope")[0] == 404
    assert request("GET /ask/{token}", token="nope")[0] == 404


def test_her_answer_the_model_cannot_read_is_kept_as_words(rig):
    rig.model.parse = "I don't know"
    rid = rig.run()
    rig.wait(rid, "ASKING")
    rig.answer_each(rid, {"text": "a good amount"})
    done = rig.wait(rid, "READY")
    assert [(q["status"], q["answer"]) for q in done["recipe"]["questions"]] == [("answered", "a good amount")] * 2
    assert next(i for i in done["recipe"]["ingredients"] if i["id"] == "ghee")["amount"]["confirmed"] is False


def test_an_answer_that_is_only_a_recording_nobody_can_hear_is_skipped(rig):
    rid = rig.run()
    rig.wait(rid, "ASKING")
    for q in ("q1", "q2"):
        pipeline._store().put_bytes(f"answers/{rid}/{q}.webm", b"audio", "audio/webm")
    rig.answer_each(rid, lambda link: {"audioKey": f"answers/{rid}/{link['questionId']}.webm"})
    assert [q["status"] for q in rig.wait(rid, "READY")["recipe"]["questions"]] == ["skipped", "skipped"]


FAILURES = {   # what is injected -> text the cook must be shown
    "transcribe fails": (lambda m: m.setattr(pipeline, "_listen", raising(RuntimeError("Transcribe job failed: bad audio"))),
                         "Transcribe job failed"),
    "model cannot be reached while watching": (lambda m: m.setattr(pipeline, "observe", raising(RuntimeError("Model API returned 401: bad key"))),
                                                "Model API returned 401"),
    "model busy for ever": (lambda m: m.setattr(pipeline, "observe", raising(type("ThrottlingException", (Exception,), {})("Model API returned 429 after 3 retries"))),
                            "returned 429"),
    "watch always replies badly": (lambda m: m.setattr(pipeline, "observe", raising(ValueError("Model did not return JSON"))), "did not return JSON"),
    "one chunk of three fails": (lambda m: m.setattr(pipeline, "observe", raising(ValueError("chunk unreadable"), after=2)), "chunk unreadable"),
    "merge finds no steps": (lambda m: setattr(m, "merge", '{"title": "x", "steps": []}'), "No cooking steps"),
    "merge returns prose": (lambda m: setattr(m, "merge", "I could not write a recipe."), "did not return JSON"),
    "merge is cut off twice": (lambda m: setattr(m, "merge", "x"), None),
    "the model errors at merge": (lambda m: setattr(m, "merge", RuntimeError("Model API returned 500: boom")), "returned 500"),
}


@pytest.mark.parametrize("name", [n for n in FAILURES if n != "merge is cut off twice"])
def test_a_failing_stage_ends_failed_with_a_readable_message(rig, monkeypatch, name):
    inject, expected = FAILURES[name]
    inject(rig.model if "merge" in name or "errors at merge" in name else monkeypatch)
    stage = readable(rig.wait(rig.run(), "FAILED"))
    assert expected in stage


def test_the_model_stumbles_once_on_the_watch_and_the_recipe_still_comes(rig, monkeypatch):
    calls = []

    def watch(client, video, start, end, tmp):
        calls.append(1)
        if len(calls) == 1:
            raise ValueError("Model did not return JSON")
        return [{"start_s": start, "end_s": end, "what": "x"}], False
    monkeypatch.setattr(pipeline, "observe", watch)
    assert rig.wait(rig.run(), "ASKING", "READY")["recipe"]["steps"] and len(calls) == CHUNKS + 1


def test_illustrate_failing_still_gives_the_recipe(rig, monkeypatch):
    monkeypatch.setattr(illustrate, "handler", raising(RuntimeError("ffmpeg missing")))
    assert rig.wait(rig.run(), "ASKING", "READY")["recipe"]["steps"]


def test_a_video_without_sound_gives_a_recipe_with_a_notice(rig, monkeypatch):
    monkeypatch.setattr(pipeline, "cut", lambda event, context: {**fake_cut(event, context), "chunk": {
        **fake_cut(event, context)["chunk"], "audio_key": None}})
    assert "no_speech" in rig.wait(rig.run(), "ASKING", "READY")["recipe"]["notices"]


def test_the_cooks_own_recording_failing_to_prepare_is_a_readable_failure(rig, monkeypatch):
    monkeypatch.setattr(pipeline, "prepare", raising(ValueError("Video is longer than 1800 seconds")))
    assert "longer than 1800 seconds" in readable(rig.wait(rig.run(), "FAILED"))


def test_a_second_process_is_refused_and_the_first_is_not_disturbed(rig):
    rid = rig.run()
    assert rig.process(rid)[0] == 409
    assert rig.wait(rid, "ASKING", "READY")["recipe"]


def test_reading_a_recipe_while_it_is_processing(rig, monkeypatch):
    gate = threading.Event()
    monkeypatch.setattr(pipeline, "prepare", lambda event, context: (gate.wait(10), fake_prepare(event, context))[1])
    rid = rig.run()
    status, body = request("GET /recipes/{id}", id=rid)
    assert status == 200 and body["status"] == "PROCESSING" and body["recipe"] is None and body["videoUrl"] is None
    assert isinstance(body["progress"]["done"], int)   # DynamoDB gives Decimals; JSON must carry plain numbers
    gate.set()
    rig.wait(rid, "ASKING", "READY")


def test_the_same_video_again_is_served_from_the_first_recipe(rig):
    first = rig.run(content=b"same")
    rig.wait(first, "ASKING")
    rid = rig.upload(content=b"same")
    assert rig.process(rid)[0] == 202 and rig.item(rid)["status"] in ("PROCESSING", "READY")


# --- the fail task itself ----------------------------------------------------------------------------------------

def test_an_execution_that_ended_without_mark_failed_is_marked_by_the_event_rule(rig):
    rid = rig.upload()
    pipeline._store().claim(rid)
    event = {"detail": {"name": rid, "status": "FAILED", "error": "States.DataLimitExceeded", "cause": "The state exceeded 256 KB"}}
    pipeline.fail(event, None)
    stage = readable(rig.item(rid))
    assert "States.DataLimitExceeded" in stage
    pipeline.fail({"detail": {"name": rid, "status": "FAILED"}}, None)   # a second event changes nothing
    assert rig.item(rid)["stage"] == stage


@pytest.mark.parametrize("status", ["READY", "ASKING", "FAILED"])
def test_the_event_rule_never_touches_a_recipe_that_is_not_processing(rig, status):
    rid = rig.upload()
    pipeline._store().update(rid, status=status, stage="keep")
    pipeline.fail({"detail": {"name": rid, "status": "TIMED_OUT"}}, None)
    assert (rig.item(rid)["status"], rig.item(rid)["stage"]) == (status, "keep")


def test_a_failed_ffprobe_says_the_file_is_damaged_not_its_command_line(rig):
    rid = rig.upload()
    cause = "Command '['ffprobe', '-v', 'error', '-of', 'json', '/tmp/tmpx/source.mp4']' returned non-zero exit status 1."
    pipeline.fail({"id": rid, "error": {"Error": "CalledProcessError", "Cause": cause}}, None)
    stage = readable(rig.item(rid))
    assert "damaged or not a video" in stage and "/tmp" not in stage and "-v" not in stage


@pytest.mark.parametrize("cause", ['{"errorMessage": "No cooking steps were found", "errorType": "ValueError"}', "plain text", "", "x" * 5000])
def test_fail_messages_stay_short_and_readable(rig, cause):
    rid = rig.upload()
    pipeline.fail({"id": rid, "error": {"Error": "ValueError", "Cause": cause}}, None)
    readable(rig.item(rid))


# --- live sessions -----------------------------------------------------------------------------------------------

@pytest.fixture
def liverig(rig, monkeypatch):
    def read(store, rid, index, src, tmp):
        if index in rig.broken:
            raise RuntimeError("segment unreadable")
        prefix = f"work/{rid}/seg-{index:03}"
        store.put_json(f"{prefix}/speech.json", [{"start_s": 0.0, "end_s": 5.0, "text": "konjam nei"}])
        store.put_json(f"{prefix}/watch.json", [{"start_s": 0.0, "end_s": 5.0, "what": f"segment {index}"}])
        store.put_bytes(f"{prefix}/playback.mp4", b"p", "video/mp4")
        return {"duration_s": 50.0, "playback_key": f"{prefix}/playback.mp4", "speech_key": f"{prefix}/speech.json",
                "watch_key": f"{prefix}/watch.json", "resplit": False}
    rig.broken = set()
    monkeypatch.setattr(live, "_read", read)
    import media.app
    monkeypatch.setattr(media.app, "concat", lambda parts, dst: Path(dst).write_bytes(b"joined"))
    return rig


def segment(rig, rid, index, store=None):
    status, body = request("POST /live/{id}/segments", {"index": index, "type": "video/webm"}, id=rid)
    assert status == 200
    name = f"seg-{index:03}.webm"
    store = pipeline._store()
    store.s3.put_object(Bucket=os.environ["BUCKET"], Key=f"live/{rid}/{name}", Body=b"webm")
    return request("POST /live/{id}/segments/{index}/done", {}, id=rid, index=str(index))[0]


def settle(rig, rid, count):
    end = time.time() + 10
    while time.time() < end and json.loads(rig.item(rid)["live"]).get("segments", {}).keys().__len__() < count:
        threading.Event().wait(0.02)


def start_live(rig):
    status, body = request("POST /live", {"consent": True})
    assert status == 201
    return body["id"]


def test_segments_that_finish_out_of_order_still_make_one_recipe(liverig):
    rid = start_live(liverig)
    for done, index in enumerate((2, 0, 1), 1):
        assert segment(liverig, rid, index) == 202
        settle(liverig, rid, done)   # one at a time: moto does not make parallel conditional writes atomic, DynamoDB does
    assert request("POST /live/{id}/finish", {}, id=rid)[0] == 202
    done = liverig.wait(rid, "ASKING", "READY")
    assert done["recipe"]["mode"] == "live" and done["recipe"]["duration_s"] == 150.0
    assert request("POST /live/{id}/finish", {}, id=rid)[0] == 409                      # twice
    assert request("POST /live/{id}/answer", {"questionId": "lq1", "text": "x"}, id=rid)[0] == 409   # after finish
    assert request("POST /live/{id}/segments", {"index": 5, "type": "video/webm"}, id=rid)[0] == 409


def test_one_segment_failing_leaves_it_out_and_the_rest_make_the_recipe(liverig):
    liverig.broken = {1}
    rid = start_live(liverig)
    for index in range(3):
        segment(liverig, rid, index)
        settle(liverig, rid, index + 1)
    request("POST /live/{id}/finish", {}, id=rid)
    assert liverig.wait(rid, "ASKING", "READY")["recipe"]["duration_s"] == 100.0


def test_every_segment_failing_is_a_readable_failure(liverig):
    liverig.broken = {0, 1}
    rid = start_live(liverig)
    for index in range(2):
        segment(liverig, rid, index)
        settle(liverig, rid, index + 1)
    request("POST /live/{id}/finish", {}, id=rid)
    assert "Nothing usable was recorded" in readable(liverig.wait(rid, "FAILED"))


def test_finish_with_nothing_recorded_is_refused_and_the_session_stays_open(liverig):
    rid = start_live(liverig)
    assert request("POST /live/{id}/finish", {}, id=rid)[0] == 409
    assert liverig.item(rid)["status"] == "LIVE" and segment(liverig, rid, 0) == 202


def test_a_segment_worker_that_never_reports_ends_failed_not_stuck(liverig, monkeypatch):
    import handlers.store
    monkeypatch.setattr(handlers.store.Store, "invoke", lambda self, name, payload: None)   # Lambda never ran the worker
    rid = start_live(liverig)
    segment(liverig, rid, 0)
    request("POST /live/{id}/finish", {}, id=rid)
    assert "never finished" in readable(liverig.wait(rid, "FAILED"))


def test_a_spoken_answer_whose_worker_died_does_not_fail_the_recording(liverig, monkeypatch):
    rid = start_live(liverig)
    segment(liverig, rid, 0)
    settle(liverig, rid, 1)

    end = time.time() + 10
    while time.time() < end and '"lq1"' not in liverig.item(rid)["live"]:   # it is saved just after the segment
        threading.Event().wait(0.02)

    def hold(state):   # the question the segment worker asked is answered by voice, and the transcription never comes back
        session.tick(state, time.time() - 399)
        assert session.answer(state, "lq1", time.time() - 350, audio_key=f"answers/{rid}/lq1.webm") == "ok"
    pipeline._store().mutate_live(rid, hold)
    request("POST /live/{id}/finish", {}, id=rid)
    assert liverig.wait(rid, "ASKING", "READY")["recipe"]["steps"]
