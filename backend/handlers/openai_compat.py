"""Any OpenAI-compatible chat API, behind the same `converse` interface as boto3's bedrock-runtime client.

Works with OpenAI, OpenRouter, Groq, Together, DeepSeek, Anthropic's OpenAI-compatible endpoint, and local
servers such as Ollama or LM Studio (LLM_BASE_URL=http://localhost:11434/v1). These APIs take images, not video,
so a video block is sent as frames sampled every FRAME_EVERY_S seconds, each labelled with its time.
"""
import base64
import json
import re
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

RETRY_WAITS_S = (5, 15, 40)
# Extra request fields for one provider, as JSON, e.g. to turn off a model's thinking:
# LLM_EXTRA_BODY={"chat_template_kwargs": {"enable_thinking": false}}
EXTRA_BODY = json.loads(os.environ.get("LLM_EXTRA_BODY")
                        or (base64.b64decode(os.environ["LLM_EXTRA_BODY_B64"]).decode() if os.environ.get("LLM_EXTRA_BODY_B64") else "{}"))
FRAME_EVERY_S = float(os.environ.get("VIDEO_FRAME_EVERY_S", "3"))
MAX_FRAMES = int(os.environ.get("VIDEO_MAX_FRAMES", "30"))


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
        duration = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                                  "-of", "csv=p=0", str(src)]).strip() or 0)
        step = max(every_s, duration / limit) if duration else every_s
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf",
                        f"fps=1/{step},scale=512:-2:out_range=full,format=yuvj420p", "-q:v", "5",
                        str(Path(tmp) / "f%03d.jpg")], check=True)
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
    def __init__(self, base_url: str, api_key: str = "", opener=urllib.request.urlopen, sleep=time.sleep):
        self.base_url, self.api_key, self.opener, self.sleep = base_url.rstrip("/"), api_key, opener, sleep

    def _post(self, body: dict) -> dict:
        headers = {"content-type": "application/json"}
        if self.api_key:
            headers["authorization"] = f"Bearer {self.api_key}"
        request = urllib.request.Request(f"{self.base_url}/chat/completions", data=json.dumps(body).encode(),
                                         method="POST", headers=headers)
        for wait in (*RETRY_WAITS_S, None):
            try:
                with self.opener(request, timeout=600) as response:
                    return json.load(response)
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 502, 503):
                    raise RuntimeError(f"Model API returned {e.code}: {e.read().decode(errors='replace')[:500]}") from None
                if wait is None:
                    raise ThrottlingException(f"Model API returned {e.code} after {len(RETRY_WAITS_S)} retries") from None
                # A 429 may say how long to wait; never wait less than that.
                after = (e.headers.get("retry-after") or "") if e.headers else ""
                self.sleep(max(wait, float(after) if after.replace(".", "", 1).isdigit() else 0))

    def converse(self, modelId: str, messages: list[dict], inferenceConfig: dict) -> dict:
        content = [p for block in messages[0]["content"] for p in _parts(block)]
        reply = self._post({**EXTRA_BODY, "model": modelId, "messages": [{"role": "user", "content": content}],
                            "temperature": inferenceConfig["temperature"], "max_tokens": inferenceConfig["maxTokens"]})
        choice = reply["choices"][0]
        return {"stopReason": "max_tokens" if choice.get("finish_reason") == "length" else "end_turn",
                # Reasoning models may still put their thinking in the content; it is not part of the answer.
                "output": {"message": {"content": [{"text": THINK.sub("", choice["message"].get("content") or "")}]}}}
