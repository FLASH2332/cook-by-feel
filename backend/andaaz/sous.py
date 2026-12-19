"""Checks on the sous-chef model's reply: only actions from the contract (web/src/lib/cookActions.ts), with known
arguments in range, survive. Anything else is dropped, never repaired by guessing."""
from datetime import datetime, timedelta

PANELS = ("ingredients", "swaps", "video", "timers", "feedback", "plan", "none")
TIMER_OPS = ("start", "pause", "resume", "reset", "cancel", "add_time")
LEVELS = ("info", "warn", "urgent")
MAX_ACTIONS, MAX_TEXT, MAX_MINUTES = 6, 700, 600
MAX_DEADLINE = timedelta(hours=24)


def _text(value) -> str | None:
    return value.strip()[:MAX_TEXT] if isinstance(value, str) and value.strip() else None


def _minutes(value, signed: bool) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if 0 < (abs(value) if signed else value) <= MAX_MINUTES else None


def action(raw, step_count: int, step_ids: set[str]) -> dict | None:
    """One contract action rebuilt from its known fields, or None when it isn't one."""
    if not isinstance(raw, dict):
        return None
    kind = raw.get("type")
    if kind in ("read_step", "stop_speaking"):
        return {"type": kind}
    if kind == "goto_step":
        to = raw.get("to")
        ok = to in ("next", "back", "first", "ingredients") or (type(to) is int and 0 <= to <= step_count)
        return {"type": kind, "to": to} if ok else None
    if kind == "show":
        return {"type": kind, "panel": raw["panel"]} if raw.get("panel") in PANELS else None
    if kind == "video":
        return {"type": kind, "op": raw["op"]} if raw.get("op") in ("play", "pause", "replay") else None
    if kind == "set_language":
        return {"type": kind, "lang": raw["lang"]} if raw.get("lang") in ("en", "hi", "ta") else None
    if kind in ("say", "ask_paati_note"):
        text = _text(raw.get("text"))
        return {"type": kind, "text": text} if text else None
    if kind == "alert":
        text = _text(raw.get("text"))
        return {"type": kind, "level": raw["level"], "text": text} if text and raw.get("level") in LEVELS else None
    if kind == "feedback":
        return {"type": kind, "open": True}
    if kind == "replan":
        return {"type": kind, "reason": _text(raw.get("reason")) or "cook asked"}
    if kind == "timer" and raw.get("op") in TIMER_OPS:
        out = {"type": kind, "op": raw["op"]}
        if _text(raw.get("name")):
            out["name"] = _text(raw["name"])[:40]
        if raw.get("step_id") in step_ids:
            out["step_id"] = raw["step_id"]
        if "minutes" in raw:
            minutes = _minutes(raw["minutes"], signed=raw["op"] == "add_time")
            if minutes is None or raw["op"] not in ("start", "add_time"):
                return None
            out["minutes"] = minutes
        if raw["op"] == "add_time" and "minutes" not in out:
            return None
        return out
    return None


def actions(raw, step_count: int, step_ids: set[str]) -> list[dict]:
    out = [a for a in map(lambda r: action(r, step_count, step_ids), raw if isinstance(raw, list) else []) if a]
    return out[:MAX_ACTIONS]


def deadline(raw, now: datetime) -> str | None:
    """A deadline the cook mentioned ("guests at 7"), as the model worked it out: kept only if it is a real time
    with a zone, in the next 24 hours."""
    try:
        at = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    return at.isoformat() if at.tzinfo and now < at <= now + MAX_DEADLINE else None
