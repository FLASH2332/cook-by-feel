"""Any OpenAI-compatible chat API, behind the same `converse` interface as boto3's bedrock-runtime client.

Works with OpenAI, OpenRouter, Groq, Together, DeepSeek, Anthropic's OpenAI-compatible endpoint, and local
servers such as Ollama or LM Studio (LLM_BASE_URL=http://localhost:11434/v1). These APIs take images, not video,
so a video block is sent as frames sampled every FRAME_EVERY_S seconds, each labelled with its time.
"""
import base64
import json
import re
import os
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from media.app import ffmpeg, ffprobe

RETRY_WAITS_S = tuple(float(x) for x in (os.environ.get("LLM_RETRY_WAITS") or "5,15,40").split(","))   # the API uses "2": someone is waiting
# A longer Retry-After is not waited for here: the caller (Step Functions, or the person) tries again later.
MAX_RETRY_AFTER_S = 5 if os.environ.get("LLM_RETRY_WAITS") else 60
# Extra request fields for one provider, as JSON, e.g. to turn off a model's thinking:
# LLM_EXTRA_BODY={"chat_template_kwargs": {"enable_thinking": false}}
EXTRA_BODY = json.loads(os.environ.get("LLM_EXTRA_BODY")
                        or (base64.b64decode(os.environ["LLM_EXTRA_BODY_B64"]).decode() if os.environ.get("LLM_EXTRA_BODY_B64") else "{}"))
FRAME_EVERY_S = float(os.environ.get("VIDEO_FRAME_EVERY_S", "3"))
MAX_FRAMES = int(os.environ.get("VIDEO_MAX_FRAMES", "30"))


DAILY = re.compile(r"per[-_ ]?day|daily", re.I)
THINK = re.compile(r"<think>.*?</think>", re.S)


class ThrottlingException(Exception):
    """Named like Bedrock's, so the state machine's Retry rules match it."""


def _image(data: bytes, fmt: str = "jpeg") -> dict:
    return {"type": "image_url", "image_url": {"url": f"data:image/{fmt};base64,{base64.b64encode(data).decode()}"}}


def video_frames(video: bytes, every_s: float = FRAME_EVERY_S, limit: int = MAX_FRAMES) -> list[tuple[float, bytes]]:
    """(time in seconds, JPEG) pairs sampled from an mp4. Spreads the samples out if the clip is long."""
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "clip.mp4"
        src.write_bytes(video)
        duration = float(ffprobe("-show_entries", "format=duration", "-of", "csv=p=0", src).strip() or 0)
        # A clip shorter than the step would get no frame at all: sample it once, in the middle.
        step = min(max(every_s, duration / limit), duration) if duration else every_s
        ffmpeg("-i", src, "-vf", f"fps=1/{step},scale=512:-2:out_range=full,format=yuvj420p", "-q:v", "5",
               Path(tmp) / "f%03d.jpg")
        # fps=1/step emits its first frame around step/2, then one every `step` seconds.
        return [(round(step / 2 + n * step, 1), p.read_bytes())
                for n, p in enumerate(sorted(Path(tmp).glob("f*.jpg"))[:limit])]


def _parts(block: dict) -> list[dict]:
    if "text" in block:
        return [{"type": "text", "text": block["text"]}]
    if "image" in block:
        return [_image(block["image"]["source"]["bytes"], block["image"]["format"])]
    frames = video_frames(block["video"]["source"]["bytes"])
    parts = [{"type": "text", "text": f"The video is given as {len(frames)} frames; each is preceded by its time."}]
    for t, jpeg in frames:
        parts += [{"type": "text", "text": f"t = {t:g} s"}, _image(jpeg)]
    return parts


