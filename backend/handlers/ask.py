"""Answer tasks (zip function): Step Functions' after-cooking question loop, and the live-answer worker.

One Lambda, dispatched on event["action"]:
  register     invoked with .waitForTaskToken: makes the cook's link for one question
  apply        her answer (from send_task_success): transcribe, parse, put into the recipe
  skip         the 24 h wait ran out
  done         all questions handled: the recipe is READY
  live_answer  async, from POST /live/{id}/answer: transcribe / parse an answer given while cooking
"""
import os
import secrets
import time

from andaaz import live
from andaaz.answers import apply_answer
from handlers import bedrock, notify_store
from handlers.models import client as _model_client

AMOUNT_KINDS = ("amount", "to_taste")


def _store():
    from handlers.store import Store
    return Store()


def hear(store, rid: str, audio_key: str) -> str:
    """Her recorded answer as text ("" if no speech was found)."""
    provider = os.environ.get("SPEECH_PROVIDER")
    if provider == "none":
        return ""
    if provider == "gemini":
        from handlers import gemini_speech
        return " ".join(s["text"] for s in gemini_speech.transcribe(store, audio_key, 0))
    if provider == "groq":
        from handlers import groq
        return " ".join(s["text"] for s in groq.transcribe(store, audio_key, 0))
    if provider == "whisper":
        import tempfile
        from pathlib import Path

        from media.app import ffmpeg, transcribe
        with tempfile.TemporaryDirectory() as tmp:
            src, wav = Path(tmp) / Path(audio_key).name, Path(tmp) / "answer.wav"
            store.s3.download_file(store.bucket, audio_key, str(src))
            ffmpeg("-i", src, "-vn", "-ac", "1", "-ar", "16000", wav)
            return " ".join(s["text"] for s in transcribe(wav, 0))
    import boto3

    from handlers.speech import transcribe_job
    segments = transcribe_job(boto3.client("transcribe"), store.get_json, bucket=store.bucket, audio_key=audio_key,
                              recipe_id=rid, index=int(time.time() * 1000) % 10**9, offset_s=0,
                              media_format=audio_key.rsplit(".", 1)[-1])
    return " ".join(s["text"] for s in segments)


def _parse(question: dict, words: str) -> dict | None:
    try:
        return bedrock.parse_answer(_model_client(), os.environ["TEXT_MODEL_ID"], question, words)
    except Exception as e:   # her words are kept either way; only the amount stays unresolved
        print(f"parse_answer failed: {e!r}")
        return None


def _question(recipe: dict, qid: str) -> dict:
    return next(q for q in recipe["questions"] if q["id"] == qid)


def register(event, store):
    rid, qid, token = event["id"], event["questionId"], secrets.token_urlsafe(24)
    store.put_token(token, rid, qid, event["taskToken"])
    recipe = store.get(rid)["recipe"]
    _question(recipe, qid)["status"] = "asked"
    store.update(rid, recipe=recipe, ask_links=[{"questionId": qid, "token": token}])
    return {}


def apply(event, store):
    rid, qid, answer = event["id"], event["questionId"], event["answer"]
    words = answer.get("text") or hear(store, rid, answer["audioKey"])
    recipe = store.get(rid)["recipe"]
    question = _question(recipe, qid)
    if words:
        recipe = apply_answer(recipe, qid, words, _parse(question, words) if question["kind"] in AMOUNT_KINDS else None)
    else:
        question["status"] = "skipped"   # nothing could be heard
    store.update(rid, recipe=recipe)
    return {}


def skip(event, store):
    recipe = store.get(event["id"])["recipe"]
    question = _question(recipe, event["questionId"])
    if question["status"] != "answered":
        question["status"] = "skipped"
        store.update(event["id"], recipe=recipe)
    return {}


def done(event, store):
    store.update(event["id"], status="READY", stage="", ask_links=[])
    notify_store.recipe_outcome(store, event["id"], None, True)   # same key as merge: no second notice
    return {}


def live_answer(event, store):
    rid, qid = event["id"], event["questionId"]
    try:
        words = event.get("text") or hear(store, rid, event["audioKey"])
    except Exception as e:   # finish waits for every answer, so a failure must still be recorded
        print(f"could not transcribe live answer {qid}: {e!r}")
        words = ""
    _, state = store.mutate_live(rid, lambda s: None)
    question = next(q for q in state["questions"] if q["id"] == qid)
    amount = _parse(question, words) if words and question["kind"] in AMOUNT_KINDS else None
    store.mutate_live(rid, lambda s: live.heard(s, qid, words, amount))
    return {}


ACTIONS = {f.__name__: f for f in (register, apply, skip, done, live_answer)}


def task(event, context):
    return ACTIONS[event["action"]](event, _store())
