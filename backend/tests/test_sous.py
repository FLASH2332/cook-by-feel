import json
import sys
from pathlib import Path

import pytest

import handlers.api  # noqa: F401  (load the router first: route modules import from it)
from andaaz import pace, sous
from handlers import sous_routes
from test_assist import RECIPE as BASE, FakeModel, Store, amount, call, env  # noqa: F401  (env: app key, model id)

STEPS = [
    {"id": "s1", "text_en": "Wash the rice and dal, add water and pressure cook.", "duration_min": 12,
     "cues": [{"kind": "whistle", "text_en": "3 whistles", "text_hi": "", "text_ta": "", "count": 3}]},
    {"id": "s2", "text_en": "Melt the jaggery and stir it in.", "duration_min": 5,
     "cues": [{"kind": "look", "text_en": "Thick and glossy", "text_hi": "", "text_ta": "", "count": None}]},
    {"id": "s3", "text_en": "Fry cashews in ghee.", "duration_min": 2, "cues": []},
    {"id": "s4", "text_en": "Pour ghee on top and serve warm.", "duration_min": None, "cues": []},
]
NOW = "2026-12-18T18:00:00+05:30"


def timer(name, step_id, remaining, running=True, done=False, total=600):
    return {"name": name, "step_id": step_id, "total_s": total, "remaining_s": remaining, "running": running, "done": done}


def state(**kw):
    return {"recipe_id": "r1", "lang": "en", "step_index": 2, "step_count": 4, "step_id": "s2", "step_text": "",
            "dish": None, "on_step_s": 60, "expected_step_s": 300, "timers": [], "now": NOW, "serve_at": None,
            "projected_finish": None, "behind_s": 0, **kw}


# pace: facts

def test_overrun_needs_half_again_and_two_minutes():
    assert not pace.facts(state(on_step_s=420), STEPS)["overrun"]        # 1.4x
    assert pace.facts(state(on_step_s=450), STEPS)["overrun"]            # 1.5x, 2.5 min over
    assert not pace.facts(state(on_step_s=150, expected_step_s=60), STEPS)["overrun"]  # 2.5x but only 90 s over


def test_timers_soon_done_and_unattended():
    f = pace.facts(state(timers=[timer("dal", "s1", 0, running=False, done=True), timer("rice", "s2", 45),
                                 timer("jaggery", "s2", 0, running=False, done=True)]), STEPS)
    assert f["timers_soon"] == ["rice"] and f["timers_done"] == ["dal", "jaggery"]
    assert f["unattended"] == ["dal"]       # the jaggery timer is for the step they are on


def test_projected_finish_and_lateness():
    # 240 s left of s2, then s3 (2 min) and s4 (default 2 min) = 480 s
    f = pace.facts(state(serve_at="2026-12-18T18:05:00+05:30"), STEPS)
    assert f["projected_finish"] == "2026-12-18T18:08:00+05:30" and f["late_by_s"] == 180
    # a long running timer sets the floor
    f = pace.facts(state(timers=[timer("dal", "s1", 900)]), STEPS)
    assert f["projected_finish"] == "2026-12-18T18:15:00+05:30"
    assert pace.facts(state(projected_finish="2026-12-18T19:00:00+05:30"), STEPS)["projected_finish"].startswith("2026-12-18T19:00")


def test_passive_steps():
    assert pace.passive(STEPS[0]) and not pace.passive(STEPS[1])
    assert pace.passive({"text_en": "Soak the dal for an hour.", "cues": []})


# pace: conflicts

def test_pausing_a_cooking_timer_is_held_but_a_named_kitchen_timer_is_not():
    s = state(step_index=1, step_id="s1", timers=[timer("dal", "s1", 400), timer("tea", None, 200)])
    level, why = pace.conflict({"type": "timer", "op": "pause"}, s, STEPS, "en")
    assert level == "hold" and "won't stop the food cooking" in why
    assert pace.conflict({"type": "timer", "op": "pause", "name": "tea"}, s, STEPS, "en") is None
    assert pace.conflict({"type": "timer", "op": "cancel", "name": "Dal"}, s, STEPS, "hi")[0] == "hold"


