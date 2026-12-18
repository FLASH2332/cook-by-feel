"""Gemini API client with the same `converse` interface as boto3's bedrock-runtime client.

Used because Bedrock is not available on this account; handlers/bedrock.py works with either.
"""
import base64
import json
import time
import urllib.error
import urllib.request

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
RETRY_WAITS_S = (5, 15, 40)


class ThrottlingException(Exception):
    """Named like Bedrock's, so the state machine's Retry rules match it."""


def _part(block: dict) -> dict:
    if "text" in block:
        return {"text": block["text"]}
    kind = "image" if "image" in block else "video"   # Bedrock image/video blocks → inline data
    media = block[kind]
    return {"inline_data": {"mime_type": f"{kind}/{media['format']}",
                            "data": base64.b64encode(media["source"]["bytes"]).decode()}}


class GeminiClient:
    def __init__(self, api_key: str, opener=urllib.request.urlopen, sleep=time.sleep):
        self.api_key, self.opener, self.sleep = api_key, opener, sleep

    def _post(self, model: str, body: dict) -> dict:
        request = urllib.request.Request(
            f"{BASE_URL}/models/{model}:generateContent", data=json.dumps(body).encode(), method="POST",
            headers={"content-type": "application/json", "x-goog-api-key": self.api_key})
        for wait in (*RETRY_WAITS_S, None):
            try:
                with self.opener(request, timeout=240) as response:
                    return json.load(response)
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 503):
                    detail = e.read().decode(errors="replace")[:500]
                    raise RuntimeError(f"Gemini returned {e.code}: {detail}") from None
                if wait is None:
                    raise ThrottlingException(f"Gemini returned {e.code} after {len(RETRY_WAITS_S)} retries") from None
                self.sleep(wait)

    def converse(self, modelId: str, messages: list[dict], inferenceConfig: dict) -> dict:
        reply = self._post(modelId, {
            "contents": [{"role": "user", "parts": [_part(b) for b in messages[0]["content"]]}],
            "generationConfig": {"temperature": inferenceConfig["temperature"],
                                 # Thinking tokens count against this limit, so leave room for them.
                                 "maxOutputTokens": inferenceConfig["maxTokens"] * 4,
                                 "responseMimeType": "application/json"},
        })
        candidates = reply.get("candidates") or []
        if not candidates:
            reason = (reply.get("promptFeedback") or {}).get("blockReason", "unknown reason")
            raise ValueError(f"Gemini gave no answer ({reason})")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        truncated = candidates[0].get("finishReason") == "MAX_TOKENS"
        return {"stopReason": "max_tokens" if truncated else "end_turn",
                "output": {"message": {"content": [{"text": text}]}}}
