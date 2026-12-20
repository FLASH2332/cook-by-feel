import io
import json
import urllib.error
import urllib.parse

import pytest

from andaaz import references
from handlers.api import handler

COMMONS = {"query": {"pages": [
    {"title": "File:Uruli 2.jpg", "index": 2, "imageinfo": [{
        "thumburl": "https://upload.wikimedia.org/thumb/u2.jpg", "descriptionurl": "https://commons.wikimedia.org/wiki/File:Uruli_2.jpg",
        "extmetadata": {"LicenseShortName": {"value": "CC BY-SA 4.0"},
                        "Artist": {"value": '<a href="//commons.wikimedia.org/wiki/User:Ravi">Ravi &amp; Co</a>'}}}]},
    {"title": "File:Brass uruli.jpg", "index": 1, "imageinfo": [{
        "thumburl": "https://upload.wikimedia.org/thumb/u1.jpg", "descriptionurl": "https://commons.wikimedia.org/wiki/File:Brass_uruli.jpg",
        "extmetadata": {"ObjectName": {"value": "Brass uruli"}, "LicenseShortName": {"value": "Public domain"}}}]},
    {"title": "File:Broken.svg", "index": 3, "imageinfo": [{"descriptionurl": "x"}]},
]}}


class FakeOpener:
    def __init__(self):
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        return io.BytesIO(json.dumps(COMMONS).encode())


class FakeStore:
    def __init__(self):
        self.objects = {}

    def head(self, key):
        return {"size": 1} if key in self.objects else None

    def get_json(self, key):
        return self.objects[key]

    def put_json(self, key, value):
        self.objects[key] = value


@pytest.fixture
def opener(monkeypatch):
    fake = FakeOpener()
    monkeypatch.setattr(references.urllib.request, "urlopen", fake)
    return fake


def get(store, **params):
    r = handler({"routeKey": "GET /references", "queryStringParameters": params or None, "headers": {}}, None, store=store)
    return r["statusCode"], json.loads(r["body"])


def test_commons_results_with_attribution_in_search_order(opener):
    status, body = get(FakeStore(), q="brass uruli", kind="utensil")
    assert status == 200
    assert body == [
        {"title": "Brass uruli", "thumb": "https://upload.wikimedia.org/thumb/u1.jpg",
         "url": "https://commons.wikimedia.org/wiki/File:Brass_uruli.jpg", "license": "Public domain", "author": "unknown"},
        {"title": "Uruli 2.jpg", "thumb": "https://upload.wikimedia.org/thumb/u2.jpg",
         "url": "https://commons.wikimedia.org/wiki/File:Uruli_2.jpg", "license": "CC BY-SA 4.0", "author": "Ravi & Co"}]
    request = opener.requests[1]   # the first one asks Wikipedia for the page of that name
    assert request.get_header("User-agent") == references.USER_AGENT
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request.full_url).query))
    assert query["gsrsearch"] == 'brass uruli deepcat:"Kitchenware" filetype:bitmap' and query["gsrnamespace"] == "6"


def test_results_are_cached_per_name_and_kind(opener):
    store = FakeStore()
    get(store, q="Brass Uruli", kind="utensil")
    get(store, q=" brass uruli ", kind="utensil")
    assert len(opener.requests) == 2   # Wikipedia, then Commons
    assert all(k.startswith("cache/refs/") for k in store.objects)
    get(store, q="brass uruli", kind="ingredient")
    assert len(opener.requests) == 4


@pytest.mark.parametrize("params", [{}, {"q": "x" * 61}, {"q": "ghee", "kind": "brand"}])
def test_bad_requests(params):
    assert get(FakeStore(), **params)[0] == 400


def test_commons_down_is_502(monkeypatch):
    def down(request, timeout):
        raise OSError("blocked")
    monkeypatch.setattr(references.urllib.request, "urlopen", down)
    assert get(FakeStore(), q="ghee")[0] == 502


RECIPE = {"utensils": [{"name": "Brass uruli"}, {"name": "ladle"}],
          "ingredients": [{"name": "jaggery", "category": "sweetener"}, {"name": "water", "category": "liquid"},
                          {"name": "Salt", "category": "salt"}, {"name": "rice", "category": "staple"},
                          {"name": "brass uruli", "category": "staple"}]}


def test_prefetch_is_off_by_default(opener):
    assert references.prefetch(RECIPE, FakeStore()) == {}
    assert opener.requests == []


def test_prefetch_skips_everyday_things_and_failures(monkeypatch):
    monkeypatch.setenv("PREFETCH_REFERENCES", "on")
    asked = []

    def flaky(request, timeout):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request.full_url).query)).get("gsrsearch", "")
        asked.append(q)
        if q.startswith("jaggery"):
            raise OSError("timeout")
        return io.BytesIO(json.dumps(COMMONS).encode())

    out = references.prefetch(RECIPE, FakeStore(), opener=flaky)
    assert [q for q in asked if "filetype" in q] == [
        'Brass uruli deepcat:"Kitchenware" filetype:bitmap', 'jaggery deepcat:"Food ingredients" filetype:bitmap']  # then Wikipedia as a fallback
    assert list(out) == ["brass uruli"] and len(out["brass uruli"]) == 2


def test_a_pan_is_looked_up_among_kitchenware_and_never_by_a_word_with_many_meanings():
    asked = []

    def nothing(request, timeout):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(request.full_url).query))
        asked.append(q.get("gsrsearch") or q["titles"])
        return io.BytesIO(json.dumps({"query": {"pages": [
            {"title": "Pan", "pageprops": {"disambiguation": ""}, "thumbnail": {"source": "god.jpg"}}]}}).encode())

    assert references.find("small tadka pan", "utensil", nothing) == []
    shelf = ' deepcat:"Kitchenware" filetype:bitmap'
    assert asked == ["small tadka pan|tadka pan|frying pan", "small tadka pan" + shelf, "tadka pan" + shelf, "frying pan" + shelf]
    assert references.variants("pan")[0] == "frying pan"


def test_a_busy_wikimedia_is_asked_once_more(monkeypatch):
    waits = []
    monkeypatch.setattr(references.time, "sleep", waits.append)

    def busy_once(request, timeout):
        if not waits:
            raise urllib.error.HTTPError(request.full_url, 429, "Too Many Requests", {}, None)
        return io.BytesIO(json.dumps(COMMONS).encode())

    assert len(references.fetch("uruli", busy_once)) == 2 and waits == [references.BUSY_WAIT_S]
