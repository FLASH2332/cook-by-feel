"""HTTP API: create a recipe, start processing it, read it back."""
import json
import os
import traceback
import uuid

from andaaz import credits, limits, names
from handlers import guests, notify_store
from handlers.identity import OWNER, current_user, owner_of

EXTENSIONS = (".mp4", ".mov")


def _reply(status: int, body: dict) -> dict:
    return {"statusCode": status, "headers": {"content-type": "application/json"},
            "body": json.dumps(body, ensure_ascii=False)}


def _error(status: int, message: str) -> dict:
    return _reply(status, {"error": message})


def _create(event: dict, store) -> dict:
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return _error(400, "Body must be JSON")
    if not isinstance(body, dict) or body.get("consent") is not True:
        return _error(400, "The family's consent is needed before uploading")
    filename, size = body.get("filename"), body.get("size")
    extension = os.path.splitext(filename)[1].lower() if isinstance(filename, str) else ""
    if extension not in EXTENSIONS:
        return _error(400, "Upload an .mp4 or .mov video")
    if type(size) is not int or not 0 < size <= limits.max_upload_mb() * 1024 * 1024:
        return _error(400, f"Videos can be up to {limits.max_upload_mb()} MB")
    rid = uuid.uuid4().hex
    # The client's filename never becomes part of the key; only its extension does.
    url = store.create(rid, f"source{extension}", current_user(event)["id"])
    if cook := credits.cook_name(body.get("cookName")):
        store.update(rid, cook_name=cook)
    return _reply(201, {"id": rid, "uploadUrl": url})


def can_edit(user: dict | None, item: dict) -> bool:
    return bool(user) and user["id"] == owner_of(item)


def _process(rid: str, item: dict, store) -> dict:
    if item["status"] != "UPLOADING":   # also a live session, which has no upload to look for
        return _error(409, "This video is already being processed" if item["status"] == "PROCESSING"
                      else "This recipe has no upload waiting to be processed")
    uploaded = store.head(item["upload_key"])
    if not uploaded:
        return _error(409, "The video has not finished uploading")
    if uploaded["size"] == 0:
        return _error(400, "The uploaded file is empty. Please upload the video again")
    if uploaded["size"] > limits.max_upload_mb() * 1024 * 1024:
        return _error(400, f"Videos can be up to {limits.max_upload_mb()} MB")
    if not store.claim(rid):
        return _error(409, "This video is already being processed")
    if store.reuse_cached(rid, uploaded["etag"]):
        notify_store.recipe_outcome(store, rid, None, True)
    else:
        store.start(rid, uploaded["etag"])
    return _reply(202, {})


def _get(rid: str, item: dict, store, event) -> dict:
    ready = item["status"] in ("READY", "ASKING")
    user = current_user(event)
    from handlers.assist_routes import recipe_with_family  # family measures, your edits, accepted adjustments
    recipe = with_images(recipe_with_family(item, store), store)
    if recipe and recipe.get("ingredients"):
        recipe = {**recipe, "ingredients": [{**i, "names": names.native(i["name"], i.get("local_names") or [])}
                                            for i in recipe["ingredients"]]}
    return _reply(200, {"status": item["status"], "stage": item["stage"],
                        "progress": {"done": int(item.get("chunks_done", 0)), "total": int(item.get("chunks_total", 0))},
                        "recipe": recipe, "canEdit": can_edit(user, item),
                        # only the app's owner sees this switch (None: no switch)
                        "sample": bool(item.get("sample")) if user and user["id"] == OWNER and can_edit(user, item) else None,
                        "videoUrl": store.video_url(rid) if ready else None,
                        "askLinks": item.get("ask_links", []) if item["status"] == "ASKING" else None})


# Routes that act on one recipe: routeKey -> fn(rid, item, store, event). Feature modules add to this.
RECIPE_ROUTES = {
    "POST /recipes/{id}/process": lambda rid, item, store, event: _process(rid, item, store),
    "GET /recipes/{id}": _get,
}
# Routes that don't need a recipe: routeKey -> fn(event, store).
OTHER_ROUTES = {
    "POST /recipes": lambda event, store: _create(event, store),
    "GET /config": lambda event, store: _reply(200, limits.config()),   # upload limits for the web app
}
# Mutating routes that authenticate with something other than the app key (e.g. The cook's question token).
KEYLESS_POSTS: set[str] = set()
# Mutating routes on a recipe that any identified user (a guest too) may use on any recipe; the rest are the owner's.
ANY_USER = {"POST /recipes/{id}/chat", "POST /recipes/{id}/assist", "POST /recipes/{id}/rescue", "POST /recipes/{id}/plan",
            "POST /recipes/{id}/together", "POST /recipes/{id}/check-dish", "POST /recipes/{id}/look"}


