"""The cook's answers: turning a parsed reply into an amount, and putting answers into the recipe."""
from andaaz.schema import Recipe, _num
from andaaz.units import convert

UNITS = ("tsp", "tbsp", "cup", "g", "kg", "ml", "l", "katori", "pinch", "piece")


def amount_from_reply(reply: dict, words: str) -> dict:
    """The model's reading of her answer, kept only if it is a usable amount. Her words are always kept."""
    low, high, unit = _num(reply.get("min")), _num(reply.get("max")), reply.get("unit")
    if high is None:
        high = low
    usable = reply.get("understood") is True and low is not None and unit in UNITS and low <= high
    return {"phrase": words, "phrase_key": "exact" if usable else None, "count": _num(reply.get("count")),
            "min": low if usable else None, "max": high if usable else None, "unit": unit if usable else None,
            "source": "paati", "confirmed": usable}


def _names(ingredient: dict) -> set[str]:
    names = [ingredient["id"], ingredient["name"], ingredient.get("canonical") or "", *ingredient["local_names"]]
    return {" ".join(n.casefold().replace("_", " ").split()) for n in names if n}


def match_ingredient(recipe: Recipe, name: str | None) -> dict | None:
    if not name:
        return None
    wanted = " ".join(name.casefold().split())
    for ingredient in recipe["ingredients"]:
        if any(wanted == n or wanted in n.split() or n in wanted.split() for n in _names(ingredient)):
            return ingredient
    return None


def _set_amount(ingredient: dict, amount: dict | None) -> None:
    if amount and amount["min"] is not None:
        merged = {**ingredient["amount"], **amount, "source": "paati", "confirmed": True, "confidence": 1.0}
        merged["metric_min"], merged["metric_max"], merged["metric_unit"] = convert(
            merged["min"], merged["max"], merged["unit"], ingredient.get("canonical"), ingredient["category"])
        ingredient["amount"] = merged


def apply_answer(recipe: Recipe, question_id: str, words: str, amount: dict | None) -> Recipe:
    """Her answer to an after-cooking question. An amount she gave is final; otherwise only her words are kept."""
    q = next(q for q in recipe["questions"] if q["id"] == question_id)
    q["status"], q["answer"] = "answered", words
    ingredient = next((i for i in recipe["ingredients"] if i["id"] == q["ingredient_id"]), None)
    if ingredient:
        _set_amount(ingredient, amount)
    return recipe


def attach_live(recipe: Recipe, live: list[dict]) -> Recipe:
    """Add the questions asked (or queued) while she cooked. `live` entries are andaaz.live queue entries."""
    from andaaz.live import as_question
    questions = []
    for entry in live:
        q = as_question(entry)
        ingredient = match_ingredient(recipe, entry.get("ingredient"))
        q["ingredient_id"] = ingredient["id"] if ingredient else None
        if q["status"] == "answered":
            if ingredient:
                _set_amount(ingredient, entry.get("amount"))
        else:
            q["status"] = "open"   # shown but never answered, or never shown: ask after cooking
        questions.append(q)
    confirmed = {i["id"] for i in recipe["ingredients"] if i["amount"]["confirmed"]}
    answered = {q["ingredient_id"] for q in questions if q["status"] == "answered" and q["ingredient_id"]}
    kept, about = [], set()
    for q in questions + recipe["questions"]:
        ing = q["ingredient_id"]
        if q["status"] == "open" and ing and (ing in confirmed or ing in answered or (q["kind"], ing) in about):
            continue   # already settled, or already asked about the same ingredient
        if ing:
            about.add((q["kind"], ing))
        kept.append(q)
    recipe["questions"] = kept
    return recipe
