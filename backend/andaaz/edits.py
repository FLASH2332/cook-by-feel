"""Your version over the cook's: an overrides layer applied at read time. Her original is never changed.

Edits are kept as a log ({"next", "edits", "feedback"} on the recipe item). At most one edit per
(target, item, field) is active: a new one supersedes the old, so a revert always goes back to the cook's.
"""
import copy

from andaaz.schema import MAX_NUM
from andaaz.units import convert

FIELDS = {"step": ("text_en", "text_hi", "text_ta"), "ingredient": ("amount",), "note": ("text",)}
MAX_TEXT = 500


def problem(recipe, target, item, field, value) -> str | None:
    """Why this edit can't be saved, or None."""
    if not all(isinstance(x, str) for x in (target, item, field)):
        return "target, id and field must be text"
    if field not in FIELDS.get(target, ()):
        return "target must be step (text_en/text_hi/text_ta), ingredient (amount) or note (text)"
    steps = {s["id"] for s in recipe["steps"]}
    ings = {i["id"] for i in recipe["ingredients"]}
    if item not in {"step": steps, "ingredient": ings, "note": steps | ings | {"recipe"}}[target]:
        return f"No {target if target != 'note' else 'step or ingredient'} {item!r} in this recipe"
    if target == "ingredient":
        low, high, unit = value.get("min"), value.get("max", value.get("min")), value.get("unit")
        ok = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (low, high))
        if not (ok and 0 < low <= high <= MAX_NUM and isinstance(unit, str) and unit.strip()):
            return "amount needs min > 0, max ≥ min and a unit"
    elif not (isinstance(value, str) and 0 < len(value.strip()) <= MAX_TEXT):
        return f"Write 1 to {MAX_TEXT} characters"
    return None


def record(doc: dict, target: str, item: str, field: str, value, at: str) -> dict:
    """Add an edit to the log, superseding the active one for the same field. Returns the new edit."""
    n = doc.get("next", 1)
    edits = doc.setdefault("edits", [])
    for e in edits:
        if (e["target"], e["item"], e["field"]) == (target, item, field) and not e["reverted"]:
            e["reverted"] = at
    if target == "ingredient":
        value = {"min": value["min"], "max": value.get("max", value["min"]), "unit": value["unit"].strip()}
    else:
        value = value.strip()
    edit = {"id": f"e{n}", "target": target, "item": item, "field": field, "value": value, "at": at, "reverted": None}
    edits.append(edit)
    doc["next"] = n + 1
    return edit


def revert(doc: dict, edit_id: str, at: str) -> dict | None:
    edit = next((e for e in doc.get("edits", []) if e["id"] == edit_id), None)
    if edit and not edit["reverted"]:
        edit["reverted"] = at
    return edit


def apply_edits(recipe: dict, edits: list[dict]) -> dict:
    """The recipe as you cook it: your active edits applied, each with the cook's original kept in `yours`."""
    if not edits:
        return recipe
    out = copy.deepcopy(recipe)
    steps = {s["id"]: s for s in out["steps"]}
    ings = {i["id"]: i for i in out["ingredients"]}
    for e in edits:
        if e["reverted"]:
            continue
        if e["target"] == "note":
            obj = out if e["item"] == "recipe" else steps.get(e["item"]) or ings.get(e["item"])
            if obj is not None:
                obj["note"] = {"id": e["id"], "text": e["value"]}
        elif e["target"] == "step" and e["item"] in steps:
            s = steps[e["item"]]
            s.setdefault("yours", {})[e["field"]] = {"id": e["id"], "original": s[e["field"]]}
            s[e["field"]] = e["value"]
        elif e["target"] == "ingredient" and e["item"] in ings:
            i, v = ings[e["item"]], e["value"]
            low, high, unit = convert(v["min"], v["max"], v["unit"], i["canonical"], i["category"])
            i.setdefault("yours", {})["amount"] = {"id": e["id"], "original": i["amount"]}
            i["amount"] = {**i["amount"], "phrase": None, "phrase_key": "exact", "count": None, "min": v["min"],
                           "max": v["max"], "unit": v["unit"], "source": "you", "to_taste": False,
                           "metric_min": low, "metric_max": high, "metric_unit": unit, "confidence": 1.0}
    return out
