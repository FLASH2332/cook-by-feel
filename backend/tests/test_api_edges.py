"""Edge cases of every HTTP route: bodies that are not JSON objects, wrong types, huge or odd values, missing keys.
Whatever the client sends, a route answers with a JSON status below 500 (or a model error as 502/503), never a crash."""
import copy
import json

import pytest

import handlers.api as api
from handlers import assist_routes, pantry_routes, rescue_routes, sous_routes
from handlers.api import handler
from test_api import FakeStore
from andaaz.grounding import finalise

KEY = "secret"
RAW = {
    "id": "r1", "title": "Pongal", "servings": 4, "duration_s": 60,
    "ingredients": [
        {"id": "rice", "name": "rice", "category": "staple",
         "amount": {"phrase_key": "exact", "min": 1, "max": 1, "unit": "cup", "source": "speech"}},
        {"id": "ghee", "name": "ghee", "category": "fat", "amount": {"phrase": "konjam", "phrase_key": "a_little"}}],
    "steps": [{"id": "s1", "text_en": "Cook the rice.", "start_s": 0, "end_s": 30, "ingredient_ids": ["rice"],
               "duration_min": 10, "cues": [{"kind": "whistle", "text_en": "3 whistles", "count": 3}]},
              {"id": "s2", "text_en": "Add ghee.", "start_s": 30, "end_s": 50, "ingredient_ids": ["ghee"]}],
    "prep_ahead": [{"text_en": "Soak the rice", "lead_min": 30, "step_id": "s1"}],
}


def good_recipe():
    return finalise(RAW, [{"start_s": 0, "end_s": 5, "text": "konjam ghee"}], {})


class Store(FakeStore):
    """Just enough of handlers.store.Store for every route, in memory."""

    def __init__(self):
        super().__init__()
        self.units, self.learn, self.tokens, self.invoked, self.notes = {}, {}, {}, [], ([], [])
        self.sfn = self
        self.recipes["r1"] = {"status": "READY", "stage": "", "recipe": good_recipe(), "playback_key": "p", "upload_key": "uploads/r1/source.mp4",
                              "live": "{}", "mode": "upload"}
        self.recipes["live1"] = {"status": "LIVE", "upload_key": "", "stage": "", "recipe": None, "mode": "live", "live": "{}"}
        self.recipes["busy"] = {"status": "PROCESSING", "upload_key": "u", "stage": "Listening", "recipe": None, "chunks_done": 1,
                                "chunks_total": 3}
        self.tokens["tok"] = {"recipe_id": "r1", "question_id": "q1", "task_token": "T", "status": "open"}

    def head(self, key):
        if not key:
            raise ValueError("Invalid length for parameter Key")   # what boto3 does with an empty key
        return super().head(key)

    def claim(self, rid, old="UPLOADING"):
        if self.recipes[rid]["status"] != old:
            return False
        self.recipes[rid]["status"] = "PROCESSING"
        return True

    def start(self, rid, etag=None):
        self.started.append((rid, etag))

    def create_live(self, rid):
        self.recipes[rid] = {"status": "LIVE", "stage": "", "recipe": None, "mode": "live", "live": "{}"}

    def mutate_live(self, rid, change):
        state = json.loads(self.recipes[rid]["live"])
        result = change(state)
        self.recipes[rid]["live"] = json.dumps(state)
        return result, copy.deepcopy(state)

    def mutate_overrides(self, rid, change):
        doc = json.loads(self.recipes[rid].get("overrides") or "{}")
        result = change(doc)
        self.recipes[rid]["overrides"] = json.dumps(doc)
        return result

    def upload_url(self, key):
        return f"https://upload.example/{key}"

    def invoke(self, name, payload):
        self.invoked.append((name, payload))

    def work_notes(self, rid):
        return self.notes

    def url(self, key):
        return f"https://s3.example/{key}"

    def put_bytes(self, key, body, content_type):
        self.objects[key] = {"size": len(body), "etag": "x"}

    def put_json(self, key, value):
        self.objects[key] = {"size": 1, "etag": "x"}

    def get_json(self, key):
        raise KeyError(key)

    def family(self):
        return list(self.units.values())

    def family_accepted(self):
        return {n: m["ml"] for n, m in self.units.items() if m["status"] == "accepted"}

    def propose_family(self, name, ml, source):
        if self.units.get(name, {}).get("status") == "accepted":
            return False
        self.units[name] = {"name": name, "ml": ml, "status": "proposed", "source": source}
        return True

    def update_family(self, name, **fields):
        if name not in self.units:
            return None
        self.units[name].update(fields)
        return self.units[name]

    def learned(self):
        return list(self.learn.values())

    def put_learned(self, adj):
        self.learn[adj["id"]] = adj

    def recipes_list(self):
        return []

    def get_token(self, token):
        return self.tokens.get(token)

    def set_token(self, token, status, old=None):
        if old and self.tokens[token]["status"] != old:
            return False
        self.tokens[token]["status"] = status
        return True

    def send_task_success(self, taskToken, output):
        pass


