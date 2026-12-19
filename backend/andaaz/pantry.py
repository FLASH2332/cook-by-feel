"""Pantry photo → what can we cook? The model lists what it sees; code names, scores and checks."""
from andaaz.names import canonical, key

STAPLES = {"water", "salt"}        # every kitchen has them; never counted as needed or missing
CONFIDENCE = ("sure", "likely", "unsure")
MATCH_STATUSES = ("READY", "ASKING")


def name_of(name: str, local_names: list[str] = ()) -> str:
    """One comparable name: the canonical English name, else the normalised name as written."""
    return canonical(name, local_names) or key(name)


def recipe_names(recipe: dict) -> list[str]:
    """The recipe's ingredients as comparable names (finalise() already set canonical where it could)."""
    return [i["canonical"] or key(i["name"]) for i in recipe["ingredients"]]


def found(items: list[dict]) -> list[dict]:
    """Model items → [{name, local_name, canonical, confidence}], one per canonical name (most certain kept)."""
    out: dict[str, dict] = {}
    for i in items:
        name = str(i.get("name") or "").strip()
        if not name:
            continue
        local = str(i.get("local_name") or "").strip() or None
        conf = i.get("confidence") if i.get("confidence") in CONFIDENCE else "unsure"
        item = {"name": name, "local_name": local, "canonical": name_of(name, [local] if local else []),
                "confidence": conf}
        old = out.get(item["canonical"])
        if not old or CONFIDENCE.index(conf) < CONFIDENCE.index(old["confidence"]):
            out[item["canonical"]] = item
    return list(out.values())


def have(items: list[dict]) -> set[str]:
    """Names that count as in the pantry: anything not marked unsure."""
    return {i["canonical"] for i in items if i["confidence"] != "unsure"}


def coverage(pantry: set[str], needed: list[str]) -> tuple[float, list[str]]:
    """have / needed over the recipe's ingredients except staples; missing in recipe order."""
    needed = list(dict.fromkeys(n for n in needed if n not in STAPLES))
    if not needed:
        return 0.0, []
    missing = [n for n in needed if n not in pantry]
    return round((len(needed) - len(missing)) / len(needed), 2), missing


def match(pantry: set[str], library: list[dict]) -> list[dict]:
    """Library entries {id, title, status, ingredients} → matches, best first (coverage, then fewer missing)."""
    out = []
    for r in library:
        if r["status"] not in MATCH_STATUSES or not r.get("ingredients"):
            continue
        score, missing = coverage(pantry, r["ingredients"])
        if score > 0:
            out.append({"recipeId": r["id"], "title": r["title"], "coverage": score, "missing": missing})
    return sorted(out, key=lambda m: (-m["coverage"], len(m["missing"]), m["title"] or ""))


def check_variation(v: dict, allowed: set[str]) -> dict | None:
    """A model-written variation, kept with its words; flagged if it uses anything outside `allowed` (+ staples)."""
    title = str(v.get("title") or "").strip()
    uses = [str(u).strip() for u in v.get("uses") if str(u).strip()] if isinstance(v.get("uses"), list) else []
    if not title or not uses:
        return None
    outside = [u for u in uses if name_of(u) not in allowed | STAPLES]
    return {"title": title, "why": str(v.get("why") or "").strip(), "uses": uses, "flagged": bool(outside),
            "outside": outside}
