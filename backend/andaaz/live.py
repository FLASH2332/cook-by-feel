"""Live cooking: the question queue shown to the cook while she cooks, and the session timeline.

The state is one plain dict (stored as JSON on the recipe item), changed only by the functions here:
  {"uploaded": [segment indexes], "segments": {"3": {"duration_s", ...}},
   "questions": [{"id", "kind", "ingredient", "topic", "text_en", "text_hi", "text_ta", "urgency",
                  "status": queued|shown|answered|after, "created_at", "shown_at", ...}],
   "last_at": time of the last question shown, expired or answered}
"""
import math

from andaaz.schema import QUESTION_KINDS

MAX_LIVE = 6          # questions shown to her per session; the rest wait until after cooking
COOLDOWN_S = 60       # quiet time after a question is shown, answered or expires
SHOW_FOR_S = 90       # a shown question nobody answers moves to the after-cooking pool
MAX_WAIT_S = 300      # a queued question this old is no longer about what is in the pan
NOMINAL_SEGMENT_S = 50
ANSWER_GRACE_S = 300  # how long finishing waits for a spoken answer to be transcribed
URGENCY = ("high", "medium", "low")


def offsets(durations: dict[int, float | None], nominal: float = NOMINAL_SEGMENT_S) -> dict[int, float]:
    """Start of each segment in session time. Segments still being processed (None) count as `nominal`."""
    out, at = {}, 0.0
    for index in sorted(durations):
        out[index] = at
        at += nominal if durations[index] is None else durations[index]
    return out


def shift(items: list[dict], offset: float) -> list[dict]:
    keys = ("start_s", "end_s", "frame_s")
    return [{**i, **{k: round(i[k] + offset, 2) for k in keys if isinstance(i.get(k), (int, float))}} for i in items]


def topic(kind: str, ingredient: str | None, text: str) -> str:
    return f"{kind}:{' '.join((ingredient or text).casefold().split())}"


def add(state: dict, candidates: list[dict], now: float) -> None:
    """Queue new candidate questions, dropping any already asked, queued or answered about the same thing."""
    questions = state.setdefault("questions", [])
    seen = {q["topic"] for q in questions}
    for c in candidates:
        if c.get("kind") not in QUESTION_KINDS or not isinstance(c.get("text_en"), str) or not c["text_en"].strip():
            continue
        ingredient = c["ingredient"] if isinstance(c.get("ingredient"), str) else None
        key = topic(c["kind"], ingredient, c["text_en"])
        if key in seen:
            continue
        seen.add(key)
        questions.append({
            "id": f"lq{len(questions) + 1}", "kind": c["kind"], "ingredient": ingredient, "topic": key,
            "text_en": c["text_en"], "text_hi": c.get("text_hi") or "", "text_ta": c.get("text_ta") or "",
            "urgency": c.get("urgency") if c.get("urgency") in URGENCY else "low",
            "status": "after" if _asked(questions) >= MAX_LIVE else "queued", "created_at": now, "shown_at": None})


def _asked(questions: list[dict]) -> int:
    return sum(q["shown_at"] is not None for q in questions)


def tick(state: dict, now: float) -> None:
    """Expire what has waited too long, then show the next question if she is free to answer one."""
    questions = state.setdefault("questions", [])
    shown = None
    for q in questions:
        if q["status"] == "shown" and now - q["shown_at"] > SHOW_FOR_S:
            q["status"], state["last_at"] = "after", now
        elif q["status"] == "queued" and (now - q["created_at"] > MAX_WAIT_S or _asked(questions) >= MAX_LIVE):
            q["status"] = "after"
        elif q["status"] == "shown":
            shown = q
    if shown or now - state.get("last_at", -math.inf) < COOLDOWN_S:
        return
    waiting = [q for q in questions if q["status"] == "queued"]
    if waiting:
        best = min(waiting, key=lambda q: (URGENCY.index(q["urgency"]), q["created_at"]))
        best["status"], best["shown_at"], state["last_at"] = "shown", now, now


def shown(state: dict) -> dict | None:
    return next((q for q in state.get("questions", []) if q["status"] == "shown"), None)


def answer(state: dict, qid: str, now: float, text: str | None = None, audio_key: str | None = None) -> str:
    """Record that she answered. Returns "ok", "missing" (no such question) or "closed" (not answerable)."""
    q = next((q for q in state.get("questions", []) if q["id"] == qid), None)
    if q is None:
        return "missing"
    # "after": it expired while she was answering; her answer is still welcome.
    if q["status"] not in ("shown", "after") or q["shown_at"] is None:
        return "closed"
    q.update(status="answered", answered_at=now, audio_key=audio_key)
    if text:
        q["answer"] = text   # an audio answer gets "answer" once it is transcribed
    state["last_at"] = now
    return "ok"


def later(state: dict, qid: str, now: float) -> bool:
    """She tapped "Later": the shown question waits until after cooking, and the cooldown restarts."""
    q = next((q for q in state.get("questions", []) if q["id"] == qid and q["status"] == "shown"), None)
    if q:
        q["status"], state["last_at"] = "after", now
    return q is not None


def heard(state: dict, qid: str, words: str, amount: dict | None) -> None:
    """Store the transcribed / parsed answer. Nothing heard puts the question back for after cooking."""
    q = next(q for q in state["questions"] if q["id"] == qid)
    if words:
        q.update(answer=words, amount=amount)
    else:
        q.update(status="after", answer=None)


def pending_answers(state: dict, now: float) -> bool:
    """An answer still being transcribed. One whose worker died is given up on after ANSWER_GRACE_S: losing a
    bonus answer is better than failing the whole recording."""
    return any(q["status"] == "answered" and "answer" not in q and now - q["answered_at"] < ANSWER_GRACE_S
               for q in state.get("questions", []))


def as_question(q: dict) -> dict:
    """A queue entry in the recipe's Question shape (ingredient ids are not known until the recipe is written)."""
    answered = q["status"] == "answered"
    return {"id": q["id"], "kind": q["kind"], "ingredient_id": None, "step_id": None,
            "phase": "live" if answered else "after", "text_en": q["text_en"], "text_hi": q["text_hi"],
            "text_ta": q["text_ta"], "status": "answered" if answered else ("asked" if q["status"] == "shown" else "open"),
            "answer": q.get("answer") if answered else None}


def counts(state: dict) -> dict:
    qs = state.get("questions", [])
    return {"segmentsDone": len(state.get("segments", {})), "segmentsTotal": len(state.get("uploaded", [])),
            "queued": sum(q["status"] == "queued" for q in qs), "answered": sum(q["status"] == "answered" for q in qs)}
