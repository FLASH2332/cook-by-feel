import json
from datetime import datetime, timedelta

import pytest

from andaaz import festivals
from andaaz.dishes import split
from andaaz.schema import validate
from andaaz.together import is_passive, schedule
from handlers.api import handler

SERVE = datetime(2027, 1, 15, 12, 30, tzinfo=festivals.IST)


def step(sid, minutes=5, text=None, whistles=0, safety=()):
    cues = [{"kind": "whistle", "text_en": f"{whistles} whistles", "text_hi": "", "text_ta": "", "count": whistles}]
    return {"id": sid, "text_en": text or f"stir {sid}", "text_hi": "", "text_ta": "", "start_s": 0, "end_s": 1,
            "quote": None, "ingredient_ids": [], "duration_min": None if whistles else minutes,
            "duration_source": None, "cues": cues if whistles else [], "flags": [], "safety": list(safety)}


def dish(did, *steps):
    return {"id": did, "title": did.title(), "steps": list(steps)}


def crew(*names, beginners=()):
    return [{"name": n, "beginner": n in beginners} for n in names]


def at(iso):
    return datetime.fromisoformat(iso)


# --- dishes in the merged recipe ---------------------------------------------------------

def raw_recipe(dishes):
    ings = [{"id": i, "name": i, "category": "staple", "amount": {}} for i in ("rice", "dal", "jaggery", "urad")]
    steps = [{"id": f"s{n}", "text_en": f"step {n}", "start_s": n, "end_s": n + 1, "ingredient_ids": ids}
             for n, ids in enumerate([["rice", "dal"], ["jaggery"], ["rice"], ["urad"]], 1)]
    return {"title": "Pongal morning", "ingredients": ings, "steps": steps, "dishes": dishes}


def test_dishes_validated_and_completed():
    recipe, problems = validate(raw_recipe([
        {"id": "sweet", "title": "Sakkarai pongal", "step_ids": ["s2", "s1", "nope"], "ingredient_ids": ["ghost"]},
        {"id": "vadai", "title": "Medu vadai", "step_ids": ["s4", "s1"], "ingredient_ids": ["urad"]},
    ]))
    sweet, vadai = recipe["dishes"]
    assert sweet["step_ids"] == ["s1", "s2", "s3"]          # recipe order; the unclaimed s3 goes to the first dish
    assert sweet["ingredient_ids"] == ["rice", "dal", "jaggery"]  # from its steps; unknown ids dropped
    assert vadai["step_ids"] == ["s4"]                        # s1 was already claimed
    assert len(problems) == 2


def test_one_dish_or_none_gives_no_dishes():
    assert validate(raw_recipe([{"id": "d1", "title": "Pongal", "step_ids": ["s1"]}]))[0]["dishes"] == []
    assert validate(raw_recipe([]))[0]["dishes"] == []
    # a second dish whose steps are all unknown disappears
    assert validate(raw_recipe([{"title": "A", "step_ids": ["s1"]}, {"title": "B", "step_ids": ["x"]}]))[0]["dishes"] == []


def test_duplicate_dish_ids_are_renamed():
    recipe, _ = validate(raw_recipe([{"id": "d", "title": "A", "step_ids": ["s1"]},
                                     {"id": "d", "title": "B", "step_ids": ["s4"]}]))
    assert [d["id"] for d in recipe["dishes"]] == ["d", "d2"]


def test_split_per_dish_and_single_dish_recipe():
    recipe, _ = validate(raw_recipe([{"id": "a", "title": "A", "step_ids": ["s1", "s2"]},
                                     {"id": "b", "title": "B", "step_ids": ["s4"], "ingredient_ids": ["rice"]}]))
    a, b = split(recipe)
    assert [s["id"] for s in a["steps"]] == ["s1", "s2", "s3"]
    assert [i["id"] for i in b["ingredients"]] == ["rice", "urad"]  # shared ingredient allowed
    plain = split({**recipe, "dishes": []})
    assert len(plain) == 1 and plain[0]["title"] == "Pongal morning" and len(plain[0]["steps"]) == 4


# --- scheduler ---------------------------------------------------------------------------

def test_passive_detection():
    assert is_passive(step("s", whistles=3))                               # 3 × 3 + 10 min, whistle cue
    assert is_passive(step("s", 240, "Soak the rice and dal"))
    assert is_passive(step("s", 10, "Let the pressure drop on its own"))
    assert not is_passive(step("s", 5, "Soak the cashews"))                # too short to walk away
    assert not is_passive(step("s", 20, "Stir the jaggery syrup"))


def no_overlap(items):
    hands = sorted((at(i["start_at"]), at(i["end_at"])) for i in items if not i["passive"])
    return all(a[1] <= b[0] for a, b in zip(hands, hands[1:]))


def test_one_cook_hands_never_overlap_but_passive_does():
    dishes = [dish("sweet", step("s1", 5), step("s2", whistles=5), step("s3", 10)),
              dish("vadai", step("v1", 15), step("v2", 20))]
    plan = schedule(dishes, SERVE, crew("Meena"))
    items = plan["perHelper"]["Meena"]
    assert len(items) == 5 and no_overlap(items)
    cooker = next(i for i in items if i["step_id"] == "s2")
    assert cooker["passive"] and any(at(i["start_at"]) < at(cooker["end_at"]) and at(cooker["start_at"]) < at(i["end_at"])
                                     for i in items if i["dish_id"] == "vadai")  # vadai fried while the cooker whistles
    assert all(at(i["end_at"]) <= SERVE for i in items)
    assert max(at(d["ready_at"]) for d in plan["dishes"]) == SERVE


