"""Turns merged model output into a recipe that is safe to show."""
import unicodedata
from typing import Any, Callable

from andaaz import allergens, roles, swaps
from andaaz.confidence import ASK_BELOW, score
from andaaz.measures import resolve
from andaaz.names import canonical
from andaaz.safety import check_text
from andaaz.schema import Ingredient, Question, Recipe, Step, validate
from andaaz.units import convert

MAX_QUESTIONS = 3
LONG_STEP_S = 300        # a step this long with no time and no cue gets a "time" question
TIME_PRIORITY = 0.5      # where time questions sort among amount confidences (lowest asked first)

TEMPLATES = {
    "amount": ("Paati, how much {name} do you use?",
               "पाटी, आप कितना {local} डालती हैं?",
               "பாட்டி, {local} எவ்வளவு போடுவீங்க?"),
    "to_taste": ("Paati, you add {name} to taste. About how much do you usually put?",
                 "पाटी, {local} आप स्वाद अनुसार डालती हैं। आम तौर पर लगभग कितना डालती हैं?",
                 "பாட்டி, {local} ருசிக்கு ஏத்த மாதிரி போடுவீங்க. பொதுவா சுமாரா எவ்வளவு போடுவீங்க?"),
    "whistle": ("Paati, about how many minutes do the {count} whistles take, and on what flame?",
                "पाटी, {count} सीटी आने में लगभग कितने मिनट लगते हैं, और आँच कितनी रखती हैं?",
                "பாட்டி, {count} விசில் வர சுமாரா எத்தனை நிமிஷம் ஆகும், அடுப்பு எந்த தீயில வைப்பீங்க?"),
    "long": ("Paati, how many minutes does this take: \"{en}\"?",
             "पाटी, इसमें कितने मिनट लगते हैं: \"{hi}\"?",
             "பாட்டி, இதுக்கு எத்தனை நிமிஷம் ஆகும்: \"{ta}\"?"),
}


def _normal(text: str) -> str:
    # Keep letters, digits and combining marks: Tamil and Hindi vowel signs are marks.
    kept = (c if unicodedata.category(c)[0] in "LMN" else " "
            for c in unicodedata.normalize("NFC", text).casefold())
    return " ".join("".join(kept).split())


def _question(n: int, kind: str, template: str, ingredient_id, step_id, **fields) -> Question:
    en, hi, ta = (t.format(**fields) for t in TEMPLATES[template])
    return Question(id=f"q{n}", kind=kind, ingredient_id=ingredient_id, step_id=step_id, phase="after",
                    text_en=en, text_hi=hi, text_ta=ta, status="open", answer=None)


def _questions(recipe: Recipe, max_questions: int) -> list[Question]:
    """Lowest confidence first: unresolved amounts, to-taste items, by-eye ranges, then step times."""
    first_step: dict[str, str] = {}
    for s in recipe["steps"]:
        for iid in s["ingredient_ids"]:
            first_step.setdefault(iid, s["id"])

    wanted = []  # (priority, kind, template, ingredient_id, step_id, fields)
    for i in recipe["ingredients"]:
        a = i["amount"]
        if a["confirmed"] or a["source"] == "paati":
            continue
        kind = "to_taste" if a["to_taste"] else "amount" if a["confidence"] < ASK_BELOW else None
        if kind:
            local = i["local_names"][0] if i["local_names"] else i["name"]
            wanted.append((a["confidence"], kind, kind, i["id"], first_step.get(i["id"]),
                           {"name": i["name"], "local": local}))
    for s in recipe["steps"]:
        if s["duration_min"] is not None or "bad_timestamp" in s["flags"]:
            continue
        whistle = next((c for c in s["cues"] if c["kind"] == "whistle" and c["count"]), None)
        if whistle:
            wanted.append((TIME_PRIORITY, "time", "whistle", None, s["id"], {"count": whistle["count"]}))
        elif not s["cues"] and s["end_s"] - s["start_s"] >= LONG_STEP_S:
            wanted.append((TIME_PRIORITY, "time", "long", None, s["id"],
                           {"en": s["text_en"], "hi": s["text_hi"] or s["text_en"], "ta": s["text_ta"] or s["text_en"]}))
    wanted.sort(key=lambda w: w[0])
    return [_question(n, kind, template, iid, sid, **fields)
            for n, (_, kind, template, iid, sid, fields) in enumerate(wanted[:max_questions], 1)]


def _ground_ingredient(i: Ingredient, family: dict[str, float], heard: Callable[[str], bool],
                       screen: list[str]) -> Ingredient:
    i = resolve({**i, "canonical": canonical(i["name"], i["local_names"])}, family)
    a = i["amount"] = dict(i["amount"])
    verified = bool(a["quote"]) and heard(a["quote"])
    a["confidence"] = score(i, verified)
    if not verified:
        a["quote"] = None
    a["metric_min"], a["metric_max"], a["metric_unit"] = convert(
        a["min"], a["max"], a["unit"], i["canonical"], i["category"])

    # Hyper-specific details (brand, variety) only with evidence: her words, a frame, or text on screen.
    if i["detail_quote"] and not heard(i["detail_quote"]):
        i["detail_quote"] = None
    detail = _normal(i["detail"] or "")
    on_screen = bool(detail) and any(detail in t or (len(t) >= 3 and t in detail) for t in screen)
    if not (i["detail_quote"] or i["detail_frame_s"] is not None or on_screen):
        i["detail"] = None
    i["allergens"] = allergens.of(i["canonical"])
    i["substitutes"] = swaps.ground(i)
    i["role_tags"], i["nutrition"] = roles.tags(i["role"], i["canonical"]), roles.nutrition(i["canonical"])
    return i


def _step_safety(step: Step) -> list[str]:
    parts = [step["text_en"], step["text_hi"], step["text_ta"], step["quote"] or ""]
    return check_text("\n".join(parts + [c["text_en"] for c in step["cues"]]))


def finalise(raw: Any, segments: list[dict], family: dict[str, float],
             max_questions: int = MAX_QUESTIONS) -> Recipe:
    recipe, _ = validate(raw)
    said = f" {_normal(' '.join(s['text'] for s in segments))} "

    def heard(quote: str) -> bool:
        return bool(_normal(quote)) and f" {_normal(quote)} " in said

    screen = [_normal(t["text"]) for t in recipe["screen_text"]]
    recipe["ingredients"] = [_ground_ingredient(i, family, heard, screen) for i in recipe["ingredients"]]
    recipe["allergens"] = allergens.summary(recipe["ingredients"])

    duration = recipe["duration_s"]
    for step in recipe["steps"]:
        quote = step["quote"]
        if quote and not heard(quote):
            step["quote"] = None
            step["flags"].append("quote_unverified")
        step["end_s"] = min(step["end_s"], duration)
        if "bad_timestamp" not in step["flags"] and step["start_s"] >= step["end_s"]:
            step["flags"].append("bad_timestamp")
        if "bad_timestamp" in step["flags"]:
            step["start_s"] = step["end_s"] = 0.0
        step["safety"] = _step_safety(step)

    recipe["questions"] = _questions(recipe, max_questions)
    if not segments and "no_speech" not in recipe["notices"]:
        recipe["notices"].append("no_speech")
    return recipe
