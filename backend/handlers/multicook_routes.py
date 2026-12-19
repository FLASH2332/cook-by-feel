"""Cook several recipes at once: POST /cook-many/plan -> one interleaved plan for one cook."""
import json
from datetime import datetime, timedelta

from andaaz import festivals
from andaaz.multicook import merged_recipe, plan
from andaaz.scaling import scale
from andaaz.together import EQUIPMENT
from handlers.api import _error, _reply

MIN_RECIPES, MAX_RECIPES = 2, 5
MAX_SERVINGS = 500
MAX_EQUIPMENT = 10


def _plan(event, store) -> dict:
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return _error(400, "Body must be JSON")
    asked = body.get("recipes") if isinstance(body, dict) else None
    if not isinstance(asked, list) or not MIN_RECIPES <= len(asked) <= MAX_RECIPES or \
            not all(isinstance(a, dict) and isinstance(a.get("id"), str) for a in asked):
        return _error(400, f"recipes: {MIN_RECIPES} to {MAX_RECIPES} of {{id, servings?}}")
    if len({a["id"] for a in asked}) != len(asked):
        return _error(400, "Each recipe can be picked once")
    if any(a.get("servings") is not None and (type(a["servings"]) is not int or not 1 <= a["servings"] <= MAX_SERVINGS)
           for a in asked):
        return _error(400, f"Servings must be a whole number from 1 to {MAX_SERVINGS}")
    equipment = {**EQUIPMENT, **(body.get("equipment") or {})}
    if set(equipment) != set(EQUIPMENT) or not all(type(v) is int and 1 <= v <= MAX_EQUIPMENT for v in equipment.values()):
        return _error(400, f"equipment: {{burners, cookers}}, each a whole number from 1 to {MAX_EQUIPMENT}")
    now = datetime.now(festivals.IST)
    ready_by = None
    if not body.get("startNow", False):
        try:
            ready_by = datetime.fromisoformat(body["readyBy"])
        except (KeyError, ValueError, TypeError):
            return _error(400, "Give startNow: true, or readyBy as an ISO date and time")
        if ready_by.tzinfo is None:
            ready_by = ready_by.replace(tzinfo=festivals.IST)
        if ready_by <= now:
            return _error(400, "The ready-by time must be in the future")
        if ready_by > now + timedelta(days=2):
            return _error(400, "The ready-by time must be within 2 days")

    chosen, notices = [], []
    for a in asked:
        item = store.get(a["id"])
        if not item:
            return _error(404, f"Recipe {a['id']} not found")
        if not item["recipe"]:
            return _error(409, f"Recipe {a['id']} is not ready yet")
        r = item["recipe"]
        servings = a.get("servings") or r["servings"]
        scaled = scale(r, servings)
        notices += [f"{r['title']}: {n}" for n in scaled["notices"] if n not in r["notices"]]
        chosen.append({"id": a["id"], "recipe": scaled, "base_servings": r["servings"]})
    result = plan(chosen, equipment, now, ready_by)
    return _reply(200, {**result, "mode": "ready_by" if ready_by else "now", "notices": notices,
                        "recipes": [{"id": c["id"], "title": c["recipe"]["title"], "servings": c["recipe"]["servings"],
                                     "base_servings": c["base_servings"], "ingredients": c["recipe"]["ingredients"]}
                                    for c in chosen]})


MAX_STEP_IDS = 100


def assist_recipe(raw, store) -> dict | None:
    """For POST /recipes/{id}/assist while cooking several recipes at once: the request's optional `recipes`
    ([{id, dish, servings?, stepIds}], one per dish, step ids in the phone's cooking order) as ONE recipe whose steps
    all name their dish, so the sous-chef's prompt covers every dish. None when absent; ValueError for a bad one."""
    if raw is None:
        return None
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_RECIPES or not all(
            isinstance(c, dict) and isinstance(c.get("id"), str) and isinstance(c.get("dish"), str)
            and isinstance(c.get("stepIds"), list) and len(c["stepIds"]) <= MAX_STEP_IDS
            and all(isinstance(x, str) and len(x) <= 200 for x in c["stepIds"]) for c in raw):
        raise ValueError(f"recipes: up to {MAX_RECIPES} of {{id, dish, servings?, stepIds}}")
    from handlers.assist_routes import recipe_with_family  # family measures and your edits, as for one recipe
    contexts, recipes = [], {}
    for c in raw:
        item = store.get(c["id"])
        if not item or not item["recipe"]:
            raise ValueError(f"Recipe {c['id']} not found or not ready")
        servings = c.get("servings")
        if servings is not None and (type(servings) is not int or not 1 <= servings <= MAX_SERVINGS):
            raise ValueError(f"Servings must be a whole number from 1 to {MAX_SERVINGS}")
        recipe = recipe_with_family(item, store)
        recipes[c["id"]] = scale(recipe, servings) if servings else recipe
        contexts.append({"id": c["id"], "dish": c["dish"].strip()[:60] or recipe["title"], "stepIds": c["stepIds"]})
    return merged_recipe(contexts, recipes)


RECIPE: dict = {}
OTHER: dict = {"POST /cook-many/plan": _plan}
# Keyless like /recipes/{id}/together: it only computes from what GET /recipes/{id} shows.
KEYLESS: set = {"POST /cook-many/plan"}
