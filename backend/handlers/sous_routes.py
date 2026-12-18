"""POST /recipes/{id}/assist: the sous-chef. The cook said something the phone couldn't match to a command; the model
picks actions, code checks them (andaaz.sous), and time can hold them back until the cook says yes (andaaz.pace)."""
import os

from andaaz import pace, sous
from andaaz.safety import check_text
from handlers import bedrock
from handlers.api import _error, _reply
from handlers.assist_routes import _body, recipe_with_family
from handlers.models import client as model_client

MAX_UTTERANCE, MAX_HISTORY = 500, 6
SAY_FALLBACK = {"en": "Sorry, I didn't catch that. Say it again?", "hi": "माफ़ कीजिए, समझ नहीं आया। फिर से कहेंगे?",
                "ta": "மன்னிக்கவும், புரியவில்லை. மறுபடியும் சொல்லுங்கள்?"}


def _for_dish(recipe: dict, dish: str | None) -> dict:
    d = next((x for x in recipe.get("dishes") or [] if x["id"] == dish), None)
    if not d:
        return recipe
    return {**recipe, "title": d["title"], "steps": [s for s in recipe["steps"] if s["id"] in d["step_ids"]],
            "ingredients": [i for i in recipe["ingredients"] if i["id"] in d["ingredient_ids"]]}


def _assist(rid, item, store, event):
    body = _body(event)
    if body is None:
        return _error(400, "Body must be JSON")
    utterance, lang, state = body.get("utterance"), body.get("lang", "en"), body.get("state")
    if not isinstance(utterance, str) or not 0 < len(utterance.strip()) <= MAX_UTTERANCE:
        return _error(400, f"Say something of up to {MAX_UTTERANCE} characters")
    if lang not in pace.LANGS:
        return _error(400, "lang must be en, hi or ta")
    if not isinstance(state, dict) or not {"now", "step_index", "step_count", "step_id", "on_step_s", "timers"} <= set(state):
        return _error(400, "Send the cook state")
    if not item["recipe"]:
        return _error(409, "The recipe is not ready yet")
    recipe = _for_dish(recipe_with_family(item, store), body.get("dish"))
    steps = recipe["steps"]
    facts = pace.facts(state, steps)
    history = (body.get("history") or [])[-MAX_HISTORY:]
    try:
        raw = bedrock.sous_chef(model_client(), os.environ["TEXT_MODEL_ID"], utterance.strip(), lang, recipe, state,
                                facts, history, body.get("localNow") or state["now"])
    except ValueError:
        return _error(502, "Could not answer that just now. Please say it again.")
    actions = sous.actions(raw.get("actions"), state["step_count"], {s["id"] for s in steps})
    say = str(raw.get("say") or "").strip()[:sous.MAX_TEXT] or (None if actions else SAY_FALLBACK[lang])
    actions, held = pace.guard(actions, state, steps, lang)
    say = None if held else say   # the hold's warning says why; the model's "OK, pausing it" would contradict it
    texts = [say or "", utterance, *(a.get("text", "") for a in actions)]
    warnings = list(dict.fromkeys(w for text in texts for w in check_text(text)))
    actions = [{"type": "alert", "level": "warn", "text": w} for w in warnings] + actions
    return _reply(200, {"say": say, "actions": actions, "held": held,
                        "deadline_at": sous.deadline(raw.get("deadline_at"), pace.when(state["now"]))})


RECIPE = {"POST /recipes/{id}/assist": _assist}
