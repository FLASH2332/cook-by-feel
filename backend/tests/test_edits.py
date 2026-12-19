import json
from datetime import datetime, timedelta, timezone

import pytest

from andaaz.edits import apply_edits, record, revert
from andaaz.feedback import CAP, apply_adjustments, propose
from handlers.api import handler
from test_api import FakeStore
from test_assist import amount

NOW = datetime(2026, 12, 18, 9, tzinfo=timezone.utc)


def ing(iid, category, canonical, **a):
    return {"id": iid, "name": canonical, "local_names": [], "canonical": canonical, "category": category,
            "amount": amount(**a)}


def recipe():
    return {
        "id": "r1", "title": "Sakkarai pongal", "servings": 4, "duration_s": 120.0, "notices": [],
        "ingredients": [
            ing("jag", "sweetener", "jaggery", phrase="oru kai", phrase_key="handful", min=30, max=50, unit="g",
                metric_min=30, metric_max=50, metric_unit="g", source="code"),
            ing("water", "liquid", "water", phrase_key="exact", min=500, max=500, unit="ml",
                metric_min=500, metric_max=500, metric_unit="ml"),
            ing("salt", "salt", "salt", phrase_key="pinch", min=0.0625, max=0.125, unit="tsp")],
        "steps": [{"id": "s1", "text_en": "Melt the jaggery.", "text_hi": "", "text_ta": "வெல்லம் கரைக்கவும்.",
                   "duration_min": 10, "cues": []},
                  {"id": "s2", "text_en": "Stir.", "text_hi": "", "text_ta": "", "duration_min": None, "cues": []}],
    }


# --- apply_edits ----------------------------------------------------------------------------------

def test_step_edit_keeps_original_and_revert_restores_it():
    doc = {}
    e = record(doc, "step", "s1", "text_ta", " வெல்லம் பாகு ", "t1")
    out = apply_edits(recipe(), doc["edits"])
    s = out["steps"][0]
    assert s["text_ta"] == "வெல்லம் பாகு"
    assert s["yours"]["text_ta"] == {"id": e["id"], "original": "வெல்லம் கரைக்கவும்."}
    revert(doc, e["id"], "t2")
    assert apply_edits(recipe(), doc["edits"])["steps"][0] == recipe()["steps"][0]


def test_amount_edit_recomputes_metric_and_supersedes():
    doc = {}
    record(doc, "ingredient", "jag", "amount", {"min": 1, "unit": "cup"}, "t1")
    second = record(doc, "ingredient", "jag", "amount", {"min": 100, "max": 120, "unit": "g"}, "t2")
    assert doc["edits"][0]["reverted"] == "t2"           # one active edit per field
    a = apply_edits(recipe(), doc["edits"])["ingredients"][0]
    assert (a["amount"]["min"], a["amount"]["max"], a["amount"]["metric_min"], a["amount"]["metric_unit"]) == (100, 120, 100, "g")
    assert a["amount"]["source"] == "you" and a["amount"]["phrase"] is None
    assert a["yours"]["amount"]["original"]["phrase"] == "oru kai"
    revert(doc, second["id"], "t3")                      # back to Paati's, not to the superseded edit
    assert apply_edits(recipe(), doc["edits"])["ingredients"][0]["amount"]["source"] == "code"


def test_volume_edit_gets_grams_by_density():
    doc = {}
    record(doc, "ingredient", "jag", "amount", {"min": 1, "max": 1, "unit": "cup"}, "t1")
    a = apply_edits(recipe(), doc["edits"])["ingredients"][0]["amount"]
    assert (a["metric_min"], a["metric_unit"]) == (180, "g")    # 240 ml × 0.75


def test_notes_on_step_and_recipe():
    doc = {}
    record(doc, "note", "s2", "text", "Use the big uruli", "t1")
    record(doc, "note", "recipe", "text", "Amma's favourite", "t1")
    out = apply_edits(recipe(), doc["edits"])
    assert out["steps"][1]["note"]["text"] == "Use the big uruli" and out["note"]["text"] == "Amma's favourite"


# --- feedback -> proposals -------------------------------------------------------------------------

def test_feedback_proposes_but_never_applies():
    props = propose(recipe(), ["too_sweet", "too_thick", "undercooked"], [], NOW)
    assert [(p["group"], p["pct"], p["target_ids"]) for p in props] == [
        ("sweetener", -15, ["jag"]), ("liquid", 10, ["water"]), ("time", 10, ["s1"])]
    assert all(p["status"] == "proposed" for p in props)
    assert props[0]["reason"] == "You said too sweet on Dec 18"
    assert apply_adjustments(recipe(), props, NOW) == recipe()


def test_proposals_are_capped_per_group():
    learned = propose(recipe(), ["too_sweet"], [], NOW)
    learned += propose(recipe(), ["too_sweet"], learned, NOW)
    third = propose(recipe(), ["too_sweet"], learned, NOW)
    assert [p["pct"] for p in learned] == [-15, -15] and third == []
    assert propose(recipe(), ["not_sweet"], learned, NOW)[0]["pct"] == 15


