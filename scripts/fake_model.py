"""A fake OpenAI-compatible model server with canned sakkarai pongal answers, for trying local mode with no API key.

    uv run scripts/fake_model.py          # http://localhost:8001/v1
    # .env: LLM_PROVIDER=openai, LLM_BASE_URL=http://localhost:8001/v1, TEXT_MODEL_ID=fake

It recognises each Andaaz prompt by its opening words and answers in the right JSON shape. The answers are
the same for every video: this tests the plumbing and the UI, not the model.
"""
import json
import os
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STEP = {"text_hi": "", "text_ta": ""}
RECIPE = {
    "title": "Sakkarai pongal (fake model)", "servings": 4,
    "ingredients": [
        {"id": "rice", "name": "raw rice", "local_names": ["pachai arisi"], "category": "staple",
         "amount": {"phrase": "1 cup", "phrase_key": "exact", "min": 1, "max": 1, "unit": "cup", "source": "speech"},
         "role": "body of the dish",
         "substitutes": [{"name": "broken rice", "why": "cooks softer", "ratio_note": "same amount",
                          "changes": "creamier", "for_allergy": False}]},
        {"id": "dal", "name": "moong dal", "local_names": ["pasi paruppu"], "category": "staple",
         "amount": {"phrase": "oru kai", "phrase_key": "handful", "source": "video", "frame_s": 4},
         "role": "creaminess and protein"},
        {"id": "jaggery", "name": "jaggery", "local_names": ["vellam"], "category": "sweetener",
         "amount": {"phrase": "rendu katori", "phrase_key": "katori", "count": 2, "source": "speech"},
         "role": "sweetness"},
        {"id": "ghee", "name": "ghee", "local_names": ["nei"], "category": "fat",
         "amount": {"phrase": "konjam", "phrase_key": "a_little", "source": "speech"}, "role": "aroma",
         "substitutes": [{"name": "coconut oil", "why": "for a milk allergy", "ratio_note": "same amount",
                          "changes": "coconut flavour", "for_allergy": True}]},
        {"id": "salt", "name": "salt", "local_names": ["uppu"], "category": "salt",
         "amount": {"phrase": "konjam", "phrase_key": "to_taste", "source": "speech"},
         "role": "balances the sweetness"},
        {"id": "water", "name": "water", "local_names": ["thanni"], "category": "liquid",
         "amount": {"phrase": "4 cup", "phrase_key": "exact", "min": 4, "max": 4, "unit": "cup", "source": "speech"}},
    ],
    "utensils": [{"id": "u1", "name": "pressure cooker", "frame_s": 3}],
    "steps": [
        {"id": "s1", **STEP, "text_en": "Wash the rice and dal, add water and pressure cook.", "start_s": 0, "end_s": 4,
         "ingredient_ids": ["rice", "dal", "water"],
         "cues": [{"kind": "whistle", "text_en": "3 whistles", "text_hi": "", "text_ta": "", "count": 3}]},
        {"id": "s2", **STEP, "text_en": "Melt the jaggery and add it with a pinch of salt.", "start_s": 4, "end_s": 7,
         "ingredient_ids": ["jaggery", "salt"], "duration_min": 5, "duration_source": "video",
         "cues": [{"kind": "look", "text_en": "Thick and glossy", "text_hi": "", "text_ta": "", "count": None}]},
        {"id": "s3", **STEP, "text_en": "Pour ghee on top and serve warm.", "start_s": 7, "end_s": 9,
         "ingredient_ids": ["ghee"]},
    ],
    "prep_ahead": [], "variants": [{"name": "Less sweet", "why": "for children", "changes": ["less jaggery"]}],
}


def answer(prompt: str) -> dict:
    if prompt.startswith("This is a") and "-second clip" in prompt:
        length = float(re.search(r"This is a (\d+)-second", prompt).group(1))
        return {"observations": [{"start_s": 0, "end_s": min(3, length), "frame_s": 1, "what": "pours rice into a cooker",
                                  "text_seen": ["PONNI RAW RICE"], "sounds": [], "utensils": ["pressure cooker"]}]}
    if prompt.startswith("You are writing a recipe"):
        return RECIPE
    if prompt.startswith("You help someone cook"):
        return {"answer": "Stir until it is thick and glossy, as she does in the video.",
                "citations": [{"start_s": 4, "end_s": 7}]}
    if prompt.startswith("A home cook is cooking"):
        return {"questions": [{"kind": "amount", "ingredient": "ghee", "urgency": "high",
                               "text_en": "How much ghee is konjam?", "text_hi": "थोड़ा घी कितना?",
                               "text_ta": "கொஞ்சம் நெய் என்றால் எவ்வளவு?"}]}
    if prompt.startswith("A home cook answered"):
        numbers = re.findall(r"\d+(?:\.\d+)?", prompt.split("Her answer:", 1)[1].split("\n", 1)[0])
        return {"understood": bool(numbers), "min": float(numbers[0]) if numbers else None,
                "max": float(numbers[0]) if numbers else None, "unit": "tbsp", "count": None}
    if prompt.startswith("A cook is making"):
        return {"verdict": "looks_right", "see": "A golden, thick pongal in the pot.", "compare": "Close to the video's frame.",
                "advice": "Add the ghee and serve warm.", "problem": None}
    if prompt.startswith("This is a photo of an Indian kitchen"):
        return {"items": [{"name": "moong dal", "local_name": "pasi paruppu", "confidence": "sure"},
                          {"name": "jaggery", "local_name": None, "confidence": "likely"},
                          {"name": "rice", "local_name": None, "confidence": "sure"}]}
    if prompt.startswith("A family has a recipe"):
        return {"variations": [{"title": "Pongal without ghee", "why": "uses what is there", "uses": ["rice", "jaggery"]}]}
    return {}