def handler(event, context, store=None):
    """Routes the request. Whatever goes wrong inside, the answer is JSON with an "error" the web app can show
    (a Lambda crash would give API Gateway's plain-text 500 instead)."""
    try:
        return _route(event, store)
    except Exception as e:
        print(f"[api] {event.get('routeKey')} failed: {e!r}\n{traceback.format_exc()}", flush=True)
        if type(e).__name__ == "ThrottlingException":   # the model's API kept saying "slow down"
            return _error(503, "The model is busy right now. Please try again in a minute.")
        return _error(500, "Something went wrong on our side. Please try again.")


def _route(event, store):
    if store is None:
        from handlers.store import Store
        store = Store()
    route = event.get("routeKey", "")
    user = current_user(event)
    checked = route.startswith(("POST ", "PATCH ", "DELETE ")) and route not in KEYLESS_POSTS
    if checked and not user:
        return _error(401, "Please sign in again" if (event.get("headers") or {}).get("authorization")
                      else "Sign in, or use the app as a guest")
    if route.startswith(("POST ", "PATCH ")):   # every route reads its body as an object; "[]", "5" or "null" are not
        try:
            valid = isinstance(json.loads(event.get("body") or "{}"), dict)
        except ValueError:
            valid = False
        if not valid:
            return _error(400, "Body must be a JSON object")
    if route in OTHER_ROUTES:
        if checked and guests.over_limit(store, user, route):
            return _error(429, guests.MESSAGE)
        return OTHER_ROUTES[route](event, store)
    if route not in RECIPE_ROUTES:
        return _error(404, "Not found")
    rid = (event.get("pathParameters") or {}).get("id", "")
    item = store.get(rid)
    if not item:
        return _error(404, "Recipe not found")
    if checked and route not in ANY_USER and not can_edit(user, item):
        return _error(403, "Only the person who added this recipe can change it")
    if checked and guests.over_limit(store, user, route):
        return _error(429, guests.MESSAGE)
    return RECIPE_ROUTES[route](rid, item, store, event)


from handlers import plan_routes  # noqa: E402
RECIPE_ROUTES.update(plan_routes.RECIPE); OTHER_ROUTES.update(plan_routes.OTHER)
# assist: follower questions, step audio, family measures
from handlers import assist_routes  # noqa: E402
RECIPE_ROUTES.update(assist_routes.RECIPE)
OTHER_ROUTES.update(assist_routes.OTHER)
# Feature route modules (imported last: they use _reply/_error from this module).
from handlers import ask_routes, live_routes  # noqa: E402

for _module in (live_routes, ask_routes):
    RECIPE_ROUTES.update(_module.RECIPE)
    OTHER_ROUTES.update(_module.OTHER)
    KEYLESS_POSTS.update(_module.KEYLESS)
# Library, step images and pantry (stretch): GET /recipes, POST /pantry
from handlers import library_routes, pantry_routes  # noqa: E402
from handlers.library_routes import with_images  # noqa: E402
OTHER_ROUTES.update(library_routes.OTHER); OTHER_ROUTES.update(pantry_routes.OTHER)
# together: several dishes, one timeline, a crew of helpers
from handlers import together_routes  # noqa: E402
RECIPE_ROUTES.update(together_routes.RECIPE)
KEYLESS_POSTS.update(together_routes.KEYLESS)
# edits and feedback: your version over the cook's, and adjustments learned from how it turned out
from handlers import edits_routes  # noqa: E402
RECIPE_ROUTES.update(edits_routes.RECIPE); OTHER_ROUTES.update(edits_routes.OTHER)
# sous-chef: POST /recipes/{id}/assist, the cook-along agent
from handlers import sous_routes  # noqa: E402
RECIPE_ROUTES.update(sous_routes.RECIPE)
# references: pictures of ingredients and utensils from Wikimedia Commons
from handlers import refs_routes  # noqa: E402
OTHER_ROUTES.update(refs_routes.OTHER)
# rescue: POST /recipes/{id}/rescue, checked fixes for a cooking mistake
from handlers import rescue_routes  # noqa: E402
RECIPE_ROUTES.update(rescue_routes.RECIPE)
# wave B: accounts, the sous-chef's tools, calendar, notifications, groceries, cooking several recipes at once
from handlers import account_routes, agent_routes, calendar_routes, grocery_routes, multicook_routes, notify_routes  # noqa: E402

for _module in (account_routes, agent_routes, calendar_routes, grocery_routes, multicook_routes, notify_routes):
    RECIPE_ROUTES.update(_module.RECIPE)
    OTHER_ROUTES.update(_module.OTHER)
    KEYLESS_POSTS.update(_module.KEYLESS)
