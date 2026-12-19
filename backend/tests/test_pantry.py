import base64
import json

import pytest

from andaaz import pantry
from handlers.api import handler

LIBRARY = [
    {"id": "p", "title": "Sakkarai pongal", "status": "READY",
     "ingredients": ["rice", "moong dal", "jaggery", "ghee", "cashew", "cardamom", "salt", "water"]},
    {"id": "v", "title": "Venn pongal", "status": "ASKING",
     "ingredients": ["rice", "moong dal", "ghee", "black pepper", "cumin", "salt"]},
    {"id": "x", "title": "Still processing", "status": "PROCESSING", "ingredients": ["rice"]},
    {"id": "k", "title": "Kesari", "status": "READY", "ingredients": ["semolina", "sugar"]},
]


def test_found_canonicalises_and_keeps_the_most_certain():
    items = pantry.found([{"name": "Vellam", "local_name": "வெல்லம்", "confidence": "likely"},
                          {"name": "jaggery", "confidence": "sure"},
                          {"name": "pasi paruppu", "confidence": "maybe"},
                          {"name": "  "}])
    assert [(i["canonical"], i["confidence"]) for i in items] == [("jaggery", "sure"), ("moong dal", "unsure")]
    assert pantry.have(items) == {"jaggery"}   # unsure items are shown, not counted


def test_coverage_ignores_water_and_salt():
    score, missing = pantry.coverage({"rice", "moong dal", "jaggery"}, LIBRARY[0]["ingredients"])
    assert score == 0.5 and missing == ["ghee", "cashew", "cardamom"]
    assert pantry.coverage({"salt"}, ["salt", "water"]) == (0.0, [])


def test_matches_best_first_only_cookable_recipes_with_something_in_common():
    have = {"rice", "moong dal", "ghee", "black pepper"}
    matches = pantry.match(have, LIBRARY)
    assert [(m["recipeId"], m["coverage"], m["missing"]) for m in matches] == [
        ("v", 0.8, ["cumin"]), ("p", 0.5, ["jaggery", "cashew", "cardamom"])]


def test_variation_flagged_when_it_uses_something_outside_pantry_and_recipe():
    allowed = {"rice", "moong dal", "ghee"}
    ok = pantry.check_variation({"title": "Plain pongal", "why": "No jaggery today", "uses": ["Arisi", "nei", "uppu"]},
                                allowed)
    assert ok["flagged"] is False and ok["outside"] == []
    bad = pantry.check_variation({"title": "Coconut pongal", "uses": ["rice", "coconut"]}, allowed)
    assert bad["flagged"] is True and bad["outside"] == ["coconut"]
    assert pantry.check_variation({"title": "", "uses": ["rice"]}, allowed) is None


class LibraryStore:
    def __init__(self):
        self.recipe = {"title": "Sakkarai pongal", "ingredients": [
            {"name": "raw rice", "canonical": "rice"}, {"name": "moong dal", "canonical": "moong dal"},
            {"name": "Paagu", "canonical": None}], "steps": [{"text_en": "Cook"}]}

    def recipes(self, user):
        return [{"id": "p", "title": "Sakkarai pongal", "status": "READY", "servings": 4,
                 "created_at": "2026-12-17T10:00:00+00:00", "demo": False, "ingredients": ["rice", "moong dal", "paagu"]}]

    def get(self, rid):
        return {"status": "READY", "recipe": self.recipe}


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("APP_KEY", "secret")
    monkeypatch.setenv("TEXT_MODEL_ID", "m")


def call(route, body=None):
    r = handler({"routeKey": route, "headers": {"x-andaaz-key": "secret"},
                 "body": json.dumps(body) if body is not None else None}, None, store=LibraryStore())
    return r["statusCode"], json.loads(r["body"])


def test_library_lists_without_ingredient_names():
    status, body = call("GET /recipes")
    assert status == 200
    assert body == [{"id": "p", "title": "Sakkarai pongal", "status": "READY", "servings": 4,
                     "created_at": "2026-12-17T10:00:00+00:00", "demo": False}]


def test_pantry_route_matches_and_checks_variations(monkeypatch):
    from handlers import bedrock, pantry_routes
    monkeypatch.setattr(pantry_routes, "model_client", lambda: None)
    monkeypatch.setattr(bedrock, "pantry_items", lambda c, m, jpeg: [
        {"name": "rice", "confidence": "sure"}, {"name": "pasi paruppu", "local_name": None, "confidence": "likely"}])
    monkeypatch.setattr(bedrock, "pantry_variations", lambda c, m, recipe, have, missing: [
        {"title": "Dal rice", "why": "simple", "uses": ["rice", "moong dal"]},
        {"title": "Coconut rice", "why": "x", "uses": ["rice", "coconut"]}])
    status, body = call("POST /pantry", {"imageBase64": base64.b64encode(b"\xff\xd8 jpeg").decode()})
    assert status == 200
    assert body["matches"] == [{"recipeId": "p", "title": "Sakkarai pongal", "coverage": 0.67, "missing": ["paagu"]}]
    assert [v["flagged"] for v in body["variations"]] == [False, True]


def test_pantry_needs_a_jpeg():
    assert call("POST /pantry", {"imageBase64": base64.b64encode(b"GIF89a").decode()})[0] == 400
    assert call("POST /pantry", {"imageBase64": "not base64!"})[0] == 400
