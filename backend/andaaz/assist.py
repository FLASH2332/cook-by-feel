"""Checks for follower answers and family measures. Pure code: the model writes words, this decides."""
import re
import unicodedata

from andaaz.measures import FAMILY_UNITS, resolve
from andaaz.schema import Recipe

MAX_CITATIONS = 3
MAX_ML = 2000
FAMILY_STATUSES = ("proposed", "accepted", "rejected")
NOT_SHOWN = {"en": "Not shown in the video.", "hi": "वीडियो में नहीं दिखाया गया।",
             "ta": "வீடியோவில் காட்டப்படவில்லை."}
# Digits in any script (\d matches Devanagari and Tamil digits), decimals, fractions, and ½-style signs.
NUMBER = re.compile(r"\d+(?:\.\d+)?(?:/\d+)?|[½¼¾⅓⅔⅛]")
# Recipe fields that hold video times, ids or scores: a number there is not a quantity she gave.
NOT_QUANTITIES = ("id", "start_s", "end_s", "frame_s", "detail_frame_s", "t_s", "confidence", "step_id")


def citations(raw, duration_s: float) -> list[dict]:
    """Clamp model citations to the video, drop reversed or empty ones, keep the first three."""
    out = []
    for c in raw if isinstance(raw, list) else []:
        try:
            start, end = max(0.0, float(c["start_s"])), min(float(duration_s), float(c["end_s"]))
        except (KeyError, TypeError, ValueError):
            continue
        if end > start:
            out.append({"start_s": round(start, 1), "end_s": round(end, 1)})
    return out[:MAX_CITATIONS]


def _value(token: str) -> float:
    if len(token) == 1 and not token.isdigit():
        return unicodedata.numeric(token)
    top, _, bottom = token.partition("/")
    return float(top) / float(bottom) if bottom and float(bottom) else float(top)


def _numbers(text: str) -> set[float]:
    return {round(_value(t), 3) for t in NUMBER.findall(text)}


def _texts(value, key=""):
    if key in NOT_QUANTITIES:
        return
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _texts(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from _texts(v, key)
    elif value is not None and not isinstance(value, bool):
        yield str(value)


def unsupported_numbers(answer: str, recipe: Recipe, segments: list[dict], observations: list[dict],
                        question: str) -> list[str]:
    """Numbers in the answer that appear nowhere in the recipe, what she said, what was seen or the question."""
    known = set().union(*map(_numbers, _texts(recipe)), *(_numbers(s.get("text", "")) for s in segments),
                        *map(_numbers, _texts(observations)), _numbers(question),
                        {float(n) for n in range(1, len(recipe["steps"]) + 1)})
    return [t for t in dict.fromkeys(NUMBER.findall(answer)) if round(_value(t), 3) not in known]


def valid_name(name) -> str | None:
    """A family measure's name, normalised ("Katori " -> "katori"), or None. Any script; letters, spaces, hyphens."""
    if not isinstance(name, str):
        return None
    name = " ".join(unicodedata.normalize("NFC", name).casefold().split())
    ok = 0 < len(name) <= 30 and all(unicodedata.category(c)[0] in "LM" or c in " -" for c in name)
    return name if ok else None


def valid_ml(ml) -> bool:
    return isinstance(ml, (int, float)) and not isinstance(ml, bool) and 0 < ml <= MAX_ML


def needs_family(recipe) -> bool:
    return bool(recipe) and any(i["amount"]["phrase_key"] in FAMILY_UNITS for i in recipe.get("ingredients", []))


def apply_family(recipe: Recipe, family: dict[str, float]) -> Recipe:
    """Resolve family units (katori) with the accepted measures only, so an edit or a reject shows at once."""
    ingredients = []
    for ing in recipe["ingredients"]:
        amount = ing["amount"]
        if amount["phrase_key"] in FAMILY_UNITS and amount["source"] == "family":
            # Resolved earlier with a measure that may since have been edited or rejected: start again.
            amount = {**amount, "source": "speech" if amount["quote"] else "video"}
        ing = resolve({**ing, "amount": amount}, family)
        a = ing["amount"]
        if a["phrase_key"] in FAMILY_UNITS and a["source"] != "paati":
            ml = a["unit"] == "ml"
            ing = {**ing, "amount": {**a, "metric_min": a["min"] if ml else None,
                                     "metric_max": a["max"] if ml else None, "metric_unit": "ml" if ml else None}}
        ingredients.append(ing)
    return {**recipe, "ingredients": ingredients}
