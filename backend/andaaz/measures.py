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
    # "To taste" for 4 servings: only a fallback, the cook is always asked.
    ("to_taste", "salt"): (0.5, 1, "tsp"),
    ("to_taste", "sweetener"): (1, 2, "tbsp"),
    ("to_taste", "spice"): (0.25, 1, "tsp"),
}
# Household vessels, per one (times `count`, which defaults to 1). A family measure of the same name wins.
HOUSEHOLD = {
    "spoon": (2, 3, "tsp"),      # an eating spoon: between a teaspoon and a tablespoon
    "ladle": (50, 80, "ml"),     # karandi
    "glass": (200, 250, "ml"),
    "cup": (150, 200, "ml"),     # a tea cup, not the 240 ml measuring cup
}
FAMILY_UNITS = ("katori",)       # no household default: only the family's own size
PHRASE_KEYS = ("exact", "a_little", "pinch", "handful", "to_taste", *HOUSEHOLD, *FAMILY_UNITS)


def resolve(ing: Ingredient, family: dict[str, float]) -> Ingredient:
    """Return a copy of `ing` with min/max/unit computed. Safe to call repeatedly."""
    amount = ing["amount"]
    key, count = amount["phrase_key"], amount["count"]
    if key == "exact" or amount["source"] == "paati":
        return ing

    low = high = unit = None
    source = amount["source"]
    if key in family and (count or key in HOUSEHOLD):
        low = high = (count or 1) * family[key]
        unit, source = "ml", "family"
    elif key in HOUSEHOLD:
        per_low, per_high, unit = HOUSEHOLD[key]
        low, high, source = (count or 1) * per_low, (count or 1) * per_high, "code"
    elif (key, ing["category"]) in TABLE:
        low, high, unit = TABLE[key, ing["category"]]
        source = "code"
    return {**ing, "amount": {**amount, "min": low, "max": high, "unit": unit, "source": source}}
