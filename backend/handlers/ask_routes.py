"""After-cooking questions: the cook opens a link with a per-question token, sees the moment, and answers.

The token stands for a Step Functions task token; answering resumes the paused workflow exactly once.
"""
import json

from handlers.api import _error, _reply

AUDIO_TYPES = {"audio/webm": "webm", "audio/mp4": "mp4", "audio/ogg": "ogg", "audio/wav": "wav", "audio/mpeg": "mp3"}
# Step Functions errors for a task that can no longer be resumed (timed out, finished, or bad token).
GONE = ("TaskTimedOut", "TaskDoesNotExist", "InvalidToken")


def audio_upload(store, rid: str, qid: str, content_type: str | None) -> dict:
    """Presigned PUT for a recorded answer. Browsers record webm (Chrome) or mp4 (Safari)."""
    ext = AUDIO_TYPES.get(str(content_type or "audio/webm").split(";")[0])
    if not ext or not isinstance(qid, str) or not qid.isalnum():
        return _error(400, "Record webm, mp4 or ogg audio")
    key = f"answers/{rid}/{qid}.{ext}"
    return _reply(200, {"uploadUrl": store.upload_url(key), "audioKey": key})


def answer_fields(body: dict) -> tuple[str, str | None]:
    """The typed answer (stripped) and the recording's key, each empty when missing or not text."""
    text, key = body.get("text"), body.get("audioKey")
    return (text.strip() if isinstance(text, str) else ""), (key if isinstance(key, str) and key else None)


def _find(event, store):
    token = (event.get("pathParameters") or {}).get("token", "")
    return token, store.get_token(token) if token else None


def _view(event, store):
    token, t = _find(event, store)
    if not t:
        return _error(404, "This link is not valid")
    rid = t["recipe_id"]
    recipe = store.get(rid)["recipe"]
    question = next(q for q in recipe["questions"] if q["id"] == t["question_id"])
    step = next((s for s in recipe["steps"] if s["id"] == question["step_id"]
                 or question["ingredient_id"] in s["ingredient_ids"]), None)
    return _reply(200, {"question": question, "recipeTitle": recipe["title"], "clipUrl": store.video_url(rid),
                        "start_s": step["start_s"] if step else 0, "end_s": step["end_s"] if step else 0})


def _audio(event, store):
    token, t = _find(event, store)
    if not t:
        return _error(404, "This link is not valid")
    if t["status"] != "open":
        return _error(409, "This question was already answered")
    return audio_upload(store, t["recipe_id"], t["question_id"], json.loads(event.get("body") or "{}").get("type"))


def _answer(event, store):
    token, t = _find(event, store)
    if not t:
        return _error(404, "This link is not valid")
    body = json.loads(event.get("body") or "{}")
    text, audio_key = answer_fields(body)
    if audio_key and not audio_key.startswith(f"answers/{t['recipe_id']}/{t['question_id']}."):
        return _error(400, "Unknown recording")
    if not text and not (audio_key and store.head(audio_key)):
        return _error(400, "Type or record an answer")
    if not store.set_token(token, "answering", old="open"):   # a second tap, or another phone
        return _error(409, "This question was already answered")
    answer = {"text": text} if text else {"audioKey": audio_key}
    try:
        store.sfn.send_task_success(taskToken=t["task_token"], output=json.dumps(
            {"id": t["recipe_id"], "questionId": t["question_id"], "answer": answer}, ensure_ascii=False))
    except Exception as e:
        if type(e).__name__ in GONE:
            store.set_token(token, "expired")
            return _error(409, "This question has expired")
        store.set_token(token, "open")   # let her try again
        raise
    store.set_token(token, "answered")
    return _reply(202, {})


RECIPE: dict = {}
OTHER = {"GET /ask/{token}": _view, "POST /ask/{token}/audio": _audio, "POST /ask/{token}": _answer}
KEYLESS = {"POST /ask/{token}/audio", "POST /ask/{token}"}
