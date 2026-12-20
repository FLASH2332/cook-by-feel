"""The model client every handler uses: Gemini by default, Bedrock when LLM_PROVIDER=bedrock, any
OpenAI-compatible API (OpenAI, OpenRouter, Groq, Ollama, ...) when LLM_PROVIDER=openai.

All expose boto3's bedrock-runtime `converse(modelId, messages, inferenceConfig[, system, toolConfig])` shape:
Bedrock Converse messages, content blocks and tool calls (toolUse / toolResult) are the one internal format.
With MODEL_CACHE=on, answers are kept in S3 and replayed, so a repeat run makes no model calls.
"""
import collections
import hashlib
import json
import os
import threading
import time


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
    """At most `per_minute` calls in any 60 s window; callers wait for a free slot. Shared by every thread of
    this process (local mode: the whole backend). Separate Lambdas each have their own, see the limitations."""

    def __init__(self, per_minute: int, clock=time.monotonic, sleep=time.sleep):
        self.per_minute, self.clock, self.sleep = per_minute, clock, sleep
        self.calls, self.lock = collections.deque(), threading.Lock()

    def wait(self) -> None:
        while True:
            with self.lock:
                now = self.clock()
                while self.calls and now - self.calls[0] >= 60:
                    self.calls.popleft()
                if len(self.calls) < self.per_minute:
                    self.calls.append(now)
                    return
                pause = 60 - (now - self.calls[0])
            self.sleep(pause)


_limiter = None


def limiter():
    """The process-wide limiter for LLM_RPM (requests per minute), or None when LLM_RPM is unset."""
    global _limiter
    rpm = int(os.environ.get("LLM_RPM") or 0)
    if rpm and (_limiter is None or _limiter.per_minute != rpm):
        _limiter = RateLimiter(rpm)
    return _limiter if rpm else None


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
        return OpenAICompatClient(os.environ["LLM_BASE_URL"], os.environ.get("LLM_API_KEY", ""))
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


def client(store=None):
    def wrap(inner):
        if limiter():   # cache hits below don't count against the limit
            inner = LimitedClient(inner, limiter())
        return CachedClient(inner, store) if os.environ.get("MODEL_CACHE") == "on" else inner
    if store is None and os.environ.get("MODEL_CACHE") == "on":
        from handlers.store import Store
        store = Store()
    main = wrap(_client())
    if not os.environ.get("PHOTO_LLM_BASE_URL"):
        return main
    from handlers.openai_compat import OpenAICompatClient
    # extra={}: LLM_EXTRA_BODY is for the main provider, another one may refuse those fields
    photo = OpenAICompatClient(os.environ["PHOTO_LLM_BASE_URL"], os.environ.get("PHOTO_LLM_API_KEY", ""), extra={})
    return PhotoRouter(main, wrap(photo), os.environ["PHOTO_MODEL_ID"])
