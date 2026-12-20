import io
import json

import pytest

from andaaz.assist import citations, unsupported_numbers
from handlers import assist_routes
from handlers.api import handler
from handlers.models import CachedClient
from test_api import FakeStore as BaseStore


class Store(BaseStore):
    def __init__(self):
        super().__init__()
        self.units, self.puts, self.notes = {}, {}, ([], [])

    def work_notes(self, rid):
        return self.notes

    def put_bytes(self, key, body, content_type):
        self.objects[key] = {"size": len(body), "etag": "x"}

    def url(self, key):
        return f"https://s3.example/{key}"

    def family(self, user):
        return list(self.units.values())

    def family_accepted(self, user):
        return {n: m["ml"] for n, m in self.units.items() if m["status"] == "accepted"}

    def propose_family(self, user, name, ml, source):
        if self.units.get(name, {}).get("status") == "accepted":
            return False
        self.units[name] = {"name": name, "ml": ml, "status": "proposed", "source": source}
        return True

    def update_family(self, user, name, **fields):
        if name not in self.units:
            return None
        self.units[name].update(fields)
        return self.units[name]

    # For the model cache
    def put_json(self, key, value):
        self.puts[key] = value
        self.objects[key] = {"size": 1, "etag": "x"}

    def get_json(self, key):
        return self.puts[key]


def amount(**kw):
    return {"phrase": None, "phrase_key": None, "count": None, "min": None, "max": None, "unit": None,
            "frame_s": None, "quote": None, "source": "speech", "confirmed": False, "to_taste": False,
            "metric_min": None, "metric_max": None, "metric_unit": None, "confidence": 0.0, **kw}


RECIPE = {
    "id": "r1", "title": "Pongal", "servings": 4, "duration_s": 120.0,
    "ingredients": [{"id": "rice", "name": "rice", "category": "staple",
                     "amount": amount(phrase="2 katori", phrase_key="katori", count=2)},
                    {"id": "ghee", "name": "ghee", "category": "fat",
                     "amount": amount(phrase_key="exact", min=3, max=3, unit="tbsp")}],
    "steps": [{"id": "s1", "text_en": "Wash the rice.", "text_hi": "चावल धो लें।", "text_ta": "அரிசியை கழுவவும்.",
               "start_s": 0.0, "end_s": 30.0, "cues": [{"kind": "look", "text_en": "Water runs clear.",
                                                        "text_hi": "पानी साफ़ हो जाए।", "text_ta": ""}]}],
}


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("APP_KEY", "secret")
    monkeypatch.setenv("TEXT_MODEL_ID", "m")


@pytest.fixture
def store():
    s = Store()
    s.recipes["r1"] = {"status": "READY", "stage": "", "recipe": json.loads(json.dumps(RECIPE))}
    return s


def call(store, route, body=None, path=None, query=None):
    event = {"routeKey": route, "headers": {"x-andaaz-key": "secret"}, "pathParameters": path,
             "queryStringParameters": query, "body": json.dumps(body) if body is not None else None}
    r = handler(event, None, store=store)
    return r["statusCode"], json.loads(r["body"])


class FakeModel:
    def __init__(self, reply):
        self.reply, self.calls = reply, []

    def converse(self, modelId, messages, inferenceConfig):
        self.calls.append(messages)
        return {"stopReason": "end_turn", "output": {"message": {"content": [{"text": json.dumps(self.reply)}]}}}


def chat(store, monkeypatch, reply, **body):
    model = FakeModel(reply)
    monkeypatch.setattr(assist_routes, "model_client", lambda: model)
    return call(store, "POST /recipes/{id}/chat", {"text": "How much rice?", "lang": "en", **body}, {"id": "r1"})


def test_chat_keeps_only_valid_citations(store, monkeypatch):
    status, body = chat(store, monkeypatch, {"answer": "Two katori of rice.", "citations": [
        {"start_s": 10, "end_s": 20}, {"start_s": 50, "end_s": 40}, {"start_s": 200, "end_s": 300},
        {"start_s": 100, "end_s": 500}, {"start_s": 1, "end_s": 2}, {"start_s": 3, "end_s": 4}]})
    assert status == 200 and body["answer"] == "Two katori of rice."
    assert body["citations"] == [{"start_s": 10, "end_s": 20}, {"start_s": 100, "end_s": 120}, {"start_s": 1, "end_s": 2}]
    assert body["safety"] == []


def test_chat_flags_numbers_that_are_not_in_the_recipe(store, monkeypatch):
    store.notes = ([{"start_s": 0, "end_s": 5, "text": "रेंडु katori arisi, 5 minutes"}], [])
    body = chat(store, monkeypatch, {"answer": "Use 2 katori, cook 5 min, then 250 ml water.", "citations": []})[1]
    assert body["safety"] == ["Check before using: 250 is not in the recipe or video."]


def test_chat_on_unknown_step_or_language(store, monkeypatch):
    assert chat(store, monkeypatch, {}, stepId="s9")[0] == 404
    assert chat(store, monkeypatch, {}, lang="fr")[0] == 400


def test_chat_sends_the_step_and_language(store, monkeypatch):
    model = FakeModel({"answer": "हाँ", "citations": []})
    monkeypatch.setattr(assist_routes, "model_client", lambda: model)
    call(store, "POST /recipes/{id}/chat", {"text": "धो लूँ?", "lang": "hi", "stepId": "s1"}, {"id": "r1"})
    prompt = model.calls[0][0]["content"][0]["text"]
    assert "Answer in Hindi" in prompt and "on step s1: Wash the rice." in prompt


