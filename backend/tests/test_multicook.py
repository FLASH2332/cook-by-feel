import json
import os
from pathlib import Path
from datetime import datetime, timedelta

import pytest

from andaaz import festivals
from andaaz.multicook import plan
from handlers.api import handler

NOW = datetime(2027, 1, 15, 17, 0, tzinfo=festivals.IST)
EQ = {"burners": 2, "cookers": 1}


def step(sid, minutes=5, text=None, whistles=0, ing=()):
    cues = [{"kind": "whistle", "text_en": "w", "text_hi": "", "text_ta": "", "count": whistles}] if whistles else []
    return {"id": sid, "text_en": text or f"Mix {sid}", "text_hi": "", "text_ta": "", "start_s": 0, "end_s": 1,
            "quote": None, "ingredient_ids": list(ing), "duration_min": None if whistles else minutes,
            "duration_source": None, "cues": cues, "flags": [], "safety": []}


def ingredient(iid, name, count):
    amount = {"phrase": None, "count": count, "min": count, "max": count, "unit": None, "to_taste": False}
    return {"id": iid, "name": name, "canonical": name, "category": "staple", "amount": amount}


def recipe(title, steps, ingredients=(), servings=4):
    return {"id": title, "title": title, "servings": servings, "duration_s": 0, "ingredients": list(ingredients),
            "steps": steps, "questions": [], "notices": [], "utensils": [], "prep_ahead": [], "screen_text": [],
            "allergens": [], "mode": "upload", "demo": False, "dishes": []}


DAL = recipe("Dal", [step("d1", 3, "Wash the dal"), step("d2", whistles=4, text="Pressure cook the dal"), step("d3", 4, "Temper with cumin")])
SABZI = recipe("Sabzi", [step("s1", 8, "Cut the potatoes"), step("s2", 10, "Fry the potatoes"), step("s3", 3, "Add spice")])


def run(*recipes, eq=EQ, ready_by=None, now=NOW):
    return plan([{"id": r["title"], "recipe": r} for r in recipes], eq, now, ready_by)


def at(iso):
    return datetime.fromisoformat(iso)


def hands(p):
    return sorted((i for i in p["timeline"] if not i["passive"]), key=lambda i: at(i["start_at"]))


def test_interleaving_saves_time_and_uses_the_wait():
    p = run(DAL, SABZI)
    assert p["total_min"] < p["one_by_one_min"] and p["saved_min"] == p["one_by_one_min"] - p["total_min"] > 0
    wait = next(i for i in p["timeline"] if i["passive"] and i["dish"] == "Dal")
    inside = [i for i in hands(p) if i["dish"] == "Sabzi" and at(wait["start_at"]) <= at(i["start_at"]) < at(wait["end_at"])]
    assert inside, "a Sabzi step should be done while the dal cooks"


def test_one_cook_never_has_two_hands_on_parts_at_once():
    h = hands(run(DAL, SABZI))
    assert all(at(a["end_at"]) <= at(b["start_at"]) for a, b in zip(h, h[1:]))


def test_one_burner_is_never_shared():
    p = run(DAL, SABZI, eq={"burners": 1, "cookers": 1})
    users = [i for i in p["timeline"] if "burner" in i["resource"]]
    assert users and all(at(a["end_at"]) <= at(b["start_at"]) or at(b["end_at"]) <= at(a["start_at"])
                         for n, a in enumerate(users) for b in users[n + 1:])
    assert p["total_min"] >= run(DAL, SABZI)["total_min"]


def test_each_dishs_steps_keep_their_order():
    p = run(DAL, SABZI)
    for r in (DAL, SABZI):
        order = [s["id"] for s in r["steps"]]
        got = sorted((i for i in p["timeline"] if i["dish_id"] == f"{r['title']}:main"), key=lambda i: (at(i["start_at"]), at(i["end_at"])))
        firsts = [order.index(i["step_id"]) for i in got]
        assert firsts == sorted(firsts)
        assert all(at(a["end_at"]) <= at(b["start_at"]) for a, b in zip(got, got[1:]) if a["step_id"] != b["step_id"])


def test_start_now_begins_now_and_ready_by_ends_then():
    p = run(DAL, SABZI)
    assert at(p["start_at"]) == NOW and at(p["serve_at"]) == NOW + timedelta(minutes=p["total_min"])
    by = NOW + timedelta(hours=3)
    q = run(DAL, SABZI, ready_by=by)
    assert q["feasible"] and at(q["serve_at"]) == by and at(q["start_at"]) == by - timedelta(minutes=q["total_min"])
    assert max(at(i["end_at"]) for i in q["timeline"]) == by


