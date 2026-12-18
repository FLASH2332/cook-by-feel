"""Per-dish views of a recipe whose video shows several dishes (pongal + vadai + chutney)."""
from andaaz.schema import Recipe


def split(recipe: Recipe) -> list[dict]:
    """[{id, title, steps, ingredients}] in recipe order. A one-dish recipe is one dish named after it."""
    dishes = recipe.get("dishes") or [{"id": "main", "title": recipe["title"],
                                       "step_ids": [s["id"] for s in recipe["steps"]],
                                       "ingredient_ids": [i["id"] for i in recipe["ingredients"]]}]
    out = []
    for d in dishes:
        steps, ings = set(d["step_ids"]), set(d["ingredient_ids"])
        out.append({"id": d["id"], "title": d["title"],
                    "steps": [s for s in recipe["steps"] if s["id"] in steps],
                    "ingredients": [i for i in recipe["ingredients"] if i["id"] in ings]})
    return out

