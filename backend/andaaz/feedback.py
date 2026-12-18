""""How did it turn out?" -> proposed adjustments for next time. Never applied until the family accepts one.

Each adjustment changes one group of a recipe (its sweeteners, salt, liquids or timed steps) by a percentage.
Accepted ones apply at read time, expire after EXPIRY_DAYS, and all of a group's together are capped at ±CAP %.
"""
import copy
import uuid
from datetime import datetime, timedelta

from andaaz.units import _round

# chip -> (group it changes, percent per "vote")
ASPECTS = {
    "too_sweet": ("sweetener", -15), "not_sweet": ("sweetener", 15),
    "too_salty": ("salt", -15), "bland": ("salt", 15),
    "too_thick": ("liquid", 10), "too_thin": ("liquid", -10),
    "undercooked": ("time", 10), "overcooked": ("time", -10),
}
LABEL = {"too_sweet": "too sweet", "not_sweet": "not sweet enough", "too_salty": "too salty", "bland": "bland",
         "too_thick": "too thick", "too_thin": "too thin", "undercooked": "undercooked", "overcooked": "overcooked"}
WATERY = ("water", "milk", "coconut milk")
CAP = 30
EXPIRY_DAYS = 90
STATUSES = ("proposed", "accepted", "rejected")
MAX_TEXT = 500


def targets(recipe: dict, group: str) -> list[dict]:
    """The steps or ingredients a group's adjustment changes."""
    if group == "time":
        return [s for s in recipe["steps"] if s["duration_min"]]
    if group == "liquid":
        return [i for i in recipe["ingredients"] if i["category"] == "liquid" or i["canonical"] in WATERY]
    return [i for i in recipe["ingredients"] if i["category"] == group]


def live(adj: dict, now: datetime) -> bool:
    return adj["status"] != "rejected" and now < datetime.fromisoformat(adj["expires_at"])


def expires(now: datetime) -> str:
    return (now + timedelta(days=EXPIRY_DAYS)).isoformat()


def propose(recipe: dict, aspects: list[str], learned: list[dict], now: datetime) -> list[dict]:
    """One proposal per aspect that has something to change, cut down so the group stays within ±CAP %
    (counting accepted and still-proposed ones). Nothing is accepted here."""
    out: list[dict] = []
    for aspect in dict.fromkeys(aspects):
        group, step = ASPECTS[aspect]
        hit = targets(recipe, group)
        used = sum(a["pct"] for a in learned + out
                   if a["recipe_id"] == recipe["id"] and a["group"] == group and live(a, now))
        pct = max(-CAP, min(CAP, used + step)) - used
        if not hit or not pct:
            continue
        out.append({
            "id": uuid.uuid4().hex[:10], "recipe_id": recipe["id"], "recipe_title": recipe["title"],
            "aspect": aspect, "group": group, "target_ids": [x["id"] for x in hit],
            "names": [x.get("name") or x["text_en"][:40] for x in hit] if group != "time" else ["cooking time"],
            "pct": pct, "reason": f"You said {LABEL[aspect]} on {now:%b} {now.day}", "status": "proposed",
            "created_at": now.isoformat(), "expires_at": expires(now),
        })
    return out


def apply_adjustments(recipe: dict, learned: list[dict], now: datetime) -> dict:
    """Accepted, unexpired adjustments for this recipe, applied to amounts (and step times), each marked."""
    per: dict[str, list[dict]] = {}
    for a in learned:
        if a["recipe_id"] == recipe["id"] and a["status"] == "accepted" and live(a, now):
            for t in a["target_ids"]:
                per.setdefault(t, []).append(a)
    if not per:
        return recipe
    out = copy.deepcopy(recipe)
    for x in out["ingredients"] + out["steps"]:
        if x["id"] not in per:
            continue
        pct = max(-CAP, min(CAP, sum(a["pct"] for a in per[x["id"]])))
        f = 1 + pct / 100
        mark = {"pct": pct, "ids": [a["id"] for a in per[x["id"]]]}
        if "amount" in x:
            a = x["amount"]
            if a["min"] is None:
                continue
            for k in ("min", "max", "metric_min", "metric_max"):
                if a[k] is not None:
                    a[k] = _round(a[k] * f)
            a["adjusted"] = mark
        else:
            x["duration_min"] = max(1, round(x["duration_min"] * f))
            x["adjusted"] = mark
    return out
