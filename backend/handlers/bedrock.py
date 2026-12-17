"""Bedrock calls: read a video chunk, and merge observations with the transcript."""
import json
from typing import Any

from andaaz.measures import PHRASE_KEYS
from andaaz.schema import CATEGORIES

WATCH_PROMPT = """This is a {length:.0f}-second clip of someone cooking an Indian dish.
List what happens, in order. Times are seconds from the start of this clip.
Do not estimate quantities. Report a number only if it is printed on a label.
Answer with JSON only:
{{"observations": [{{"start_s": 0, "end_s": 0, "frame_s": 0, "what": "pours ghee into a brass pan"}}]}}"""

MERGE_PROMPT = """You are writing a recipe from one video of a grandmother cooking.
She speaks a mix of Tamil, Hindi and English and measures by eye.

What the camera saw (times in seconds from the start of the video):
{observations}

What she said (automatic transcript, may contain errors):
{segments}

First list the ingredients. Then write the steps, referring only to those ingredient ids.
Rules:
- "quote" must be copied exactly from the transcript, in its original script, or null.
- phrase_key is one of {keys}. Use "exact" only when she states a number and unit; only then give min, max and unit.
- For any other phrase_key give no min, max or unit. For "katori" give "count".
- category is one of {categories}.
- Write every step in English (text_en), Hindi (text_hi) and Tamil (text_ta).
Answer with JSON only:
{{"title": "", "servings": 4,
 "ingredients": [{{"id": "ghee", "name": "ghee", "category": "fat",
   "amount": {{"phrase": "konjam", "phrase_key": "a_little", "frame_s": 42, "source": "speech"}}}}],
 "steps": [{{"id": "s1", "text_en": "", "text_hi": "", "text_ta": "", "start_s": 0, "end_s": 0,
   "quote": null, "ingredient_ids": ["ghee"], "duration_min": 5}}]}}"""


def _converse(client, model_id: str, content: list[dict], max_tokens: int) -> tuple[str, bool]:
    response = client.converse(
        modelId=model_id,
        messages=[{"role": "user", "content": content}],
        inferenceConfig={"maxTokens": max_tokens, "temperature": 0},
    )
    text = "".join(b.get("text", "") for b in response["output"]["message"]["content"])
    return text, response["stopReason"] == "max_tokens"


def _json(text: str) -> Any:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("Model did not return JSON")
    return json.loads(text[start:end + 1])


def watch_chunk(client, model_id: str, video: bytes, length_s: float) -> dict:
    text, truncated = _converse(client, model_id, [
        {"video": {"format": "mp4", "source": {"bytes": video}}},
        {"text": WATCH_PROMPT.format(length=length_s)},
    ], max_tokens=4000)
    if truncated:
        return {"observations": [], "resplit": True}
    observations = _json(text).get("observations", [])
    return {"observations": [o for o in observations if isinstance(o, dict)], "resplit": False}


def merge(client, model_id: str, observations: list, segments: list, duration_s: float) -> dict:
    prompt = MERGE_PROMPT.format(
        observations=json.dumps(observations, ensure_ascii=False),
        segments=json.dumps(segments, ensure_ascii=False),
        keys=", ".join(PHRASE_KEYS), categories=", ".join(CATEGORIES),
    )
    text, truncated = _converse(client, model_id, [{"text": prompt}], max_tokens=8000)
    if truncated:
        raise ValueError("The merged recipe was cut off by the model's output limit")
    return {**_json(text), "duration_s": duration_s}
