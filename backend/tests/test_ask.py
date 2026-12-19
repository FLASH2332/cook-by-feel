import json

import pytest

from handlers.api import handler
from test_api import FakeStore


class TaskTimedOut(Exception):
    """Named like boto3's Step Functions error."""


class FakeSfn:
    def __init__(self, error=None):
        self.error, self.sent = error, []

    def send_task_success(self, taskToken, output):
        if self.error:
            raise self.error
        self.sent.append((taskToken, json.loads(output)))


class AskStore(FakeStore):
    def __init__(self):
        super().__init__()
        self.tokens, self.sfn = {}, FakeSfn()
        self.recipes["r1"] = {"status": "ASKING", "stage": "", "ask_links": [{"questionId": "q1", "token": "t1"}],
                              "recipe": {"title": "Pongal", "questions": [
                                  {"id": "q1", "ingredient_id": "ghee", "step_id": None, "text_en": "How much ghee?"}],
                                  "steps": [{"id": "s1", "start_s": 4, "end_s": 9, "ingredient_ids": ["ghee"]}]}}
        self.tokens["t1"] = {"recipe_id": "r1", "question_id": "q1", "task_token": "TT", "status": "open"}

    def get_token(self, token):
        return self.tokens.get(token)

    def set_token(self, token, status, old=None):
        if old and self.tokens[token]["status"] != old:
            return False
        self.tokens[token]["status"] = status
        return True

    def upload_url(self, key):
        return f"https://upload.example/{key}"


@pytest.fixture
def store():
    return AskStore()


def ask(store, route, token="t1", body=None):
    event = {"routeKey": route, "headers": {}, "pathParameters": {"token": token},
             "body": json.dumps(body) if body is not None else None}
    r = handler(event, None, store=store)
    return r["statusCode"], json.loads(r["body"])


def test_first_answer_resumes_the_workflow_once(store):
    assert ask(store, "POST /ask/{token}", body={"text": "rendu spoon"})[0] == 202
    assert ask(store, "POST /ask/{token}", body={"text": "again"})[0] == 409
    assert store.sfn.sent == [("TT", {"id": "r1", "questionId": "q1", "answer": {"text": "rendu spoon"}})]


def test_expired_task_is_409(store):
    store.sfn = FakeSfn(TaskTimedOut("Task Timed Out"))
    assert ask(store, "POST /ask/{token}", body={"text": "konjam"})[0] == 409
    assert store.tokens["t1"]["status"] == "expired"


def test_other_errors_let_her_try_again(store):
    store.sfn = FakeSfn(RuntimeError("network"))
    assert ask(store, "POST /ask/{token}", body={"text": "konjam"})[0] == 500   # JSON error, not a Lambda crash
    assert store.tokens["t1"]["status"] == "open"


@pytest.mark.parametrize("route", ["GET /ask/{token}", "POST /ask/{token}", "POST /ask/{token}/audio"])
def test_unknown_token_is_404(store, route):
    assert ask(store, route, token="nope", body={"text": "x"})[0] == 404


def test_view_shows_the_question_and_its_moment(store):
    status, view = ask(store, "GET /ask/{token}")
    assert status == 200 and view["question"]["id"] == "q1" and view["recipeTitle"] == "Pongal"
    assert (view["start_s"], view["end_s"], view["clipUrl"]) == (4, 9, "https://video.example/r1")


def test_audio_answer_must_be_her_own_upload(store):
    _, up = ask(store, "POST /ask/{token}/audio", body={"type": "audio/webm;codecs=opus"})
    assert up["audioKey"] == "answers/r1/q1.webm"
    assert ask(store, "POST /ask/{token}", body={"audioKey": up["audioKey"]})[0] == 400   # not uploaded yet
    store.objects[up["audioKey"]] = {"size": 10, "etag": "e"}
    assert ask(store, "POST /ask/{token}", body={"audioKey": "uploads/other/source.mp4"})[0] == 400
    assert ask(store, "POST /ask/{token}", body={"audioKey": up["audioKey"]})[0] == 202
    assert store.sfn.sent[0][1]["answer"] == {"audioKey": "answers/r1/q1.webm"}


def test_recipe_lists_ask_links_while_asking(store):
    event = {"routeKey": "GET /recipes/{id}", "headers": {}, "pathParameters": {"id": "r1"}, "body": None}
    body = json.loads(handler(event, None, store=store)["body"])
    assert body["askLinks"] == [{"questionId": "q1", "token": "t1"}]


class TaskStore(AskStore):
    def put_token(self, token, rid, qid, task_token):
        self.tokens[token] = {"recipe_id": rid, "question_id": qid, "task_token": task_token, "status": "open"}

    def update(self, rid, **fields):
        self.recipes[rid].update(fields)


def test_register_makes_a_link_and_apply_uses_the_answer(monkeypatch):
    from handlers import ask as tasks
    store = TaskStore()
    store.recipes["r1"]["recipe"]["questions"][0].update(kind="amount", status="open", answer=None)
    store.recipes["r1"]["recipe"]["ingredients"] = [{"id": "ghee", "category": "fat", "canonical": "ghee",
                                                    "amount": {"min": None, "confirmed": False}}]
    tasks.register({"id": "r1", "questionId": "q1", "taskToken": "TT2"}, store)
    link = store.recipes["r1"]["ask_links"][0]
    assert store.tokens[link["token"]]["task_token"] == "TT2" and len(link["token"]) >= 32
    monkeypatch.setattr(tasks, "_parse", lambda q, words: {"phrase": words, "min": 2, "max": 2, "unit": "tbsp"})
    tasks.apply({"id": "r1", "questionId": "q1", "answer": {"text": "rendu spoon"}}, store)
    recipe = store.recipes["r1"]["recipe"]
    assert recipe["questions"][0]["status"] == "answered"
    assert recipe["ingredients"][0]["amount"] == {"phrase": "rendu spoon", "min": 2, "max": 2, "unit": "tbsp",
                                                  "source": "paati", "confirmed": True, "confidence": 1.0,
                                                  "metric_min": 30, "metric_max": 30, "metric_unit": "ml"}
    tasks.skip({"id": "r1", "questionId": "q1"}, store)   # a late timeout never undoes an answer
    assert recipe["questions"][0]["status"] == "answered"
