"""Accounts and guests: who may change what, the Cognito token checks, guest caps, claiming a guest's recipes."""
import base64
import json
import time

import pytest

from handlers import identity
from handlers.api import handler
from test_api import FakeStore

GUEST_A, GUEST_B = "a" * 32, "b" * 32
POOL, CLIENT = "us-east-1_Pool", "client123"
ISS = "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_Pool"


class Store(FakeStore):
    def __init__(self):
        super().__init__()
        self.counts = {}

    def count(self, key, limit, expires):
        if self.counts.get(key, 0) >= limit:
            return False
        self.counts[key] = self.counts.get(key, 0) + 1
        return True


@pytest.fixture(autouse=True)
def env(monkeypatch):
    for k, v in {"APP_KEY": "secret", "LOCAL_AUTH": "1", "OWNER_EMAIL": "boss@example.com", "COGNITO_POOL_ID": POOL,
                 "COGNITO_CLIENT_ID": CLIENT, "TEXT_MODEL_ID": "m"}.items():
        monkeypatch.setenv(k, v)
    identity._verified.clear()


def jwt(**claims):
    body = {"client_id": CLIENT, "iss": ISS, "token_use": "access", "exp": time.time() + 3600, **claims}
    part = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    return f"{part({'alg': 'RS256'})}.{part(body)}.sig"


def call(store, route, body=None, rid=None, **headers):
    event = {"routeKey": route, "headers": headers, "body": json.dumps(body) if body is not None else None,
             "pathParameters": {"id": rid} if rid else None}
    r = handler(event, None, store=store)
    return r["statusCode"], json.loads(r["body"])


def guest(g=GUEST_A):
    return {"x-guest-id": g}


GOOD = {"consent": True, "filename": "pongal.mov", "size": 1000}


def test_guest_can_add_recipes_but_not_change_the_owners():
    store = Store()
    mine = call(store, "POST /recipes", GOOD, **guest())[1]["id"]
    assert store.recipes[mine]["owner"] == f"guest:{GUEST_A}"
    store.recipes["old"] = {"status": "READY", "stage": "", "recipe": None, "upload_key": "k"}   # before accounts: the owner's
    for route in ("POST /recipes/{id}/process", "POST /recipes/{id}/feedback", "PATCH /recipes/{id}/edits"):
        assert call(store, route, {}, rid="old", **guest()) == (403, {"error": "Only the person who added this recipe can change it"})
    assert call(store, "POST /recipes/{id}/process", rid=mine, **guest())[0] == 409   # allowed in; the video isn't there
    assert call(store, "POST /recipes/{id}/process", rid=mine, **guest(GUEST_B))[0] == 403
    assert call(store, "POST /recipes/{id}/process", rid="old", **{"x-andaaz-key": "secret"})[0] == 409   # owner key


def test_anyone_identified_may_chat_but_a_stranger_may_not():
    store = Store()
    store.recipes["old"] = {"status": "READY", "stage": "", "recipe": None}
    assert call(store, "POST /recipes/{id}/chat", {}, rid="old", **guest())[0] == 400   # past the gates, bad body
    assert call(store, "POST /recipes/{id}/chat", {}, rid="old")[0] == 401


def test_reading_stays_public_and_says_whether_you_can_edit():
    store = Store()
    store.recipes["old"] = {"status": "UPLOADING", "stage": "", "recipe": None}
    assert call(store, "GET /recipes/{id}", rid="old")[1]["canEdit"] is False
    assert call(store, "GET /recipes/{id}", rid="old", **guest())[1]["canEdit"] is False
    assert call(store, "GET /recipes/{id}", rid="old", **{"x-andaaz-key": "secret"})[1]["canEdit"] is True


def test_invalid_bearer_is_rejected_not_treated_as_a_guest():
    store = Store()
    assert call(store, "POST /recipes", GOOD, authorization="Bearer nonsense", **guest())[0] == 401
    store.recipes["old"] = {"status": "UPLOADING", "stage": "", "recipe": None}
    assert call(store, "GET /recipes/{id}", rid="old", authorization="Bearer nonsense")[0] == 200


def test_local_login_works_only_locally(monkeypatch):
    store = Store()
    assert call(store, "POST /recipes", GOOD, authorization="Bearer dev:cook@example.com")[0] == 201
    monkeypatch.delenv("LOCAL_AUTH")
    assert call(store, "POST /recipes", GOOD, authorization="Bearer dev:cook@example.com")[0] == 401


