"""POST /recipes/{id}/rescue: the cook made a mistake ("too salty, fix it"); checked options from andaaz.rescue,
picked and worded for this recipe by the model, with a disclosure that they are not from the cook's video."""
import os

from andaaz import rescue
from andaaz.safety import check_text
from handlers import bedrock
from handlers.api import _error, _reply
from handlers.assist_routes import _body, recipe_with_family
from handlers.models import client as model_client

MAX_PROBLEM = 300


def _rescue(rid, item, store, event):
    body = _body(event)
    if body is None:
        return _error(400, "Body must be JSON")
    problem, lang, step_id = body.get("problem"), body.get("lang", "en"), body.get("stepId")
    if not isinstance(problem, str) or not 0 < len(problem.strip()) <= MAX_PROBLEM:
        return _error(400, f"Say what went wrong in up to {MAX_PROBLEM} characters")
    if not isinstance(lang, str) or lang not in rescue.NOTE:
        return _error(400, "lang must be en, hi or ta")
    if not item["recipe"]:
        return _error(409, "The recipe is not ready yet")
    recipe = recipe_with_family(item, store)
    step = next((s for s in recipe["steps"] if s["id"] == step_id), None)
    if step_id is not None and not step:
        return _error(404, "Step not found")

    problem = problem.strip()
    matched = rescue.match(problem)
    usable, filtered = rescue.split_by_allergens(matched, recipe["allergens"], body.get("allergic", True) is not False)
    raw = {}
    if usable:
        try:
            raw = bedrock.rescue_options(model_client(), os.environ["TEXT_MODEL_ID"], problem, lang, recipe, step, usable)
        except ValueError:
            pass   # the model's answer was not JSON: the table's own wording still helps
    options = rescue.choose(raw, usable) if usable else []
    safety = list(dict.fromkeys(w for o in options for w in check_text(f"{o['text']} {o['why']}") + check_text(problem)))
    return _reply(200, {"problems": [{"id": k, "label": rescue.PROBLEMS[k][0]} for k in matched], "options": options,
                        "filtered": filtered, "note": rescue.NOTE[lang],
                        "disclosure": rescue.DISCLOSURE[lang], "safety": safety})


RECIPE = {"POST /recipes/{id}/rescue": _rescue}
