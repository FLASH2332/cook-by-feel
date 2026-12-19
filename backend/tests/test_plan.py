import json
from datetime import date, datetime, timedelta

import pytest

from andaaz import festivals
from andaaz.appliance import convert, equivalents
from andaaz.scaling import scale, shopping_list
from andaaz.timeline import backward, upcoming
from handlers.api import handler

IST = festivals.IST


def amount(lo=None, hi=None, unit=None, mlo=None, mhi=None, munit=None, phrase=None):
    return {"phrase": phrase, "phrase_key": "exact" if lo is not None else None, "count": None, "min": lo, "max": hi,
            "unit": unit, "frame_s": None, "quote": None, "source": "video", "confirmed": False, "to_taste": False,
            "metric_min": mlo, "metric_max": mhi, "metric_unit": munit, "confidence": 1.0}


def ing(iid, name, category, a, canonical=None):
    return {"id": iid, "name": name, "local_names": [], "canonical": canonical, "category": category, "amount": a,
            "detail": None, "detail_frame_s": None, "detail_quote": None, "allergens": [], "role": None}


def step(sid, minutes=None, cues=()):
    return {"id": sid, "text_en": f"do {sid}", "text_hi": "", "text_ta": "", "start_s": 0, "end_s": 1, "quote": None,
            "ingredient_ids": [], "duration_min": minutes, "duration_source": None, "cues": list(cues),
            "flags": [], "safety": []}


def recipe(ingredients=(), steps=(), prep=()):
    return {"id": "r1", "title": "Pongal", "servings": 4, "duration_s": 0, "ingredients": list(ingredients),
            "steps": list(steps), "questions": [], "notices": [], "utensils": [], "prep_ahead": list(prep),
            "screen_text": [], "allergens": [], "mode": "upload", "demo": False}


RICE = ing("i1", "raw rice", "staple", amount(200, 200, "g", 200, 200, "g"), canonical="rice")
SALT = ing("i2", "salt", "salt", amount(1, 1, "tsp", 6, 6, "g"))
JAGGERY = ing("i3", "vellam", "sweetener", amount(phrase="some"))


def test_scale_4_to_18():
    out = scale(recipe([RICE, SALT, JAGGERY]), 18)
    rice, salt, jaggery = out["ingredients"]
    assert out["servings"] == 18
    assert (rice["amount"]["min"], rice["amount"]["metric_max"]) == (900, 900)
    assert salt["amount"]["min"] == 3.1 and salt["amount"]["metric_min"] == 19
    assert jaggery["amount"]["min"] is None and jaggery["amount"]["metric_min"] is None
    assert any("batches" in n for n in out["notices"])
    assert RICE["amount"]["min"] == 200  # input untouched


def test_small_scale_has_no_batch_notice():
    assert scale(recipe([RICE]), 8)["notices"] == []


def test_shopping_merges_same_item_and_uses_kg():
    more_rice = ing("i4", "rice", "staple", amount(1000, 1200, "g", 1000, 1200, "g"), canonical="rice")
    water = ing("i5", "water", "liquid", amount(500, 500, "ml", 500, 500, "ml"))
    items = shopping_list(recipe([RICE, more_rice, SALT, water, JAGGERY]))
    assert items[0] == {"name": "rice", "amount": "1200–1400 g", "metric": "1.2–1.4 kg", "ingredient_ids": ["i1", "i4"]}
    assert items[1]["amount"] == "1 tsp" and items[1]["metric"] == "6 g"
    assert items[2] == {"name": "vellam", "amount": "some", "metric": None, "ingredient_ids": ["i3"]}
    assert len(items) == 3


SERVE = datetime(2027, 1, 15, 12, 30, tzinfo=IST)


def test_backward_timeline():
    items = backward(recipe(steps=[step("s1", 40), step("s2", 20)]), SERVE)
    assert [(i["step_id"], i["start_at"], i["end_at"]) for i in items] == [
        ("s1", "2027-01-15T11:30:00+05:30", "2027-01-15T12:10:00+05:30"),
        ("s2", "2027-01-15T12:10:00+05:30", "2027-01-15T12:30:00+05:30")]


