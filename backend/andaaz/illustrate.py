"""Which video frame illustrates each step: a real frame from the cook's video, never generated art."""
from typing import Optional


def step_frame(step: dict, observations: list[dict]) -> Optional[float]:
    """The observation frame inside the step closest to its middle, else the middle; None for bad timestamps."""
    start, end = step["start_s"], step["end_s"]
    if "bad_timestamp" in step["flags"] or end <= start:
        return None
    middle = (start + end) / 2
    frames = [o["frame_s"] for o in observations
              if o.get("frame_s") is not None and start <= o["frame_s"] <= end]
    return round(min(frames, key=lambda f: abs(f - middle)) if frames else middle, 2)


def image_key(rid: str, step_id: str) -> str:
    return f"work/{rid}/step-{step_id}.jpg"
