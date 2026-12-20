"""Routes for the person following a recipe: questions, step audio, and the family's own measures."""
import hashlib
import json
import os
from urllib.parse import unquote

from andaaz import assist
from andaaz.safety import check_text
from handlers import bedrock, tts
from handlers.api import _error, _reply
from handlers.identity import current_user, owner_of
from handlers.models import client as model_client

MAX_QUESTION = 500
VOICES = {"hi": "hi-IN", "en": "en-IN"}


def polly():
    import boto3
    return boto3.client("polly")


def _body(event):
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return None
    return body if isinstance(body, dict) else None


def recipe_with_family(item, store):
    recipe = item["recipe"]
    recipe = assist.apply_family(recipe, store.family_accepted(owner_of(item))) if assist.needs_family(recipe) else recipe
    from handlers.edits_routes import personalise  # your edits and accepted adjustments, after family measures
    return personalise(recipe, item, store)


def _chat(rid, item, store, event):
    body = _body(event)
    if body is None:
        return _error(400, "Body must be JSON")
    text, lang, step_id = body.get("text"), body.get("lang", "en"), body.get("stepId")
    if not isinstance(text, str) or not 0 < len(text.strip()) <= MAX_QUESTION:
        return _error(400, f"Ask a question of up to {MAX_QUESTION} characters")
    if not isinstance(lang, str) or lang not in assist.NOT_SHOWN:
        return _error(400, "lang must be en, hi or ta")
    if not item["recipe"]:
        return _error(409, "The recipe is not ready yet")
    recipe = recipe_with_family(item, store)
    step = next((s for s in recipe["steps"] if s["id"] == step_id), None)
    if step_id is not None and not step:
        return _error(404, "Step not found")

    segments, observations = store.work_notes(rid)
    try:
        raw = bedrock.answer_follower(model_client(), os.environ["TEXT_MODEL_ID"], text.strip(), lang, recipe,
                                      segments, observations, step, assist.NOT_SHOWN[lang])
    except ValueError:
        return _error(502, "Could not answer that just now. Please ask again.")
    answer = str(raw.get("answer") or "").strip() or assist.NOT_SHOWN[lang]
    safety = check_text(answer) + check_text(text)
    invented = assist.unsupported_numbers(answer, recipe, segments, observations, text)
    if invented:
        safety.append(f"Check before using: {', '.join(invented)} is not in the recipe or video.")
    return _reply(200, {"answer": answer, "citations": assist.citations(raw.get("citations"), recipe["duration_s"]),
                        "safety": list(dict.fromkeys(safety))})


def _audio(rid, item, store, event):
    lang = (event.get("queryStringParameters") or {}).get("lang", "hi")
    if lang != "ta" and lang not in VOICES:
        return _error(400, "lang must be en, hi or ta")
    if not item["recipe"]:
        return _error(409, "The recipe is not ready yet")
    step_id = (event.get("pathParameters") or {}).get("stepId")
    step = next((s for s in recipe_with_family(item, store)["steps"] if s["id"] == step_id), None)
    if not step:
        return _error(404, "Step not found")
    text = " ".join(t for t in [step[f"text_{lang}"], *(c[f"text_{lang}"] for c in step["cues"])] if t)
    if not text:
        return _error(409, "This step has no text in that language")
    if lang == "ta":
        return _reply(200, {"url": tts.tamil(store, text)})   # None: the app uses the phone's voice
    key = f"tts/{rid}/{step_id}-{lang}-{hashlib.sha256(text.encode()).hexdigest()[:8]}.mp3"
    if not store.head(key):
        audio = polly().synthesize_speech(Text=text, VoiceId="Kajal", Engine="neural", LanguageCode=VOICES[lang],
                                          OutputFormat="mp3")["AudioStream"].read()
        store.put_bytes(key, audio, "audio/mpeg")
    return _reply(200, {"url": store.url(key)})


def _speak(event, store):
    """What the sous-chef says in Tamil; English and Hindi are the phone's own voice."""
    text = (_body(event) or {}).get("text")
    if not isinstance(text, str) or not 0 < len(text.strip()) <= tts.MAX_CHARS:
        return _error(400, f"Send up to {tts.MAX_CHARS} characters")
    return _reply(200, {"url": tts.tamil(store, text)})


def _family_add(event, store):
    body = _body(event) or {}
    name, ml = assist.valid_name(body.get("name")), body.get("ml")
    if not name:
        return _error(400, "Give the measure a name of up to 30 letters")
    if not assist.valid_ml(ml):
        return _error(400, f"ml must be more than 0 and at most {assist.MAX_ML}")
    if not store.propose_family(current_user(event)["id"], name, ml, "cook"):
        return _error(409, "This measure is already accepted; edit it instead")
    return _reply(201, {"name": name, "ml": ml, "status": "proposed", "source": "cook"})


def _family_edit(event, store):
    body = _body(event) or {}
    name = assist.valid_name(unquote((event.get("pathParameters") or {}).get("name", "")))
    fields = {k: body[k] for k in ("status", "ml") if k in body}
    if not name or not fields:
        return _error(400, "Send a status and/or ml")
    if "status" in fields and fields["status"] not in assist.FAMILY_STATUSES:
        return _error(400, "status must be proposed, accepted or rejected")
    if "ml" in fields and not assist.valid_ml(fields["ml"]):
        return _error(400, f"ml must be more than 0 and at most {assist.MAX_ML}")
    measure = store.update_family(current_user(event)["id"], name, **fields)
    return _reply(200, measure) if measure else _error(404, "No such measure")


RECIPE = {
    "POST /recipes/{id}/chat": _chat,
    "GET /recipes/{id}/steps/{stepId}/audio": _audio,
}
OTHER = {
    "GET /family": lambda event, store: _reply(200, sorted(store.family(current_user(event)["id"]), key=lambda m: m["name"]))
    if current_user(event) else _reply(200, []),
    "POST /speak": _speak,
    "POST /family": _family_add,
    "PATCH /family/{name}": _family_edit,
}
