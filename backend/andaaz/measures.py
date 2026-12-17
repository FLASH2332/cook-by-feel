"""By-eye phrases to measurable ranges. The model names the phrase; this file picks the numbers."""
from andaaz.schema import Ingredient

# (phrase_key, category) -> (min, max, unit)
TABLE = {
    ("a_little", "fat"): (1, 2, "tbsp"),
    ("a_little", "spice"): (0.25, 0.5, "tsp"),
    ("a_little", "salt"): (0.25, 0.5, "tsp"),
    ("a_little", "liquid"): (30, 60, "ml"),
    ("pinch", "spice"): (0.0625, 0.125, "tsp"),
    ("pinch", "salt"): (0.0625, 0.125, "tsp"),
    ("handful", "staple"): (30, 50, "g"),
    ("handful", "sweetener"): (30, 50, "g"),
    ("handful", "garnish"): (20, 35, "g"),
}
FAMILY_UNITS = ("katori",)
PHRASE_KEYS = ("exact", "a_little", "pinch", "handful", *FAMILY_UNITS)


def resolve(ing: Ingredient, family: dict[str, float]) -> Ingredient:
    """Return a copy of `ing` with min/max/unit computed. Safe to call repeatedly."""
    amount = ing["amount"]
    key = amount["phrase_key"]
    if key == "exact" or amount["source"] == "paati":
        return ing

    low = high = unit = None
    source = amount["source"]
    if key in FAMILY_UNITS:
        if key in family and amount["count"]:
            low = high = amount["count"] * family[key]
            unit, source = "ml", "family"
    elif (key, ing["category"]) in TABLE:
        low, high, unit = TABLE[key, ing["category"]]
        source = "code"
    return {**ing, "amount": {**amount, "min": low, "max": high, "unit": unit, "source": source}}
