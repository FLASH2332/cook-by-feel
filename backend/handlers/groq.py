"""Speech to text with Whisper on Groq (SPEECH_PROVIDER=groq): free within its limits, and no Amazon Transcribe needed."""
import json
import os
import time
import urllib.error
import urllib.request
import uuid

from andaaz import vocabulary
from handlers.models import RateLimiter
from handlers.openai_compat import DAILY, RETRY_WAITS_S, ThrottlingException

URL = "https://api.groq.com/openai/v1/audio/transcriptions"
MODEL = "whisper-large-v3"   # better than -turbo at Tamil and Hindi, the same free limits
MAX_PROMPT = 896             # bytes, although Groq says characters (Tamil and Hindi take 3 each); longer is a 400
RPM = 10                     # the free plan; also 100 requests and 2 hours of audio a day


def _form(fields: dict, filename: str, audio: bytes) -> tuple[bytes, str]:
    mark = uuid.uuid4().hex
    parts = [f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items()]
    parts.append(f'--{mark}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                 "Content-Type: application/octet-stream\r\n\r\n".encode() + audio + b"\r\n")
    return b"".join(parts) + f"--{mark}--\r\n".encode(), f"multipart/form-data; boundary={mark}"


def _prompt() -> str:
    """The cook's kitchen words, whole words only, within the length Groq accepts."""
    words = vocabulary.whisper_prompt().encode()
    return (words if len(words) <= MAX_PROMPT else words[:MAX_PROMPT].rsplit(b", ", 1)[0]).decode()


def _speech(segment: dict) -> bool:
    """Whisper writes text for silence and sizzling; its own two scores tell (its default rule)."""
    return bool(segment["text"].strip()) and not (segment.get("no_speech_prob", 0) > 0.6 and segment.get("avg_logprob", 0) < -1)


def transcribe(store, audio_key: str, offset_s: float, opener=urllib.request.urlopen, sleep=time.sleep) -> list[dict]:
    """A recording in S3 as [{start_s, end_s, text}] in whole-video time."""
    audio = store.s3.get_object(Bucket=store.bucket, Key=audio_key)["Body"].read()
    body, kind = _form({"model": MODEL, "response_format": "verbose_json", "temperature": "0",
                        "prompt": _prompt()}, audio_key.rsplit("/", 1)[-1], audio)
    request = urllib.request.Request(URL, data=body, method="POST", headers={
        "authorization": f"Bearer {os.environ['GROQ_API_KEY']}", "content-type": kind,
        "user-agent": "Andaaz/0.1"})   # Python's default one is refused
    limit = RateLimiter(store, "groq", RPM, sleep=sleep)
    for wait in (*RETRY_WAITS_S, None):
        limit.wait()
        after = 0.0
        try:
            with opener(request, timeout=120) as response:
                found = json.load(response).get("segments") or []
            return [{"start_s": round(s["start"] + offset_s, 2), "end_s": round(s["end"] + offset_s, 2), "text": s["text"].strip()}
                    for s in found if _speech(s)]
        except urllib.error.HTTPError as e:
            said = e.read().decode(errors="replace")[:500]
            if e.code == 429 and DAILY.search(said):
                raise RuntimeError(f"The speech limit for today is used up: {said}") from None
            if e.code not in (429, 500, 502, 503):
                raise RuntimeError(f"Speech API returned {e.code}: {said}") from None
            problem, given = f"returned {e.code}", (e.headers.get("retry-after") or "") if e.headers else ""
            after = min(float(given), 60) if given.replace(".", "", 1).isdigit() else 0.0
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            problem = f"could not be reached ({getattr(e, 'reason', e)})"
        if wait is None:
            raise ThrottlingException(f"Speech API {problem} after {len(RETRY_WAITS_S)} retries") from None
        sleep(max(wait, after))
