"""Convert pressure-cooker whistle steps to an open pot, an electric rice cooker or an Instant Pot.

Values are common household rules of thumb (medium flame, 3-5 l stovetop cooker, soaked where usual),
not measured: they are shown as estimates, and the cook's own cue is kept next to them. Sources, all
rule-of-thumb: stovetop cooker manuals (Hawkins/Prestige: dal and rice in 3-5 whistles, soaked chana /
rajma 6-8+), Indian Instant Pot guides (high-pressure minutes: rice 6, toor dal 10-12, moong dal 6-8,
pongal 10-12, soaked chana 35-40, soaked rajma 30-35, potatoes 8-10, each plus natural release),
and "without a pressure cooker" guides for open-pot times. See docs/ARCHITECTURE.md assumptions.
"""
import copy

from andaaz.timeline import WHISTLE_MIN

APPLIANCES = ("pressure_cooker", "open_pot", "electric_cooker", "instant_pot")
WHERE = {"open_pot": "in an open pot", "electric_cooker": "in an electric rice cooker",
         "instant_pot": "in an Instant Pot"}
IP_OVERHEAD = 20      # ~10 min to come to pressure + ~10 min natural release
OPEN_POT_FACTOR = 3   # unknown food: pressure cooking is commonly said to save about two thirds of the time

# food -> (whistles, open-pot min, electric-rice-cooker min, Instant Pot high-pressure min); None = not advised
TABLE = {
    "pongal": (5, 40, 35, 12),
    "khichdi": (4, 35, 35, 10),
    "rice": (3, 20, 25, 6),
    "toor dal": (4, 50, 45, 12),
    "moong dal": (3, 25, 35, 6),
    "masoor dal": (3, 25, 35, 6),
    "chana dal": (4, 45, 45, 10),
    "urad dal": (5, 60, None, 15),
    "chana": (6, 90, None, 40),        # chickpeas, soaked overnight; electric rice cookers struggle
    "rajma": (7, 100, None, 35),       # soaked overnight; must boil hard 10+ min (raw kidney beans)
    "potato": (3, 25, 30, 10),
    "sweet potato": (3, 25, 30, 10),
    "mutton": (6, 75, None, 25),
    "chicken": (2, 25, None, 8),
}
DISHES = ("pongal", "khichdi")  # matched in the recipe title: the dish decides doneness, not one ingredient


def equivalents(food: str, whistles: int | None = None) -> dict | None:
    """Times for `food` on each appliance, scaled by whistles when she used a different count."""
    row = TABLE.get(food.lower())
    if not row:
        return None
    base, pot, electric, ip = row
    f = (whistles or base) / base
    return {"whistles": whistles or base, "open_pot_min": round(pot * f),
            "electric_min": round(electric * f) if electric else None,
            "instant_pot_min": round(ip * f) + IP_OVERHEAD}


def _food(recipe, step) -> str | None:
    """The table food for a step: a dish named in the title, else the slowest-cooking step ingredient."""
    title = recipe["title"].lower()
    dish = next((d for d in DISHES if d in title), None)
    if dish:
        return dish
    by_id = {i["id"]: i for i in recipe["ingredients"]}
    names = [(by_id[i]["canonical"] or by_id[i]["name"]).lower() for i in step["ingredient_ids"] if i in by_id]
    # longest key first so "chana dal" wins over "chana"
    found = [next((k for k in sorted(TABLE, key=len, reverse=True) if k in n), None) for n in names]
    found = [k for k in found if k]
    return max(found, key=lambda k: TABLE[k][1], default=None)


def _minutes(food: str | None, whistles: int, appliance: str) -> tuple[int, bool]:
    """(minutes, from the table). Unknown food or an appliance the table advises against: a rough factor."""
    eq = equivalents(food, whistles) if food else None
    key = {"open_pot": "open_pot_min", "electric_cooker": "electric_min", "instant_pot": "instant_pot_min"}[appliance]
    if eq and eq[key]:
        return eq[key], True
    pressure = whistles * WHISTLE_MIN
    return (pressure + IP_OVERHEAD if appliance == "instant_pot" else pressure * OPEN_POT_FACTOR), False


def convert(recipe, appliance: str) -> tuple[dict, dict[str, str]]:
    """A copy of the recipe whose whistle steps carry the appliance's minutes, plus a note per converted step."""
    if appliance == "pressure_cooker":
        return recipe, {}
    out, notes = copy.deepcopy(recipe), {}
    for step in out["steps"]:
        whistles = sum(c["count"] or 0 for c in step["cues"] if c["kind"] == "whistle")
        if not whistles:
            continue
        food = _food(out, step)
        minutes, known = _minutes(food, whistles, appliance)
        note = f"{whistles} whistles ≈ {minutes} min {WHERE[appliance]} ({'estimate' if known else 'rough estimate'})"
        if appliance == "instant_pot":
            note += f": {minutes - IP_OVERHEAD} min high pressure + ~{IP_OVERHEAD} min to pressurise and release"
        elif appliance == "electric_cooker" and not known:
            note += "; a rice cooker may not soften this well"
        if food == "rajma" and appliance != "instant_pot":
            note += "; boil hard for the first 10 min"
        if not known:
            note += "; check by the recipe's cue"
        step["duration_min"] = minutes
        step["cues"] = [c if c["kind"] != "whistle" else
                        {"kind": "time", "text_en": note, "text_hi": note, "text_ta": note, "count": None}
                        for c in step["cues"]]
        notes[step["id"]] = note
    return out, notes
