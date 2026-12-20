import base64
import io
import json
import wave

from handlers import tts


class Store:
    def __init__(self):
        self.files = {}

    def head(self, key):
        return key in self.files

    def put_bytes(self, key, data, content_type):
        self.files[key] = (data, content_type)

    def url(self, key):
        return f"https://x/{key}"


def answers(*replies):
    asked, left = [], list(replies)

    def opener(request, timeout):
        asked.append(request.full_url)
        reply = left.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(json.dumps(reply).encode())

    return opener, asked


SARVAM = {"audios": [base64.b64encode(b"mp3!").decode()]}
GEMINI = {"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(b"\0\0" * 4).decode()}}]}}]}


def test_sarvam_speaks_and_the_audio_is_reused(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "s")
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    store, (opener, asked) = Store(), answers(SARVAM)
    url = tts.tamil(store, "அடுப்பை அணை", opener)
    assert url.endswith(".mp3") and tts.tamil(store, "அடுப்பை அணை", opener) == url and asked == [tts.SARVAM]


def test_gemini_takes_over_as_a_wav_and_no_keys_means_no_voice(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "s")
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    store, (opener, asked) = Store(), answers(OSError("down"), GEMINI)
    assert tts.tamil(store, "சரி", opener).endswith(".wav") and asked == [tts.SARVAM, tts.GEMINI]
    data, kind = next(iter(store.files.values()))
    assert kind == "audio/wav" and wave.open(io.BytesIO(data)).getnframes() == 4
    monkeypatch.setenv("SARVAM_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    assert tts.tamil(store, "சரி") is None
