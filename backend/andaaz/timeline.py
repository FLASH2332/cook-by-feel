"""Work backwards from the time the food must be on the table."""
from datetime import datetime, timedelta

from andaaz.schema import Recipe

DEFAULT_STEP_MIN = 5      # a step with no stated or seen duration
WHISTLE_MIN = 3           # minutes per pressure-cooker whistle (medium flame, rule of thumb)
RELEASE_MIN = 10          # natural pressure release after the last whistle


def step_minutes(step) -> int:
    if step["duration_min"]:
        return step["duration_min"]
    whistles = sum(c["count"] or 0 for c in step["cues"] if c["kind"] == "whistle")
    return whistles * WHISTLE_MIN + RELEASE_MIN if whistles else DEFAULT_STEP_MIN


def backward(recipe: Recipe, serve_at: datetime) -> list[dict]:
    """Steps back to back, the last one ending at `serve_at`; prep-ahead items before their step."""
    items, end = [], serve_at
    for step in reversed(recipe["steps"]):
        start = end - timedelta(minutes=step_minutes(step))
        items.append({"step_id": step["id"], "label": step["text_en"], "start_at": start, "end_at": end, "kind": "step"})
        end = start
    starts = {i["step_id"]: i["start_at"] for i in items}
    for p in recipe["prep_ahead"]:
        ready_by = starts.get(p["step_id"], end)  # unknown step: before the first step
        items.append({"step_id": p["step_id"], "label": p["text_en"],
                      "start_at": ready_by - timedelta(minutes=p["lead_min"]), "end_at": ready_by, "kind": "prep"})
    items.sort(key=lambda i: i["start_at"])
    return [{**i, "start_at": i["start_at"].isoformat(), "end_at": i["end_at"].isoformat()} for i in items]


def upcoming(items: list[dict], now: datetime) -> list[dict]:
    """Drop items that have already ended; an item under way stays."""
    return [i for i in items if datetime.fromisoformat(i["end_at"]) > now]
