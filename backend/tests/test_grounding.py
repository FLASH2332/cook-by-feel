from andaaz.grounding import finalise

SEGMENTS = [{"start_s": 10.0, "end_s": 14.0, "text": "Ippo konjam ghee podunga,"},
            {"start_s": 14.0, "end_s": 18.0, "text": "கொஞ்சம் நெய் போடுங்க"}]


def raw(quote="konjam ghee podunga", ingredients=None, start=10, end=18):
    return {
        "duration_s": 360.0,
        "ingredients": ingredients if ingredients is not None else [
            {"id": "ghee", "name": "ghee", "category": "fat", "amount": {"phrase": "konjam", "phrase_key": "a_little"}}],
        "steps": [{"id": "s1", "text_en": "Add ghee", "start_s": start, "end_s": end, "quote": quote}],
    }


def test_spoken_quote_is_kept():
    step = finalise(raw(), SEGMENTS, {})["steps"][0]
    assert step["quote"] == "konjam ghee podunga" and step["flags"] == []


def test_tamil_quote_is_matched():
    assert finalise(raw("கொஞ்சம் நெய்"), SEGMENTS, {})["steps"][0]["quote"] == "கொஞ்சம் நெய்"


def test_invented_quote_is_removed_and_flagged():
    step = finalise(raw("add two cups of saffron"), SEGMENTS, {})["steps"][0]
    assert step["quote"] is None and "quote_unverified" in step["flags"]


def test_amounts_are_resolved():
    amount = finalise(raw(), SEGMENTS, {})["ingredients"][0]["amount"]
    assert (amount["min"], amount["max"], amount["unit"]) == (1, 2, "tbsp")


def test_at_most_three_questions_unresolved_first():
    ings = [{"id": "ghee", "name": "ghee", "category": "fat", "amount": {"phrase_key": "a_little"}}] + [
        {"id": f"i{n}", "name": f"thing {n}", "category": "staple", "amount": {}} for n in range(5)]
    questions = finalise(raw(ingredients=ings), SEGMENTS, {})["questions"]
    assert [q["ingredient_id"] for q in questions] == ["i0", "i1", "i2"]
    assert all(q["status"] == "open" and q["text_en"] and q["text_ta"] for q in questions)


def test_stated_amounts_are_not_questioned():
    ings = [{"id": "rice", "name": "rice", "category": "staple", "amount": {"phrase_key": "exact", "min": 200, "max": 200, "unit": "g"}}]
    assert finalise(raw(ingredients=ings), SEGMENTS, {})["questions"] == []


def test_no_speech_still_gives_steps():
    recipe = finalise(raw(), [], {})
    assert recipe["steps"] and "no_speech" in recipe["notices"]


def test_step_running_past_the_video_is_clamped():
    assert finalise(raw(end=999), SEGMENTS, {})["steps"][0]["end_s"] == 360.0


def test_step_starting_after_the_video_is_flagged():
    step = finalise(raw(start=500, end=520), SEGMENTS, {})["steps"][0]
    assert (step["start_s"], step["end_s"]) == (0.0, 0.0) and "bad_timestamp" in step["flags"]


def one(amount, **extra):
    return {"id": "x", "name": "x", "category": "staple", "amount": amount, **extra}


def test_ingredient_is_enriched():
    ings = [{"id": "ghee", "name": "nei", "category": "fat",
             "amount": {"phrase_key": "a_little", "quote": "konjam ghee"}}]
    recipe = finalise(raw(ingredients=ings), SEGMENTS, {})
    i = recipe["ingredients"][0]
    assert (i["canonical"], i["allergens"]) == ("ghee", ["milk"])
    assert (i["amount"]["metric_min"], i["amount"]["metric_max"], i["amount"]["metric_unit"]) == (15, 30, "ml")
    assert i["amount"]["quote"] == "konjam ghee" and i["amount"]["confidence"] == 0.5
    assert recipe["allergens"] == [{"allergen": "milk", "ingredient_ids": ["ghee"]}]


def test_invented_amount_quote_is_dropped_and_lowers_confidence():
    a = finalise(raw(ingredients=[one({"phrase_key": "handful", "quote": "oru kai arisi"})]), SEGMENTS, {})
    amount = a["ingredients"][0]["amount"]
    assert amount["quote"] is None and amount["confidence"] == 0.3


def test_detail_needs_evidence():
    ings = [one({}, detail="Aachi"), one({}, id="y", detail="ponni", detail_frame_s=3.0),
            one({}, id="z", detail="ghee brand", detail_quote="konjam ghee"),
            one({}, id="w", detail="ponni", detail_quote="ponni arisi")]
    r = raw(ingredients=ings)
    r["screen_text"] = [{"t_s": 1, "text": "AACHI Sambar Powder 200g"}]
    got = [i["detail"] for i in finalise(r, SEGMENTS, {})["ingredients"]]
    assert got == ["Aachi", "ponni", "ghee brand", None]


def test_to_taste_is_always_asked_with_a_fallback():
    ings = [{"id": "salt", "name": "salt", "local_names": ["uppu"], "category": "salt",
             "amount": {"phrase_key": "to_taste"}}]
    recipe = finalise({**raw(ingredients=ings), "steps": [
        {"id": "s1", "text_en": "Add salt", "start_s": 10, "end_s": 18, "ingredient_ids": ["salt"]}]}, SEGMENTS, {})
    q = recipe["questions"][0]
    assert (q["kind"], q["ingredient_id"], q["step_id"], q["phase"]) == ("to_taste", "salt", "s1", "after")
    assert "uppu" in q["text_ta"]
    a = recipe["ingredients"][0]["amount"]
    assert a["to_taste"] and (a["min"], a["max"], a["metric_unit"]) == (0.5, 1, "g") and a["confidence"] <= 0.3


def test_confident_amounts_are_not_asked_but_by_eye_ones_are():
    ings = [one({"phrase_key": "katori", "count": 1}, id="fam"), one({"phrase_key": "handful"}, id="eye")]
    assert [q["ingredient_id"] for q in finalise(raw(ingredients=ings), SEGMENTS, {"katori": 150})["questions"]] == ["eye"]


def test_whistle_and_long_steps_get_time_questions_after_unresolved_amounts():
    r = {"duration_s": 2000, "ingredients": [one({})], "steps": [
        {"id": "s1", "text_en": "Pressure cook", "start_s": 0, "end_s": 60,
         "cues": [{"kind": "whistle", "text_en": "3 whistles", "count": 3}]},
        {"id": "s2", "text_en": "Simmer", "start_s": 60, "end_s": 900},
        {"id": "s3", "text_en": "Rest", "start_s": 900, "end_s": 1500, "duration_min": 10}]}
    qs = finalise(r, SEGMENTS, {}, max_questions=5)["questions"]
    assert [(q["kind"], q["ingredient_id"], q["step_id"]) for q in qs] == [
        ("amount", "x", None), ("time", None, "s1"), ("time", None, "s2")]
    assert "3" in qs[1]["text_en"] and "Simmer" in qs[2]["text_en"]


def test_max_questions_is_a_parameter():
    ings = [one({}, id=f"i{n}") for n in range(5)]
    assert len(finalise(raw(ingredients=ings), SEGMENTS, {}, max_questions=1)["questions"]) == 1


def test_step_safety_is_filled():
    step = finalise(raw(quote=None) | {"steps": [
        {"id": "s1", "text_en": "Open the cooker immediately", "start_s": 10, "end_s": 18}]}, SEGMENTS, {})["steps"][0]
    assert step["safety"] and "pressure" in step["safety"][0]
