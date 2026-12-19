"""What real models and their APIs send back when things go wrong, and what Andaaz does with it.

Rule: a bad reply is either recovered from silently, or ends as a ValueError with a readable message (the routes turn
that into a 502, the state machine into a FAILED recipe with the message). Never a KeyError, TypeError or a crash."""
import copy
import io
import json
import random
import urllib.error
from datetime import datetime, timedelta, timezone

import pytest

from andaaz import credits, live, pantry, rescue
from andaaz.appliance import APPLIANCES, convert
from andaaz.dishes import split
from andaaz.grounding import finalise
from andaaz.scaling import scale, shopping_list
from andaaz.timeline import backward, upcoming
from andaaz.together import schedule
from handlers import bedrock as b
from handlers.gemini import GeminiClient
from handlers.gemini import ThrottlingException as GeminiThrottle
from handlers.models import CachedClient
from handlers.openai_compat import OpenAICompatClient, ThrottlingException
from test_gemini import FakeApi as GeminiApi
from test_gemini import answer as gemini_answer


def reply(text="", stop="end_turn", blocks=None):
    class Model:
        def converse(self, **request):
            return {"stopReason": stop, "output": {"message": {"role": "assistant",
                                                              "content": blocks if blocks is not None else [{"text": text}]}}}
    return Model()


OBS = {"observations": [{"start_s": 0, "end_s": 3, "what": "x"}]}
RECIPE = {"id": "r", "title": "Pongal", "servings": 4, "duration_s": 9,
          "ingredients": [{"id": "rice", "name": "rice", "category": "staple", "amount": {}}],
          "steps": [{"id": "s1", "text_en": "Cook", "start_s": 0, "end_s": 4}]}
STEP = RECIPE["steps"][0]
OPTION = {"id": "x", "do": "d", "why": "w", "suits": [], "caution": "", "needs_stove": False, "minutes": None}
TOOL = {"name": "t", "description": "d", "inputSchema": {"json": {}}}
HI = [{"role": "user", "content": [{"text": "hi"}]}]

CALLS = {
    "watch": lambda m: b.watch_chunk(m, "m", b"x", 9),
    "merge": lambda m: b.merge(m, "m", [], [], 9.0),
    "live_questions": lambda m: b.live_questions(m, "m", [], [], []),
    "parse_answer": lambda m: b.parse_answer(m, "m", {"text_en": "how much"}, "2 spoons"),
    "follower": lambda m: b.answer_follower(m, "m", "q", "en", RECIPE, [], [], STEP),
    "pantry_items": lambda m: b.pantry_items(m, "m", b"\xff\xd8"),
    "pantry_variations": lambda m: b.pantry_variations(m, "m", RECIPE, ["a"], ["b"]),
    "sous_text": lambda m: b.sous_step(m, "m", "sys", HI, [TOOL]),
    "rescue": lambda m: b.rescue_options(m, "m", "salty", "en", RECIPE, STEP, [OPTION]),
}
REPLIES = ["", "   ", "Sorry, I can't help with that.", "```json\n{}\n```", "{}", "[]", "null", '{"a":', '{"observations": "none"}',
           json.dumps({"observations": [1, "x", None]}), '{"observations": null}', '{"questions": "x"}',
           '{"questions": [1, null, {"text_en": "q"}]}', '{"items": "x"}', '{"items": [1, {"name": 3}]}',
           '{"variations": {"a": 1}}', '{"answer": null, "citations": "x"}', '{"understood": "yes", "min": "1-2", "unit": 5}',
           '{"options": "x"}', '{"options": [null]}', json.dumps([OBS]), "हिन्दी केवल", "தமிழ் மட்டும்", "\ud800 lone surrogate",
           '{"steps": "just text"}', '{"title": 5, "steps": {"a": 1}, "ingredients": "salt"}', "{" * 5000, '{"calls": "x", "say": 5}',
           '{"say": "ok", "calls": [5, {"name": 3}, {"name": "t", "input": "str"}]}']


@pytest.mark.parametrize("stop", ["end_turn", "max_tokens"])
@pytest.mark.parametrize("text", REPLIES)
@pytest.mark.parametrize("call", CALLS)
def test_a_bad_reply_is_recovered_or_a_readable_value_error(call, text, stop):
    try:
        CALLS[call](reply(text, stop))
    except ValueError as e:
        assert str(e)