class Model:
    """A model that answers every prompt with `reply` (text), whatever it is asked."""

    def __init__(self, reply="{}"):
        self.reply = reply

    def converse(self, **request):
        return {"stopReason": "end_turn", "output": {"message": {"role": "assistant", "content": [{"text": self.reply}]}}}


@pytest.fixture(autouse=True)
def env(monkeypatch):
    for k, v in {"APP_KEY": KEY, "TEXT_MODEL_ID": "m", "LIVE_WORKER": "seg", "ANSWER_WORKER": "ans"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(api.__dict__.get("assist_routes", assist_routes), "model_client", lambda: Model())
    for module in (pantry_routes, rescue_routes, sous_routes):
        monkeypatch.setattr(module, "model_client", lambda: Model())
    monkeypatch.setattr(Store, "recipes_list", lambda self: [])


@pytest.fixture
def store():
    return Store()


def call(store, route, body=None, key=KEY, params=None, query=None, raw=None):
    event = {"routeKey": route, "headers": {"x-andaaz-key": key} if key else {},
             "body": raw if raw is not None else json.dumps(body) if body is not None else None,
             "pathParameters": params, "queryStringParameters": query}
    r = handler(event, None, store=store)
    return r["statusCode"], json.loads(r["body"])


ROUTES = {**api.RECIPE_ROUTES, **api.OTHER_ROUTES}
PARAMS = {"id": "r1", "stepId": "s1", "editId": "e1", "token": "tok", "index": "0", "name": "x"}
BODIES = ["", "not json", "[]", "5", "null", '"text"', "true", "{", '{"a": 1}', '{"text": 5, "lang": [], "problem": {}}',
          '{"messages": "x", "tools": 5, "state": []}', '{"crew": "x", "serveAt": 5, "servings": []}']


def params_for(route):
    names = [p[1:-1] for p in route.split(" ", 1)[1].split("/") if p.startswith("{")]
    return {n: PARAMS[n] for n in names} or None


@pytest.mark.parametrize("raw", BODIES)
@pytest.mark.parametrize("route", [r for r in ROUTES if r.startswith(("POST", "PATCH"))])
def test_a_body_that_is_not_what_the_route_wants_is_a_400_never_a_crash(store, route, raw):
    status, body = call(store, route, raw=raw, params=params_for(route))
    assert status < 500 and (status < 400 or "error" in body), (route, raw, status, body)


FUTURE = "2099-01-01T10:00:00+05:30"
VALID = {   # a good body per route; the test below swaps each field for a wrong-typed or extreme value
    "POST /recipes": {"consent": True, "filename": "a.mp4", "size": 1000, "cookName": "Paati"},
    "POST /recipes/{id}/plan": {"servings": 8, "serveAt": FUTURE, "appliance": "pressure_cooker", "festivalId": None},
    "POST /recipes/{id}/together": {"crew": [{"name": "Asha", "beginner": True}], "serveAt": FUTURE, "servings": 6,
                                    "equipment": {"burners": 2, "cookers": 1}, "recipeIds": []},
    "PATCH /recipes/{id}/edits": {"target": "step", "id": "s1", "field": "text_en", "value": "Stir"},
    "POST /recipes/{id}/feedback": {"aspects": ["too_sweet"], "text": "ok"},
    "PATCH /family/learned/{id}": {"status": "accepted", "pct": 5},
    "POST /recipes/{id}/chat": {"text": "How much?", "lang": "en", "stepId": "s1"},
    "POST /recipes/{id}/rescue": {"problem": "too salty", "lang": "en", "stepId": "s1", "allergic": True},
    "POST /recipes/{id}/assist": {"messages": [{"role": "user", "content": [{"text": "hi"}]}], "tools": [], "lang": "en",
                                  "state": {"now": "2099-01-01T10:00:00+05:30", "step_index": 1, "step_count": 2,
                                            "step_id": "s1", "on_step_s": 5, "timers": []}},
    "POST /family": {"name": "my katori", "ml": 150},
    "PATCH /family/{name}": {"status": "accepted", "ml": 120},
    "POST /pantry": {"imageBase64": "/9j/4AAQ"},
    "POST /live": {"consent": True, "cookName": "Paati"},
    "POST /live/{id}/segments": {"index": 1, "type": "video/webm"},
    "POST /live/{id}/answer/audio": {"questionId": "lq1", "type": "audio/webm"},
    "POST /live/{id}/answer": {"questionId": "lq1", "text": "konjam", "audioKey": None},
    "POST /live/{id}/later": {"questionId": "lq1"},
    "POST /ask/{token}/audio": {"type": "audio/webm"},
    "POST /ask/{token}": {"text": "2 spoons", "audioKey": None},
}
WRONG = [None, "", " ", 5, -1, 0, 1e30, 2 ** 70, 1.5, True, [], [None], {}, {"a": 1}, "x" * 5000, "💥", ["x"] * 500, [[]],
         [{"name": 5}], [{}], "../../etc", "NaN"]


@pytest.mark.parametrize("route", VALID)
def test_every_field_of_every_body_survives_wrong_types_and_extremes(store, route):
    live = copy.deepcopy(store.recipes["live1"])
    for field in VALID[route]:
        for wrong in WRONG:
            store.recipes["live1"] = copy.deepcopy(live)
            params = {**params_for(route)} if params_for(route) else None
            if params and "id" in params and route.split()[1].startswith("/live/"):
                params["id"] = "live1"
            body = {**VALID[route], field: wrong}
            status, reply = call(store, route, body, params=params)
            assert status < 500, (route, field, wrong, status, reply)


@pytest.mark.parametrize("route", [r for r in ROUTES if r.startswith(("POST", "PATCH")) and r not in api.KEYLESS_POSTS])
def test_every_mutating_route_needs_the_app_key(store, route):
    for key in (None, "", "wrong", "secret "):
        assert call(store, route, {}, key=key, params=params_for(route))[0] == 401


@pytest.mark.parametrize("route", sorted(api.KEYLESS_POSTS))
def test_keyless_routes_are_only_the_ones_that_have_their_own_token_or_change_nothing(store, route):
    assert route in {"POST /ask/{token}", "POST /ask/{token}/audio", "POST /recipes/{id}/together"}
    assert call(store, route, {}, key=None, params=params_for(route))[0] != 401


@pytest.mark.parametrize("route", [r for r in api.RECIPE_ROUTES if "{id}" in r and not r.startswith(("POST /live", "GET /live"))])
def test_an_unknown_recipe_is_a_404(store, route):
    assert call(store, route, {}, params={**params_for(route), "id": "nope"})[0] == 404


@pytest.mark.parametrize("route", ["GET /recipes/{id}", "POST /recipes/{id}/chat", "POST /recipes/{id}/plan",
                                   "POST /recipes/{id}/together", "POST /recipes/{id}/assist", "POST /recipes/{id}/rescue",
                                   "POST /recipes/{id}/feedback", "PATCH /recipes/{id}/edits",
                                   "GET /recipes/{id}/steps/{stepId}/audio"])
@pytest.mark.parametrize("rid", ["busy", "live1"])
def test_a_recipe_that_is_not_written_yet_is_readable_and_the_rest_say_409(store, route, rid):
    status, body = call(store, route, VALID.get(route, {}), params={**params_for(route), "id": rid})
    assert status == (200 if route == "GET /recipes/{id}" else 409), body
    if status == 200:
        assert body["recipe"] is None and body["status"] in ("PROCESSING", "LIVE") and body["videoUrl"] is None


def test_a_failed_recipe_shows_its_message(store):
    store.recipes["busy"].update(status="FAILED", stage="We could not read this video (ValueError: x). Please try another one.")
    status, body = call(store, "GET /recipes/{id}", params={"id": "busy"})
    assert status == 200 and body["status"] == "FAILED" and "could not read" in body["stage"]


@pytest.mark.parametrize("rid", ["r1", "busy", "live1"])
def test_process_only_works_on_a_fresh_upload(store, rid):
    store.objects["uploads/r1/source.mp4"] = {"size": 5, "etag": "e"}
    assert call(store, "POST /recipes/{id}/process", {}, params={"id": rid})[0] == 409 and store.started == []


@pytest.mark.parametrize("index", ["abc", "-1", "", "1.5", "99999999999999999999", "٣"])
def test_a_segment_index_that_is_not_a_number_is_a_400_or_409(store, index):
    status, body = call(store, "POST /live/{id}/segments/{index}/done", {}, params={"id": "live1", "index": index})
    assert status in (400, 409), body


STATE = VALID["POST /recipes/{id}/assist"]["state"]
TOOL = {"name": "next_step", "description": "go on", "inputSchema": {"json": {"type": "object"}}}
MESSAGES = [[{"role": "user"}], [{"role": "user", "content": "hi"}], [{"role": "user", "content": [5]}],
            [{"role": "user", "content": []}], [{"role": "user", "content": [{"text": 5}]}],
            [{"role": "user", "content": [{"toolResult": {"toolUseId": "x"}}]}],
            [{"role": "assistant", "content": [{"toolUse": {"name": "x"}}]}, {"role": "user", "content": [{"text": "hi"}]}],
            [{"role": "user", "content": [{"text": "hi"}]}] * 41, [{"role": "user", "content": [{"text": "hi" * 50000}]}]]


@pytest.mark.parametrize("messages", MESSAGES)
@pytest.mark.parametrize("tools", [[], [TOOL], [5], [{"name": "x"}], [{**TOOL, "inputSchema": 5}]])
def test_assist_survives_malformed_conversations(store, messages, tools):
    status, body = call(store, "POST /recipes/{id}/assist", {**VALID["POST /recipes/{id}/assist"], "messages": messages,
                                                              "tools": tools}, params={"id": "r1"})
    assert status < 500, body


class Broken(Exception):
    pass


@pytest.mark.parametrize("error, status", [(type("ThrottlingException", (Exception,), {})("429"), 503),
                                           (RuntimeError("Model API returned 401: bad key"), 500), (KeyError("x"), 500)])
def test_a_crash_inside_a_route_is_json_with_a_message(store, monkeypatch, error, status):
    def boom():
        raise error
    monkeypatch.setattr(assist_routes, "model_client", boom)
    code, body = call(store, "POST /recipes/{id}/chat", {"text": "hi"}, params={"id": "r1"})
    assert code == status and body["error"] and "Traceback" not in body["error"]
