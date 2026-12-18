"""Time awareness for the sous-chef. Pure functions over CookState (web/src/lib/cookActions.ts).

The model proposes actions; this decides whether time allows them. A request that conflicts with a timer, a step
that needs the cook, or the serve time is held until the cook says yes, with a warning saying why.
TS twin: web/src/lib/sousChef/pace.ts (instant checks for locally matched commands). Keep the two in step.
"""
import re
from datetime import datetime, timedelta

from andaaz import sous

SOON_S = 60                       # a timer this close to zero gets a heads-up
OVERRUN_RATIO, OVERRUN_MIN_S = 1.5, 120  # check in when 50% and at least 2 min over the expected time
DEFAULT_STEP_S = 120              # a step with no known duration, for the finish projection
TOO_LONG = 2                      # a timer over twice Paati's time for the step
# Steps that cook on their own (the cook can leave them), in English and the words Indian recipes use.
PASSIVE = re.compile(r"(pressure|cooker|whistles?|simmer|soak|ferment|marinat|boil|bake|steam|let it (sit|stand|rest)"
                     r"|\bdum\b|सीटी|कुकर|उबाल|भिगो|விசில்|குக்கர்|ஊற|கொதி)", re.I)

MESSAGES = {
    "pause_cooking": ("Pausing the {name} timer won't stop the food cooking. Turn the heat off first, then say yes.",
                      "{name} टाइमर रोकने से खाना पकना नहीं रुकेगा। पहले आँच बंद करें, फिर हाँ कहें।",
                      "{name} டைமரை நிறுத்தினால் சமையல் நிற்காது. முதலில் அடுப்பை அணையுங்கள், பிறகு ஆமாம் சொல்லுங்கள்."),
    "leave_active": ("The {name} timer is still running and this step needs you. Stay with it, or say yes to move on.",
                     "{name} टाइमर चल रहा है और इस चरण में आपकी ज़रूरत है। यहीं रहें, या आगे जाने के लिए हाँ कहें।",
                     "{name} டைமர் ஓடுகிறது, இந்த படிக்கு நீங்கள் தேவை. இங்கேயே இருங்கள், அல்லது தொடர ஆமாம் சொல்லுங்கள்."),
    "keep_running": ("The {name} timer keeps running; I'll call you.",
                     "{name} टाइमर चलता रहेगा; मैं बुला लूँगी।",
                     "{name} டைமர் ஓடிக்கொண்டே இருக்கும்; நான் கூப்பிடுகிறேன்."),
    "skip_steps": ("That skips steps {first} to {last}. Say yes to skip them.",
                   "इससे चरण {first} से {last} छूट जाएंगे। छोड़ना है तो हाँ कहें।",
                   "இதனால் படி {first} முதல் {last} வரை விடுபடும். விட வேண்டுமானால் ஆமாம் சொல்லுங்கள்."),
    "past_serve": ("That runs about {late} min past your serve time. Say yes to do it anyway.",
                   "इससे परोसने का समय लगभग {late} मिनट निकल जाएगा। फिर भी करना है तो हाँ कहें।",
                   "இதனால் பரிமாறும் நேரத்தை சுமார் {late} நிமிடம் தாண்டும். அப்படியும் வேண்டுமானால் ஆமாம் சொல்லுங்கள்."),
    "too_long": ("Paati cooks this about {paati} min; {minutes} min may overcook it. Say yes to set it anyway.",
                 "पाटी इसे लगभग {paati} मिनट पकाती हैं; {minutes} मिनट में ज़्यादा पक सकता है। फिर भी लगाना है तो हाँ कहें।",
                 "பாட்டி இதை சுமார் {paati} நிமிடம் சமைக்கிறார்; {minutes} நிமிடம் அதிகமாகலாம். அப்படியும் வைக்க ஆமாம் சொல்லுங்கள்."),
    "unattended": ("The {name} timer has finished. Check it first.",
                   "{name} टाइमर पूरा हो गया है। पहले उसे देखें।",
                   "{name} டைமர் முடிந்துவிட்டது. முதலில் அதைப் பாருங்கள்."),
}
LANGS = ("en", "hi", "ta")


def message(key: str, lang: str, **values) -> str:
    return MESSAGES[key][LANGS.index(lang)].format(**values)