def test_leaving_a_step_with_a_running_timer():
    passive = state(step_index=1, step_id="s1", timers=[timer("dal", "s1", 400)])
    assert pace.conflict({"type": "goto_step", "to": "next"}, passive, STEPS, "en")[0] == "info"
    active = state(timers=[timer("jaggery", "s2", 200)])
    assert pace.conflict({"type": "goto_step", "to": "next"}, active, STEPS, "en")[0] == "hold"
    assert pace.conflict({"type": "goto_step", "to": "back"}, active, STEPS, "en") is None
    almost = state(timers=[timer("jaggery", "s2", 30)])
    assert pace.conflict({"type": "goto_step", "to": "next"}, almost, STEPS, "en") is None


def test_skipping_steps_is_held():
    level, why = pace.conflict({"type": "goto_step", "to": 4}, state(step_index=1, step_id="s1"), STEPS, "en")
    assert level == "hold" and why == "That skips steps 2 to 3. Say yes to skip them."


def test_timers_past_serve_time_or_much_longer_than_paati():
    s = state(serve_at="2026-12-18T18:10:00+05:30", timers=[timer("jaggery", "s2", 300)])
    level, why = pace.conflict({"type": "timer", "op": "add_time", "minutes": 10}, s, STEPS, "en")
    assert level == "hold" and "5 min past your serve time" in why
    assert pace.conflict({"type": "timer", "op": "start", "minutes": 8}, s, STEPS, "en") is None
    assert pace.conflict({"type": "timer", "op": "start", "minutes": 15}, state(), STEPS, "en")[0] == "hold"  # 3x of 5
    assert pace.conflict({"type": "timer", "op": "start", "minutes": 15, "name": "rice"}, state(), STEPS, "en") is None


def test_guard_holds_runs_and_warns_about_an_unattended_timer():
    s = state(timers=[timer("dal", "s1", 0, running=False, done=True), timer("jaggery", "s2", 200)])
    run, held = pace.guard([{"type": "show", "panel": "ingredients"}, {"type": "goto_step", "to": "next"}], s, STEPS, "ta")
    assert held == [{"type": "goto_step", "to": "next"}]
    assert [a["type"] for a in run] == ["alert", "alert", "show"]
    assert run[0]["level"] == "urgent" and run[0]["text"].startswith("dal டைமர்")
    assert run[1]["level"] == "warn"


# sous: validation

def test_actions_keep_only_the_contract():
    raw = [{"type": "goto_step", "to": 9}, {"type": "goto_step", "to": "next", "extra": 1}, {"type": "launch"},
           {"type": "timer", "op": "start", "minutes": 0}, {"type": "timer", "op": "start", "minutes": 601},
           {"type": "timer", "op": "start", "minutes": 5, "name": "rice", "step_id": "s9"},
           {"type": "timer", "op": "add_time", "minutes": -2}, {"type": "timer", "op": "add_time"},
           {"type": "timer", "op": "pause", "minutes": 3}, {"type": "show", "panel": "settings"},
           {"type": "alert", "level": "loud", "text": "x"}, {"type": "say", "text": "  "}, "next"]
    assert sous.actions(raw, 4, {"s1", "s2"}) == [
        {"type": "goto_step", "to": "next"}, {"type": "timer", "op": "start", "name": "rice", "minutes": 5},
        {"type": "timer", "op": "add_time", "minutes": -2}]
    assert len(sous.actions([{"type": "read_step"}] * 9, 4, set())) == sous.MAX_ACTIONS
    assert sous.actions(None, 4, set()) == []


def test_deadline_must_be_a_zoned_time_in_the_next_day():
    now = pace.when(NOW)
    assert sous.deadline("2026-12-18T19:00:00+05:30", now) == "2026-12-18T19:00:00+05:30"
    assert sous.deadline("2026-12-18T19:00:00", now) is None
    assert sous.deadline("2026-12-18T17:00:00+05:30", now) is None
    assert sous.deadline("2026-12-20T19:00:00+05:30", now) is None
    assert sous.deadline("seven", now) is None and sous.deadline(None, now) is None


# the route

