import pytest

from handlers.bedrock import merge, watch_chunk


class StubClient:
    def __init__(self, text, stop="end_turn"):
        self.text, self.stop, self.calls = text, stop, []

    def converse(self, **kwargs):
        self.calls.append(kwargs)
        return {"stopReason": self.stop,
                "output": {"message": {"content": [{"text": self.text}]}}}


def test_truncated_answer_asks_for_a_resplit():
    client = StubClient('{"observations": [{"start_s": 1', stop="max_tokens")
    assert watch_chunk(client, "m", b"mp4", 90.0) == {"observations": [], "resplit": True}


def test_video_bytes_are_sent_inline():
    client = StubClient('{"observations": []}')
    watch_chunk(client, "m", b"mp4-bytes", 90.0)
    content = client.calls[0]["messages"][0]["content"]
    assert content[0]["video"] == {"format": "mp4", "source": {"bytes": b"mp4-bytes"}}


def test_fenced_json_is_read():
    client = StubClient('```json\n{"observations": [{"what": "pours ghee"}]}\n```')
    assert watch_chunk(client, "m", b"", 90.0)["observations"] == [{"what": "pours ghee"}]


def test_merge_takes_duration_from_code_not_the_model():
    client = StubClient('{"title": "Pongal", "duration_s": 99999}')
    assert merge(client, "m", [], [], 360.0)["duration_s"] == 360.0


def test_merge_that_is_cut_off_twice_raises():
    client = StubClient('{"title": "Po', stop="max_tokens")
    with pytest.raises(ValueError, match="cut off"):
        merge(client, "m", [], [], 360.0)
    assert len(client.calls) == 2


class CutOnce(StubClient):
    def converse(self, **kwargs):
        self.stop = "max_tokens" if not self.calls else "end_turn"
        return super().converse(**kwargs)


def test_cut_off_merge_is_retried_shorter_with_a_bigger_budget(monkeypatch):
    monkeypatch.setenv("MERGE_RETRY_MAX_TOKENS", "20000")
    client = CutOnce('{"title": "Pongal"}')
    assert merge(client, "m", [], [], 1800.0)["title"] == "Pongal"
    first, second = client.calls
    assert first["inferenceConfig"]["maxTokens"] == 8000 and second["inferenceConfig"]["maxTokens"] == 20000
    assert "at most 25 steps" in second["messages"][0]["content"][0]["text"]


def test_merge_leaves_empty_observation_fields_out():
    client = StubClient('{"title": "Pongal"}')
    merge(client, "m", [{"start_s": 1, "what": "stirs", "text_seen": [], "sounds": [], "frame_s": None}], [], 60.0)
    assert '{"start_s": 1, "what": "stirs"}' in client.calls[0]["messages"][0]["content"][0]["text"]


def test_text_after_the_json_object_is_ignored():
    client = StubClient('{"observations": [{"start_s": 1, "what": "stirs"}]}\nNote: {done}')
    assert watch_chunk(client, "m", b"mp4", 90.0)["observations"] == [{"start_s": 1, "what": "stirs"}]


def test_observations_sent_as_separate_objects_are_collected():
    client = StubClient('{"start_s": 1, "what": "stirs"}\n{"start_s": 5, "what": "pours"}')
    assert [o["start_s"] for o in watch_chunk(client, "m", b"mp4", 90.0)["observations"]] == [1, 5]
