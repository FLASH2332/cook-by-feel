"""Live cooking routes: the cook's phone uploads short segments while she cooks and gets one question at a time."""
import json
import os
import time
import uuid

from andaaz import credits, live
from handlers.api import _error, _reply
from handlers.ask_routes import answer_fields, audio_upload
from handlers.identity import current_user

MAX_SEGMENTS = 40   # about 30-40 minutes of cooking
VIDEO_TYPES = {"video/webm": "webm", "video/mp4": "mp4", "video/quicktime": "mov"}


def _body(event) -> dict:
    return json.loads(event.get("body") or "{}")


def _start(event, store):
    if _body(event).get("consent") is not True:
        return _error(400, "The family's consent is needed before recording")
    rid = uuid.uuid4().hex
    store.create_live(rid, current_user(event)["id"])
    if cook := credits.cook_name(_body(event).get("cookName")):
        store.update(rid, cook_name=cook)
    return _reply(201, {"id": rid})


def _live(route):
    """Mutating live routes only work on a live session that is still recording."""
    def checked(rid, item, store, event):
        if item.get("mode") != "live" or item["status"] != "LIVE":
            return _error(409, "This cooking session has finished")
        return route(rid, item, store, event)
    return checked


def _segment_url(rid, item, store, event):
    body = _body(event)
    index, ext = body.get("index"), VIDEO_TYPES.get(str(body.get("type", "")).split(";")[0])
    if type(index) is not int or not 0 <= index < MAX_SEGMENTS:
        return _error(400, f"Segment index must be 0 to {MAX_SEGMENTS - 1}")
    if not ext:
        return _error(400, "Record webm or mp4 video")

    def remember(state):   # the worker needs the file name, and "done" checks the upload by it
        state.setdefault("files", {})[str(index)] = f"seg-{index:03}.{ext}"

    store.mutate_live(rid, remember)
    return _reply(200, {"uploadUrl": store.upload_url(f"live/{rid}/seg-{index:03}.{ext}")})


def _segment_done(rid, item, store, event):
    given = (event.get("pathParameters") or {}).get("index", "")
    if not (given.isascii() and given.isdigit()):
        return _error(400, "Segment index must be a number")
    index = int(given)
    name = json.loads(item["live"]).get("files", {}).get(str(index))
    if not name or not store.head(f"live/{rid}/{name}"):
        return _error(409, "The segment has not finished uploading")

    def mark(state):
        if index in state.setdefault("uploaded", []):
            return False
        state["uploaded"].append(index)
        return True

    if store.mutate_live(rid, mark)[0]:   # a repeated "done" does not process the segment twice
        store.invoke(os.environ["LIVE_WORKER"], {"id": rid, "index": index, "name": name})
    return _reply(202, {})


def _state(rid, item, store, event):
    if item["status"] == "LIVE":
        _, state = store.mutate_live(rid, lambda s: live.tick(s, time.time()))
    else:
        state = json.loads(item.get("live") or "{}")
    shown = live.shown(state)
    return _reply(200, {"status": item["status"], **live.counts(state),
                        "question": live.as_question(shown) if shown else None})


def _answer_audio(rid, item, store, event):
    body = _body(event)
    return audio_upload(store, rid, body.get("questionId", ""), body.get("type"))


def _answer(rid, item, store, event):
    body = _body(event)
    qid, text, audio_key = body.get("questionId", ""), *answer_fields(body)
    if audio_key and not audio_key.startswith(f"answers/{rid}/{qid}."):
        return _error(400, "Unknown recording")
    if not text and not (audio_key and store.head(audio_key)):
        return _error(400, "Type or record an answer")
    result, _ = store.mutate_live(rid, lambda s: live.answer(s, qid, time.time(), text or None, audio_key))
    if result != "ok":
        return _error(404 if result == "missing" else 409, "No such question" if result == "missing"
                      else "This question was already answered")
    store.invoke(os.environ["ANSWER_WORKER"], {"action": "live_answer", "id": rid, "questionId": qid,
                                               "text": text or None, "audioKey": None if text else audio_key})
    return _reply(202, {})


def _later(rid, item, store, event):
    qid = _body(event).get("questionId", "")
    moved, _ = store.mutate_live(rid, lambda s: live.later(s, qid, time.time()))
    return _reply(202, {}) if moved else _error(409, "That question is not being asked now")


def _finish(rid, item, store, event):
    if not json.loads(item["live"]).get("uploaded"):
        return _error(409, "Nothing has been recorded yet")
    if not store.claim(rid, old="LIVE"):
        return _error(409, "This cooking session has already finished")
    store.update(rid, stage="Finishing the last pieces")
    store.start(rid)
    return _reply(202, {})


RECIPE = {
    "POST /live/{id}/segments": _live(_segment_url),
    "POST /live/{id}/segments/{index}/done": _live(_segment_done),
    "GET /live/{id}": _state,
    "POST /live/{id}/answer/audio": _live(_answer_audio),
    "POST /live/{id}/answer": _live(_answer),
    "POST /live/{id}/later": _live(_later),
    "POST /live/{id}/finish": _live(_finish),
}
OTHER = {"POST /live": _start}
KEYLESS: set[str] = set()