def test_impossible_ready_by_warns():
    q = run(DAL, SABZI, ready_by=NOW + timedelta(minutes=10))
    assert not q["feasible"] and "only 10 min are left" in q["warnings"][0] and "start now" in q["warnings"][0]


def test_every_item_names_its_dish_and_timers_are_named_by_dish():
    p = run(DAL, SABZI)
    assert all(i["dish"] in ("Dal", "Sabzi") and i["label"].startswith(f"{i['dish']}: ") for i in p["timeline"])
    assert {i["timer"]["name"] for i in p["timeline"] if i["timer"]} >= {"Dal: whistles"}


def test_same_titles_get_told_apart():
    other = {**DAL}
    p = plan([{"id": "a", "recipe": DAL}, {"id": "b", "recipe": other}], EQ, NOW)
    assert {d["title"] for d in p["dishes"]} == {"Dal", "Dal (2)"}


def test_five_recipes_are_quick():
    import time
    t = time.time()
    run(DAL, SABZI, recipe("Rice", [step("r1", whistles=3), step("r2", 2)]), recipe("Raita", [step("t1", 6), step("t2", 2)]),
        recipe("Roti", [step("o1", 10), step("o2", 15, "Roast the roti")]))
    assert time.time() - t < 1


def test_same_prep_of_two_dishes_is_batched_with_both_amounts():
    a = recipe("Dal", [step("d1", 3, "Chop the onion", ing=["o"]), step("d2", 6, "Fry the onion")], [ingredient("o", "onion", 1)])
    b = recipe("Sabzi", [step("s1", 3, "Chop the onion", ing=["o"]), step("s2", 6, "Fry it")], [ingredient("o", "onion", 2)])
    p = run(a, b)
    merged = [i for i in p["timeline"] if i.get("batch")]
    assert len(merged) == 1 and sorted(x["amount"] for x in merged[0]["batch"]) == ["1", "2"]
    assert "Dal (1)" in merged[0]["what"] and "Sabzi (2)" in merged[0]["what"] and merged[0]["minutes"] == 6
    assert sum(1 for i in p["timeline"] if i["step_id"] == "d1" or i["step_id"] == "s1") == 1


def test_different_ingredients_are_not_batched():
    a = recipe("Dal", [step("d1", 3, "Chop the onion", ing=["o"])], [ingredient("o", "onion", 1)])
    b = recipe("Sabzi", [step("s1", 3, "Chop the potato", ing=["o"])], [ingredient("o", "potato", 2)])
    assert not [i for i in run(a, b)["timeline"] if i.get("batch")]


# --- route ---------------------------------------------------------------------------------

class Store:
    def __init__(self, items):
        self.items = items

    def get(self, rid):
        return self.items.get(rid)

    def family_accepted(self, *user):
        return []

    def learned(self, *user):
        return []


ITEMS = {"dal": {"status": "READY", "recipe": DAL}, "sabzi": {"status": "READY", "recipe": SABZI},
         "wip": {"status": "PROCESSING", "recipe": None}}


@pytest.fixture(autouse=True)
def app_key(monkeypatch):
    monkeypatch.setenv("APP_KEY", "secret")


def call(body, headers=None):
    event = {"routeKey": "POST /cook-many/plan", "headers": {"x-andaaz-key": "secret"} if headers is None else headers,
             "body": json.dumps(body)}
    r = handler(event, None, store=Store(ITEMS))
    return r["statusCode"], json.loads(r["body"])


def test_route_plans_and_scales():
    status, b = call({"recipes": [{"id": "dal", "servings": 8}, {"id": "sabzi"}], "startNow": True})
    assert status == 200 and b["mode"] == "now" and b["saved_min"] > 0 and b["feasible"]
    assert [r["servings"] for r in b["recipes"]] == [8, 4] and b["equipment"] == EQ
    status, b = call({"recipes": [{"id": "dal"}, {"id": "sabzi"}],
                      "readyBy": (datetime.now(festivals.IST) + timedelta(hours=2)).isoformat()})
    assert status == 200 and b["mode"] == "ready_by"


