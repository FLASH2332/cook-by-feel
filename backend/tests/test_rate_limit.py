"""One requests-per-minute limit per provider, shared by every Lambda, with room kept for the person waiting."""
import io
import urllib.error

import pytest

from handlers import models, openai_compat

ASK = {"messages": [{"role": "user", "content": [{"text": "hi"}]}], "inferenceConfig": {"temperature": 0, "maxTokens": 5}}


class Counter:
    """Store.count in memory, shared like the DynamoDB table."""

    def __init__(self):
        self.n = {}

    def count(self, key, limit, expires):
        if self.n.get(key, 0) >= limit:
            return False
        self.n[key] = self.n.get(key, 0) + 1
        return True


def limiter(store, now, rpm=10, name="nvidia"):
    slept = []

    def sleep(s):
        slept.append(s)
        now[0] += s
    return models.RateLimiter(store, name, rpm, clock=lambda: now[0], sleep=sleep), slept


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for k in ("LLM_RPM", "PHOTO_LLM_RPM", "LLM_RETRY_WAITS", "MODEL_CACHE", "PHOTO_LLM_BASE_URL"):
        monkeypatch.delenv(k, raising=False)


def test_two_lambdas_share_one_limit_and_background_work_leaves_room(monkeypatch):
    store, now = Counter(), [600.0]
    (one, slept1), (two, slept2) = limiter(store, now), limiter(store, now)
    for n in range(7):
        (one if n % 2 else two).wait()
    assert not slept1 and not slept2           # 7 of 10 a minute for work nobody waits for
    monkeypatch.setenv("LLM_RETRY_WAITS", "2")
    for _ in range(3):
        one.wait()                              # the sous-chef still gets the last 3
    monkeypatch.delenv("LLM_RETRY_WAITS")
    two.wait()
    assert slept2 == [60.0] and now[0] == 660.0  # background waits for the next minute


def test_a_person_hears_busy_instead_of_waiting_out_the_minute(monkeypatch):
    monkeypatch.setenv("LLM_RETRY_WAITS", "2")
    now = [600.0]
    limit, slept = limiter(Counter(), now, rpm=1)
    limit.wait()
    with pytest.raises(Exception) as e:
        limit.wait()
    assert type(e.value).__name__ == "ThrottlingException" and not slept
    now[0] = 655.0
    limit.wait()                                # only 5 s to the next minute: worth waiting
    assert slept == [5.0]


def test_a_broken_counter_never_blocks_an_answer():
    class Broken:
        def count(self, *_):
            raise RuntimeError("table gone")
    limiter(Broken(), [0.0])[0].wait()


def setup(monkeypatch, photo_url, **env):
    for k, v in {"LLM_PROVIDER": "openai", "LLM_BASE_URL": "https://nvidia/v1", "LLM_RPM": "40", "PHOTO_LLM_BASE_URL": photo_url,
                 "PHOTO_MODEL_ID": "eyes", **env}.items():
        monkeypatch.setenv(k, v)
    store = Counter()
    c = models.client(store)
    for inner in (c.main, c.photo):
        inner.opener = lambda request, timeout: io.BytesIO(b'{"choices": [{"message": {"content": "ok"}}]}')
    photo = {**ASK, "messages": [{"role": "user", "content": [{"image": {"format": "jpeg", "source": {"bytes": b"x"}}}]}]}
    c.converse(modelId="text", **ASK)
    c.converse(modelId="sous", **ASK)
    c.converse(modelId="text", **photo)
    return {k.split("#")[1]: n for k, n in store.n.items()}


def test_all_models_of_a_provider_count_together_and_photos_apart(monkeypatch):
    assert setup(monkeypatch, "https://openrouter/v1", PHOTO_LLM_RPM="20") == {"nvidia": 2, "openrouter": 1}


def test_photos_at_the_same_provider_share_its_limit(monkeypatch):
    assert sum(setup(monkeypatch, "https://nvidia/v1").values()) == 3


def test_retries_are_counted_and_a_used_up_day_is_not_retried():
    counted, slept = [], []

    def refuse(code, body):
        def opener(request, timeout):
            raise urllib.error.HTTPError("u", code, "no", {}, io.BytesIO(body))
        return opener
    c = openai_compat.OpenAICompatClient("https://x", opener=refuse(429, b"slow down"), sleep=slept.append)
    c.before = lambda: counted.append(1)
    with pytest.raises(Exception):
        c.converse(modelId="m", **ASK)
    assert len(counted) == len(openai_compat.RETRY_WAITS_S) + 1
    counted.clear()
    c.opener = refuse(429, b'{"error": {"message": "Rate limit exceeded: free-models-per-day"}}')
    with pytest.raises(RuntimeError, match="limit for today is used up"):
        c.converse(modelId="m", **ASK)
    assert len(counted) == 1
