"""Cook several dishes together with a crew of helpers, everything ready at serving time.

Greedy backward list scheduling (the serial schedule-generation scheme of RCPSP heuristics, run from the
serve time backwards): repeatedly take the dish whose next unplaced step (from its end) has the latest
deadline, ties to the dish with the most work left; place the step as late as it fits.
- Hands-on steps need one helper's hands for the whole step; a helper never has two at once.
- Passive steps (pressure cooking, soaking, simmering, resting...) hold no hands, so they overlap other
  dishes' steps. They still get a helper (who keeps an eye on it): the one doing that dish's next step.
- Steps of one dish keep their order: a step ends before the next one starts.
- Every step ends by serve time; each dish's last step ends as close to it as the crew allows.
- Beginners only get steps without safety warnings.
- Among helpers who can finish the step equally late, keep the dish with the same helper unless they
  already have BALANCE_SLACK_MIN more hands-on minutes than the least busy one; else the least busy.
"""
import re
from datetime import datetime, timedelta

from andaaz.timeline import step_minutes

PASSIVE_MIN = 8           # shorter waits are spent standing at the stove anyway
PASSIVE_WORDS = re.compile(
    r"pressure[- ]?cook|whistle|soak|simmer|ferment|marinat|\brest\b|set aside|steam|"
    r"let (it |them |the \w+ )?(cool|rest|stand|sit|drop|settle)", re.I)
BALANCE_SLACK_MIN = 15


def is_passive(step) -> bool:
    """A long wait (whistle cue or waiting words in the English text) that needs no hands."""
    return step_minutes(step) >= PASSIVE_MIN and (
        any(c["kind"] == "whistle" for c in step["cues"]) or bool(PASSIVE_WORDS.search(step["text_en"])))


def _latest_end(busy: list[tuple], minutes: int, deadline: datetime) -> datetime:
    end, length = deadline, timedelta(minutes=minutes)
    for start, stop in sorted(busy, reverse=True):  # a helper's intervals never overlap
        if start < end and end - length < stop:
            end = start
    return end


def schedule(dishes: list[dict], serve_at: datetime, crew: list[dict]) -> dict:
    """dishes: [{id, title, steps}]; crew: [{name, beginner}].
    Returns {timeline, perHelper, dishes: [{id, title, ready_at}], start_at}; raises ValueError if a step
    has nobody who may do it."""
    busy = {h["name"]: [] for h in crew}
    load = {h["name"]: 0 for h in crew}
    todo = [{"dish": d, "k": len(d["steps"]) - 1, "deadline": serve_at, "helper": None,
             "left": sum(map(step_minutes, d["steps"]))} for d in dishes if d["steps"]]
    placed = []
    while open_ := [t for t in todo if t["k"] >= 0]:
        t = max(open_, key=lambda x: (x["deadline"], x["left"]))
        step = t["dish"]["steps"][t["k"]]
        minutes, passive = step_minutes(step), is_passive(step)
        able = [h["name"] for h in crew if not (h["beginner"] and step["safety"])]
        if not able:
            raise ValueError(f"\"{step['text_en']}\" has a safety warning; add a helper who is not a beginner")
        if passive:
            end = t["deadline"]
            helper = t["helper"] if t["helper"] in able else min(able, key=load.get)
        else:
            ends = {h: _latest_end(busy[h], minutes, t["deadline"]) for h in able}
            end = max(ends.values())
            tied = [h for h in able if ends[h] == end]
            least = min(load[h] for h in tied)
            helper = (t["helper"] if t["helper"] in tied and load[t["helper"]] - least <= BALANCE_SLACK_MIN
                      else min(tied, key=load.get))
        start = end - timedelta(minutes=minutes)
        if not passive:
            busy[helper].append((start, end))
            load[helper] += minutes
        if t["k"] == len(t["dish"]["steps"]) - 1:
            t["ready_at"] = end
        placed.append({"step_id": step["id"], "dish_id": t["dish"]["id"], "dish": t["dish"]["title"],
                       "label": step["text_en"], "helper": helper, "start_at": start, "end_at": end,
                       "minutes": minutes, "passive": passive})
        t.update(k=t["k"] - 1, deadline=start, helper=helper, left=t["left"] - minutes)
    placed.sort(key=lambda p: (p["start_at"], p["end_at"]))
    timeline = [{**p, "start_at": p["start_at"].isoformat(), "end_at": p["end_at"].isoformat()} for p in placed]
    return {"timeline": timeline,
            "perHelper": {h["name"]: [p for p in timeline if p["helper"] == h["name"]] for h in crew},
            "dishes": [{"id": t["dish"]["id"], "title": t["dish"]["title"], "ready_at": t["ready_at"].isoformat()}
                       for t in todo],
            "start_at": timeline[0]["start_at"] if timeline else serve_at.isoformat()}
