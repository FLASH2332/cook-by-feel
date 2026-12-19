"""The family's recipe library, and real video frames for each step."""
from handlers.api import _reply
from handlers.identity import current_user

FIELDS = ("id", "title", "status", "servings", "created_at", "demo")


def with_images(recipe: dict | None, store) -> dict | None:
    """Presigned imageUrl for each step that has a thumbnail (presigning is local, no S3 call)."""
    if not recipe or not any(s.get("image_key") for s in recipe.get("steps", [])):
        return recipe
    return {**recipe, "steps": [{**s, "imageUrl": store.url(s["image_key"])} if s.get("image_key") else s
                                for s in recipe["steps"]]}


OTHER = {
    "GET /recipes": lambda event, store: _reply(200, [{k: r[k] for k in FIELDS} for r in store.recipes((current_user(event) or {}).get("id"))]),
}
