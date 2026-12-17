"""Recipe types and the check every piece of model output goes through."""
import math
from typing import Any, Optional, TypedDict

CATEGORIES = ("staple", "fat", "sweetener", "liquid", "spice", "salt", "garnish")
SOURCES = ("video", "speech", "paati", "family", "code")
QUESTION_STATUSES = ("open", "answered", "skipped")


class Amount(TypedDict):
    phrase: Optional[str]
    phrase_key: Optional[str]
    count: Optional[float]
    min: Optional[float]
    max: Optional[float]
    unit: Optional[str]
    frame_s: Optional[float]
    source: str
    confirmed: bool


class Ingredient(TypedDict):
    id: str
    name: str
    category: str
    amount: Amount


class Step(TypedDict):
    id: str
    text_en: str
    text_hi: str
    text_ta: str
    start_s: float
    end_s: float
    quote: Optional[str]
    ingredient_ids: list[str]
    duration_min: Optional[int]
    flags: list[str]


class Question(TypedDict):
    id: str
    ingredient_id: str
    text_en: str
    text_ta: str
    status: str


class Recipe(TypedDict):
    id: str
    title: str
    servings: int
    duration_s: float
    ingredients: list[Ingredient]
    steps: list[Step]
    questions: list[Question]
    notices: list[str]


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return v if math.isfinite(v) and v >= 0 else None


def _str(v: Any) -> Optional[str]:
    return v.strip() or None if isinstance(v, str) else None


def _dicts(v: Any, field: str, problems: list[str]) -> list[dict]:
    if not isinstance(v, list):
        problems.append(f"{field}: expected a list")
        return []
    good = [x for x in v if isinstance(x, dict)]
    if len(good) != len(v):
        problems.append(f"{field}: dropped {len(v) - len(good)} non-object entries")
    return good


def _amount(v: Any) -> Amount:
    a = v if isinstance(v, dict) else {}
    key = _str(a.get("phrase_key"))
    exact = key == "exact"
    if exact and not (_num(a.get("min")) and _num(a.get("max")) and _str(a.get("unit"))):
        # Nothing was actually stated, so it is an open amount (and a question for Paati).
        key, exact = None, False
    source = a.get("source") if a.get("source") in SOURCES else "video"
    return Amount(
        phrase=_str(a.get("phrase")),
        phrase_key=key,
        count=_num(a.get("count")),
        # A model may report a stated number; it may never estimate a range.
        min=_num(a.get("min")) if exact else None,
        max=_num(a.get("max")) if exact else None,
        unit=_str(a.get("unit")) if exact else None,
        frame_s=_num(a.get("frame_s")),
        source=source,
        confirmed=a.get("confirmed") is True,
    )


def validate(raw: Any) -> tuple[Recipe, list[str]]:
    """Coerce model output into a Recipe. Never raises; returns problems found."""
    problems: list[str] = []
    if not isinstance(raw, dict):
        problems.append("recipe: expected an object")
        raw = {}

    ingredients: list[Ingredient] = []
    for i in _dicts(raw.get("ingredients", []), "ingredients", problems):
        iid, name = _str(i.get("id")), _str(i.get("name"))
        if not iid or not name:
            problems.append("ingredient: missing id or name")
            continue
        category = i.get("category")
        if category not in CATEGORIES:
            problems.append(f"ingredient {iid}: unknown category {category!r}")
            category = "staple"
        ingredients.append(Ingredient(id=iid, name=name, category=category, amount=_amount(i.get("amount"))))
    known = {i["id"] for i in ingredients}

    steps: list[Step] = []
    for n, s in enumerate(_dicts(raw.get("steps", []), "steps", problems), 1):
        sid = _str(s.get("id")) or f"s{n}"
        flags: list[str] = []
        text_en = _str(s.get("text_en"))
        if not text_en:
            flags.append("invalid")
            problems.append(f"step {sid}: missing text_en")
        start, end = _num(s.get("start_s")), _num(s.get("end_s"))
        if start is None or end is None or end <= start:
            flags.append("bad_timestamp")
            problems.append(f"step {sid}: bad timestamps")
            start, end = 0.0, 0.0
        raw_ids = s.get("ingredient_ids")
        ids = [x for x in raw_ids if isinstance(x, str)] if isinstance(raw_ids, list) else []
        if any(x not in known for x in ids):
            flags.append("unknown_ingredient")
            problems.append(f"step {sid}: references an unknown ingredient")
        minutes = _num(s.get("duration_min"))
        steps.append(Step(
            id=sid, text_en=text_en or "", text_hi=_str(s.get("text_hi")) or "",
            text_ta=_str(s.get("text_ta")) or "", start_s=start, end_s=end,
            quote=_str(s.get("quote")), ingredient_ids=[x for x in ids if x in known],
            duration_min=round(minutes) if minutes else None, flags=flags,
        ))

    questions: list[Question] = []
    for q in _dicts(raw.get("questions", []), "questions", problems):
        if not (_str(q.get("id")) and q.get("ingredient_id") in known):
            problems.append("question: missing id or unknown ingredient")
            continue
        status = q.get("status") if q.get("status") in QUESTION_STATUSES else "open"
        questions.append(Question(id=_str(q["id"]), ingredient_id=q["ingredient_id"],
                                  text_en=_str(q.get("text_en")) or "", text_ta=_str(q.get("text_ta")) or "",
                                  status=status))

    notices = raw.get("notices", [])
    servings = _num(raw.get("servings"))
    return Recipe(
        id=_str(raw.get("id")) or "", title=_str(raw.get("title")) or "Untitled recipe",
        servings=round(servings) if servings and servings >= 1 else 4,
        duration_s=_num(raw.get("duration_s")) or 0.0,
        ingredients=ingredients, steps=steps, questions=questions,
        notices=[x for x in notices if isinstance(x, str)] if isinstance(notices, list) else [],
    ), problems
