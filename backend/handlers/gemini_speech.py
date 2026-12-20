"""Speech to text with Gemini Transcribe (SPEECH_PROVIDER=gemini): a time for every word, and our kitchen words as a
custom vocabulary. On the one Tamil clip we compared (Dec 20) it was nearly word for word where Whisper was not,
although Tamil is not in its list of languages. Groq's Whisper takes over when it fails and GROQ_API_KEY is set."""
import base64
import json
import os
import time
import urllib.error
import urllib.request

from andaaz import vocabulary
from handlers.models import RateLimiter
from handlers.openai_compat import DAILY, RETRY_WAITS_S, ThrottlingException
from handlers.speech import segments_from_result

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-transcribe-1"
MIME = {"wav": "audio/wav", "webm": "audio/webm", "mp4": "audio/m4a", "ogg": "audio/ogg", "mp3": "audio/mp3"}
MAX_WORDS = 1000   # custom vocabulary
RPM = 10           # Google shows a project's real limit only in AI Studio


def _words() -> list[str]:
    """The cook's words first, then every ingredient name we know, in the three languages."""
    found = [*(w for lang in vocabulary.LANGUAGES for w in vocabulary.FIXED[lang]),
             *(p.replace("-", " ") for lang in vocabulary.LANGUAGES for p in vocabulary.phrases(lang))]
    return list(dict.fromkeys(found))[:MAX_WORDS]


def segments(reply: dict, offset_s: float) -> list[dict]:
    """Sentences in whole-video time from the words' times (start_index and end_index count UTF-8 bytes)."""
    items = []
    for content in (c for step in reply.get("steps") or [] for c in step.get("content") or []):
        text = (content.get("text") or "").encode()
        marks = [a for a in content.get("annotations") or [] if a.get("type") == "word_info" and a.get("start_offset")]
        for a, after in zip(marks, [*marks[1:], None]):
            word = a["text"].strip()
            bare = word.rstrip(".,!?।")   # the full stop may come as part of the word
            items.append({"type": "pronunciation", "start_time": a["start_offset"].rstrip("s"), "end_time": a["end_offset"].rstrip("s"),
                          "alternatives": [{"content": bare or word}]})
            between = text[a["end_index"]:after["start_index"] if after else None].decode(errors="ignore").strip()
            items += [{"type": "punctuation", "alternatives": [{"content": mark}]} for mark in (word[len(bare):] if bare else "") + between]
    return segments_from_result({"results": {"items": items}}, offset_s)


def _ask(store, audio_key: str, offset_s: float, opener, sleep) -> list[dict]:
    audio = store.s3.get_object(Bucket=store.bucket, Key=audio_key)["Body"].read()
    body = {"model": MODEL, "input": [{"type": "audio", "data": base64.b64encode(audio).decode(),
                                       "mime_type": MIME.get(audio_key.rsplit(".", 1)[-1], "audio/wav")}],
            "generation_config": {"transcription_config": {
                "custom_vocabulary": _words(), "mode": {"type": "verbatim", "timestamp_granularities": ["word"]}}}}
    request = urllib.request.Request(URL, data=json.dumps(body).encode(), method="POST", headers={
        "content-type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    limit = RateLimiter(store, "gemini-speech", RPM, sleep=sleep)
    for wait in (*RETRY_WAITS_S, None):
        limit.wait()
        try:
            with opener(request, timeout=180) as response:
                return segments(json.load(response), offset_s)
        except urllib.error.HTTPError as e:
            said = e.read().decode(errors="replace")[:2000]
            if e.code == 429 and DAILY.search(said):
                raise RuntimeError(f"Gemini's speech limit for today is used up: {said[:300]}") from None
            if e.code not in (429, 500, 502, 503):
                raise RuntimeError(f"Gemini speech returned {e.code}: {said[:300]}") from None
            problem = f"returned {e.code}"
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            problem = f"could not be reached ({getattr(e, 'reason', e)})"
        if wait is None:
            raise ThrottlingException(f"Gemini speech {problem} after {len(RETRY_WAITS_S)} retries") from None
        sleep(wait)


def transcribe(store, audio_key: str, offset_s: float, opener=urllib.request.urlopen, sleep=time.sleep) -> list[dict]:
    """A recording in S3 as [{start_s, end_s, text}] in whole-video time."""
    try:
        return _ask(store, audio_key, offset_s, opener, sleep)
    except Exception as e:
        if not os.environ.get("GROQ_API_KEY"):
            raise
        print(f"[speech] Gemini failed, using Groq: {e!r}")
        from handlers import groq
        return groq.transcribe(store, audio_key, offset_s)
