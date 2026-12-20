"""Speech through Groq's Whisper: request shape, times, silence, refusals; and Gemini as the photo provider."""
import io
import json
import urllib.error

import pytest

from handlers import ask, groq, models, pipeline


class Store:
    bucket = "b"

    def __init__(self):
        self.s3 = self

    def get_object(self, Bucket, Key):
        return {"Body": io.BytesIO(b"AUDIO")}

    def count(self, *_):
        return True


def reply(*segments):
    sent = []

    def opener(request, timeout):
        sent.append(request)
        return io.BytesIO(json.dumps({"segments": list(segments)}).encode())
    return opener, sent


SAID = {"start": 1.0, "end": 2.5, "text": " konjam nei ", "no_speech_prob": 0.1, "avg_logprob": -0.3}
NOISE = {"start": 3.0, "end": 4.0, "text": "Thank you.", "no_speech_prob": 0.9, "avg_logprob": -1.5}


@pytest.fixture(autouse=True)
def key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "k")


def test_segments_are_in_whole_video_time_and_silence_is_dropped():
    opener, sent = reply(SAID, NOISE)
    assert groq.transcribe(Store(), "work/r/a.wav", 90, opener=opener) == [{"start_s": 91.0, "end_s": 92.5, "text": "konjam nei"}]
    body = sent[0].data
    assert b"AUDIO" in body and b'filename="a.wav"' in body and b"whisper-large-v3" in body and b"verbose_json" in body
    assert sent[0].get_header("Authorization") == "Bearer k" and "urllib" not in sent[0].get_header("User-agent").lower()


def refuse(code, body):
    def opener(request, timeout):
        raise urllib.error.HTTPError("u", code, "no", {}, io.BytesIO(body))
    return opener


def test_a_busy_minute_is_retried_but_a_used_up_day_is_not():
    slept = []
    with pytest.raises(Exception) as e:
        groq.transcribe(Store(), "a.wav", 0, opener=refuse(429, b"requests per minute"), sleep=slept.append)
    assert type(e.value).__name__ == "ThrottlingException" and len(slept) == len(groq.RETRY_WAITS_S)
    slept.clear()
    with pytest.raises(RuntimeError, match="limit for today"):
        groq.transcribe(Store(), "a.wav", 0, opener=refuse(429, b"audio seconds per day (ASPD)"), sleep=slept.append)
    assert not slept


def test_videos_and_her_answers_both_use_it(monkeypatch):
    monkeypatch.setenv("SPEECH_PROVIDER", "groq")
    monkeypatch.setattr(groq, "transcribe", lambda store, key, offset: [{"start_s": offset, "end_s": offset, "text": key}])
    assert pipeline._listen(Store(), "r", {"audio_key": "a.wav", "start_s": 90, "index": 1})[0]["start_s"] == 90
    assert ask.hear(Store(), "r", "answers/r/q.webm") == "answers/r/q.webm"


def test_gemini_gets_the_video_and_the_main_provider_the_text(monkeypatch):
    from handlers.gemini import GeminiClient
    for k in ("LLM_RPM", "PHOTO_LLM_RPM", "MODEL_CACHE"):
        monkeypatch.delenv(k, raising=False)
    for k, v in {"LLM_PROVIDER": "openai", "LLM_BASE_URL": "https://main/v1", "PHOTO_PROVIDER": "gemini", "GEMINI_API_KEY": "g",
                 "PHOTO_MODEL_ID": "gemini-flash-lite-latest", "PHOTO_LLM_BASE_URL": "https://other/v1"}.items():
        monkeypatch.setenv(k, v)
    c = models.client()
    assert isinstance(c.photo, GeminiClient) and c.photo_model == "gemini-flash-lite-latest"
    assert models.has_pictures([{"role": "user", "content": [{"video": {}}]}])


def test_geminis_used_up_day_is_not_retried():
    from handlers.gemini import GeminiClient
    slept = []
    c = GeminiClient("g", opener=refuse(429, b'"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"'), sleep=slept.append)
    with pytest.raises(RuntimeError, match="limit for today"):
        c.converse(modelId="m", messages=[{"role": "user", "content": [{"text": "hi"}]}], inferenceConfig={"temperature": 0, "maxTokens": 5})
    assert not slept


def test_the_word_list_fits_what_groq_accepts():
    from andaaz import vocabulary
    words = groq._prompt()
    assert 700 < len(words.encode()) <= 896 and set(words.split(", ")) <= set(vocabulary.whisper_prompt().split(", "))
