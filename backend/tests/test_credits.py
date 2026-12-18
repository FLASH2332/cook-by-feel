import pytest

from andaaz import credits
from andaaz.schema import validate
from test_api import GOOD, FakeStore, call
from test_live_routes import LiveStore
from test_live_routes import call as live_call
from test_schema import raw


@pytest.fixture(autouse=True)
def app_key(monkeypatch):
    monkeypatch.setenv("APP_KEY", "secret")


def test_cook_name_is_sanitised():
    assert credits.cook_name("  Meena   Paati\n") == "Meena Paati"
    assert credits.cook_name("<b>Ammamma</b>") == "b Ammamma /b"
    assert credits.cook_name("x" * 60) == "x" * 40
    assert credits.cook_name("   ") is None and credits.cook_name(7) is None and credits.cook_name(None) is None


def test_validate_gives_neutral_credits_the_model_cannot_set():
    recipe, _ = validate({**raw(), "credits": {"cook": "Somebody", "translated_by": "Nobody"}, "mode": "live"})
    assert recipe["credits"] == {"cook": None, "recorded_on": None, "translated_by": None, "edited_by": [],
                                 "source": "live", "edits": 0, "confirmed": 0}


def test_build_names_cook_date_and_translator():
    recipe, _ = validate(raw())
    c = credits.build(recipe, None, "2026-12-17")
    assert c["cook"] == "Paati" and c["recorded_on"] == "2026-12-17" and c["source"] == "video"
    assert c["translated_by"] == "AI (model), checked by code"
    assert credits.build(recipe, "Ammamma", "2026-12-17")["cook"] == "Ammamma"
    for s in recipe["steps"]:
        s["text_hi"] = s["text_ta"] = ""
    assert credits.build(recipe, None, "2026-12-17")["translated_by"] is None


def test_at_read_counts_active_edits_and_confirmed_amounts():
    recipe, _ = validate(raw())
    recipe["ingredients"][0]["amount"]["source"] = "paati"
    edits = [{"reverted": None}, {"reverted": "t"}, {"reverted": None}]
    c = credits.at_read(recipe, edits)["credits"]
    assert (c["edits"], c["edited_by"], c["confirmed"]) == (2, ["family"], 1)
    assert credits.at_read(recipe, [])["credits"]["edited_by"] == []
    old = {"steps": [], "ingredients": []}
    assert credits.at_read(old, edits) is old   # recipes from before credits are left alone


def test_upload_stores_the_cook_name():
    store = FakeStore()
    rid = call(store, "POST /recipes", {**GOOD, "cookName": "Ammamma"})[1]["id"]
    assert store.recipes[rid]["cook_name"] == "Ammamma"
    rid = call(store, "POST /recipes", GOOD)[1]["id"]
    assert "cook_name" not in store.recipes[rid]


def test_live_start_stores_the_cook_name():
    store = LiveStore()
    rid = live_call(store, "POST /live", body={"consent": True, "cookName": "Ammamma"})[1]["id"]
    assert store.recipes[rid]["cook_name"] == "Ammamma"
