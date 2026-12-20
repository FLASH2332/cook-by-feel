"""The model client every handler uses: Gemini by default, Bedrock when LLM_PROVIDER=bedrock, any
OpenAI-compatible API (OpenAI, OpenRouter, Groq, Ollama, ...) when LLM_PROVIDER=openai.

All expose boto3's bedrock-runtime `converse(modelId, messages, inferenceConfig[, system, toolConfig])` shape:
Bedrock Converse messages, content blocks and tool calls (toolUse / toolResult) are the one internal format.
With MODEL_CACHE=on, answers are kept in S3 and replayed, so a repeat run makes no model calls.
"""
import hashlib
import json
import os
import time
from urllib.parse import urlsplit


def _plain(value):
    """Messages as JSON-able data; video bytes become their hash, so the key stays small."""
    if isinstance(value, bytes):
        return {"sha256": hashlib.sha256(value).hexdigest()}
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def cache_key(modelId: str, messages: list, inferenceConfig: dict, extra: dict | None = None) -> str:
    request = json.dumps(_plain([modelId, messages, inferenceConfig, *([extra] if extra else [])]), sort_keys=True,
                         ensure_ascii=False)
    return f"cache/model/{hashlib.sha256(request.encode()).hexdigest()}.json"


class RateLimiter:
    """At most `per_minute` calls a minute to one provider, counted together by every Lambda (an atomic DynamoDB
    counter per minute; local mode the same, on moto). Work nobody is waiting for (reading videos, writing recipes)
    stops at 70 %, so the sous-chef always has room. A person waits at most MAX_WAIT_S, then hears "busy, try again".
    shortcut: fixed minutes, so two bursts can meet at the turn of a minute; the provider's 429 is then retried."""

    BACKGROUND, MAX_WAIT_S = 0.7, 8

    def __init__(self, store, name: str, per_minute: int, clock=time.time, sleep=time.sleep):
        self.store, self.name, self.per_minute, self.clock, self.sleep = store, name, per_minute, clock, sleep

    def wait(self) -> None:
        waiting = bool(os.environ.get("LLM_RETRY_WAITS"))   # set on the function that answers people (template.yaml)
        limit = self.per_minute if waiting else max(1, int(self.per_minute * self.BACKGROUND))
        while True:
            now = self.clock()
            try:
                if self.store.count(f"rpm#{self.name}#{int(now // 60)}", limit, int(now) + 600):
                    return
            except Exception as e:   # the counter must never be the reason there is no answer
                print(f"[rate limit] not counted: {e!r}")
                return
            pause = 60 - now % 60
            if waiting and pause > self.MAX_WAIT_S:
                from handlers.openai_compat import ThrottlingException
                raise ThrottlingException(f"{self.name}: {self.per_minute} requests a minute are used up")
            self.sleep(pause)


class LimitedClient:
    def __init__(self, inner, limit: RateLimiter):
        self.inner, self.limit = inner, limit

    def converse(self, **request) -> dict:
        self.limit.wait()
        return self.inner.converse(**request)


class CachedClient:
    def __init__(self, inner, store):
        self.inner, self.store = inner, store

    def converse(self, modelId: str, messages: list, inferenceConfig: dict, **extra) -> dict:
        key = cache_key(modelId, messages, inferenceConfig, extra)
        if self.store.head(key):
            return self.store.get_json(key)
        response = self.inner.converse(modelId=modelId, messages=messages, inferenceConfig=inferenceConfig, **extra)
        blocks = response["output"]["message"]["content"]
        if any(b.get("text", "").strip() or "toolUse" in b for b in blocks):   # an empty reply would be replayed for ever
            self.store.put_json(key, {"stopReason": response["stopReason"], "output": response["output"]})
        return response


def _client():
    if os.environ.get("LLM_PROVIDER") == "openai":
        from handlers.openai_compat import OpenAICompatClient
        return OpenAICompatClient(os.environ["LLM_BASE_URL"], os.environ.get("LLM_API_KEY", ""))   # counts itself
    if os.environ.get("LLM_PROVIDER") == "gemini":
        from handlers.gemini import GeminiClient
        return GeminiClient(os.environ["GEMINI_API_KEY"])
    import boto3
    from botocore.config import Config
    return boto3.client("bedrock-runtime", region_name=os.environ["BEDROCK_REGION"],
                        config=Config(read_timeout=300, retries={"max_attempts": 4, "mode": "adaptive"}))


def has_pictures(messages: list) -> bool:
    return any("image" in block or "video" in block for m in messages for block in m["content"])


class PhotoRouter:
    """Requests with pictures (video frames, pantry and dish photos) go to the photo provider, the rest to the main one."""

    def __init__(self, main, photo, photo_model: str):
        self.main, self.photo, self.photo_model = main, photo, photo_model

    def converse(self, modelId: str, messages: list, **rest) -> dict:
        if has_pictures(messages):
            return self.photo.converse(modelId=self.photo_model, messages=messages, **rest)
        return self.main.converse(modelId=modelId, messages=messages, **rest)


def _limited(inner, store, name: str, rpm: str | None):
    """`inner` with the provider's requests-per-minute limit, if one is set. The OpenAI-style client counts its
    retries too; the others are counted once per call."""
    if not int(rpm or 0):
        return inner
    limit = RateLimiter(store, name, int(rpm))
    if hasattr(inner, "before"):
        inner.before = limit.wait
        return inner
    return LimitedClient(inner, limit)


def client(store=None):
    env, cached = os.environ, os.environ.get("MODEL_CACHE") == "on"
    if store is None and (cached or env.get("LLM_RPM") or env.get("PHOTO_LLM_RPM")):
        from handlers.store import Store
        store = Store()
    keep = lambda inner: CachedClient(inner, store) if cached else inner  # noqa: E731  cache hits are not counted
    name = urlsplit(env.get("LLM_BASE_URL", "")).netloc if env.get("LLM_PROVIDER") == "openai" else env.get("LLM_PROVIDER") or "bedrock"
    main = keep(_limited(_client(), store, name, env.get("LLM_RPM")))
    if env.get("PHOTO_PROVIDER") == "gemini":   # watches the video itself; the others get still frames
        from handlers.gemini import GeminiClient
        photo = _limited(GeminiClient(env["GEMINI_API_KEY"]), store, "gemini", env.get("PHOTO_LLM_RPM"))
        return PhotoRouter(main, keep(photo), env["PHOTO_MODEL_ID"])
    if not env.get("PHOTO_LLM_BASE_URL"):
        return main
    from handlers.openai_compat import OpenAICompatClient
    # extra={}: LLM_EXTRA_BODY is for the main provider, another one may refuse those fields
    photo = OpenAICompatClient(env["PHOTO_LLM_BASE_URL"], env.get("PHOTO_LLM_API_KEY", ""), extra={})
    other = urlsplit(env["PHOTO_LLM_BASE_URL"]).netloc   # the same provider for both: one shared limit
    photo = _limited(photo, store, other, env.get("LLM_RPM") if other == name else env.get("PHOTO_LLM_RPM"))
    return PhotoRouter(main, keep(photo), env["PHOTO_MODEL_ID"])
