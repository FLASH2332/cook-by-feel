"""Rough equivalents between a pressure cooker, an open pot and an electric rice cooker.

Values are common household rules of thumb (medium flame, 3-5 l cooker, pre-soaked where usual),
not measured: show them as "about", and prefer Paati's own cue when there is one.
"""

# food -> (whistles, open-pot minutes, electric-cooker minutes)
TABLE = {
    "rice": (3, 20, 25),
    "toor dal": (4, 40, 45),
    "moong dal": (3, 25, 35),
    "chana": (6, 90, None),      # soaked overnight; electric rice cookers struggle
    "rajma": (7, 100, None),     # soaked overnight
    "potato": (3, 20, 30),
}


def equivalents(food: str, whistles: int | None = None) -> dict | None:
    """Open-pot and electric times for `food`, scaled by whistles when she used a different count."""
    row = TABLE.get(food.lower())
    if not row:
        return None
    base, pot, electric = row
    f = (whistles or base) / base
    return {"whistles": whistles or base, "open_pot_min": round(pot * f),
            "electric_min": round(electric * f) if electric else None}
