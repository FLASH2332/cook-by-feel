import json

import pytest

from handlers.api import handler


class FakeStore:
    def __init__(self):
        self.recipes, self.objects, self.started, self.cache = {}, {}, [], {}

    def create(self, rid, filename):
        self.recipes[rid] = {"status": "UPLOADING", "stage": "", "recipe": None, "upload_key": f"uploads/{rid}/{filename}"}
        return f"https://upload.example/{rid}"

    def get(self, rid):
        return self.recipes.get(rid)

    def head(self, key):
        return self.objects.get(key)

    def claim(self, rid):
        if self.recipes[rid]["status"] != "UPLOADING":
            return False
        self.recipes[rid]["status"] = "PROCESSING"
        return True

    def reuse_cached(self, rid, etag):
        if etag in self.cache:
            self.recipes[rid].update(status="READY", recipe=self.cache[etag])
            return True
        return False

    def start(self, rid, etag):
        self.started.append((rid, etag))

    def video_url(self, rid):
        return f"https://video.example/{rid}"

    def learned(self):
        return []


@pytest.fixture(autouse=True)
def app_key(monkeypatch):
    monkeypatch.setenv("APP_KEY", "secret")


@pytest.fixture
def store():
    return FakeStore()


def call(store, route, body=None, key="secret", rid=None):
    event = {"routeKey": route, "headers": {"x-andaaz-key": key} if key else {},
             "body": json.dumps(body) if body is not None else None,
             "pathParameters": {"id": rid} if rid else None}
    r = handler(event, None, store=store)
    return r["statusCode"], json.loads(r["body"])


GOOD = {"consent": True, "filename": "pongal.mov", "size": 1000}


def created(store, size=1000, etag="abc"):
    rid = call(store, "POST /recipes", GOOD)[1]["id"]
    store.objects[store.recipes[rid]["upload_key"]] = {"size": size, "etag": etag}
    return rid


def test_create_returns_id_and_upload_url(store):
    status, body = call(store, "POST /recipes", GOOD)
    assert status == 201 and body["uploadUrl"].endswith(body["id"])


@pytest.mark.parametrize("patch", [{"consent": False}, {"consent": None}, {"size": 600 * 1024 * 1024},
                                   {"size": "big"}, {"filename": "notes.txt"}])
def test_bad_upload_requests_are_refused(store, patch):
    assert call(store, "POST /recipes", {**GOOD, **patch})[0] == 400


@pytest.mark.parametrize("key", [None, "wrong"])
def test_app_key_is_required(store, key):
    assert call(store, "POST /recipes", GOOD, key=key)[0] == 401


def test_filename_cannot_escape_its_folder(store):
    rid = call(store, "POST /recipes", {**GOOD, "filename": "../../evil.mp4"})[1]["id"]
    assert store.recipes[rid]["upload_key"] == f"uploads/{rid}/source.mp4"


def test_unknown_recipe_is_404(store):
    assert call(store, "GET /recipes/{id}", key=None, rid="nope")[0] == 404


def test_process_starts_the_workflow_once(store):
    rid = created(store)
    assert call(store, "POST /recipes/{id}/process", rid=rid)[0] == 202
    assert call(store, "POST /recipes/{id}/process", rid=rid)[0] == 409
    assert store.started == [(rid, "abc")]


def test_process_before_the_upload_finished(store):
    rid = call(store, "POST /recipes", GOOD)[1]["id"]
    assert call(store, "POST /recipes/{id}/process", rid=rid)[0] == 409


def test_process_checks_the_real_size(store):
    rid = created(store, size=600 * 1024 * 1024)
    assert call(store, "POST /recipes/{id}/process", rid=rid)[0] == 400


def test_same_video_is_not_processed_twice(store):
    store.cache["abc"] = {"title": "Pongal"}
    rid = created(store)
    assert call(store, "POST /recipes/{id}/process", rid=rid)[0] == 202
    assert store.started == []
    assert call(store, "GET /recipes/{id}", rid=rid)[1]["recipe"] == {"title": "Pongal"}


def test_video_url_only_once_ready(store):
    rid = created(store)
    assert call(store, "GET /recipes/{id}", rid=rid)[1]["videoUrl"] is None
    store.recipes[rid]["status"] = "READY"
    assert call(store, "GET /recipes/{id}", rid=rid)[1]["videoUrl"] == f"https://video.example/{rid}"
