"""Gemini API client with the same `converse` interface as boto3's bedrock-runtime client.

Used because Bedrock is not available on this account; handlers/bedrock.py works with either.
"""
import base64
import json
import os
import time
import urllib.error
import urllib.request

from handlers.openai_compat import DAILY, result_text

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
RETRY_WAITS_S = tuple(float(x) for x in (os.environ.get("LLM_RETRY_WAITS") or "5,15,40").split(","))   # the API uses "2": someone is waiting


class ThrottlingException(Exception):
    """Named like Bedrock's, so the state machine's Retry rules match it."""


def _part(block: dict, names: dict) -> dict:
    if "text" in block:
        return {"text": block["text"]}
    if "toolUse" in block:   # sent back exactly as Gemini gave it: Gemini 3 rejects a call without its signature
        use = block["toolUse"]
        return {"functionCall": {"name": use["name"], "args": use["input"]},
                **({"thoughtSignature": use["signature"]} if use.get("signature") else {})}
    if "toolResult" in block:
        result = block["toolResult"]
        return {"functionResponse": {"name": names[result["toolUseId"]], "response": {"result": result_text(block)}}}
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
                if e.code == 429 and DAILY.search(said := e.read().decode(errors="replace")[:2000]):
                    raise RuntimeError(f"Gemini's limit for today is used up: {said[:300]}") from None   # retrying only wastes more
                problem = f"returned {e.code}"
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:   # the network dropped, or no answer in time
                problem = f"could not be reached ({getattr(e, 'reason', e)})"
            if wait is None:
                raise ThrottlingException(f"Gemini {problem} after {len(RETRY_WAITS_S)} retries") from None
            self.sleep(wait)

    def converse(self, modelId: str, messages: list[dict], inferenceConfig: dict, system: list[dict] | None = None,
                 toolConfig: dict | None = None) -> dict:
        names = {b["toolUse"]["toolUseId"]: b["toolUse"]["name"] for m in messages for b in m["content"] if "toolUse" in b}
        body = {
            "contents": [{"role": "model" if m["role"] == "assistant" else "user",
                          "parts": [_part(b, names) for b in m["content"] if b.get("text") != ""]} for m in messages],
            "generationConfig": {"temperature": inferenceConfig["temperature"],
                                 # Thinking tokens count against this limit, so leave room for them.
                                 "maxOutputTokens": inferenceConfig["maxTokens"] * 4},
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": b["text"]} for b in system]}
        if toolConfig:
            body["tools"] = [{"functionDeclarations": [
                {"name": t["toolSpec"]["name"], "description": t["toolSpec"]["description"],
                 "parameters": t["toolSpec"]["inputSchema"]["json"]} for t in toolConfig["tools"]]}]
        else:   # every other Andaaz prompt answers in JSON
            body["generationConfig"]["responseMimeType"] = "application/json"
        reply = self._post(modelId, body)
        candidates = reply.get("candidates") or []
        if not candidates:
            reason = (reply.get("promptFeedback") or {}).get("blockReason") or str(reply.get("error") or "unknown reason")[:200]
            raise ValueError(f"Gemini gave no answer ({reason})")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        content = [{"text": "".join(p.get("text", "") for p in parts if not p.get("thought"))}]
        calls = [p for p in parts if "functionCall" in p]
        content += [{"toolUse": {"toolUseId": p["functionCall"].get("id") or f"call_{len(messages)}_{n}", "name": p["functionCall"]["name"],
                                 "input": p["functionCall"].get("args") or {},
                                 **({"signature": p["thoughtSignature"]} if p.get("thoughtSignature") else {})}}
                    for n, p in enumerate(calls)]
        truncated = candidates[0].get("finishReason") == "MAX_TOKENS"
        stop = "tool_use" if calls else "max_tokens" if truncated else "end_turn"
        return {"stopReason": stop, "output": {"message": {"role": "assistant", "content": content}}}
