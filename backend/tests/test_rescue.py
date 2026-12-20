from handlers.api import handler  # noqa: F401  (import api first: the route modules import it back)
import json

import pytest

from andaaz import allergens, names, rescue
from test_assist import FakeModel, RECIPE, call, env, Store  # noqa: F401  (env: app key, model id)
from handlers import rescue_routes  # noqa: E402  (after handlers.api, which registers it)


def test_every_option_belongs_to_a_problem_and_uses_known_ingredients():
    assert {o["id"].split(".")[0] for o in rescue.OPTIONS} == set(rescue.PROBLEMS)
    assert len(rescue.BY_ID) == len(rescue.OPTIONS)
    for o in rescue.OPTIONS:
        assert all(u in names.SYNONYMS or u in allergens.BY_INGREDIENT for u in o["uses"]), o["id"]
        assert o["do"] and o["why"] and o["suits"]


def test_options_invent_no_amounts():
    # quantities come only as proportions: no digits in any option
    assert not [o["id"] for o in rescue.OPTIONS if any(c.isdigit() for c in o["do"] + o["why"] + (o["caution"] or ""))]


@pytest.mark.parametrize("text, problem", [
    ("too salty, fix it", "salty"), ("I added too much salt", "salty"), ("the pongal is too sweet", "sweet"),
    ("I added too much chilli", "spicy"), ("it's too runny", "runny"), ("I burnt the base", "burnt"),
    ("dal is still hard", "undercooked"), ("the milk split", "split"), ("it is bland", "bland"),
    ("उप्पू बहुत ज़्यादा, नमक ज़्यादा हो गया", "salty"), ("தண்ணீர் அதிகம்", "runny"), ("too sour", "sour"),
])
def test_matching_the_cooks_words(text, problem):
    assert problem in rescue.match(text)


def test_nothing_matched_means_every_option_is_a_candidate():
    assert rescue.match("it looks odd") == []
    usable, filtered = rescue.split_by_allergens([], [], True)
    assert len(usable) == len(rescue.OPTIONS) and filtered == []


def test_allergen_filter_says_why_and_keeps_the_rest():
    usable, filtered = rescue.split_by_allergens(["spicy"], [{"allergen": "milk", "ingredient_ids": ["ghee"]}], True)
    assert [f["id"] for f in filtered] == ["spicy.curd"] and "milk" in filtered[0]["why"]
    assert "spicy.curd" not in {o["id"] for o in usable} and "spicy.coconut" in {o["id"] for o in usable}
    usable, filtered = rescue.split_by_allergens(["spicy"], [{"allergen": "milk", "ingredient_ids": ["ghee"]}], False)
    assert filtered == [] and "spicy.curd" in {o["id"] for o in usable}


def test_choose_keeps_valid_picks_and_rejects_invented_numbers():
    usable, _ = rescue.split_by_allergens(["salty"], [], True)
    raw = {"options": [{"id": "salty.dilute", "text": "Add water", "why": "Spreads salt", "caution": ""},
                       {"id": "nope", "text": "x"},
                       {"id": "salty.base", "text": "Add 3 cups of rice", "why": "w", "caution": ""},
                       {"id": "salty.dilute", "text": "dup"}]}
    out = rescue.choose(raw, usable)
    assert [o["id"] for o in out] == ["salty.dilute", "salty.base"]
    assert out[0]["text"] == "Add water"
    assert out[1]["text"] == rescue.BY_ID["salty.base"]["do"]   # numbers not in the table: the table's words


def test_choose_falls_back_to_the_first_two_options():
    usable, _ = rescue.split_by_allergens(["salty"], [], True)
    assert [o["id"] for o in rescue.choose({}, usable)] == ["salty.dilute", "salty.base"]
    assert [o["id"] for o in rescue.choose(None, usable)] == ["salty.dilute", "salty.base"]


@pytest.fixture
def store():
    s = Store()
    s.recipes["r1"] = {"status": "READY", "stage": "", "recipe": json.loads(json.dumps(
        {**RECIPE, "allergens": [{"allergen": "milk", "ingredient_ids": ["ghee"]}]}))}
    return s


def post(store, monkeypatch, reply, **body):
    model = FakeModel(reply)
    monkeypatch.setattr(rescue_routes, "model_client", lambda: model)
    return call(store, "POST /recipes/{id}/rescue", {"problem": "too much chilli", "lang": "en", **body}, {"id": "r1"}), model


def test_route_returns_checked_options_with_disclosure(store, monkeypatch):
    (status, body), model = post(store, monkeypatch, {"options": [
        {"id": "spicy.coconut", "text": "Stir in a little coconut milk.", "why": "Fat softens heat.", "caution": "Taste."},
        {"id": "spicy.curd", "text": "Stir in curd.", "why": "w", "caution": ""}]})
    assert status == 200
    assert [o["id"] for o in body["options"]] == ["spicy.coconut"]       # curd is not offered: it was filtered before the model
    assert [f["id"] for f in body["filtered"]] == ["spicy.curd"]
    assert body["problems"] == [{"id": "spicy", "label": "too spicy"}]
    assert "Taste and add a little" in body["note"] and "not from the video" in body["disclosure"]
    prompt = model.calls[0][0]["content"][0]["text"]
    assert "spicy.coconut" in prompt and "spicy.curd" not in prompt


def test_route_not_allergic_keeps_milk_options(store, monkeypatch):
    (_, body), _ = post(store, monkeypatch, {}, allergic=False)
    assert body["filtered"] == [] and {o["id"] for o in body["options"]} <= {"spicy.coconut", "spicy.curd"}


def test_route_warns_on_unsafe_model_text(store, monkeypatch):
    (_, body), _ = post(store, monkeypatch, {"options": [{"id": "undercooked.cooker", "text": "Open the cooker immediately while it is hissing.",
                                                           "why": "w", "caution": ""}]}, problem="dal is undercooked")
    assert body["safety"] and "pressure cooker" in body["safety"][0]


def test_route_survives_a_model_that_returns_text(store, monkeypatch):
    class Bad:
        def converse(self, **kw):
            return {"stopReason": "end_turn", "output": {"message": {"content": [{"text": "sorry"}]}}}
    monkeypatch.setattr(rescue_routes, "model_client", lambda: Bad())
    status, body = call(store, "POST /recipes/{id}/rescue", {"problem": "too salty", "lang": "hi"}, {"id": "r1"})
    assert status == 200 and [o["id"] for o in body["options"]] == ["salty.dilute", "salty.base"]


def test_route_validates(store, monkeypatch):
    assert post(store, monkeypatch, {}, problem="")[0][0] == 400
    assert post(store, monkeypatch, {}, lang="fr")[0][0] == 400
    assert post(store, monkeypatch, {}, stepId="s9")[0][0] == 404
