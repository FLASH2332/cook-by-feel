import io
import json
import sys
from pathlib import Path

import pytest

import handlers.api  # noqa: F401  (load the router first: route modules import from it)
from andaaz import pace, sous
from handlers import bedrock, sous_routes
from handlers.gemini import GeminiClient
from handlers.openai_compat import OpenAICompatClient
from test_gemini import FakeApi
from test_assist import RECIPE as BASE, Store, amount, call, env  # noqa: F401  (env: app key, model id)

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


def test_guard_holds_and_runs_without_repeating_the_unattended_timer():
    s = state(timers=[timer("dal", "s1", 0, running=False, done=True), timer("jaggery", "s2", 200)])
    run, held = pace.guard([{"type": "show", "panel": "ingredients"}, {"type": "goto_step", "to": "next"}], s, STEPS, "ta")
    assert held == [{"type": "goto_step", "to": "next"}]
    # The finished dal timer is the ticker's to raise (once per change of state), not every command's.
    assert [a["type"] for a in run] == ["alert", "show"] and run[0]["level"] == "warn"


# pace: the guard as a policy on UI tool calls

def test_tool_conflict_by_tool_name():
    s = state(step_index=1, step_id="s1", timers=[timer("dal", "s1", 400), timer("tea", None, 200)])
    assert pace.tool_conflict("timer_pause", {}, s, STEPS, "en")[0] == "hold"
    assert pace.tool_conflict("timer_pause", {"name": "tea"}, s, STEPS, "en") is None
    assert pace.tool_conflict("next_step", {}, s, STEPS, "en")[0] == "info"           # the cooker keeps going
    assert pace.tool_conflict("goto_step", {"step": 4}, s, STEPS, "en")[0] == "hold"  # skips 2 and 3
    assert pace.tool_conflict("timer_start", {"minutes": 15}, state(), STEPS, "en")[0] == "hold"   # 3x Paati's 5
    assert pace.tool_conflict("timer_start", {"minutes": 15, "step": 1}, state(), STEPS, "en") is None  # s1: 12 min
    assert pace.tool_conflict("show_panel", {"panel": "plan"}, s, STEPS, "en") is None
    assert pace.tool_conflict("timer_start", {"minutes": "lots"}, s, STEPS, "en") is None  # left to the schema check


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


# converse with tools: one internal shape (Bedrock Converse), mapped per provider

TOOLS = [{"name": "timer_pause", "description": "Pause a timer.",
          "inputSchema": {"json": {"type": "object", "properties": {"name": {"type": "string"}}}}},
         {"name": "next_step", "description": "Go to the next step.", "inputSchema": {"json": {"type": "object", "properties": {}}}}]
CONFIG = {"tools": [{"toolSpec": t} for t in TOOLS]}
HISTORY = [
    {"role": "user", "content": [{"text": "pause it"}]},
    {"role": "assistant", "content": [{"toolUse": {"toolUseId": "c1", "name": "timer_pause", "input": {"name": "tea"},
                                                   "signature": "sig=="}}]},
    {"role": "user", "content": [{"toolResult": {"toolUseId": "c1", "content": [{"text": "tea paused, 3:20 left"}]}}]},
]


def test_openai_compat_maps_tools_calls_and_results():
    api = FakeApi({"choices": [{"finish_reason": "tool_calls", "message": {"content": None, "tool_calls": [
        {"id": "x9", "type": "function", "function": {"name": "next_step", "arguments": "{}"}}]}}]})
    client = OpenAICompatClient("http://m/v1", "k", opener=api, sleep=lambda s: None)
    out = client.converse("m", HISTORY, {"temperature": 0, "maxTokens": 9}, system=[{"text": "be brief"}], toolConfig=CONFIG)
    body = json.loads(api.requests[0].data)
    assert body["tools"][0] == {"type": "function", "function": {"name": "timer_pause", "description": "Pause a timer.",
                                                                 "parameters": TOOLS[0]["inputSchema"]["json"]}}
    assert body["messages"] == [
        {"role": "system", "content": "be brief"},
        {"role": "user", "content": [{"type": "text", "text": "pause it"}]},
        {"role": "assistant", "content": None, "tool_calls": [
            {"id": "c1", "type": "function", "function": {"name": "timer_pause", "arguments": '{"name": "tea"}'}}]},
        {"role": "tool", "tool_call_id": "c1", "content": "tea paused, 3:20 left"}]
    assert out["stopReason"] == "tool_use"
    assert out["output"]["message"]["content"][1] == {"toolUse": {"toolUseId": "x9", "name": "next_step", "input": {}}}


