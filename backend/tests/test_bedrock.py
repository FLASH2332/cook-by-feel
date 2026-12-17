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


def test_merge_that_is_cut_off_raises():
    with pytest.raises(ValueError, match="cut off"):
        merge(StubClient('{"title": "Po', stop="max_tokens"), "m", [], [], 360.0)
