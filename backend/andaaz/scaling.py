"""Scale a recipe to more (or fewer) people and turn it into a shopping list."""
import copy

from andaaz.schema import Recipe

# Spices and salt grow slower than the pot: amount * r**0.75 (a common rule of thumb in
# recipe scaling; see docs/ARCHITECTURE.md assumptions).
DAMPED = ("spice", "salt")
DAMPING = 0.75
BIG_BATCH = 3  # above this factor, cooking times no longer hold for one pot


def _round(v, digits=1):
    return None if v is None else round(v, digits) if digits else round(v)


def scale(recipe: Recipe, servings: int) -> Recipe:
    r = servings / recipe["servings"]
    out = copy.deepcopy(recipe)
    out["servings"] = servings
    for ing in out["ingredients"]:
        a = ing["amount"]
        f = r ** DAMPING if ing["category"] in DAMPED else r
        for key in ("min", "max", "count"):
            if a[key] is not None:
                a[key] = _round(a[key] * f)
        for key in ("metric_min", "metric_max"):
            if a[key] is not None:
                a[key] = _round(a[key] * f, 0)
    if r > BIG_BATCH:
        out["notices"].append(f"This is {r:g}x the original. Cooking times are kept as in the original; "
                              "cook in batches or use a bigger vessel, and check by the cues, not the clock.")
    return out


def _num(v: float) -> str:
    return f"{v:g}"


def _range(low: float, high: float, unit: str) -> str:
    return f"{_num(low)} {unit}" if low == high else f"{_num(low)}–{_num(high)} {unit}"


def _metric(low: float, high: float, unit: str) -> str:
    if high >= 1000:
        return _range(round(low / 1000, 1), round(high / 1000, 1), {"g": "kg", "ml": "l"}[unit])
    return _range(low, high, unit)


def shopping_list(recipe: Recipe) -> list[dict]:
    """One line per ingredient and household unit; same canonical name + unit are added up."""
    groups: dict[tuple, dict] = {}
    for ing in recipe["ingredients"]:
        name = ing["canonical"] or ing["name"]
        if name.lower() == "water":
            continue
        a = ing["amount"]
        g = groups.setdefault((name.lower(), a["unit"]), {
            "name": name, "unit": a["unit"], "min": 0.0, "max": 0.0, "phrase": a["phrase"],
            "metric_min": 0.0, "metric_max": 0.0, "metric_unit": a["metric_unit"], "has_metric": True,
            "ingredient_ids": []})
        g["ingredient_ids"].append(ing["id"])
        if a["min"] is not None:
            g["min"] += a["min"]
            g["max"] += a["max"]
        if a["metric_min"] is None or a["metric_unit"] != g["metric_unit"]:
            g["has_metric"] = False
        else:
            g["metric_min"] += a["metric_min"]
            g["metric_max"] += a["metric_max"]
    return [{"name": g["name"],
             "amount": _range(round(g["min"], 1), round(g["max"], 1), g["unit"]) if g["unit"]
             else g["phrase"] or "as needed",
             "metric": _metric(g["metric_min"], g["metric_max"], g["metric_unit"]) if g["has_metric"] else None,
             "ingredient_ids": g["ingredient_ids"]}
            for g in groups.values()]
