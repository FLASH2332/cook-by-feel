"""POST /recipes/{id}/assist: one step of the sous-chef's agent loop. The phone sends the conversation so far (Bedrock
Converse messages, tool results included) and the tools its UI exposes (web/src/lib/uiTools.ts); the model answers
with text and/or tool calls. Time is a policy on those calls (andaaz.pace.tool_conflict): a call it says no to is
held, with the reason, until the cook says yes. The phone runs the other calls and calls again with their results."""
import os

from andaaz import pace, sous
from andaaz.safety import check_text
from handlers import agent_store, bedrock
from handlers.identity import current_user
from handlers.api import _error, _reply
from handlers.assist_routes import _body, recipe_with_family
from handlers.models import client as model_client
from handlers.multicook_routes import assist_recipe

MAX_MESSAGES, MAX_TOOLS, MAX_SAID, QUOTE_CHARS = 40, 64, 12, 160
SAY_FALLBACK = {"en": "Sorry, I didn't catch that. Say it again?", "hi": "माफ़ कीजिए, समझ नहीं आया। फिर से कहेंगे?",
                "ta": "மன்னிக்கவும், புரியவில்லை. மறுபடியும் சொல்லுங்கள்?"}
_quotes: dict[str, dict[str, str]] = {}   # per recipe, per Lambda instance: the transcript doesn't change


def _plain(text: str) -> str:
    return text.strip(" .!?।\"'").casefold()


def _for_dish(recipe: dict, dish: str | None) -> dict:
    d = next((x for x in recipe.get("dishes") or [] if x["id"] == dish), None)
    if not d:
        return recipe
    return {**recipe, "title": d["title"], "steps": [s for s in recipe["steps"] if s["id"] in d["step_ids"]],
            "ingredients": [i for i in recipe["ingredients"] if i["id"] in d["ingredient_ids"]]}


def quotes(rid: str, recipe: dict, store) -> dict[str, str]:
    """What the cook said during each step (the transcript inside the step's part of the video), cut short."""
    if rid not in _quotes:
        segments = store.work_notes(rid)[0]
        _quotes[rid] = {s["id"]: " ".join(g["text"].strip() for g in segments
                                          if g["end_s"] > s["start_s"] and g["start_s"] < s["end_s"])[:QUOTE_CHARS]
                        for s in recipe["steps"]}
    return _quotes[rid]


def _in_order(steps: list[dict], order) -> list[dict]:
    """Steps in the phone's cooking order (a plan can reorder them); steps it didn't list keep their place after."""
    rank = {sid: n for n, sid in enumerate(order or [])}
    return sorted(steps, key=lambda s: rank.get(s["id"], len(rank)))


def _memory(store, event, messages) -> list[dict]:
    """A few of this cook's earlier questions that share words with what they just said; never fails the answer."""
    try:
        said = " ".join(b.get("text", "") for b in messages[-1]["content"])[:300]
        return agent_store.search(store, current_user(event), said, limit=3) if said.strip() else []
    except Exception as e:
        print(f"[memory] {e}")
        return []


def _message(m) -> bool:
    return (isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), list)
            and bool(m["content"]) and all(isinstance(b, dict) and isinstance(b.get("text", ""), str) for b in m["content"]))


def _tool(t) -> bool:
    return (isinstance(t, dict) and isinstance(t.get("name"), str) and isinstance(t.get("description"), str)
            and isinstance(t.get("inputSchema"), dict) and isinstance(t["inputSchema"].get("json"), dict))


def _assist(rid, item, store, event):
    body = _body(event)
    if body is None:
        return _error(400, "Body must be JSON")
    messages, tools, lang, state = body.get("messages"), body.get("tools"), body.get("lang", "en"), body.get("state")
    if (not isinstance(messages, list) or not 0 < len(messages) <= MAX_MESSAGES or not all(map(_message, messages))
            or messages[-1]["role"] != "user"):
        return _error(400, f"Send up to {MAX_MESSAGES} messages, the last one from the cook")
    if not isinstance(tools, list) or len(tools) > MAX_TOOLS or not all(map(_tool, tools)):
        return _error(400, f"Send up to {MAX_TOOLS} tools")
    if lang not in pace.LANGS:
        return _error(400, "lang must be en, hi or ta")
    if not isinstance(state, dict) or not {"now", "step_index", "step_count", "step_id", "on_step_s", "timers"} <= set(state):
        return _error(400, "Send the cook state")
    if not item["recipe"]:
        return _error(409, "The recipe is not ready yet")
    try:
        many = assist_recipe(body.get("recipes"), store)   # cooking several recipes at once: every dish, one recipe
    except ValueError as e:
        return _error(400, str(e))
    recipe = many or _for_dish(recipe_with_family(item, store), body.get("dish"))
    steps = _in_order(recipe["steps"], body.get("order"))
    system = bedrock.sous_system(recipe, steps, state, pace.facts(state, steps), lang, body.get("localNow") or state["now"],
                                 {} if many else quotes(rid, recipe, store), (body.get("said") or [])[-MAX_SAID:],
                                 _memory(store, event, messages))
    try:
        message = bedrock.sous_step(model_client(), os.environ.get("SOUS_MODEL_ID") or os.environ["TEXT_MODEL_ID"],
                                    system, messages, tools)
    except ValueError:
        return _error(502, "Could not answer that just now. Please say it again.")

    calls, held, rejected, notes = [], [], [], []
    for block in message["content"]:
        if "toolUse" not in block:
            continue
        use = block["toolUse"]
        call = {"id": use["toolUseId"], "name": use["name"], "input": use["input"]}
        if use["name"] == "set_deadline" and not sous.deadline(use["input"].get("at"), pace.when(state["now"])):
            rejected.append({**call, "why": "Not a time with a UTC offset in the next 24 hours."})
            continue
        verdict = pace.tool_conflict(use["name"], use["input"], state, steps, lang)
        if verdict and verdict[0] == "hold":
            held.append({**call, "why": verdict[1]})
            continue
        calls.append(call)
        if verdict:
            notes.append(verdict[1])
    text = "".join(b.get("text", "") for b in message["content"]).replace(bedrock.NOTHING, "").strip()[:sous.MAX_TEXT]
    heard = messages[-1]["content"][-1].get("text", "").rsplit("\n", 1)[-1]
    if bedrock.SILENT in text or _plain(text) == _plain(heard):
        text = ""   # talk for someone else; a small model sometimes just repeats it
    if held:
        text = ""   # the hold's reason says why; the model's "OK, pausing it" would contradict it
    elif body.get("direct") is not False and not text and not calls and not rejected and messages[-1]["content"][0].get("text"):
        text = SAY_FALLBACK[lang]   # typed or push-to-talk and got nothing back; silence is right for overheard talk
    said = " ".join(b.get("text", "") for b in messages[-1]["content"])
    warnings = list(dict.fromkeys(check_text(text) + check_text(said)))
    return _reply(200, {"message": message, "text": text or None, "calls": calls, "held": held, "rejected": rejected,
                        "notes": notes, "warnings": warnings})


RECIPE = {"POST /recipes/{id}/assist": _assist}