@pytest.mark.parametrize("blocks", [[], [{}], [{"reasoningContent": {"text": "hmm"}}], [{"text": ""}, {"toolUse": {"toolUseId": "1", "name": "t", "input": {}}}]])
@pytest.mark.parametrize("call", CALLS)
def test_odd_content_blocks(call, blocks):
    try:
        CALLS[call](reply(blocks=blocks))
    except ValueError:
        pass


def test_the_sous_chef_never_hands_on_tool_input_that_is_not_an_object(monkeypatch):
    monkeypatch.setenv("SOUS_TOOLS", "text")
    text = '{"say": "ok", "calls": [{"name": "next_step", "input": "str"}, {"name": "x", "input": [1]}]}'
    blocks = b.sous_step(reply(text), "m", "sys", HI, [TOOL])["content"]
    assert [x["toolUse"]["input"] for x in blocks if "toolUse" in x] == [{}, {}]


# --- the adapters ---------------------------------------------------------------------------------------------

def openai(*replies, sleeps=None):
    return OpenAICompatClient("http://x/v1", "k", opener=GeminiApi(*replies), sleep=(sleeps.append if sleeps is not None else lambda s: None))


def ask_openai(client, tools=False):
    return client.converse("m", HI, {"temperature": 0, "maxTokens": 9}, toolConfig={"tools": [{"toolSpec": TOOL}]} if tools else None)


def choice(message, finish="stop"):
    return {"choices": [{"finish_reason": finish, "message": message}]}


@pytest.mark.parametrize("body", [{}, {"choices": []}, {"error": {"message": "quota exceeded"}}, {"choices": None}])
def test_openai_200_without_an_answer_is_a_readable_error(body):
    with pytest.raises(ValueError, match="no answer"):
        ask_openai(openai(body))


@pytest.mark.parametrize("message, text", [({"content": None}, ""), ({}, ""), ({"content": [{"type": "text", "text": "hi"}, "x"]}, "hi"),
                                           ({"content": "<think>x</think>{}"}, "{}")])
def test_openai_content_shapes(message, text):
    assert ask_openai(openai(choice(message)))["output"]["message"]["content"][0]["text"] == text


def call(args, id="c1"):
    return {"id": id, "type": "function", "function": {"name": "t", "arguments": args}}


def test_openai_tool_calls_without_an_id_or_arguments_get_one():
    message = {"content": None, "tool_calls": [{"type": "function", "function": {"name": "a"}}, call("", id=None), call('{"x": 1}')]}
    uses = [x["toolUse"] for x in ask_openai(openai(choice(message, "tool_calls")), tools=True)["output"]["message"]["content"] if "toolUse" in x]
    assert [u["input"] for u in uses] == [{}, {}, {"x": 1}] and len({u["toolUseId"] for u in uses}) == 3


@pytest.mark.parametrize("args", ["{bad", "[1]", '"x"', "5"])
def test_openai_unusable_tool_arguments_are_a_value_error(args):
    with pytest.raises(ValueError):
        ask_openai(openai(choice({"tool_calls": [call(args)]}, "tool_calls")), tools=True)


class Headers(dict):
    pass


def http_error(code, after=None):
    return urllib.error.HTTPError("http://x", code, "e", Headers({"retry-after": after} if after else {}), io.BytesIO(b'{"error": "x"}'))


class Flaky:
    def __init__(self, *outcomes):
        self.outcomes, self.n = list(outcomes), 0

    def __call__(self, request, timeout):
        self.n += 1
        out = self.outcomes.pop(0)
        if isinstance(out, BaseException):
            raise out
        return io.BytesIO(json.dumps(out).encode())


@pytest.mark.parametrize("code", [400, 401, 403, 404, 413])
def test_client_errors_are_not_retried_and_say_what_the_api_said(code):
    api = Flaky(http_error(code))
    with pytest.raises(RuntimeError, match=str(code)):
        ask_openai(OpenAICompatClient("http://x/v1", "k", opener=api, sleep=lambda s: None))
    assert api.n == 1