def test_route_needs_an_identity_but_a_guest_will_do():
    body = {"recipes": [{"id": "dal"}, {"id": "sabzi"}], "startNow": True}
    assert call(body, headers={})[0] == 401
    assert call(body, headers={"x-guest-id": "a" * 32})[0] == 200


@pytest.mark.parametrize("body,code", [
    ({"recipes": [{"id": "dal"}], "startNow": True}, 400),
    ({"recipes": [{"id": "dal"}, {"id": "dal"}], "startNow": True}, 400),
    ({"recipes": [{"id": "dal"}, {"id": "sabzi", "servings": 0}], "startNow": True}, 400),
    ({"recipes": [{"id": "dal"}, {"id": "sabzi"}]}, 400),
    ({"recipes": [{"id": "dal"}, {"id": "sabzi"}], "readyBy": "2001-01-01T00:00:00+05:30"}, 400),
    ({"recipes": [{"id": "dal"}, {"id": "sabzi"}], "startNow": True, "equipment": {"burners": 0, "cookers": 1}}, 400),
    ({"recipes": [{"id": "dal"}, {"id": "nope"}], "startNow": True}, 404),
    ({"recipes": [{"id": "dal"}, {"id": "wip"}], "startNow": True}, 409),
])
def test_route_rejects(body, code):
    assert call(body)[0] == code


def test_assist_context_names_every_dish_and_keeps_the_phones_ids():
    from handlers.multicook_routes import assist_recipe
    store = Store({"dal": {"status": "READY", "recipe": DAL}, "sabzi": {"status": "READY", "recipe": SABZI}})
    r = assist_recipe([{"id": "dal", "dish": "Dal", "stepIds": ["dal:main:d1:0", "dal:main:d2:0", "dal:main:d2:1"]},
                       {"id": "sabzi", "dish": "Sabzi", "servings": 8, "stepIds": ["sabzi:main:s1:0"]}], store)
    assert r["title"] == "Dal + Sabzi" and [s["id"] for s in r["steps"]] == ["dal:main:d1:0", "dal:main:d2:0", "dal:main:d2:1", "sabzi:main:s1:0"]
    assert r["steps"][0]["text_en"] == "[Dal] Wash the dal" and r["steps"][3]["text_en"].startswith("[Sabzi] ")
    assert assist_recipe(None, store) is None
    for bad in ([{"id": "nope", "dish": "x", "stepIds": []}], "x", [{"id": "dal", "dish": "x", "stepIds": [1]}]):
        with pytest.raises(ValueError):
            assist_recipe(bad, store)


# --- the TS port must give the same plan -----------------------------------------------------

FIXTURE = Path(__file__).parents[2] / "web/src/lib/multicook.fixture.json"


def summary(p):
    start = at(p["start_at"])
    return {"total_min": p["total_min"], "one_by_one_min": p["one_by_one_min"], "feasible": p["feasible"],
            "items": sorted([i["id"], int((at(i["start_at"]) - start).total_seconds() // 60), i["minutes"], len(i.get("batch", []))]
                            for i in p["timeline"])}


def fixture_input():
    onion = [ingredient("o", "onion", 1)]
    a = recipe("Dal", [step("d1", 3, "Chop the onion", ing=["o"]), step("d2", whistles=4, text="Pressure cook the dal"),
                       step("d3", 4, "Temper with cumin")], onion)
    b = recipe("Sabzi", [step("s1", 3, "Chop the onion", ing=["o"]), step("s2", 10, "Fry the potatoes"), step("s3", 3, "Add spice")],
               [ingredient("o", "onion", 2)])
    c = recipe("Rice", [step("r1", whistles=3, text="Pressure cook the rice"), step("r2", 2, "Fluff the rice")])
    return {"recipes": [{"id": r["title"].lower(), "recipe": r} for r in (a, b, c)], "equipment": {"burners": 1, "cookers": 1}}


def test_shared_fixture_matches_python():
    """web/src/lib/multicook.fixture.json is the golden plan both ports must produce (see multicook.test.ts).
    Regenerate it with MULTICOOK_WRITE=1 after changing the scheduler."""
    i = fixture_input()
    got = summary(plan(i["recipes"], i["equipment"], NOW))
    if os.environ.get("MULTICOOK_WRITE"):
        FIXTURE.write_text(json.dumps({"input": i, "now": NOW.isoformat(), "expected": got}, indent=1) + "\n", encoding="utf-8")
    assert json.loads(FIXTURE.read_text(encoding="utf-8"))["expected"] == got
