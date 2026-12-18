"""Who made a recipe: set by code from what the app knows, never written by the model."""
import re

MAX_COOK_NAME = 40
TRANSLATED_BY = "AI (model), checked by code"


def cook_name(value) -> str | None:
    """The name the uploader typed for the cook: control characters and angle brackets dropped, spaces collapsed, 40 chars."""
    if not isinstance(value, str):
        return None
    clean = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f<>]", " ", value)).strip()[:MAX_COOK_NAME].strip()
    return clean or None


def build(recipe: dict, cook: str | None, recorded_on: str) -> dict:
    """Credits when the recipe is written: cook, date, who translated. Edits and confirmations are added at read time."""
    translated = any(s["text_hi"] or s["text_ta"] for s in recipe["steps"])
    return {**recipe["credits"], "cook": cook or "Paati", "recorded_on": recorded_on,
            "translated_by": TRANSLATED_BY if translated else None}


def at_read(recipe: dict, edits: list[dict]) -> dict:
    """Your active edits and the amounts the cook confirmed, counted from the recipe as it is now. Old recipes are left alone."""
    if "credits" not in recipe:
        return recipe
    active = sum(not e["reverted"] for e in edits)
    confirmed = sum(i["amount"]["source"] == "paati" for i in recipe["ingredients"])
    return {**recipe, "credits": {**recipe["credits"], "edits": active, "edited_by": ["family"] if active else [],
                                  "confirmed": confirmed}}