def test_long_step_rolls_into_previous_day():
    items = backward(recipe(steps=[step("s1", 540)]), datetime(2027, 1, 15, 6, 0, tzinfo=IST))
    assert items[0]["start_at"] == "2027-01-14T21:00:00+05:30"


def test_default_and_whistle_durations():
    whistle = {"kind": "whistle", "text_en": "3 whistles", "text_hi": "", "text_ta": "", "count": 3}
    items = backward(recipe(steps=[step("s1", cues=[whistle]), step("s2")]), SERVE)
    assert [i["start_at"][11:16] for i in items] == ["12:06", "12:25"]  # 3*3+10 = 19, then 5


def test_prep_ahead_lead():
    prep = [{"id": "p1", "text_en": "soak dal", "lead_min": 240, "step_id": "s2"},
            {"id": "p2", "text_en": "buy flowers", "lead_min": 30, "step_id": None}]
    items = backward(recipe(steps=[step("s1", 40), step("s2", 20)], prep=prep), SERVE)
    by_label = {i["label"]: i for i in items}
    assert by_label["soak dal"]["start_at"] == "2027-01-15T08:10:00+05:30"
    assert by_label["soak dal"]["end_at"] == "2027-01-15T12:10:00+05:30" and by_label["soak dal"]["kind"] == "prep"
    assert by_label["buy flowers"]["start_at"] == "2027-01-15T11:00:00+05:30"
    assert items[0]["label"] == "soak dal"


def test_upcoming_drops_past_items():
    items = backward(recipe(steps=[step("s1", 40), step("s2", 20)]), SERVE)
    assert [i["step_id"] for i in upcoming(items, datetime(2027, 1, 15, 12, 15, tzinfo=IST))] == ["s2"]
    assert len(upcoming(items, datetime(2027, 1, 15, 11, 45, tzinfo=IST))) == 2


def test_festivals_in_next_year():
    found = festivals.upcoming(date(2026, 12, 17))
    ids = [f["id"] for f in found]
    assert ids[0] == "sunday-lunch" and found[0]["date"] == "2026-12-20"
    assert "pongal-2027" in ids and "karthigai-deepam-2027" in ids
    assert [f["date"] for f in found] == sorted(f["date"] for f in found)
    assert set(found[1]) == {"id", "name", "date", "defaultServings", "dishes"}
    assert "christmas-2026" not in [f["id"] for f in festivals.upcoming(date(2026, 12, 26))]
    assert festivals.serve_at(found[1]).isoformat().endswith("12:30:00+05:30")


def test_appliance_equivalents():
    assert equivalents("Toor dal") == {"whistles": 4, "open_pot_min": 50, "electric_min": 45, "instant_pot_min": 32}
    assert equivalents("chana", 3)["open_pot_min"] == 45 and equivalents("paneer") is None
    assert equivalents("rajma")["electric_min"] is None


WHISTLE5 = {"kind": "whistle", "text_en": "5 whistles", "text_hi": "", "text_ta": "", "count": 5}
DAL = ing("i9", "thuvaram paruppu", "staple", amount(), canonical="toor dal")


def whistle_recipe(title="Dal", cues=(WHISTLE5,), ids=("i1", "i9")):
    s = {**step("s1", cues=list(cues)), "ingredient_ids": list(ids)}
    return {**recipe([RICE, DAL], [s, step("s2", 5)]), "title": title}


def test_convert_uses_slowest_ingredient_and_scales_whistles():
    out, notes = convert(whistle_recipe(), "open_pot")
    s1 = out["steps"][0]
    assert s1["duration_min"] == 62  # toor dal 50 min for 4 whistles, she used 5
    assert notes == {"s1": "5 whistles ≈ 62 min in an open pot (estimate)"}
    assert s1["cues"][0]["kind"] == "time" and s1["cues"][0]["text_en"] == notes["s1"]
    assert whistle_recipe()["steps"][0]["duration_min"] is None  # input untouched


def test_convert_dish_in_title_and_instant_pot():
    out, notes = convert(whistle_recipe("Sakkarai Pongal"), "instant_pot")
    assert out["steps"][0]["duration_min"] == 32
    assert notes["s1"].startswith("5 whistles ≈ 32 min in an Instant Pot (estimate): 12 min high pressure")