class OpenAICompatClient:
    def __init__(self, base_url: str, api_key: str = "", opener=urllib.request.urlopen, sleep=time.sleep,
                 extra: dict | None = None):
        self.base_url, self.api_key, self.opener, self.sleep = base_url.rstrip("/"), api_key, opener, sleep
        self.extra = extra   # None: EXTRA_BODY
        self.before = lambda: None   # the rate limit (models._limited), asked before every attempt

    def _post(self, body: dict) -> dict:
        headers = {"content-type": "application/json"}
        if self.api_key:
            headers["authorization"] = f"Bearer {self.api_key}"
        request = urllib.request.Request(f"{self.base_url}/chat/completions", data=json.dumps(body).encode(),
                                         method="POST", headers=headers)
        for wait in (*RETRY_WAITS_S, None):
            self.before()
            after = 0.0
            try:
                with self.opener(request, timeout=600) as response:
                    return json.load(response)
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 502, 503):
                    raise RuntimeError(f"Model API returned {e.code}: {e.read().decode(errors='replace')[:500]}") from None
                if e.code == 429 and DAILY.search(said := e.read().decode(errors="replace")[:500]):
                    raise RuntimeError(f"The model provider's limit for today is used up: {said}") from None   # retrying only wastes more
                problem = f"returned {e.code}"
                # A 429 may say how long to wait; never wait less than that.
                given = (e.headers.get("retry-after") or "") if e.headers else ""
                after = min(float(given), MAX_RETRY_AFTER_S) if given.replace(".", "", 1).isdigit() else 0.0
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:   # the network dropped, or no answer in time
                problem = f"could not be reached ({getattr(e, 'reason', e)})"
            if wait is None:
                raise ThrottlingException(f"Model API {problem} after {len(RETRY_WAITS_S)} retries") from None
            self.sleep(max(wait, after))

    def converse(self, modelId: str, messages: list[dict], inferenceConfig: dict, system: list[dict] | None = None,
                 toolConfig: dict | None = None) -> dict:
        body = {**(EXTRA_BODY if self.extra is None else self.extra), "model": modelId, "messages": chat_messages(messages, system),
                "temperature": inferenceConfig["temperature"], "max_tokens": inferenceConfig["maxTokens"]}
        if toolConfig:
            body["tools"] = [{"type": "function", "function": {
                "name": t["toolSpec"]["name"], "description": t["toolSpec"]["description"],
                "parameters": t["toolSpec"]["inputSchema"]["json"]}} for t in toolConfig["tools"]]
        try:
            reply = self._post(body)
        except RuntimeError as e:   # a 4xx: say tools were in it, so the caller can try again with tools as text
            raise RuntimeError(f"{e} (request had tools)" if toolConfig else str(e)) from None
        if not reply.get("choices"):   # a 200 that carries an error, or nothing
            raise ValueError(f"Model API gave no answer ({str(reply.get('error') or 'no choices')[:200]})")
        choice = reply["choices"][0]
        message = choice.get("message") or {}
        text = message.get("content") or ""
        if not isinstance(text, str):   # some servers send a list of parts
            text = "".join(p.get("text", "") for p in text if isinstance(p, dict))
        # Reasoning models may still put their thinking in the content; it is not part of the answer.
        content = [{"text": THINK.sub("", text)}]
        calls = message.get("tool_calls") or []
        content += [{"toolUse": {"toolUseId": c.get("id") or f"call_{len(messages)}_{n}", "name": c["function"]["name"],
                                 "input": _arguments(c["function"].get("arguments"))}} for n, c in enumerate(calls)]
        stop = "tool_use" if calls else "max_tokens" if choice.get("finish_reason") == "length" else "end_turn"
        return {"stopReason": stop, "output": {"message": {"role": "assistant", "content": content}}}


def _arguments(raw) -> dict:
    """A tool call's arguments (a JSON string) as a dict; anything else is an unusable call."""
    args = json.loads(raw or "{}")
    if not isinstance(args, dict):
        raise ValueError("Model sent tool arguments that are not an object")
    return args


def result_text(block: dict) -> str:
    """A Bedrock toolResult's content as one string."""
    return "\n".join(c["text"] if "text" in c else json.dumps(c["json"], ensure_ascii=False)
                     for c in block["toolResult"]["content"])


def chat_messages(messages: list[dict], system: list[dict] | None = None) -> list[dict]:
    """Bedrock Converse messages → chat-completions messages: toolUse blocks become the assistant's tool_calls,
    toolResult blocks become role "tool" messages."""
    out = [{"role": "system", "content": "\n".join(b["text"] for b in system)}] if system else []
    for m in messages:
        if m["role"] == "assistant":
            text = "".join(b.get("text", "") for b in m["content"])
            calls = [{"id": b["toolUse"]["toolUseId"], "type": "function",
                      "function": {"name": b["toolUse"]["name"],
                                   "arguments": json.dumps(b["toolUse"]["input"], ensure_ascii=False)}}
                     for b in m["content"] if "toolUse" in b]
            out.append({"role": "assistant", "content": text or None, **({"tool_calls": calls} if calls else {})})
            continue
        out += [{"role": "tool", "tool_call_id": b["toolResult"]["toolUseId"], "content": result_text(b)}
                for b in m["content"] if "toolResult" in b]
        parts = [p for b in m["content"] if "toolResult" not in b for p in _parts(b)]
        if parts:
            out.append({"role": "user", "content": parts})
    return out
