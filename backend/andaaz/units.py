"""Any (min, max, unit) to grams or millilitres, with a density per ingredient.

Densities are g/ml for the ingredient as it is usually measured in an Indian kitchen (raw rice, dry dal,
grated jaggery, fresh grated coconut), rounded from common cup-to-gram charts. They are approximations.
"""
from typing import Optional

VOLUME_ML = {"tsp": 5, "teaspoon": 5, "tbsp": 15, "tablespoon": 15, "cup": 240, "ml": 1, "millilitre": 1,
             "milliliter": 1, "l": 1000, "litre": 1000, "liter": 1000, "ltr": 1000, "pinch": 0.3125}
MASS_G = {"g": 1, "gm": 1, "gram": 1, "gramme": 1, "kg": 1000, "kilo": 1000, "mg": 0.001}
COUNT_UNITS = {"piece", "pc", "pod", "no", "nos", "number", "whole", "clove", "stick", "leaf", "leaves", "sprig"}

DENSITY = {
    "water": 1.0, "milk": 1.03, "coconut milk": 0.97, "curd": 1.03, "ghee": 0.91, "butter": 0.95,
    "oil": 0.92, "sesame oil": 0.92, "coconut oil": 0.92, "mustard oil": 0.92, "honey": 1.42, "lemon": 1.03,
    "rice": 0.8, "poha": 0.42, "vermicelli": 0.35, "moong dal": 0.82, "toor dal": 0.82, "urad dal": 0.82,
    "chana dal": 0.82, "masoor dal": 0.82, "chickpeas": 0.8, "kidney beans": 0.8, "peas": 0.6, "peanut": 0.6,
    "jaggery": 0.75, "sugar": 0.85, "salt": 1.2, "wheat flour": 0.53, "maida": 0.53, "rice flour": 0.65,
    "gram flour": 0.45, "semolina": 0.7, "coconut": 0.4, "cashew": 0.55, "almond": 0.6, "raisins": 0.6,
    "pistachio": 0.5, "cumin": 0.4, "mustard seeds": 0.7, "fenugreek": 0.75, "black pepper": 0.5,
    "turmeric": 0.6, "red chilli powder": 0.55, "coriander powder": 0.4, "coriander seeds": 0.35,
    "garam masala": 0.45, "sambar powder": 0.45, "cardamom": 0.5, "fennel": 0.4, "sesame seeds": 0.6,
    "asafoetida": 0.6, "tamarind": 0.6, "dry ginger": 0.5, "paneer": 0.5,
}
CATEGORY_DENSITY = {"staple": 0.8, "fat": 0.92, "sweetener": 0.85, "liquid": 1.0, "spice": 0.5,
                    "salt": 1.2, "garnish": 0.3}
PIECE_G = {  # grams per piece / pod / clove / leaf
    "cardamom": 0.2, "clove": 0.1, "bay leaf": 0.2, "cinnamon": 2, "dried red chilli": 0.5, "green chilli": 4,
    "garlic": 4, "ginger": 10, "onion": 110, "tomato": 100, "potato": 150, "egg": 50, "lemon": 60,
    "cashew": 1.5, "almond": 1.2, "raisins": 0.5, "curry leaves": 0.1, "carrot": 70, "brinjal": 80,
}
LIQUIDS = {"water", "milk", "coconut milk", "ghee", "oil", "sesame oil", "coconut oil", "mustard oil"}


def _unit(unit: str) -> str:
    u = unit.strip().casefold().rstrip(".")
    for c in (u, u.removesuffix("s"), u.removesuffix("es")):  # cups, pods, pinches
        if c in VOLUME_ML or c in MASS_G or c in COUNT_UNITS:
            return c
    return u


def _round(x: float) -> float:
    return round(x, 2) if x < 1 else round(x, 1) if x < 10 else round(x)


def convert(low: Optional[float], high: Optional[float], unit: Optional[str], canonical: Optional[str],
            category: str) -> tuple[Optional[float], Optional[float], Optional[str]]:
    """Metric (min, max, "g" | "ml") for an amount, or (None, None, None) if it can't be converted."""
    if low is None or not unit:
        return None, None, None
    u = _unit(unit)
    liquid = canonical in LIQUIDS or category == "liquid"
    density = DENSITY.get(canonical) or CATEGORY_DENSITY[category]
    if u in VOLUME_ML:
        f = VOLUME_ML[u] if liquid else VOLUME_ML[u] * density
    elif u in MASS_G:
        f = MASS_G[u] / density if liquid else MASS_G[u]
    elif u in COUNT_UNITS and canonical in PIECE_G:
        f, liquid = PIECE_G[canonical], False
    else:
        return None, None, None
    return _round(low * f), _round(high * f), "ml" if liquid else "g"


def fmt_metric(low: Optional[float], high: Optional[float], unit: Optional[str]) -> str:
    """'250 g', '200–300 ml', '1.2 kg', '0.8–1.2 l'; '' when there is no amount."""
    if low is None:
        return ""
    if high >= 1000:
        low, high, unit = low / 1000, high / 1000, {"g": "kg", "ml": "l"}[unit]
    n = lambda x: f"{round(x, 2):g}"
    return f"{n(low)} {unit}" if low == high else f"{n(low)}–{n(high)} {unit}"
