"""Pantry from a photo: what is on the shelf, which family recipes it covers, and variations to cook now."""
import base64
import os

from andaaz import pantry
from handlers import bedrock
from handlers.api import _error, _reply
from handlers.assist_routes import _body
from handlers.identity import current_user
from handlers.models import client as model_client

MAX_IMAGE = 3 * 1024 * 1024   # Lambda's 6 MB request limit, after base64 (+33 %)


def _pantry(event, store):
    body = _body(event) or {}
    try:
        jpeg = base64.b64decode(body.get("imageBase64") or "", validate=True)
    except (ValueError, TypeError):   # not base64 (binascii.Error), not ASCII, or not text
        return _error(400, "imageBase64 must be base64")
    if not jpeg.startswith(b"\xff\xd8"):
        return _error(400, "Send a JPEG photo")
    if len(jpeg) > MAX_IMAGE:
        return _error(413, "The photo must be under 3 MB; shrink it first")
    model, llm = os.environ["TEXT_MODEL_ID"], model_client()
    try:
        found = pantry.found(bedrock.pantry_items(llm, model, jpeg))
    except ValueError:
        return _error(502, "Could not read the photo just now. Please try again.")
    have = pantry.have(found)
    matches = pantry.match(have, store.recipes(current_user(event)["id"]))
    variations = []
    if matches:
        best = matches[0]
        recipe = store.get(best["recipeId"])["recipe"]
        try:
            raw = bedrock.pantry_variations(llm, model, recipe, sorted(have), best["missing"])
        except ValueError:
            raw = []   # the matches still help; variations are a bonus
        allowed = have | set(pantry.recipe_names(recipe))
        variations = [v for v in (pantry.check_variation(x, allowed) for x in raw) if v]
    return _reply(200, {"found": found, "matches": matches, "variations": variations})


OTHER = {"POST /pantry": _pantry}
