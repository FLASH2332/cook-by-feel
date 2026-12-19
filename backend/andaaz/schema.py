"""Recipe types and the check every piece of model output goes through."""
import math
from typing import Any, Optional, TypedDict

CATEGORIES = ("staple", "fat", "sweetener", "liquid", "spice", "salt", "garnish")
SOURCES = ("video", "speech", "screen", "paati", "family", "code")
QUESTION_STATUSES = ("open", "asked", "answered", "skipped")
QUESTION_KINDS = ("amount", "to_taste", "time", "cue", "detail")
CUE_KINDS = ("look", "sound", "smell", "touch", "whistle", "time")
MAX_SUBSTITUTES = 3      # per ingredient
MAX_VARIANTS = 4
MAX_VARIANT_CHANGES = 4


class Amount(TypedDict):
    phrase: Optional[str]
    phrase_key: Optional[str]
    count: Optional[float]
    min: Optional[float]
    max: Optional[float]
    unit: Optional[str]
    frame_s: Optional[float]
    quote: Optional[str]          # where she said the amount, verified against the transcript
    source: str
    confirmed: bool
    # Filled by code, never by the model:
    to_taste: bool
    metric_min: Optional[float]   # same amount in g or ml
    metric_max: Optional[float]
    metric_unit: Optional[str]    # "g" | "ml" (display may turn 1000+ into kg / l)
    confidence: float             # 0..1, decides whether to ask the cook


class Substitute(TypedDict):
    name: str                     # model
    why: str                      # model: when and why to use it
    ratio_note: Optional[str]     # model: "same amount", "a little less"
    changes: Optional[str]        # model: how taste, colour, texture change
    for_allergy: bool             # model: offered as an allergy swap
    # Filled by code (andaaz/swaps.py):
    canonical: Optional[str]
    allergens: list[str]
    allergen_free_for: list[str]  # the original's allergens this swap avoids (known substitutes only)


class Variant(TypedDict):
    name: str                     # "temple style", "with milk", "less sweet"
    why: str
    changes: list[str]


class Ingredient(TypedDict):
    id: str
    name: str                     # as the model wrote it
    local_names: list[str]        # what the cook called it ("vellam")
    canonical: Optional[str]      # code: normalised English name ("jaggery")
    category: str
    amount: Amount
    detail: Optional[str]         # brand / variety, only with evidence
    detail_frame_s: Optional[float]
    detail_quote: Optional[str]
    allergens: list[str]          # code
    role: Optional[str]           # model: why it is in the dish (stretch)
    substitutes: list[Substitute]
    role_tags: list[str]          # code: andaaz/roles.py
    nutrition: list[str]          # code: general hints, not medical advice


class Utensil(TypedDict):
    id: str
    name: str
    frame_s: Optional[float]


class Cue(TypedDict):
    kind: str                     # CUE_KINDS
    text_en: str
    text_hi: str
    text_ta: str
    count: Optional[int]          # whistles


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
    duration_source: Optional[str]  # "said" | "video" | None
    cues: list[Cue]
    flags: list[str]
    safety: list[str]             # code: unsafe-advice warnings
    image_key: Optional[str]      # code: a real video frame for the step; absent until the Illustrate task runs


class Question(TypedDict):
    id: str
    kind: str                     # QUESTION_KINDS
    ingredient_id: Optional[str]
    step_id: Optional[str]
    phase: str                    # "live" (while cooking) | "after"
    text_en: str
    text_hi: str
    text_ta: str
    status: str
    answer: Optional[str]         # her words, as typed or transcribed


class PrepAhead(TypedDict):
    id: str
    text_en: str
    lead_min: int                 # how long before the step it must start
    step_id: Optional[str]


class ScreenText(TypedDict):
    t_s: float
    text: str


class Recipe(TypedDict):
    id: str
    title: str
    servings: int
    duration_s: float
    ingredients: list[Ingredient]
    steps: list[Step]
    questions: list[Question]
    notices: list[str]
    utensils: list[Utensil]
    prep_ahead: list[PrepAhead]
    screen_text: list[ScreenText]
    allergens: list[dict]         # code: [{"allergen", "ingredient_ids"}]
    mode: str                     # "upload" | "live"
    demo: bool
    variants: list[Variant]
    dishes: list["Dish"]          # only when the video shows more than one dish; else []
    credits: "Credits"            # code: who made it (andaaz/credits.py); never written by the model