@pytest.fixture
def store():
    s = Store()
    recipe = {**json.loads(json.dumps(BASE)), "steps": [
        {**st, "text_hi": "", "text_ta": "", "start_s": 0.0, "end_s": 10.0} for st in STEPS],
        "dishes": [{"id": "d1", "title": "Pongal", "step_ids": ["s1", "s2"], "ingredient_ids": ["rice"]}]}
    recipe["ingredients"].append({"id": "jaggery", "name": "jaggery", "category": "sweetener",
                                  "amount": amount(phrase="rendu katori", phrase_key="katori", count=2)})
    s.recipes["r1"] = {"status": "READY", "stage": "", "recipe": recipe}
    return s


def assist(store, monkeypatch, reply, **body):
    model = FakeModel(reply)
    monkeypatch.setattr(sous_routes, "model_client", lambda: model)
    status, out = call(store, "POST /recipes/{id}/assist",
                       {"utterance": "I need more time", "lang": "en", "state": state(), **body}, {"id": "r1"})
    return status, out, model


def test_assist_checks_actions_and_holds_what_time_forbids(store, monkeypatch):
    s = state(timers=[timer("jaggery", "s2", 200)])
    status, out, model = assist(store, monkeypatch, {"say": "Moving on!", "actions": [
        {"type": "goto_step", "to": "next"}, {"type": "rm", "path": "/"}, {"type": "video", "op": "play"}],
        "deadline_at": None}, state=s)
    assert status == 200 and out["say"] is None and out["held"] == [{"type": "goto_step", "to": "next"}]
    assert out["actions"][0]["level"] == "warn" and out["actions"][1:] == [{"type": "video", "op": "play"}]
    prompt = model.calls[0][0]["content"][0]["text"]
    assert prompt.startswith("You are a sous-chef") and "NOW 2. (s2) Melt the jaggery" in prompt
    assert "Done when: Thick and glossy" in prompt and '"timers_soon": []' in prompt and "Reply in English" in prompt


def test_assist_adds_safety_warnings_and_a_deadline(store, monkeypatch):
    status, out, _ = assist(store, monkeypatch, {"say": "Open the cooker immediately.", "actions": [],
                                                 "deadline_at": "2026-12-18T19:00:00+05:30"},
                            utterance="guests at 7, can I open the cooker now?", lang="hi")
    assert out["say"] == "Open the cooker immediately."
    assert out["actions"][0]["type"] == "alert" and "pressure has fully dropped" in out["actions"][0]["text"]
    assert out["deadline_at"] == "2026-12-18T19:00:00+05:30"


def test_assist_falls_back_when_the_model_says_nothing(store, monkeypatch):
    out = assist(store, monkeypatch, {"say": "", "actions": "nope"}, lang="ta")[1]
    assert out == {"say": sous_routes.SAY_FALLBACK["ta"], "actions": [], "held": [], "deadline_at": None}


def test_assist_narrows_to_the_dish(store, monkeypatch):
    model = assist(store, monkeypatch, {"say": "ok", "actions": []}, dish="d1")[2]
    prompt = model.calls[0][0]["content"][0]["text"]
    assert "(s2)" in prompt and "(s3)" not in prompt


def test_assist_rejects_bad_requests(store, monkeypatch):
    assert assist(store, monkeypatch, {}, utterance="")[0] == 400
    assert assist(store, monkeypatch, {}, lang="fr")[0] == 400
    assert assist(store, monkeypatch, {}, state={"now": NOW})[0] == 400


def test_fake_model_answers_the_assist_prompt(store, monkeypatch):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    import fake_model

    class Local:
        def converse(self, modelId, messages, inferenceConfig):
            text = json.dumps(fake_model.answer(messages[0]["content"][0]["text"]))
            return {"stopReason": "end_turn", "output": {"message": {"content": [{"text": text}]}}}
    monkeypatch.setattr(sous_routes, "model_client", lambda: Local())
    status, out = call(store, "POST /recipes/{id}/assist", {"utterance": "Guests at 7", "lang": "en", "state": state(),
                                                            "localNow": NOW}, {"id": "r1"})
    assert status == 200 and out["deadline_at"] == "2026-12-18T19:00:00+05:30"
    assert out["actions"] == [{"type": "replan", "reason": "deadline"}]