@pytest.mark.parametrize("code", [429, 500, 502, 503])
def test_server_errors_are_retried_then_reported_as_throttling(code):
    api = Flaky(*[http_error(code)] * 4)
    with pytest.raises(ThrottlingException, match=str(code)):
        ask_openai(OpenAICompatClient("http://x/v1", "k", opener=api, sleep=lambda s: None))
    assert api.n == 4


@pytest.mark.parametrize("dropped", [urllib.error.URLError("connection reset"), TimeoutError("timed out"), ConnectionResetError("reset")])
def test_a_dropped_connection_is_retried_like_a_503(dropped):
    api = Flaky(dropped, choice({"content": "hi"}))
    assert ask_openai(OpenAICompatClient("http://x/v1", "k", opener=api, sleep=lambda s: None))["output"]["message"]["content"][0]["text"] == "hi"
    api = Flaky(*[dropped] * 4)
    with pytest.raises(ThrottlingException, match="could not be reached"):
        ask_openai(OpenAICompatClient("http://x/v1", "k", opener=api, sleep=lambda s: None))


@pytest.mark.parametrize("after, waited", [("30", 30), ("3600", 60), ("soon", 5), ("0.5", 5), ("Wed, 21 Oct 2026 07:28:00 GMT", 5)])
def test_retry_after_is_obeyed_but_never_for_an_hour(after, waited):
    sleeps = []
    api = Flaky(http_error(429, after), choice({"content": "ok"}))
    ask_openai(OpenAICompatClient("http://x/v1", "k", opener=api, sleep=sleeps.append))
    assert sleeps == [waited]


def test_gemini_drops_and_error_bodies():
    sleeps = []
    api = Flaky(TimeoutError("slow"), gemini_answer("{}"))
    GeminiClient("k", opener=api, sleep=sleeps.append).converse("m", HI, {"temperature": 0, "maxTokens": 9})
    assert sleeps == [5]
    with pytest.raises(ValueError, match="quota"):
        GeminiClient("k", opener=Flaky({"error": {"message": "quota"}}), sleep=lambda s: None).converse(
            "m", HI, {"temperature": 0, "maxTokens": 9})
    with pytest.raises(GeminiThrottle):
        GeminiClient("k", opener=Flaky(*[http_error(503)] * 4), sleep=lambda s: None).converse("m", HI, {"temperature": 0, "maxTokens": 9})


@pytest.mark.parametrize("candidate", [{}, {"finishReason": "SAFETY"}, {"finishReason": "SAFETY", "content": {}},
                                       {"content": {"parts": [{"thought": True, "text": "hmm"}]}}])
def test_gemini_candidate_without_text_ends_as_a_value_error_for_json_prompts(candidate):
    with pytest.raises(ValueError):
        b.merge(GeminiClient("k", opener=GeminiApi({"candidates": [candidate]}), sleep=lambda s: None), "m", [], [], 9.0)


def test_an_empty_model_answer_is_not_cached_for_ever():
    class Store:
        def __init__(self):
            self.saved = {}

        def head(self, key):
            return key in self.saved

        def get_json(self, key):
            return self.saved[key]

        def put_json(self, key, value):
            self.saved[key] = value

    store = Store()
    request = dict(modelId="m", messages=HI, inferenceConfig={})
    CachedClient(reply(""), store).converse(**request)
    assert store.saved == {}
    CachedClient(reply("{}"), store).converse(**request)
    assert len(store.saved) == 1


# --- code that takes what the model said ------------------------------------------------------------------------

def test_live_questions_with_odd_types_are_dropped_or_cleaned():
    state = {}
    live.add(state, [{"kind": "amount", "ingredient": 5, "text_en": "Salt?"}, {"kind": "amount", "text_en": 5},
                     {"kind": [], "text_en": "x"}, {"kind": "amount", "text_en": "  "}, {"kind": "cue", "text_en": "Ready?", "urgency": []}], 0)
    assert [(q["ingredient"], q["text_en"], q["urgency"]) for q in state["questions"]] == [(None, "Salt?", "low"), (None, "Ready?", "low")]


@pytest.mark.parametrize("uses", [5, "rice", None, [None, ""], {"a": 1}])
def test_pantry_variation_with_odd_uses_is_dropped_or_flagged(uses):
    got = pantry.check_variation({"title": "t", "uses": uses}, set())
    assert got is None or got["flagged"]


