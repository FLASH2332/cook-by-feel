import json
import subprocess

import pytest

from handlers.bedrock import merge, watch_chunk
from handlers.openai_compat import OpenAICompatClient, ThrottlingException, video_frames
from tests.test_gemini import FakeApi


def answer(text, finish="stop"):
    return {"choices": [{"finish_reason": finish, "message": {"content": text}}]}


def client(api, key="sk-test"):
    return OpenAICompatClient("http://localhost:11434/v1/", key, opener=api, sleep=lambda s: None)


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    path = tmp_path_factory.mktemp("v") / "clip.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=10:duration=9",
                    "-pix_fmt", "yuv420p", str(path)], check=True)
    return path.read_bytes()


def test_text_request_shape_and_key_header():
    api = FakeApi(answer('{"title": "Pongal", "steps": []}'))
    merge(client(api), "gpt-x", [], [], 60.0)
    request = api.requests[0]
    body = json.loads(request.data)
    assert request.full_url == "http://localhost:11434/v1/chat/completions"
    assert request.get_header("Authorization") == "Bearer sk-test"
    assert body["model"] == "gpt-x" and body["messages"][0]["content"][0]["type"] == "text"


def test_no_key_sends_no_auth_header():
    api = FakeApi(answer("{}"))
    client(api, key="").converse("m", [{"role": "user", "content": [{"text": "hi"}]}], {"temperature": 0, "maxTokens": 9})
    assert api.requests[0].get_header("Authorization") is None


def test_video_becomes_timed_frames(clip):
    frames = video_frames(clip, every_s=3)
    assert [t for t, _ in frames] == [1.5, 4.5, 7.5] and all(f[:2] == b"\xff\xd8" for _, f in frames)
    api = FakeApi(answer('{"observations": []}'))
    watch_chunk(client(api), "vision", clip, 9)
    content = json.loads(api.requests[0].data)["messages"][0]["content"]
    assert sum(p["type"] == "image_url" for p in content) == 3
    assert {"type": "text", "text": "t = 4.5 s"} in content


def test_long_clip_is_spread_over_the_frame_limit(clip):
    assert len(video_frames(clip, every_s=1, limit=4)) <= 4


def test_cut_off_answer_reports_max_tokens(clip):
    assert watch_chunk(client(FakeApi(answer("{", "length"))), "m", clip, 9) == {"observations": [], "resplit": True}


def test_rate_limit_is_retried_then_raises_retryable_error():
    assert merge(client(FakeApi(429, answer('{"steps": []}'))), "m", [], [], 1.0)["duration_s"] == 1.0
    with pytest.raises(ThrottlingException):
        merge(client(FakeApi(429, 429, 429, 429)), "m", [], [], 1.0)


def test_extra_body_is_sent_and_thinking_is_dropped(monkeypatch):
    import handlers.openai_compat as oc
    monkeypatch.setattr(oc, "EXTRA_BODY", {"chat_template_kwargs": {"enable_thinking": False}})
    api = FakeApi(answer('<think>maybe {"x": 1}</think>{"title": "Pongal", "steps": []}'))
    assert merge(client(api), "m", [], [], 1.0)["title"] == "Pongal"
    assert json.loads(api.requests[0].data)["chat_template_kwargs"] == {"enable_thinking": False}


def test_rate_limiter_waits_for_a_free_slot():
    from handlers.models import RateLimiter
    now, slept = [0.0], []

    def sleep(s):
        slept.append(s)
        now[0] += s

    limit = RateLimiter(2, clock=lambda: now[0], sleep=sleep)
    limit.wait(); now[0] = 10; limit.wait()
    assert slept == []
    now[0] = 20
    limit.wait()                       # third call in the window waits until the first is 60 s old
    assert slept == [40] and now[0] == 60


def test_limited_client_only_when_llm_rpm_is_set(monkeypatch):
    import handlers.models as models
    monkeypatch.setattr(models, "_client", lambda: "inner")
    monkeypatch.delenv("MODEL_CACHE", raising=False)
    monkeypatch.delenv("LLM_RPM", raising=False)
    assert models.client() == "inner"
    monkeypatch.setenv("LLM_RPM", "40")
    assert isinstance(models.client(), models.LimitedClient) and models.limiter().per_minute == 40


def test_extra_body_can_arrive_as_base64(monkeypatch):
    import base64 as b64
    import importlib

    import handlers.openai_compat as oc
    monkeypatch.delenv("LLM_EXTRA_BODY", raising=False)
    monkeypatch.setenv("LLM_EXTRA_BODY_B64", b64.b64encode(b'{"chat_template_kwargs": {"enable_thinking": false}}').decode())
    try:
        assert importlib.reload(oc).EXTRA_BODY == {"chat_template_kwargs": {"enable_thinking": False}}
    finally:
        monkeypatch.delenv("LLM_EXTRA_BODY_B64")
        importlib.reload(oc)