def test_gemini_maps_tools_calls_results_and_keeps_the_signature():
    api = FakeApi({"candidates": [{"finishReason": "STOP", "content": {"parts": [
        {"text": "Next one."}, {"functionCall": {"name": "next_step", "args": {}}, "thoughtSignature": "s2=="}]}}]})
    out = GeminiClient("k", opener=api, sleep=lambda s: None).converse(
        "g", HISTORY, {"temperature": 0, "maxTokens": 9}, system=[{"text": "be brief"}], toolConfig=CONFIG)
    body = json.loads(api.requests[0].data)
    assert body["systemInstruction"] == {"parts": [{"text": "be brief"}]}
    assert body["tools"][0]["functionDeclarations"][1]["name"] == "next_step"
    assert "responseMimeType" not in body["generationConfig"]   # JSON mode and function calling don't mix
    assert body["contents"][1] == {"role": "model", "parts": [
        {"functionCall": {"name": "timer_pause", "args": {"name": "tea"}}, "thoughtSignature": "sig=="}]}
    assert body["contents"][2]["parts"][0] == {"functionResponse": {"name": "timer_pause",
                                                                    "response": {"result": "tea paused, 3:20 left"}}}
    content = out["output"]["message"]["content"]
    assert out["stopReason"] == "tool_use" and content[0] == {"text": "Next one."}
    assert content[1]["toolUse"]["name"] == "next_step" and content[1]["toolUse"]["signature"] == "s2=="


class Recorder:
    """A Bedrock-shaped client: records requests; answers with queued messages, or raises queued errors."""

    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []

    def converse(self, **request):
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return {"stopReason": "end_turn", "output": {"message": reply}}


def test_bedrock_gets_tools_as_is_and_empty_text_is_dropped():
    model = Recorder({"role": "assistant", "content": [{"text": ""}, {"toolUse": {"toolUseId": "t", "name": "next_step",
                                                                                   "input": {}}}]})
    out = bedrock.sous_step(model, "m", "sys", HISTORY, TOOLS)
    assert model.requests[0]["toolConfig"] == CONFIG and model.requests[0]["system"] == [{"text": "sys"}]
    assert model.requests[0]["messages"] == HISTORY
    assert out["content"] == [{"toolUse": {"toolUseId": "t", "name": "next_step", "input": {}}}]


def test_a_provider_without_tools_gets_them_as_text(monkeypatch):
    monkeypatch.setattr(bedrock, "NO_TOOLS", set())
    model = Recorder(RuntimeError("Model API returned 400: tools are not supported"),
                     {"role": "assistant", "content": [{"text": '{"say": "Paused.", "calls": [{"name": "timer_pause"}]}'}]},
                     {"role": "assistant", "content": [{"text": "Just words, no JSON"}]})
    out = bedrock.sous_step(model, "m", "sys", HISTORY, TOOLS)
    retry = model.requests[1]
    assert "toolConfig" not in retry and "timer_pause: Pause a timer." in retry["system"][0]["text"]
    assert retry["messages"][1]["content"][0]["text"] == '[called timer_pause {"name": "tea"}]'
    assert retry["messages"][2]["content"][0]["text"] == "[timer_pause result: tea paused, 3:20 left]"
    assert out["content"] == [{"text": "Paused."},
                              {"toolUse": {"toolUseId": "text_3_0", "name": "timer_pause", "input": {}}}]
    # remembered: the next step goes straight to text, and plain text is taken as the reply
    assert bedrock.sous_step(model, "m", "sys", HISTORY, TOOLS)["content"] == [{"text": "Just words, no JSON"}]
    assert len(model.requests) == 3


