"""Gemini Transcribe: sentences from word times (byte offsets, Tamil), the vocabulary, and Groq as the backup."""
import io
import json
import urllib.error

import pytest

from handlers import gemini_speech, groq
from test_groq import Store, refuse

TEXT = "நெய் சேர்த்து விடுங்க. Now stir."
WORDS = [("நெய்", 1.0, 1.4), ("சேர்த்து", 1.5, 2.0), ("விடுங்க", 2.1, 2.6), ("Now", 3.0, 3.2), ("stir", 3.3, 3.6)]


def reply():
    marks, raw, at = [], TEXT.encode(), 0
    for w, a, b in WORDS:
        at = raw.index(w.encode(), at)
        marks.append({"type": "word_info", "text": w, "start_index": at, "end_index": at + len(w.encode()),
                      "start_offset": f"{a}s", "end_offset": f"{b}s"})
        at += len(w.encode())
    return {"steps": [{"content": [{"text": TEXT, "annotations": marks}]}]}


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)


def test_words_become_sentences_in_whole_video_time():
    sent = []

    def opener(request, timeout):
        sent.append(json.loads(request.data))
        return io.BytesIO(json.dumps(reply()).encode())
    assert gemini_speech.transcribe(Store(), "answers/r/q.webm", 90, opener=opener) == [
        {"start_s": 91.0, "end_s": 92.6, "text": "நெய் சேர்த்து விடுங்க."}, {"start_s": 93.0, "end_s": 93.6, "text": "Now stir."}]
    words = sent[0]["generation_config"]["transcription_config"]["custom_vocabulary"]
    assert sent[0]["input"][0]["mime_type"] == "audio/webm" and "vellam" in words and len(words) == len(set(words)) <= 1000


def test_a_full_stop_inside_the_word_also_ends_the_sentence():
    mark = lambda w, n: {"type": "word_info", "text": w, "start_index": n, "end_index": n + len(w), "start_offset": f"{n}s", "end_offset": f"{n + 1}s"}
    said = {"steps": [{"content": [{"text": "Stir. Serve.", "annotations": [mark("Stir.", 0), mark("Serve.", 6)]}]}]}
    assert [s["text"] for s in gemini_speech.segments(said, 0)] == ["Stir.", "Serve."]


def test_silence_is_no_segments():
    assert gemini_speech.segments({"steps": [{"content": [{"text": ""}]}]}, 0) == [] == gemini_speech.segments({}, 0)


def test_groq_takes_over_only_when_there_is_a_key(monkeypatch):
    used_up = refuse(429, b"GenerateRequestsPerDayPerProjectPerModel-FreeTier")
    with pytest.raises(RuntimeError, match="used up"):
        gemini_speech.transcribe(Store(), "a.wav", 0, opener=used_up)
    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setattr(groq, "transcribe", lambda store, key, offset: [{"text": "from groq"}])
    assert gemini_speech.transcribe(Store(), "a.wav", 0, opener=used_up) == [{"text": "from groq"}]