def test_rescue_pick_with_an_unhashable_id():
    assert rescue.choose({"options": [{"id": ["x"]}, {"id": {"a": 1}}, 5]}, [OPTION])[0]["id"] == "x"


# --- every parsed recipe survives everything that reads it -------------------------------------------------------

BASE = {
    **RECIPE, "notices": ["a"], "mode": "live", "screen_text": [{"t_s": 1, "text": "PONNI"}],
    "ingredients": [
        {"id": "rice", "name": "raw rice", "category": "staple", "local_names": ["arisi"], "role": "body",
         "amount": {"phrase_key": "exact", "min": 1, "max": 1, "unit": "cup", "source": "speech", "quote": "arisi"},
         "substitutes": [{"name": "broken rice", "why": "softer", "for_allergy": False}]},
        {"id": "ghee", "name": "ghee", "category": "fat", "amount": {"phrase": "konjam", "phrase_key": "a_little"}},
        {"id": "salt", "name": "salt", "category": "salt", "amount": {"phrase_key": "to_taste"}}],
    "steps": [{"id": "s1", "text_en": "Cook", "start_s": 0, "end_s": 4, "ingredient_ids": ["rice"], "duration_min": 5,
               "cues": [{"kind": "whistle", "text_en": "3 whistles", "count": 3}]},
              {"id": "s2", "text_en": "Add ghee", "start_s": 4, "end_s": 9, "ingredient_ids": ["ghee", "salt"], "quote": "nei"}],
    "questions": [{"id": "q1", "kind": "amount", "ingredient_id": "ghee", "step_id": "s2", "phase": "live", "text_en": "x"}],
    "dishes": [{"id": "d1", "title": "A", "step_ids": ["s1"], "ingredient_ids": ["rice"]},
               {"id": "d2", "title": "B", "step_ids": ["s2"], "ingredient_ids": []}],
    "prep_ahead": [{"text_en": "Soak", "lead_min": 30, "step_id": "s1"}],
    "variants": [{"name": "less sweet", "why": "kids", "changes": ["less"]}],
}
NASTY = [None, "", "1-2", "abc", -1, 0, 1e308, float("nan"), float("inf"), 10 ** 30, True, [], {}, [None], ["x"], [{}], {"a": 1},
         "💥" * 50, "x" * 10000, 3.5, "exact", "1", [[]], [1, 2]]


def _paths(o, p=()):
    yield p
    for k, v in (o.items() if isinstance(o, dict) else enumerate(o) if isinstance(o, list) else ()):
        yield from _paths(v, p + (k,))


def _mutated(rnd):
    raw = copy.deepcopy(BASE)
    for _ in range(rnd.randint(1, 4)):
        path = rnd.choice([p for p in _paths(raw) if p])
        parent = raw
        for k in path[:-1]:
            parent = parent[k]
        if rnd.random() < .15:
            del parent[path[-1]]
        else:
            parent[path[-1]] = copy.deepcopy(rnd.choice(NASTY))
    return raw


def _read_everywhere(recipe):
    json.dumps(recipe, ensure_ascii=False, allow_nan=False)   # what GET /recipes/{id} sends: NaN would break the browser
    now = datetime.now(timezone.utc)
    shopping_list(scale(recipe, 2))
    scale(recipe, 7)
    for appliance in APPLIANCES:
        convert(recipe, appliance)
    upcoming(backward(recipe, now + timedelta(hours=5)), now)
    schedule([{**d, "id": f"a:{d['id']}"} for d in split(recipe)], now + timedelta(hours=9), [{"name": "A", "beginner": False}], None, now)
    credits.build(recipe, None, "2026-01-01")
    pantry.recipe_names(recipe)


def test_no_mutation_of_a_valid_raw_recipe_can_crash_finalise_or_what_reads_the_result():
    rnd = random.Random(7)
    for _ in range(400):
        raw = _mutated(rnd)
        try:
            _read_everywhere(finalise(raw, [{"start_s": 0, "end_s": 3, "text": "arisi nei"}], {}))
        except Exception:
            print(json.dumps(raw, default=str))
            raise