@pytest.fixture
def cognito(monkeypatch):
    calls = []

    def get_user(token):
        calls.append(token)
        return {"Username": "u1", "UserAttributes": [{"Name": "sub", "Value": "sub-1"}, {"Name": "email", "Value": "Boss@Example.com"},
                                                      {"Name": "email_verified", "Value": "true"}]}
    monkeypatch.setattr(identity, "_get_user", get_user)
    return calls


def test_token_from_another_client_pool_or_kind_is_refused_without_asking_cognito(cognito):
    for bad in (jwt(client_id="other"), jwt(iss=ISS + "x"), jwt(token_use="id"), jwt(exp=time.time() - 5), "a.b.c", "x"):
        assert identity.current_user({"headers": {"authorization": f"Bearer {bad}"}}) is None
    assert cognito == []


def test_good_token_is_checked_once_then_cached(cognito):
    token = jwt()
    event = lambda: {"headers": {"authorization": f"Bearer {token}"}}
    first = identity.current_user(event())
    assert first == {"id": "default", "email": "Boss@Example.com", "guest": False}   # the owner's verified email
    identity.current_user(event())
    assert len(cognito) == 1


def test_cache_never_outlives_the_token(cognito, monkeypatch):
    token = jwt(exp=time.time() + 10)
    identity.current_user({"headers": {"authorization": f"Bearer {token}"}})
    assert next(iter(identity._verified.values()))[0] <= time.time() + 10


def test_cache_is_bounded(cognito, monkeypatch):
    monkeypatch.setattr(identity, "CACHE_SIZE", 3)
    for n in range(6):
        identity.current_user({"headers": {"authorization": f"Bearer {jwt(jti=n)}"}})
    assert len(identity._verified) == 3


def test_unverified_email_is_not_the_owner(cognito, monkeypatch):
    monkeypatch.setattr(identity, "_get_user", lambda t: {"Username": "u", "UserAttributes": [
        {"Name": "sub", "Value": "sub-9"}, {"Name": "email", "Value": "boss@example.com"}, {"Name": "email_verified", "Value": "false"}]})
    assert identity.current_user({"headers": {"authorization": f"Bearer {jwt()}"}})["id"] == "sub-9"


def test_cognito_refusal_means_not_signed_in(monkeypatch):
    def refuse(token):
        raise RuntimeError("NotAuthorizedException")
    monkeypatch.setattr(identity, "_get_user", refuse)
    assert identity.current_user({"headers": {"authorization": f"Bearer {jwt()}"}}) is None


def test_guest_upload_caps_are_per_guest_and_shared(monkeypatch):
    store = Store()
    monkeypatch.setenv("GUESTS_DAILY_UPLOADS", "3")
    assert [call(store, "POST /recipes", GOOD, **guest())[0] for _ in range(3)] == [201, 201, 429]   # 2 a day each
    assert call(store, "POST /recipes", GOOD, **guest(GUEST_B))[0] == 201                             # 3rd of 3 for everyone
    assert call(store, "POST /recipes", GOOD, **guest("c" * 32)) == (429, {"error": "Guest limit reached for today. Sign in to keep going."})
    assert call(store, "POST /recipes", GOOD, **{"x-andaaz-key": "secret"})[0] == 201                 # accounts are not capped


def test_guest_call_cap(monkeypatch):
    store = Store()
    store.recipes["old"] = {"status": "READY", "stage": "", "recipe": None}
    monkeypatch.setenv("GUEST_DAILY_CALLS", "2")
    assert [call(store, "POST /recipes/{id}/chat", {}, rid="old", **guest())[0] for _ in range(3)] == [400, 400, 429]
    assert call(store, "POST /recipes/{id}/plan", {}, rid="old", **guest())[0] != 429   # not a costly route


def test_claim_needs_an_account_and_a_good_id():
    store = Store()
    assert call(store, "POST /account/claim-guest", {"guestId": GUEST_A}, **guest())[0] == 401
    assert call(store, "POST /account/claim-guest", {"guestId": "nope"}, authorization="Bearer dev:a@example.com")[0] == 400


def test_only_the_apps_owner_can_offer_samples():
    from handlers.account_routes import _sample

    class Fake:
        def set_sample(self, rid, on):
            self.got = (rid, on)
    store, body = Fake(), '{"sample": true}'
    assert _sample("r", {}, store, {"_user": {"id": "acct-a", "email": "a@x", "guest": False}, "body": body})["statusCode"] == 403
    assert _sample("r", {}, store, {"_user": {"id": "default", "email": "o@x", "guest": False}, "body": body})["statusCode"] == 200
    assert store.got == ("r", True)
    assert _sample("r", {}, store, {"_user": {"id": "default", "email": "o@x", "guest": False}, "body": '{"sample": 1}'})["statusCode"] == 400