def sous_chef(system: str, messages: list[dict]) -> dict:
    """One step of the sous-chef loop (chat-completions shape, native tool calls), by keyword. After tool results
    it just confirms; a deadline like "guests at 7" becomes set_deadline (today, their offset)."""
    def text_of(m):
        c = m["content"]
        return c if isinstance(c, str) else " ".join(p["text"] for p in c if p["type"] == "text")
    asked_at = max(n for n, m in enumerate(messages) if m["role"] == "user")
    said = text_of(messages[asked_at]).lower().rsplit("\n", 1)[-1]   # the client may put a note before the words
    called = [c["function"]["name"] for m in messages[asked_at:] if m["role"] == "assistant" for c in m.get("tool_calls") or []]
    egg_timer = "timer" in said and "egg" in said and not re.search(r"\d", said)
    if messages[-1]["role"] == "tool":
        held = any("held" in m["content"] for m in messages if m["role"] == "tool")
        if egg_timer and "timer_start" not in called:
            return {"role": "assistant", "content": None, "tool_calls": [{"id": "call_t", "type": "function", "function": {
                "name": "timer_start", "arguments": json.dumps({"name": "eggs", "minutes": 10})}}]}
        if egg_timer:
            return {"role": "assistant", "content": "Started a 10 minute eggs timer. Most websites say 9 to 12 minutes for hard-boiled."}
        if re.search(r"don't have|out of|instead of", said):
            return {"role": "assistant", "content": "You could use brown sugar instead, the same amount; it is a little less deep in flavour."}
        return {"role": "assistant", "content": "" if held else "Done."}
    local_now = re.search(r"Their local time now: (\S+?)\.?$", system, re.M).group(1)
    at = re.search(r"\b(?:at|by)\s+(\d{1,2})(?::(\d\d))?\s*(am|pm)?", said)

    def calls(*named):
        return {"role": "assistant", "content": None, "tool_calls": [
            {"id": f"call_{n}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
            for n, (name, args) in enumerate(named)]}
    if egg_timer:
        return calls(("web_search", {"query": "how long to boil eggs"}))
    if re.search(r"don't have|out of|instead of", said):
        return calls(("find_swaps", {"ingredient": said.split()[-1]}))
    if re.search(r"how (do i|to) use|show me how", said):
        return calls(("show_reference", {"query": "pressure cooker", "kind": "video"}))
    if "look right" in said or "check my dish" in said:
        return calls(("check_dish", {}))
    if at:
        from datetime import datetime, timedelta
        now = datetime.fromisoformat(local_now.replace("Z", "+00:00"))
        hour = int(at.group(1)) % 12 + (12 if at.group(3) == "pm" or (not at.group(3) and int(at.group(1)) < 12) else 0)
        when = now.replace(hour=hour % 24, minute=int(at.group(2) or 0), second=0, microsecond=0)
        when += timedelta(days=1) if when <= now else timedelta()
        return calls(("set_deadline", {"at": when.isoformat()}), ("replan", {"reason": "deadline"}))
    if "burn" in said or "jal" in said or "smok" in said:
        return {"role": "assistant", "content": "Turn the heat down now and keep stirring."}
    if "pause" in said or "stop the timer" in said:
        return calls(("timer_pause", {}))
    if "how much" in said or "kitna" in said or "evvalavu" in said:
        return calls(("show_panel", {"panel": "ingredients"}))
    if "done with" in said or "finished" in said or "ho gaya" in said:
        return calls(("next_step", {}), ("timer_start", {}))
    return {"role": "assistant", "content": "Take your time. I'm keeping an eye on the timers."}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        mode = os.environ.get("FAKE_MODEL_MODE", "")   # failure paths: garbage, empty, two_json_blocks, slow, error500
        if mode == "slow":
            time.sleep(8)
        if mode == "error500":
            return self.reply(500, b'{"error":"boom"}')
        if mode in ("garbage", "empty") and not body.get("tools"):
            message = {"role": "assistant", "content": "I cannot help with that." if mode == "garbage" else ""}
            return self.reply(200, json.dumps({"choices": [{"finish_reason": "stop", "message": message}]}).encode())
        if body.get("tools"):
            message = sous_chef(body["messages"][0]["content"], body["messages"][1:])
        else:
            texts = [p["text"] for p in body["messages"][-1]["content"] if p.get("type") == "text"]
            # The Andaaz prompt is the last text part (video frames come first).
            text = json.dumps(answer(texts[-1] if texts else ""), ensure_ascii=False)
            message = {"role": "assistant", "content": text + "\n" + text if mode == "two_json_blocks" else text}
        out = json.dumps({"choices": [{"finish_reason": "tool_calls" if message.get("tool_calls") else "stop",
                                       "message": message}]})
        self.reply(200, out.encode())

    def reply(self, status, data):
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    print("Fake model on http://localhost:8001/v1", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8001), Handler).serve_forever()