def test_convert_unknown_food_and_unadvised_appliance_are_rough():
    out, notes = convert(whistle_recipe(ids=()), "open_pot")
    assert out["steps"][0]["duration_min"] == 45 and "rough estimate" in notes["s1"]
    rajma = {**whistle_recipe(ids=("i9",)), "ingredients": [{**DAL, "canonical": "rajma"}]}
    out, notes = convert(rajma, "electric_cooker")
    assert out["steps"][0]["duration_min"] == 45 and "rice cooker may not" in notes["s1"] and "boil hard" in notes["s1"]


def test_convert_pressure_cooker_and_no_whistles_unchanged():
    r = whistle_recipe()
    assert convert(r, "pressure_cooker") == (r, {})
    assert convert(whistle_recipe(cues=()), "open_pot")[1] == {}


# --- routes ---------------------------------------------------------------------------

class Store:
    def __init__(self, item):
        self.item = item

    def get(self, rid):
        return self.item if rid == "r1" else None

    def learned(self, user):
        return []


@pytest.fixture(autouse=True)
def app_key(monkeypatch):
    monkeypatch.setenv("APP_KEY", "secret")


def call(route, body=None, item=None, key="secret"):
    event = {"routeKey": route, "headers": {"x-andaaz-key": key}, "body": json.dumps(body) if body else None,
             "pathParameters": {"id": "r1"}}
    r = handler(event, None, store=Store(item))
    return r["statusCode"], json.loads(r["body"])


READY = {"status": "READY", "stage": "", "recipe": recipe([RICE, SALT], [step("s1", 40), step("s2", 20)])}
LATER = (datetime.now(IST) + timedelta(days=2)).isoformat()


def test_festivals_route_needs_no_key():
    status, body = call("GET /festivals", key=None)
    assert status == 200 and body[0]["id"] == "sunday-lunch"


def test_plan_route():
    status, body = call("POST /recipes/{id}/plan", {"servings": 18, "serveAt": LATER}, READY)
    assert status == 200
    assert body["recipe"]["servings"] == 18 and body["shopping"][0]["metric"] == "900 g"
    assert body["timeline"][-1]["end_at"] == LATER


def test_plan_with_appliance():
    item = {**READY, "recipe": whistle_recipe()}
    status, body = call("POST /recipes/{id}/plan", {"servings": 4, "serveAt": LATER, "appliance": "open_pot"}, item)
    assert status == 200 and body["appliance"] == "open_pot"
    first = body["timeline"][0]
    assert first["note"].startswith("5 whistles ≈ 62 min") and body["timeline"][1]["note"] is None
    assert call("POST /recipes/{id}/plan", {"servings": 4, "serveAt": LATER}, item)[1]["timeline"][0]["note"] is None


def test_plan_from_festival_defaults():
    status, body = call("POST /recipes/{id}/plan", {"festivalId": "sunday-lunch"}, READY)
    assert status == 200 and body["recipe"]["servings"] == 6
    assert body["timeline"][-1]["end_at"].endswith("12:30:00+05:30")


@pytest.mark.parametrize("body", [
    {"servings": 0, "serveAt": LATER}, {"servings": 501, "serveAt": LATER}, {"servings": "4", "serveAt": LATER},
    {"servings": 4, "serveAt": "2020-01-01T12:30:00+05:30"}, {"servings": 4, "serveAt": "tomorrow"},
    {"servings": 4}, {"servings": 4, "serveAt": LATER, "festivalId": "nope"},
    {"servings": 4, "serveAt": LATER, "appliance": "microwave"}])
def test_plan_rejects_bad_requests(body):
    assert call("POST /recipes/{id}/plan", body, READY)[0] == 400


def test_plan_needs_key_and_ready_recipe():
    assert call("POST /recipes/{id}/plan", {"servings": 4, "serveAt": LATER}, READY, key="x")[0] == 401
    assert call("POST /recipes/{id}/plan", {"servings": 4, "serveAt": LATER}, {**READY, "recipe": None})[0] == 409