class Credits(TypedDict):
    cook: Optional[str]           # "Paati" unless the uploader typed another name
    recorded_on: Optional[str]    # YYYY-MM-DD the recipe was written down
    translated_by: Optional[str]  # set when Hindi/Tamil text exists: it is written by the model, checked by code
    edited_by: list[str]          # ["family"] once an edit of yours is active
    source: str                   # "video" | "live" | "seed"
    edits: int                    # active edits of yours
    confirmed: int                # amounts the cook confirmed when we asked


class Dish(TypedDict):
    id: str
    title: str
    step_ids: list[str]           # in recipe order; every step belongs to exactly one dish
    ingredient_ids: list[str]     # the model's list plus every ingredient its steps use (shared ones allowed)


MAX_NUM = 1e7   # seconds, minutes, grams, counts: anything larger is a model slip, and overflows date and unit maths


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return v if math.isfinite(v) and 0 <= v <= MAX_NUM else None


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
        quote=_str(a.get("quote")),
        source=source,
        confirmed=a.get("confirmed") is True,
        to_taste=key == "to_taste",
        metric_min=None, metric_max=None, metric_unit=None,
        confidence=0.0,
    )


def _strs(v: Any) -> list[str]:
    return [x.strip() for x in v if isinstance(x, str) and x.strip()] if isinstance(v, list) else []


def _cue(c: dict) -> Optional[Cue]:
    if c.get("kind") not in CUE_KINDS or not _str(c.get("text_en")):
        return None
    count = _num(c.get("count"))
    return Cue(kind=c["kind"], text_en=_str(c["text_en"]), text_hi=_str(c.get("text_hi")) or "",
               text_ta=_str(c.get("text_ta")) or "", count=round(count) if count else None)


def _substitutes(v: Any, iid: str, problems: list[str]) -> list[Substitute]:
    subs = [Substitute(name=_str(x["name"]), why=_str(x["why"]), ratio_note=_str(x.get("ratio_note")),
                       changes=_str(x.get("changes")), for_allergy=x.get("for_allergy") is True,
                       canonical=None, allergens=[], allergen_free_for=[])
            for x in _dicts(v, f"ingredient {iid} substitutes", problems)
            if _str(x.get("name")) and _str(x.get("why"))]
    return subs[:2 * MAX_SUBSTITUTES]  # room for repeats code drops later; swaps.ground caps