def test_order_within_a_dish_and_finish_by_serve_time():
    dishes = [dish("a", step("a1", 10), step("a2", 10), step("a3", 10)), dish("b", step("b1", 30), step("b2", 5))]
    plan = schedule(dishes, SERVE, crew("Anu", "Bala"))
    for d in ("a", "b"):
        own = [i for i in plan["timeline"] if i["dish_id"] == d]
        assert [i["step_id"] for i in own] == sorted(i["step_id"] for i in own)
        assert all(at(x["end_at"]) <= at(y["start_at"]) for x, y in zip(own, own[1:]))
    # two people: both dishes end exactly at serve time, starting 30 / 35 min before
    assert all(d["ready_at"] == SERVE.isoformat() for d in plan["dishes"])
    assert at(plan["start_at"]) == SERVE - timedelta(minutes=35)
    for items in plan["perHelper"].values():
        assert no_overlap(items)


def test_load_is_balanced_on_one_long_dish():
    plan = schedule([dish("a", *[step(f"a{n}", 10) for n in range(1, 7)])], SERVE, crew("Anu", "Bala"))
    loads = {h: sum(i["minutes"] for i in items) for h, items in plan["perHelper"].items()}
    assert abs(loads["Anu"] - loads["Bala"]) <= 20 and min(loads.values()) > 0


def test_beginner_gets_no_step_with_a_safety_warning():
    hot = step("h1", 10, "Fry the vadai in hot oil", safety=["Hot oil: keep children away"])
    dishes = [dish("vadai", step("v1", 10), hot), dish("chutney", step("c1", 10), step("c2", 10))]
    plan = schedule(dishes, SERVE, crew("Kavya", "Paati", beginners=("Kavya",)))
    assert next(i for i in plan["timeline"] if i["step_id"] == "h1")["helper"] == "Paati"
    assert all(not i["step_id"].startswith("h") for i in plan["perHelper"]["Kavya"])
    with pytest.raises(ValueError):
        schedule(dishes, SERVE, crew("Kavya", beginners=("Kavya",)))


# --- route -------------------------------------------------------------------------------

class Store:
    def __init__(self, items):
        self.items = items

    def get(self, rid):
        return self.items.get(rid)


def recipe(rid, steps, dishes=()):
    return {"id": rid, "title": rid.title(), "servings": 4, "duration_s": 0, "ingredients": [], "steps": steps,
            "questions": [], "notices": [], "utensils": [], "prep_ahead": [], "screen_text": [], "allergens": [],
            "mode": "upload", "demo": False, "dishes": list(dishes)}


ITEMS = {
    "r1": {"status": "READY", "recipe": recipe("r1", [step("s1", 10), step("s2", whistles=3), step("v1", 15)], [
        {"id": "pongal", "title": "Pongal", "step_ids": ["s1", "s2"], "ingredient_ids": []},
        {"id": "vadai", "title": "Vadai", "step_ids": ["v1"], "ingredient_ids": []}])},
    "r2": {"status": "READY", "recipe": recipe("r2", [step("c1", 10)])},
    "r3": {"status": "PROCESSING", "recipe": None},
}
LATER = (datetime.now(festivals.IST) + timedelta(days=2)).replace(microsecond=0).isoformat()


@pytest.fixture(autouse=True)
def app_key(monkeypatch):
    monkeypatch.setenv("APP_KEY", "secret")


def call(body, rid="r1", key="secret"):
    event = {"routeKey": "POST /recipes/{id}/together", "headers": {"x-andaaz-key": key},
             "body": json.dumps(body), "pathParameters": {"id": rid}}
    r = handler(event, None, store=Store(ITEMS))
    return r["statusCode"], json.loads(r["body"])


def test_together_route():
    status, body = call({"serveAt": LATER, "crew": [{"name": "Meena"}, {"name": "Kavya", "beginner": True}],
                         "recipeIds": ["r2"], "servings": 18})
    assert status == 200
    assert {i["dish_id"] for i in body["timeline"]} == {"r1:pongal", "r1:vadai", "r2:main"}
    assert set(body["perHelper"]) == {"Meena", "Kavya"}
    assert all(i["end_at"] <= LATER for i in body["timeline"])
    assert any("batches" in n for n in body["notices"])


@pytest.mark.parametrize("body", [
    {"serveAt": LATER}, {"serveAt": LATER, "crew": []}, {"serveAt": LATER, "crew": [{"name": ""}]},
    {"serveAt": LATER, "crew": [{"name": "A"}, {"name": "a"}]}, {"serveAt": LATER, "crew": [{"name": "A"}] * 9},
    {"serveAt": "2020-01-01T12:30:00+05:30", "crew": [{"name": "A"}]}, {"crew": [{"name": "A"}]},
    {"serveAt": LATER, "crew": [{"name": "A"}], "servings": 0},
    {"serveAt": LATER, "crew": [{"name": "A"}], "recipeIds": "r2"}])
def test_together_rejects_bad_requests(body):
    assert call(body)[0] == 400


def test_together_needs_no_key_but_ready_recipes():
    good = {"serveAt": LATER, "crew": [{"name": "A"}]}
    assert call(good, key="x")[0] == 200  # a helper's shared link works without the app key
    assert call(good, rid="r3")[0] == 409
    assert call({**good, "recipeIds": ["r3"]})[0] == 404
    assert call({**good, "recipeIds": ["nope"]})[0] == 404
