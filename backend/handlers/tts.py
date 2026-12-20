"""A Tamil voice (AWS Polly has none): Sarvam's Bulbul when SARVAM_API_KEY is set, else Gemini's TTS with
GEMINI_API_KEY (a handful of free requests a day, so the audio is cached by text). With neither, or when they fail,
the web app uses the phone's own voice."""
import base64
import hashlib
import io
import json
import os
import urllib.request
import wave

SARVAM = "https://api.sarvam.ai/text-to-speech"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-lite-tts:generateContent"
MAX_CHARS = 700


def _post(url: str, headers: dict, body: dict, opener) -> dict:
    request = urllib.request.Request(url, method="POST", data=json.dumps(body).encode(),
                                     headers={"content-type": "application/json", **headers})
    with (opener or urllib.request.urlopen)(request, timeout=20) as response:
        return json.load(response)


def _sarvam(text: str, opener) -> tuple[bytes, str]:
    out = _post(SARVAM, {"api-subscription-key": os.environ["SARVAM_API_KEY"]},
                {"text": text, "language_code": "ta-IN", "model": "bulbul:v3", "speaker": "kavitha",
                 "output_audio_codec": "mp3"}, opener)
    return base64.b64decode(out["audios"][0]), "mp3"


def _gemini(text: str, opener) -> tuple[bytes, str]:
    out = _post(GEMINI, {"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                {"contents": [{"parts": [{"text": text}]}],
                 "generationConfig": {"responseModalities": ["AUDIO"],
                                      "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Kore"}}}}}, opener)
    pcm = base64.b64decode(out["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:   # 16-bit mono at 24 kHz, without a header
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(pcm)
    return buffer.getvalue(), "wav"


def tamil(store, text: str, opener=None) -> str | None:
    """A URL playing `text`, or None when no voice could be had."""
    text = text.strip()[:MAX_CHARS]
    providers = [fn for key, fn in (("SARVAM_API_KEY", _sarvam), ("GEMINI_API_KEY", _gemini)) if os.environ.get(key)]
    if not text or not providers:
        return None
    stem = f"tts/ta/{hashlib.sha256(text.encode()).hexdigest()[:24]}"
    for fn in providers:
        key = f"{stem}-{fn.__name__[1:]}.{'mp3' if fn is _sarvam else 'wav'}"
        if store.head(key):
            return store.url(key)
        try:
            audio, ext = fn(text, opener)
        except Exception as e:
            print(f"[tts] {fn.__name__[1:]} failed: {e!r}")
            continue
        store.put_bytes(key, audio, "audio/mpeg" if ext == "mp3" else "audio/wav")
        return store.url(key)
    return None
