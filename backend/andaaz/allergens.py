"""Allergens per canonical ingredient. Informational only: never blocks a recipe."""
from typing import Optional

from andaaz.schema import Ingredient

SOURCES = {
    "milk": ("ghee", "milk", "curd", "paneer", "butter"),
    "tree nuts": ("cashew", "almond", "pistachio"),
    "peanut": ("peanut",),
    # Compounded hing is usually cut with wheat flour.
    "gluten": ("wheat flour", "maida", "semolina", "vermicelli", "asafoetida"),
    "sesame": ("sesame seeds", "sesame oil"),
    "mustard": ("mustard seeds", "mustard oil"),
    "soy": ("soy sauce",),
    "fish": ("fish",),
    "shellfish": ("prawns",),
    "egg": ("egg",),
}
BY_INGREDIENT: dict[str, list[str]] = {}
for _allergen, _names in SOURCES.items():
    for _name in _names:
        BY_INGREDIENT.setdefault(_name, []).append(_allergen)


def of(canonical: Optional[str]) -> list[str]:
    return list(BY_INGREDIENT.get(canonical, []))


def summary(ingredients: list[Ingredient]) -> list[dict]:
    """[{"allergen", "ingredient_ids"}] in SOURCES order, only allergens present."""
    return [{"allergen": a, "ingredient_ids": ids} for a in SOURCES
            if (ids := [i["id"] for i in ingredients if a in i["allergens"]])]