def test_accepted_adjustments_apply_with_cap_and_expire():
    learned = propose(recipe(), ["too_sweet", "undercooked"], [], NOW)
    for p in learned:
        p["status"] = "accepted"
    learned.append({**learned[0], "id": "x", "pct": -30})   # e.g. edited by hand: total would be −45
    out = apply_adjustments(recipe(), learned, NOW)
    jag = out["ingredients"][0]["amount"]
    assert (jag["min"], jag["max"], jag["metric_max"]) == (21, 35, 35) and jag["adjusted"]["pct"] == -CAP
    assert out["steps"][0]["duration_min"] == 11 and out["steps"][0]["adjusted"]["pct"] == 10
    assert apply_adjustments(recipe(), learned, NOW + timedelta(days=91)) == recipe()
    assert apply_adjustments({**recipe(), "id": "other"}, learned, NOW)["ingredients"] == recipe()["ingredients"]


# --- routes ---------------------------------------------------------------------------------------

class Store(FakeStore):
    def __init__(self):
        super().__init__()
        self.adjustments = {}
        self.recipes["r1"] = {"status": "READY", "stage": "", "recipe": recipe()}

    def mutate_overrides(self, rid, change):
        doc = json.loads(self.recipes[rid].get("overrides") or "{}")
        result = change(doc)
        self.recipes[rid]["overrides"] = json.dumps(doc)
        return result

    def learned(self, user):
        return list(self.adjustments.values())

    def put_learned(self, user, adj):
        self.adjustments[adj["id"]] = adj

    def family_accepted(self, user):
        return {}


@pytest.fixture(autouse=True)
def app_key(monkeypatch):
    monkeypatch.setenv("APP_KEY", "secret")


def call(store, route, body=None, **path):
    event = {"routeKey": route, "headers": {"x-andaaz-key": "secret"},
             "body": json.dumps(body) if body is not None else None, "pathParameters": {"id": "r1", **path}}
    r = handler(event, None, store=store)
    return r["statusCode"], json.loads(r["body"])


def test_edit_routes_apply_at_read_and_revert():
    store = Store()
    status, edit = call(store, "PATCH /recipes/{id}/edits",
                        {"target": "ingredient", "id": "jag", "field": "amount", "value": {"min": 80, "unit": "g"}})
    assert status == 200
    jag = call(store, "GET /recipes/{id}")[1]["recipe"]["ingredients"][0]
    assert jag["amount"]["source"] == "you" and jag["amount"]["metric_min"] == 80
    assert store.recipes["r1"]["recipe"]["ingredients"][0]["amount"]["source"] == "code"   # Paati's untouched
    assert call(store, "POST /recipes/{id}/edits/{editId}/revert", editId=edit["id"])[0] == 200
    assert call(store, "GET /recipes/{id}")[1]["recipe"]["ingredients"][0]["amount"]["source"] == "code"
    assert call(store, "POST /recipes/{id}/edits/{editId}/revert", editId="e99")[0] == 404


@pytest.mark.parametrize("body", [
    {"target": "step", "id": "nope", "field": "text_en", "value": "x"},
    {"target": "step", "id": "s1", "field": "quote", "value": "x"},
    {"target": "step", "id": "s1", "field": "text_en", "value": "  "},
    {"target": "ingredient", "id": "jag", "field": "amount", "value": {"min": 5, "max": 2, "unit": "g"}},
    {"target": "ingredient", "id": "jag", "field": "amount", "value": "lots"},
])
def test_bad_edits_are_refused(body):
    assert call(Store(), "PATCH /recipes/{id}/edits", body)[0] == 400


def test_feedback_proposes_then_family_accepts_and_undoes():
    store = Store()
    status, body = call(store, "POST /recipes/{id}/feedback", {"aspects": ["too_sweet"], "text": "lovely though"})
    assert status == 201 and body["proposals"][0]["pct"] == -15
    assert json.loads(store.recipes["r1"]["overrides"])["feedback"][0]["text"] == "lovely though"
    jag = lambda: call(store, "GET /recipes/{id}")[1]["recipe"]["ingredients"][0]["amount"]
    assert "adjusted" not in jag()                                     # proposed: not applied
    aid = body["proposals"][0]["id"]
    assert call(store, "PATCH /family/learned/{id}", {"status": "accepted", "pct": -10}, id=aid)[0] == 200
    assert jag()["adjusted"] == {"pct": -10, "ids": [aid]} and jag()["min"] == 27
    assert call(store, "GET /family/learned")[1][0]["status"] == "accepted"
    call(store, "PATCH /family/learned/{id}", {"status": "rejected"}, id=aid)
    assert "adjusted" not in jag()


def test_feedback_and_learned_validation():
    store = Store()
    assert call(store, "POST /recipes/{id}/feedback", {"aspects": ["too_spicy"]})[0] == 400
    assert call(store, "POST /recipes/{id}/feedback", {})[0] == 400
    _, body = call(store, "POST /recipes/{id}/feedback", {"aspects": ["bland"]})
    aid = body["proposals"][0]["id"]
    assert call(store, "PATCH /family/learned/{id}", {"pct": 45}, id=aid)[0] == 400
    assert call(store, "PATCH /family/learned/{id}", {"status": "maybe"}, id=aid)[0] == 400
    assert call(store, "PATCH /family/learned/{id}", {"status": "accepted"}, id="nope")[0] == 404
    store.adjustments[aid]["expires_at"] = "2020-01-01T00:00:00+00:00"
    assert call(store, "GET /family/learned")[1][0]["status"] == "expired"