def _variants(v: Any, problems: list[str]) -> list[Variant]:
    out = [Variant(name=_str(x["name"]), why=_str(x["why"]), changes=_strs(x.get("changes"))[:MAX_VARIANT_CHANGES])
           for x in _dicts(v, "variants", problems) if _str(x.get("name")) and _str(x.get("why"))]
    return [x for x in out if x["changes"]][:MAX_VARIANTS]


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
        ingredients.append(Ingredient(
            id=iid, name=name, local_names=_strs(i.get("local_names")), canonical=None,
            category=category, amount=_amount(i.get("amount")),
            detail=_str(i.get("detail")), detail_frame_s=_num(i.get("detail_frame_s")),
            detail_quote=_str(i.get("detail_quote")), allergens=[], role=_str(i.get("role")),
            substitutes=_substitutes(i.get("substitutes", []), iid, problems), role_tags=[], nutrition=[]))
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
            duration_min=round(minutes) if minutes else None,
            duration_source=s.get("duration_source") if s.get("duration_source") in ("said", "video") else None,
            cues=[c for c in map(_cue, _dicts(s.get("cues", []), f"step {sid} cues", problems)) if c],
            flags=flags, safety=[],
        ))
    step_ids = {s["id"] for s in steps}

    questions: list[Question] = []
    for q in _dicts(raw.get("questions", []), "questions", problems):
        ing, step = _str(q.get("ingredient_id")), _str(q.get("step_id"))
        if not _str(q.get("id")) or (ing is not None and ing not in known) or (step is not None and step not in step_ids):
            problems.append("question: missing id or unknown ingredient/step")
            continue
        questions.append(Question(
            id=_str(q["id"]), kind=q.get("kind") if q.get("kind") in QUESTION_KINDS else "amount",
            ingredient_id=ing, step_id=step, phase="live" if q.get("phase") == "live" else "after",
            text_en=_str(q.get("text_en")) or "", text_hi=_str(q.get("text_hi")) or "",
            text_ta=_str(q.get("text_ta")) or "",
            status=q.get("status") if q.get("status") in QUESTION_STATUSES else "open",
            answer=_str(q.get("answer"))))

    utensils = [Utensil(id=_str(u.get("id")) or f"u{n}", name=_str(u["name"]), frame_s=_num(u.get("frame_s")))
                for n, u in enumerate(_dicts(raw.get("utensils", []), "utensils", problems), 1) if _str(u.get("name"))]
    prep = []
    for n, p in enumerate(_dicts(raw.get("prep_ahead", []), "prep_ahead", problems), 1):
        lead = _num(p.get("lead_min"))
        if _str(p.get("text_en")) and lead:
            prep.append(PrepAhead(id=_str(p.get("id")) or f"p{n}", text_en=_str(p["text_en"]), lead_min=round(lead),
                                  step_id=_str(p.get("step_id")) if _str(p.get("step_id")) in step_ids else None))
    screen = [ScreenText(t_s=_num(t.get("t_s")) or 0.0, text=_str(t["text"]))
              for t in _dicts(raw.get("screen_text", []), "screen_text", problems) if _str(t.get("text"))]

    notices = raw.get("notices", [])
    servings = _num(raw.get("servings"))
    return Recipe(
        id=_str(raw.get("id")) or "", title=_str(raw.get("title")) or "Untitled recipe",
        servings=round(servings) if servings and servings >= 1 else 4,
        duration_s=_num(raw.get("duration_s")) or 0.0,
        ingredients=ingredients, steps=steps, questions=questions,
        notices=[x for x in notices if isinstance(x, str)] if isinstance(notices, list) else [],
        utensils=utensils, prep_ahead=prep, screen_text=screen, allergens=[],
        mode="live" if raw.get("mode") == "live" else "upload", demo=raw.get("demo") is True,
        variants=_variants(raw.get("variants", []), problems),
        dishes=_dishes(raw.get("dishes", []), ingredients, steps, problems),
        credits={"cook": None, "recorded_on": None, "translated_by": None, "edited_by": [],
                 "source": "live" if raw.get("mode") == "live" else "video", "edits": 0, "confirmed": 0},
    ), problems


def _dishes(v: Any, ingredients: list[Ingredient], steps: list[Step], problems: list[str]) -> list[Dish]:
    """Each step in at most one dish (first claim wins); steps left over go to the first dish."""
    ing_order = {i["id"]: n for n, i in enumerate(ingredients)}
    step_order = {s["id"]: n for n, s in enumerate(steps)}
    claimed: set[str] = set()
    dishes = []
    for n, d in enumerate(_dicts(v, "dishes", problems), 1):
        title = _str(d.get("title"))
        if not title:
            problems.append(f"dish {n}: missing title")
            continue
        ids = []
        for sid in _strs(d.get("step_ids")):
            if sid not in step_order or sid in claimed:
                problems.append(f"dish {title}: unknown or already used step {sid!r}")
                continue
            claimed.add(sid)
            ids.append(sid)
        did = _str(d.get("id"))
        if not did or any(x["id"] == did for x in dishes):
            did = f"d{n}"
        dishes.append({"id": did, "title": title, "step_ids": ids,
                       "ingredient_ids": [x for x in _strs(d.get("ingredient_ids")) if x in ing_order]})
    if dishes:
        dishes[0]["step_ids"] += [s["id"] for s in steps if s["id"] not in claimed]
    dishes = [d for d in dishes if d["step_ids"]]
    if len(dishes) < 2:
        return []
    by_id = {s["id"]: s for s in steps}
    for d in dishes:
        d["step_ids"].sort(key=step_order.get)
        used = set(d["ingredient_ids"]) | {x for sid in d["step_ids"] for x in by_id[sid]["ingredient_ids"]}
        d["ingredient_ids"] = sorted(used, key=ing_order.get)
    return [Dish(**d) for d in dishes]