def when(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def passive(step: dict | None) -> bool:
    return bool(step) and (any(c["kind"] == "whistle" for c in step["cues"]) or bool(PASSIVE.search(step["text_en"])))


def _position(state: dict, steps: list[dict]) -> int:
    """Index in `steps` of the step the cook is on; -1 on the ingredients step."""
    return next((n for n, s in enumerate(steps) if s["id"] == state["step_id"]), -1)


def projected_finish(state: dict, steps: list[dict]) -> datetime:
    """The state's own projection, else: what is left of this step, every later step, and no earlier than the
    longest running timer."""
    if state.get("projected_finish"):
        return when(state["projected_finish"])
    now, at = when(state["now"]), _position(state, steps)
    left = max(0, (state.get("expected_step_s") or 0) - state["on_step_s"])
    left += sum((s.get("duration_min") or 0) * 60 or DEFAULT_STEP_S for s in steps[at + 1:])
    timers = max((t["remaining_s"] for t in state["timers"] if t["running"] and not t["done"]), default=0)
    return now + timedelta(seconds=max(left, timers))


def facts(state: dict, steps: list[dict]) -> dict:
    """What time says right now; the model gets these and the client's ticker alerts on them."""
    expected, on = state.get("expected_step_s"), state["on_step_s"]
    over = on - expected if expected else 0
    finish, serve = projected_finish(state, steps), state.get("serve_at")
    late = (finish - when(serve)).total_seconds() if serve else None
    by_id = {s["id"]: s for s in steps}
    return {
        "on_step_s": on, "expected_step_s": expected, "overrun_s": max(0, over),
        "overrun": bool(expected) and on >= OVERRUN_RATIO * expected and over >= OVERRUN_MIN_S,
        "timers_soon": [t["name"] for t in state["timers"] if t["running"] and not t["done"] and t["remaining_s"] <= SOON_S],
        "timers_done": [t["name"] for t in state["timers"] if t["done"]],
        "unattended": [t["name"] for t in state["timers"] if t["done"] and t["step_id"] and t["step_id"] != state["step_id"]],
        "current_step_passive": passive(by_id.get(state["step_id"])),
        "projected_finish": finish.isoformat(), "serve_at": serve,
        "late_by_s": round(late) if late is not None else None, "behind_s": state.get("behind_s", 0),
    }


def target_timer(action: dict, state: dict) -> dict | None:
    """The timer an action means: by name, by step, the current step's, or the only running one."""
    timers = state["timers"]
    name = (action.get("name") or "").casefold()
    if name:
        return next((t for t in timers if t["name"].casefold() == name), None) or \
            next((t for t in timers if name in t["name"].casefold()), None)
    step_id = action.get("step_id") or state["step_id"]
    mine = next((t for t in timers if t["step_id"] == step_id and not t["done"]), None)
    running = [t for t in timers if t["running"] and not t["done"]]
    return mine or (running[0] if len(running) == 1 else None)


def target_index(to, state: dict) -> int:
    """goto_step's destination as a step_index (0 = ingredients step)."""
    current, count = state["step_index"], state["step_count"]
    index = {"next": current + 1, "back": current - 1, "first": 1, "ingredients": 0}.get(to, to)
    return max(0, min(count, index))


def conflict(action: dict, state: dict, steps: list[dict], lang: str) -> tuple[str, str] | None:
    """("hold", why) when time says no until the cook confirms, ("info", note) to run it with a note, else None."""
    by_id = {s["id"]: s for s in steps}
    kind, now = action["type"], when(state["now"])
    if kind == "timer":
        t, op = target_timer(action, state), action["op"]
        if op in ("pause", "cancel", "reset") and t and t["running"] and not t["done"] and t["step_id"]:
            return "hold", message("pause_cooking", lang, name=t["name"])
        minutes = action.get("minutes")
        if op in ("start", "add_time") and minutes:
            end = now + timedelta(minutes=minutes, seconds=t["remaining_s"] if op == "add_time" and t else 0)
            if state.get("serve_at") and end > when(state["serve_at"]):
                late = round((end - when(state["serve_at"])).total_seconds() / 60)
                return "hold", message("past_serve", lang, late=max(1, late))
            step = by_id.get(action.get("step_id") or state["step_id"])
            if op == "start" and not action.get("name") and step and step.get("duration_min") \
                    and minutes > TOO_LONG * step["duration_min"]:
                return "hold", message("too_long", lang, paati=step["duration_min"], minutes=minutes)
    if kind == "goto_step":
        to, current = target_index(action["to"], state), state["step_index"]
        if to > current + 1:
            return "hold", message("skip_steps", lang, first=current + 1, last=to - 1)
        mine = next((t for t in state["timers"] if t["step_id"] and t["step_id"] == state["step_id"] and t["running"]
                     and not t["done"] and t["remaining_s"] > SOON_S), None)
        if to > current and mine:
            if passive(by_id.get(state["step_id"])):
                return "info", message("keep_running", lang, name=mine["name"])
            return "hold", message("leave_active", lang, name=mine["name"])
    return None


def guard(actions: list[dict], state: dict, steps: list[dict], lang: str) -> tuple[list[dict], list[dict]]:
    """(actions to run, actions held for a yes). Warnings and notes run first, as alerts. A finished timer the cook
    walked away from is not repeated here: the client's ticker raises it once per change of state."""
    run, held, notes = [], [], []
    for action in actions:
        verdict = conflict(action, state, steps, lang)
        if verdict and verdict[0] == "hold":
            held.append(action)
            notes.append({"type": "alert", "level": "warn", "text": verdict[1]})
            continue
        if verdict:
            notes.append({"type": "alert", "level": "info", "text": verdict[1]})
        run.append(action)
    return notes + run, held


def tool_action(name: str, args: dict, steps: list[dict]) -> dict | None:
    """The CookAction a UI tool call stands for, when time has a say in it: timers and moving between steps.
    Tool names are web/src/lib/cookTools.ts's; `step` arguments count from 1 in cooking order."""
    if name.startswith("timer_"):
        action = {"type": "timer", "op": name[6:], **{k: args[k] for k in ("name", "minutes") if k in args}}
        if type(args.get("step")) is int and 0 < args["step"] <= len(steps):
            action["step_id"] = steps[args["step"] - 1]["id"]
        return action
    return {"next_step": {"type": "goto_step", "to": "next"}, "previous_step": {"type": "goto_step", "to": "back"},
            "goto_step": {"type": "goto_step", "to": args.get("step")}}.get(name)


def tool_conflict(name: str, args: dict, state: dict, steps: list[dict], lang: str) -> tuple[str, str] | None:
    """The time guard as a policy on tool calls, by tool name: ("hold", why), ("info", note) or None.
    Arguments outside the contract are left to the client's schema check."""
    raw = tool_action(name, args, steps)
    checked = raw and sous.action(raw, state["step_count"], {s["id"] for s in steps})
    return conflict(checked, state, steps, lang) if checked else None
