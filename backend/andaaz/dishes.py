"""Per-dish views of a recipe whose video shows several dishes (pongal + vadai + chutney)."""
from andaaz.schema import Recipe


def split(recipe: Recipe) -> list[dict]:
    """[{id, title, steps, ingredients, prep_ahead}] in recipe order. A one-dish recipe is one dish named after it.
    A prep-ahead item goes with the dish of its step; one tied to no step goes with the first dish."""
    dishes = recipe.get("dishes") or [{"id": "main", "title": recipe["title"],
                                       "step_ids": [s["id"] for s in recipe["steps"]],
                                       "ingredient_ids": [i["id"] for i in recipe["ingredients"]]}]
    all_steps = {s for d in dishes for s in d["step_ids"]}
    out = []
    for n, d in enumerate(dishes):
        steps, ings = set(d["step_ids"]), set(d["ingredient_ids"])
        out.append({"id": d["id"], "title": d["title"],
                    "steps": [s for s in recipe["steps"] if s["id"] in steps],
                    "ingredients": [i for i in recipe["ingredients"] if i["id"] in ings],
                    "prep_ahead": [p for p in recipe["prep_ahead"]
                                   if p["step_id"] in steps or (n == 0 and p["step_id"] not in all_steps)]})
    return out

