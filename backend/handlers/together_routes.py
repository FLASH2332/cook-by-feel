"""Cook together: several dishes (of this recipe and others) on one timeline for a crew of helpers."""
import json
from datetime import datetime

from andaaz import festivals
from andaaz.dishes import split
from andaaz.scaling import scale
from andaaz.together import EQUIPMENT, schedule
from handlers.api import _error, _reply

MAX_CREW = 8
MAX_OTHER_RECIPES = 4
MAX_NAME = 30
MAX_SERVINGS = 500
MAX_EQUIPMENT = 10


def _crew(raw) -> list[dict] | None:
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_CREW:
        return None
    crew = [{"name": h.get("name", "").strip() if isinstance(h.get("name"), str) else "",
             "beginner": h.get("beginner") is True} for h in raw if isinstance(h, dict)]
    names = [h["name"].casefold() for h in crew]
    if len(crew) != len(raw) or not all(0 < len(h["name"]) <= MAX_NAME for h in crew) or len(set(names)) != len(names):
        return None
    return crew


def _together(rid, item, store, event) -> dict:
    if not item["recipe"]:
        return _error(409, "The recipe is not ready yet")
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return _error(400, "Body must be JSON")
    crew = _crew(body.get("crew"))
    if not crew:
        return _error(400, f"crew: 1 to {MAX_CREW} people with different names of up to {MAX_NAME} characters")
    try:
        serve_at = datetime.fromisoformat(body["serveAt"])
    except (KeyError, ValueError, TypeError):
        return _error(400, "serveAt must be an ISO date and time")
    if serve_at.tzinfo is None:
        serve_at = serve_at.replace(tzinfo=festivals.IST)
    if serve_at <= datetime.now(festivals.IST):
        return _error(400, "Serving time must be in the future")
    servings = body.get("servings")
    if servings is not None and (type(servings) is not int or not 1 <= servings <= MAX_SERVINGS):
        return _error(400, f"Servings must be a whole number from 1 to {MAX_SERVINGS}")
    given = body.get("equipment") or {}
    equipment = {**EQUIPMENT, **given} if isinstance(given, dict) else None
    if not equipment or set(equipment) != set(EQUIPMENT) or not all(type(v) is int and 1 <= v <= MAX_EQUIPMENT for v in equipment.values()):
        return _error(400, f"equipment: {{burners, cookers}}, each a whole number from 1 to {MAX_EQUIPMENT}")
    others = body.get("recipeIds") or []
    if not isinstance(others, list) or len(others) > MAX_OTHER_RECIPES or not all(isinstance(x, str) for x in others):
        return _error(400, f"recipeIds: up to {MAX_OTHER_RECIPES} other recipe ids")

    recipes = [(rid, item["recipe"])]
    for other in dict.fromkeys(x for x in others if x != rid):
        found = store.get(other)
        if not found or not found["recipe"]:
            return _error(404, f"Recipe {other} not found or not ready")
        recipes.append((other, found["recipe"]))

    dishes, notices = [], []
    for r_id, recipe in recipes:
        if servings:  # durations never scale; scaling only tells us when a pot gets too big
            notices += [n for n in scale(recipe, servings)["notices"] if n not in recipe["notices"]]
        dishes += [{**d, "id": f"{r_id}:{d['id']}"} for d in split(recipe)]
    try:
        plan = schedule(dishes, serve_at, crew, equipment, datetime.now(festivals.IST))
    except ValueError as e:
        return _error(400, str(e))
    return _reply(200, {**plan, "notices": list(dict.fromkeys(notices))})


RECIPE = {"POST /recipes/{id}/together": _together}
# Keyless: it changes nothing and reads only what GET /recipes/{id} already shows, so a helper opening a
# shared "your tasks" link on their own phone can compute the plan without the app key.
KEYLESS = {"POST /recipes/{id}/together"}
