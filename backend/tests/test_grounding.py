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
