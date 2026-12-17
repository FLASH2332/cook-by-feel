import base64
import io
import json
import urllib.error

import pytest

from handlers.bedrock import merge, watch_chunk
from handlers.gemini import GeminiClient, ThrottlingException


class FakeApi:
    """Stands in for urllib's urlopen: records requests, returns queued replies."""

    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []

    def __call__(self, request, timeout):
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, int):
            raise urllib.error.HTTPError(request.full_url, reply, "nope", {}, io.BytesIO(b"{}"))
        return io.BytesIO(json.dumps(reply).encode())


def answer(text, finish="STOP"):
    return {"candidates": [{"finishReason": finish, "content": {"parts": [{"text": text}]}}]}


def client(api):
    return GeminiClient("test-key", opener=api, sleep=lambda s: None)


def test_video_chunk_is_sent_inline():
    api = FakeApi(answer('{"observations": [{"what": "pours ghee"}]}'))
    result = watch_chunk(client(api), "some-model", b"mp4-bytes", 90.0)
    assert result["observations"] == [{"what": "pours ghee"}]
    parts = json.loads(api.requests[0].data)["contents"][0]["parts"]
    assert parts[0]["inline_data"] == {"mime_type": "video/mp4", "data": base64.b64encode(b"mp4-bytes").decode()}
    assert "90-second clip" in parts[1]["text"]


def test_key_travels_in_a_header_not_the_url():
    api = FakeApi(answer("{}"))
    merge(client(api), "some-model", [], [], 10.0)
    request = api.requests[0]
    assert "test-key" not in request.full_url
    assert request.get_header("X-goog-api-key") == "test-key"
    assert request.full_url.endswith("/models/some-model:generateContent")


def test_truncated_answer_asks_for_a_resplit():
    api = FakeApi(answer('{"observ', finish="MAX_TOKENS"))
    assert watch_chunk(client(api), "m", b"", 90.0)["resplit"] is True


def test_thinking_parts_are_not_part_of_the_answer():
    reply = answer("")
    reply["candidates"][0]["content"]["parts"] = [{"text": "let me {think}", "thought": True}, {"text": '{"title": "Pongal"}'}]
    assert merge(client(FakeApi(reply)), "m", [], [], 10.0)["title"] == "Pongal"


def test_rate_limit_is_retried():
    api = FakeApi(429, 503, answer('{"title": "Pongal"}'))
    assert merge(client(api), "m", [], [], 10.0)["title"] == "Pongal"
    assert len(api.requests) == 3


def test_persistent_rate_limit_raises_a_retryable_error():
    with pytest.raises(ThrottlingException):
        merge(client(FakeApi(429, 429, 429, 429)), "m", [], [], 10.0)


def test_bad_request_is_not_retried():
    api = FakeApi(400)
    with pytest.raises(RuntimeError, match="400"):
        merge(client(api), "m", [], [], 10.0)
    assert len(api.requests) == 1


def test_blocked_response_has_a_readable_error():
    with pytest.raises(ValueError, match="no answer"):
        merge(client(FakeApi({"promptFeedback": {"blockReason": "SAFETY"}})), "m", [], [], 10.0)