def test_other_model_errors_are_not_mistaken_for_missing_tools(monkeypatch):
    monkeypatch.setattr(bedrock, "NO_TOOLS", set())
    with pytest.raises(RuntimeError):
        bedrock.sous_step(Recorder(RuntimeError("Model API returned 401: bad key")), "m", "sys", HISTORY, TOOLS)


# the route: one step of the loop

@pytest.fixture
def store(monkeypatch):
    monkeypatch.setattr(sous_routes, "_quotes", {})
    s = Store()
    recipe = {**json.loads(json.dumps(BASE)), "steps": [
        {**st, "text_hi": "", "text_ta": "", "start_s": n * 10.0, "end_s": n * 10.0 + 10} for n, st in enumerate(STEPS)],
        "dishes": [{"id": "d1", "title": "Pongal", "step_ids": ["s1", "s2"], "ingredient_ids": ["rice"]}]}
    recipe["ingredients"].append({"id": "jaggery", "name": "jaggery", "category": "sweetener",
                                  "amount": amount(phrase="rendu katori", phrase_key="katori", count=2)})
    s.recipes["r1"] = {"status": "READY", "stage": "", "recipe": recipe}
    s.notes = ([{"start_s": 12, "end_s": 16, "text": "vellam nalla urugattum"}], [])
    return s


def said(text):
    return [{"role": "user", "content": [{"text": text}]}]


def assist(store, monkeypatch, *replies, **body):
    model = Recorder(*replies)
    monkeypatch.setattr(sous_routes, "model_client", lambda: model)
    status, out = call(store, "POST /recipes/{id}/assist", {"messages": said("I need more time"), "tools": TOOLS,
                                                            "lang": "en", "state": state(), **body}, {"id": "r1"})
    return status, out, model


def use(name, **args):
    return {"toolUse": {"toolUseId": f"id-{name}", "name": name, "input": args}}


def test_assist_step_runs_calls_and_holds_what_time_forbids(store, monkeypatch):
    s = state(timers=[timer("jaggery", "s2", 200)])
    reply = {"role": "assistant", "content": [{"text": "Moving on!"}, use("next_step"), use("show_panel", panel="plan")]}
    status, out, model = assist(store, monkeypatch, reply, state=s, said=[{"text": "Stir well.", "ago_s": 30}])
    assert status == 200 and out["text"] is None
    assert out["calls"] == [{"id": "id-show_panel", "name": "show_panel", "input": {"panel": "plan"}}]
    assert out["held"] == [{"id": "id-next_step", "name": "next_step", "input": {},
                            "why": pace.message("leave_active", "en", name="jaggery")}]
    assert out["message"] == reply   # the phone keeps it, signatures and all, for the next step
    system = model.requests[0]["system"][0]["text"]
    assert system.startswith("You are the sous-chef") and "NOW 2. Melt the jaggery" in system
    assert "Done when: Thick and glossy" in system and 'Said: "vellam nalla urugattum"' in system
    assert '"timers_soon": []' in system and "Speak English only" in system and '"Stir well."' in system
    assert model.requests[0]["inferenceConfig"]["temperature"] <= 0.2


def test_assist_rejects_a_bad_deadline_and_passes_a_good_one(store, monkeypatch):
    reply = {"role": "assistant", "content": [use("set_deadline", at="2026-12-18T19:00:00+05:30")]}
    out = assist(store, monkeypatch, reply)[1]
    assert [c["name"] for c in out["calls"]] == ["set_deadline"] and out["rejected"] == []
    out = assist(store, monkeypatch, {"role": "assistant", "content": [use("set_deadline", at="7pm")]})[1]
    assert out["calls"] == [] and out["rejected"][0]["name"] == "set_deadline"


def test_assist_notes_and_safety_warnings(store, monkeypatch):
    s = state(step_index=1, step_id="s1", timers=[timer("dal", "s1", 400)])
    out = assist(store, monkeypatch, {"role": "assistant", "content": [{"text": "Open the cooker immediately."},
                                                                       use("next_step")]},
                 state=s, messages=said("can I open the cooker now?"))[1]
    assert out["text"] == "Open the cooker immediately." and out["notes"] == [pace.message("keep_running", "en", name="dal")]
    assert any("pressure has fully dropped" in w for w in out["warnings"])