def test_number_check_reads_other_scripts_and_fractions():
    recipe = {**RECIPE, "steps": []}
    assert unsupported_numbers("२ katori, ½ tsp", recipe, [{"text": "half 1/2"}], [], "") == []
    assert unsupported_numbers("30 g", recipe, [], [], "") == ["30"]  # 30 is only a video time


def test_citations_need_numbers():
    assert citations([{"start_s": "a", "end_s": 3}, {"end_s": 3}, "x"], 10) == []


def audio(store, lang, step="s1"):
    return call(store, "GET /recipes/{id}/steps/{stepId}/audio", path={"id": "r1", "stepId": step}, query={"lang": lang})


def test_tamil_has_its_own_voice_for_steps_and_replies(store, monkeypatch):
    from handlers import tts
    said = []
    monkeypatch.setattr(tts, "tamil", lambda _, text: said.append(text) or "https://x/ta.mp3")
    assert audio(store, "ta") == (200, {"url": "https://x/ta.mp3"})
    assert call(store, "POST /speak", {"text": "சரி"}) == (200, {"url": "https://x/ta.mp3"}) and said[-1] == "சரி"
    assert call(store, "POST /speak", {"text": "x" * (tts.MAX_CHARS + 1)})[0] == 400


def test_step_audio_is_made_once_and_cached(store, monkeypatch):
    calls = []

    class Polly:
        def synthesize_speech(self, **kw):
            calls.append(kw)
            return {"AudioStream": io.BytesIO(b"mp3")}

    monkeypatch.setattr(assist_routes, "polly", Polly)
    first, second = audio(store, "hi"), audio(store, "hi")
    assert first == second and first[1]["url"].startswith("https://s3.example/tts/r1/s1-hi-")
    assert len(calls) == 1
    assert calls[0] == {"Text": "चावल धो लें। पानी साफ़ हो जाए।", "VoiceId": "Kajal", "Engine": "neural",
                        "LanguageCode": "hi-IN", "OutputFormat": "mp3"}


def rice(store):
    return call(store, "GET /recipes/{id}", path={"id": "r1"})[1]["recipe"]["ingredients"][0]["amount"]


def test_family_measure_applies_only_once_accepted(store):
    assert call(store, "POST /family", {"name": " Katori", "ml": 150})[0] == 201
    assert rice(store)["min"] is None
    call(store, "PATCH /family/{name}", {"status": "accepted"}, {"name": "katori"})
    assert (rice(store)["min"], rice(store)["unit"], rice(store)["source"], rice(store)["metric_max"]) == (300, "ml", "family", 300)
    call(store, "PATCH /family/{name}", {"ml": 200}, {"name": "katori"})
    assert rice(store)["max"] == 400
    call(store, "PATCH /family/{name}", {"status": "rejected"}, {"name": "katori"})
    assert (rice(store)["min"], rice(store)["source"]) == (None, "speech")
    assert call(store, "GET /family")[1] == [{"name": "katori", "ml": 200, "status": "rejected", "source": "cook"}]


def test_a_stored_family_resolution_is_undone_when_rejected(store):
    store.recipes["r1"]["recipe"]["ingredients"][0]["amount"].update(min=300, max=300, unit="ml", source="family")
    assert (rice(store)["min"], rice(store)["source"]) == (None, "video")  # no quote, so it came from the video


@pytest.mark.parametrize("body", [{"name": "katori", "ml": 0}, {"name": "katori", "ml": 2001},
                                  {"name": "katori", "ml": "150"}, {"name": "katori", "ml": True},
                                  {"name": "", "ml": 150}, {"name": "k@tori", "ml": 150}])
def test_invalid_family_measures_are_refused(store, body):
    assert call(store, "POST /family", body)[0] == 400


def test_family_edit_checks(store):
    assert call(store, "PATCH /family/{name}", {"ml": 100}, {"name": "glass"})[0] == 404
    call(store, "POST /family", {"name": "katori", "ml": 150})
    assert call(store, "PATCH /family/{name}", {"ml": -1}, {"name": "katori"})[0] == 400
    assert call(store, "PATCH /family/{name}", {"status": "maybe"}, {"name": "katori"})[0] == 400
    call(store, "PATCH /family/{name}", {"status": "accepted"}, {"name": "katori"})
    assert call(store, "POST /family", {"name": "katori", "ml": 90})[0] == 409


def test_model_cache_replays_without_a_second_call():
    model, store = FakeModel({"answer": "ok"}), Store()
    cached = CachedClient(model, store)
    messages = [{"role": "user", "content": [{"video": {"format": "mp4", "source": {"bytes": b"clip"}}}, {"text": "hi"}]}]
    first = cached.converse(modelId="m", messages=messages, inferenceConfig={"maxTokens": 5, "temperature": 0})
    second = cached.converse(modelId="m", messages=messages, inferenceConfig={"maxTokens": 5, "temperature": 0})
    assert first == second and len(model.calls) == 1
    cached.converse(modelId="m", messages=messages, inferenceConfig={"maxTokens": 6, "temperature": 0})
    assert len(model.calls) == 2
