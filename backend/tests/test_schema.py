from andaaz.schema import validate


def raw(**amount):
    return {
        "id": "r1", "title": "Sakkarai pongal", "servings": 4, "duration_s": 360.0,
        "ingredients": [{"id": "ghee", "name": "ghee", "category": "fat",
                         "amount": {"phrase": "konjam", "phrase_key": "a_little", "source": "speech", **amount}}],
        "steps": [{"id": "s1", "text_en": "Add ghee", "text_hi": "घी डालें", "text_ta": "நெய்",
                   "start_s": 10, "end_s": 20, "quote": "konjam ghee", "ingredient_ids": ["ghee"],
                   "duration_min": 2}],
    }


def test_valid_recipe_has_no_problems():
    recipe, problems = validate(raw())
    assert problems == []
    assert recipe["steps"][0]["flags"] == []
    assert recipe["ingredients"][0]["amount"]["confirmed"] is False


def test_step_with_unknown_ingredient_id_is_flagged():
    r = raw()
    r["steps"][0]["ingredient_ids"] = ["saffron"]
    recipe, _ = validate(r)
    assert "unknown_ingredient" in recipe["steps"][0]["flags"]


def test_step_missing_text_en_is_flagged():
    r = raw()
    del r["steps"][0]["text_en"]
    recipe, problems = validate(r)
    assert "invalid" in recipe["steps"][0]["flags"]
    assert problems


def test_model_supplied_min_max_are_discarded():
    amount = validate(raw(min=999, max=999, count=2))[0]["ingredients"][0]["amount"]
    assert (amount["min"], amount["max"], amount["count"]) == (None, None, 2)
    exact = validate(raw(phrase_key="exact", min=200, max=200, unit="g"))[0]["ingredients"][0]["amount"]
    assert (exact["min"], exact["max"], exact["unit"]) == (200, 200, "g")


def test_garbage_input_returns_empty_recipe_with_problem():
    recipe, problems = validate({"steps": "nope"})
    assert recipe["steps"] == []
    assert problems
    assert validate(None)[0]["ingredients"] == []


def test_exact_without_a_real_number_and_unit_is_unresolved():
    for bad in [dict(min=0, max=0, unit=None), dict(min=0, max=0, unit="g"), dict(min=200, max=200), dict()]:
        amount = validate(raw(phrase_key="exact", **bad))[0]["ingredients"][0]["amount"]
        assert (amount["phrase_key"], amount["min"], amount["max"], amount["unit"]) == (None, None, None, None), bad