def test_assist_falls_back_only_when_the_cook_got_nothing(store, monkeypatch):
    out = assist(store, monkeypatch, {"role": "assistant", "content": [{"text": bedrock.NOTHING}]}, lang="ta")[1]
    assert out["text"] == sous_routes.SAY_FALLBACK["ta"]
    out = assist(store, monkeypatch, {"role": "assistant", "content": [{"text": bedrock.NOTHING}]}, direct=False)[1]
    assert out["text"] is None   # the open microphone picked up talk that was for someone else
    for parrot in (bedrock.SILENT, "I need more time."):
        out = assist(store, monkeypatch, {"role": "assistant", "content": [{"text": parrot}]}, direct=False)[1]
        assert out["text"] is None, parrot
    after_tools = [*HISTORY]
    out = assist(store, monkeypatch, {"role": "assistant", "content": [{"text": bedrock.NOTHING}]}, messages=after_tools)[1]
    assert out["text"] is None   # nothing to add after the tools ran is fine


def test_assist_uses_the_phones_order_and_the_dish(store, monkeypatch):
    model = assist(store, monkeypatch, {"role": "assistant", "content": [{"text": "ok"}]}, order=["s3", "s1"])[2]
    system = model.requests[0]["system"][0]["text"]
    assert "1. Fry cashews" in system and "2. Wash the rice" in system and "NOW 3. Melt" in system
    model = assist(store, monkeypatch, {"role": "assistant", "content": [{"text": "ok"}]}, dish="d1")[2]
    assert "Fry cashews" not in model.requests[0]["system"][0]["text"]


def test_sous_model_id_overrides_the_text_model(store, monkeypatch):
    monkeypatch.setenv("SOUS_MODEL_ID", "strong")
    assert assist(store, monkeypatch, {"role": "assistant", "content": [{"text": "ok"}]})[2].requests[0]["modelId"] == "strong"


def test_assist_rejects_bad_requests(store, monkeypatch):
    assert assist(store, monkeypatch, messages=[])[0] == 400
    assert assist(store, monkeypatch, messages=HISTORY[:2])[0] == 400   # must end with the cook's turn
    assert assist(store, monkeypatch, lang="fr")[0] == 400
    assert assist(store, monkeypatch, state={"now": NOW})[0] == 400


def test_loop_with_the_fake_model_over_openai_compat(store, monkeypatch):
    """The local fake model through the real OpenAI-compatible client: a tool call, then a reply to its result."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    import fake_model

    def opener(request, timeout):
        body = json.loads(request.data)
        return io.BytesIO(json.dumps({"choices": [{"finish_reason": "stop", "message": fake_model.sous_chef(
            body["messages"][0]["content"], body["messages"][1:])}]}).encode())
    model = OpenAICompatClient("http://fake/v1", opener=opener)
    monkeypatch.setattr(sous_routes, "model_client", lambda: model)
    ask = {"tools": TOOLS, "lang": "en", "state": state(), "localNow": NOW}
    out = call(store, "POST /recipes/{id}/assist", {**ask, "messages": said("Guests at 7")}, {"id": "r1"})[1]
    assert [(c["name"], c["input"]) for c in out["calls"]] == [("set_deadline", {"at": "2026-12-18T19:00:00+05:30"}),
                                                               ("replan", {"reason": "deadline"})]
    results = {"role": "user", "content": [{"toolResult": {"toolUseId": c["id"], "content": [{"text": "ok"}]}}
                                           for c in out["calls"]]}
    out = call(store, "POST /recipes/{id}/assist", {**ask, "messages": [*said("Guests at 7"), out["message"], results]},
               {"id": "r1"})[1]
    assert out["text"] == "Done." and out["calls"] == []


def test_a_kitchen_timer_started_on_the_ingredients_list_does_not_hold_next():
    s = state(step_index=0, step_id=None, timers=[timer("rice", None, 280)])
    assert pace.conflict({"type": "goto_step", "to": "next"}, s, STEPS, "en") is None
