"""Festival planning: scale a recipe, make the shopping list and a timeline back from serving time."""
import json
from datetime import datetime

from andaaz import festivals
from andaaz.scaling import scale, shopping_list
from andaaz.timeline import backward, upcoming
from handlers.api import _error, _reply

MAX_SERVINGS = 500


def _festivals(event, store) -> dict:
    return _reply(200, festivals.upcoming(datetime.now(festivals.IST).date()))


def _plan(rid, item, store, event) -> dict:
    if not item["recipe"]:
        return _error(409, "The recipe is not ready yet")
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return _error(400, "Body must be JSON")
    now = datetime.now(festivals.IST)
    festival = None
    if body.get("festivalId"):
        festival = festivals.find(body["festivalId"], now.date())
        if not festival:
            return _error(400, "Unknown festival")
    servings = body.get("servings") or (festival and festival["defaultServings"])
    if type(servings) is not int or not 1 <= servings <= MAX_SERVINGS:
        return _error(400, f"Servings must be a whole number from 1 to {MAX_SERVINGS}")
    try:
        serve_at = datetime.fromisoformat(body["serveAt"]) if body.get("serveAt") else festivals.serve_at(festival)
    except (ValueError, TypeError):
        return _error(400, "serveAt must be an ISO date and time")
    if serve_at.tzinfo is None:
        serve_at = serve_at.replace(tzinfo=festivals.IST)
    if serve_at <= now:
        return _error(400, "Serving time must be in the future")
    from handlers.assist_routes import recipe_with_family
    recipe = scale(recipe_with_family(item, store), servings)
    return _reply(200, {"recipe": recipe, "shopping": shopping_list(recipe),
                        "timeline": upcoming(backward(recipe, serve_at), now)})


RECIPE = {"POST /recipes/{id}/plan": _plan}
OTHER = {"GET /festivals": _festivals}
