"""Turns merged model output into a recipe that is safe to show."""
import unicodedata
from typing import Any

from andaaz.measures import resolve
from andaaz.schema import Question, Recipe, validate

MAX_QUESTIONS = 3


def _normal(text: str) -> str:
    # Keep letters, digits and combining marks: Tamil and Hindi vowel signs are marks.
    kept = (c if unicodedata.category(c)[0] in "LMN" else " "
            for c in unicodedata.normalize("NFC", text).casefold())
    return " ".join("".join(kept).split())


def _questions(recipe: Recipe) -> list[Question]:
    open_ = [i for i in recipe["ingredients"]
             if i["amount"]["phrase_key"] != "exact" and not i["amount"]["confirmed"]]
    open_.sort(key=lambda i: i["amount"]["min"] is not None)
    return [Question(id=f"q{n}", kind="amount", ingredient_id=i["id"], step_id=None, phase="after",
                     text_en=f"Paati, how much {i['name']} do you use?",
                     text_hi=f"पाटी, आप कितना {i['name']} डालती हैं?",
                     text_ta=f"பாட்டி, {i['name']} எவ்வளவு போடுவீங்க?",
                     status="open", answer=None)
            for n, i in enumerate(open_[:MAX_QUESTIONS], 1)]


def finalise(raw: Any, segments: list[dict], family: dict[str, float]) -> Recipe:
    recipe, _ = validate(raw)
    recipe["ingredients"] = [resolve(i, family) for i in recipe["ingredients"]]

    said = f" {_normal(' '.join(s['text'] for s in segments))} "
    duration = recipe["duration_s"]
    for step in recipe["steps"]:
        quote = step["quote"]
        if quote and (not _normal(quote) or f" {_normal(quote)} " not in said):
            step["quote"] = None
            step["flags"].append("quote_unverified")
        step["end_s"] = min(step["end_s"], duration)
        if "bad_timestamp" not in step["flags"] and step["start_s"] >= step["end_s"]:
            step["flags"].append("bad_timestamp")
        if "bad_timestamp" in step["flags"]:
            step["start_s"] = step["end_s"] = 0.0

    recipe["questions"] = _questions(recipe)
    if not segments and "no_speech" not in recipe["notices"]:
        recipe["notices"].append("no_speech")
    return recipe
