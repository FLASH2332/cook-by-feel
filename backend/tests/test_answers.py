from andaaz.answers import amount_from_reply, apply_answer, attach_live
from andaaz.schema import validate
from handlers.bedrock import live_questions, parse_answer
from test_bedrock import StubClient


def recipe():
    r, _ = validate({"title": "Pongal", "ingredients": [
        {"id": "salt", "name": "salt", "local_names": ["uppu"], "category": "salt", "amount": {"phrase": "konjam"}},
        {"id": "ghee", "name": "ghee", "local_names": ["nei"], "category": "fat", "amount": {"phrase": "konjam"}}],
        "steps": [{"id": "s1", "text_en": "Add ghee", "start_s": 0, "end_s": 5, "ingredient_ids": ["ghee"]}],
        "questions": [{"id": "q1", "kind": "amount", "ingredient_id": "ghee", "text_en": "How much ghee?"},
                      {"id": "q2", "kind": "amount", "ingredient_id": "salt", "text_en": "How much salt?"}]})
    return r


def test_parse_answer_unparseable_keeps_her_words():
    client = StubClient('{"understood": false, "min": null, "max": null, "unit": null}')
    amount = parse_answer(client, "m", {"text_en": "How much ghee?"}, "kai alavu theriyum")
    assert amount["phrase"] == "kai alavu theriyum" and amount["min"] is None and amount["confirmed"] is False


def test_parse_answer_reads_an_amount():
    client = StubClient('{"understood": true, "min": 2, "max": null, "unit": "tbsp"}')
    amount = parse_answer(client, "m", {"text_en": "How much ghee?"}, "rendu spoon")
    assert (amount["min"], amount["max"], amount["unit"], amount["phrase_key"]) == (2, 2, "tbsp", "exact")


def test_made_up_units_are_not_accepted():
    assert amount_from_reply({"understood": True, "min": 1, "unit": "handful-ish"}, "w")["min"] is None


def test_applying_a_parsed_answer_confirms_it_as_paatis():
    amount = amount_from_reply({"understood": True, "min": 2, "max": 2, "unit": "tbsp"}, "rendu spoon")
    r = apply_answer(recipe(), "q1", "rendu spoon", amount)
    ghee = r["ingredients"][1]["amount"]
    assert (ghee["source"], ghee["confirmed"], ghee["min"], ghee["unit"]) == ("paati", True, 2, "tbsp")
    assert r["questions"][0]["status"] == "answered" and r["questions"][0]["answer"] == "rendu spoon"


def test_unparseable_answer_leaves_the_amount_open():
    r = apply_answer(recipe(), "q1", "theriyala", amount_from_reply({"understood": False}, "theriyala"))
    assert r["ingredients"][1]["amount"]["confirmed"] is False and r["ingredients"][1]["amount"]["min"] is None
    assert r["questions"][0]["answer"] == "theriyala"


def test_live_answers_settle_their_after_questions():
    live = [{"id": "lq1", "kind": "amount", "ingredient": "Nei", "text_en": "How much ghee?", "text_hi": "",
             "text_ta": "", "status": "answered", "answer": "rendu spoon",
             "amount": amount_from_reply({"understood": True, "min": 2, "unit": "tbsp"}, "rendu spoon")},
            {"id": "lq2", "kind": "amount", "ingredient": "salt", "text_en": "Salt?", "text_hi": "", "text_ta": "",
             "status": "after", "shown_at": 3}]
    r = attach_live(recipe(), live)
    by_id = {q["id"]: q for q in r["questions"]}
    assert by_id["lq1"]["phase"] == "live" and by_id["lq1"]["ingredient_id"] == "ghee"
    assert r["ingredients"][1]["amount"]["source"] == "paati"
    assert "q1" not in by_id                      # ghee is settled
    assert by_id["lq2"]["phase"] == "after" and by_id["lq2"]["status"] == "open"
    assert "q2" not in by_id                      # same ingredient already asked by lq2


def test_live_questions_are_filtered_and_capped():
    client = StubClient('{"questions": [{"kind": "amount", "text_en": "a"}, "junk", {"kind": "time", "text_en": "b"},'
                        ' {"kind": "cue", "text_en": "c"}, {"kind": "cue", "text_en": "d"}]}')
    assert [q["text_en"] for q in live_questions(client, "m", [], [], [])] == ["a", "b", "c"]


def test_parsed_answer_also_gets_a_metric_amount():
    from andaaz.answers import _set_amount
    ing = {"id": "ghee", "name": "ghee", "canonical": "ghee", "category": "fat",
           "amount": {"phrase_key": "a_little", "min": 1, "max": 2, "unit": "tbsp", "source": "code"}}
    _set_amount(ing, {"phrase": "rendu spoon", "phrase_key": "exact", "min": 2, "max": 2, "unit": "tbsp"})
    a = ing["amount"]
    assert a["source"] == "paati" and a["confidence"] == 1.0 and a["metric_unit"] == "ml" and a["metric_min"] == 30
