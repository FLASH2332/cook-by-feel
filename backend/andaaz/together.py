"""Cook several dishes together with a crew of helpers and a kitchen of N burners and M pressure cookers,
everything ready at serving time.

Greedy backward list scheduling (the serial schedule-generation scheme of RCPSP heuristics with renewable
resources, run from the serve time backwards, i.e. a right-justified schedule): repeatedly take the dish whose
next unplaced step (from its end) has the latest deadline, ties to the dish with the most work left; place the
step as late as it fits.
- A waiting step is split into parts that run back to back: a short hands-on start ("put it on the cooker"),
  the passive wait (with a timer) and, when the text says "..., then mash", a hands-on finish.
- Hands-on parts need one helper's hands; a helper never has two at once. Passive parts hold no hands, so they
  overlap other dishes' steps; they still get a helper (who keeps an eye on it).
- Resources: a pressure-cooking part holds a cooker and a burner, the pressure release only the cooker, a
  simmer or a stove step a burner. Never more in use at once than the kitchen has.
- Steps of one dish keep their order; every step ends by serve time.
- Soaks may run longer: a soak whose start would fall at night starts the evening before. Prep-ahead items
  ("soak overnight", "buy fresh jaggery") are placed their lead time before their step, also not at night.
- Beginners only get steps without safety warnings.
- Among helpers who can finish the step equally late, keep the dish with the same helper unless they
  already have BALANCE_SLACK_MIN more hands-on minutes than the least busy one; else the least busy.
"""
import re
from datetime import datetime, timedelta

from andaaz.timeline import RELEASE_MIN, step_minutes

PASSIVE_MIN = 8           # shorter waits are spent standing at the stove anyway
PASSIVE_WORDS = re.compile(
    r"pressure[- ]?cook|whistle|soak|simmer|ferment|marinat|\brest\b|set aside|steam|"
    r"let (it |them |the \w+ )?(cool|rest|stand|sit|drop|settle)", re.I)
BALANCE_SLACK_MIN = 15
START_MIN = 2             # hands-on minutes to put a pot on the stove or something to soak
FINISH_MIN = 3            # hands-on "then ..." after a wait (mash, drain, grind)
PREP_MIN = 5              # a prep-ahead task's own hands-on minutes
EQUIPMENT = {"burners": 2, "cookers": 1}
NIGHT_FROM, NIGHT_TO, EVENING = 22, 6, 21   # local hours: no hands-on work 22:00-06:00; evening prep at 21:00
KEEP_WARM_MIN = 15        # a dish ready this much before serving gets a keep-warm note

COOKER = re.compile(r"pressure[- ]?cook|whistle", re.I)
PRESSURE = re.compile(r"pressure", re.I)
SIMMER = re.compile(r"simmer|steam|boil", re.I)
SOAK = re.compile(r"soak|ferment|marinat", re.I)
STOVE = re.compile(r"fry|roast|boil|stir|heat|melt|temper|tadka|saut|cook|simmer|toast|steam", re.I)
THEN = re.compile(r",?\s*\bthen\b\s*(.+)$", re.I)


def is_passive(step) -> bool:
    """A long wait (whistle cue or waiting words in the English text) that needs no hands."""
    return step_minutes(step) >= PASSIVE_MIN and (
        any(c["kind"] == "whistle" for c in step["cues"]) or bool(PASSIVE_WORDS.search(step["text_en"])))


def fmt(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return f"{h} h {m} min" if h and m else f"{h} h" if h else f"{m} min"


def _lower(text: str) -> str:
    return text[:1].lower() + text[1:]


def parts(step) -> list[dict]:
    """What the step does, in back-to-back parts: [{part, what, minutes, passive, res, timer, stretch}]."""
    m, text = step_minutes(step), step["text_en"].strip().rstrip(".")
    if not is_passive(step):
        return [{"part": "step", "what": _lower(text), "minutes": m, "passive": False,
                 "res": ["burner"] if STOVE.search(text) else [], "timer": None, "stretch": False}]
    then = THEN.search(text)
    head = text[:then.start()] if then else text
    wait = m - (FINISH_MIN if then else 0)
    whistles = sum(c["count"] or 0 for c in step["cues"] if c["kind"] == "whistle")

    def hands(what, minutes, res=()):
        return {"part": "start", "what": what, "minutes": minutes, "passive": False, "res": list(res),
                "timer": None, "stretch": False}

    def passive(what, minutes, res, timer, stretch=False, detail=None):
        return {"part": "wait", "what": f"{what} (passive, {detail or fmt(minutes)})", "minutes": minutes, "passive": True,
                "res": list(res), "timer": timer, "stretch": stretch}

    if whistles or COOKER.search(head):
        release = RELEASE_MIN if whistles and not step["duration_min"] and not then else 0
        heat = wait - START_MIN - release
        out = [hands("put it on the cooker", START_MIN, ("cooker", "burner")),
               passive("pressure-cook", heat, ("cooker", "burner"), "whistles",
                       detail=f"{whistles} whistles ≈ {fmt(heat)}" if whistles else None)]
        if release:
            out[1]["what"] += ", then turn off the heat"
            out.append(passive("let the pressure drop", release, ("cooker",), "pressure drop"))
    elif SIMMER.search(head):
        word = SIMMER.search(head).group(0).lower()
        out = [hands("put it on the stove", START_MIN, ("burner",)),
               passive(word, wait - START_MIN, ("burner",), word)]
    elif SOAK.search(head):
        word = SOAK.search(head).group(0).lower()
        word = {"marinat": "marinate"}.get(word, word)
        out = [hands(f"put it to {word}", START_MIN), passive(word, wait - START_MIN, (), word, stretch=True)]
    else:
        out = [passive(_lower(head), wait, ("cooker",) if PRESSURE.search(head) else (),
                       "pressure drop" if PRESSURE.search(head) else "wait")]
    if then:
        out.append({"part": "finish", "what": _lower(then.group(1)), "minutes": FINISH_MIN, "passive": False,
                    "res": [], "timer": None, "stretch": False})
    return out


def _fits(intervals: list[tuple], cap: int, start: datetime, end: datetime) -> bool:
    """True if one more interval [start, end) keeps every moment below `cap` concurrent uses."""
    points = [start] + [a for a, _ in intervals if start < a < end]
    return all(sum(a <= p < b for a, b in intervals) < cap for p in points)


def _spans(ps: list[dict]) -> list[tuple]:
    """(part, minutes from its start to the unit's end, minutes from its end to the unit's end)."""
    out, after = [], 0
    for p in reversed(ps):
        out.append((p, after + p["minutes"], after))
        after += p["minutes"]
    return out[::-1]


def _latest(ps: list[dict], deadline: datetime, used: dict, caps: dict, hands: list | None) -> datetime:
    """The latest unit end <= deadline at which every part fits its resources and (if given) the helper's hands.
    It is the deadline or a moment where some part's end meets the start of a busy interval."""
    spans = _spans(ps)

    def need(p):
        return [(used[r], caps[r]) for r in p["res"]] + ([(hands, 1)] if hands is not None and not p["passive"] else [])

    cands = {deadline} | {a + timedelta(minutes=oe) for p, _, oe in spans for iv, _ in need(p) for a, _ in iv}
    for end in sorted((c for c in cands if c <= deadline), reverse=True):
        if all(_fits(iv, cap, end - timedelta(minutes=os), end - timedelta(minutes=oe))
               for p, os, oe in spans for iv, cap in need(p)):
            return end


def _night(t: datetime, tz) -> bool:
    h = t.astimezone(tz).hour
    return h >= NIGHT_FROM or h < NIGHT_TO


def _evening(t: datetime, tz) -> datetime:
    """21:00 local on the evening before the night that `t` falls in."""
    local = t.astimezone(tz)
    day = local if local.hour >= NIGHT_FROM else local - timedelta(days=1)
    return day.replace(hour=EVENING, minute=0, second=0, microsecond=0)


def hm(t: datetime, tz) -> str:
    return f"{t.astimezone(tz):%H:%M}"


def schedule(dishes: list[dict], serve_at: datetime, crew: list[dict], equipment: dict | None = None,
             now: datetime | None = None, pick=None, at_night: bool = True) -> dict:
    """dishes: [{id, title, steps, prep_ahead?}]; crew: [{name, beginner}]; equipment: {burners, cookers}.
    Returns {timeline, perHelper, dishes: [{id, title, ready_at}], start_at, serve_at, equipment, crew, warnings};
    raises ValueError if a step has nobody who may do it. `pick(todo_entry) -> sort key` replaces the rule that
    chooses which dish is placed next (largest key wins; default: latest deadline, then most work left);
    at_night=False switches off the evening-before soaks and night warnings (a cook starting now)."""
    tz = serve_at.tzinfo
    equipment = {**EQUIPMENT, **(equipment or {})}
    caps = {"burner": equipment["burners"], "cooker": equipment["cookers"]}
    used = {"burner": [], "cooker": []}
    busy = {h["name"]: [] for h in crew}
    load = {h["name"]: 0 for h in crew}
    todo = [{"dish": d, "k": len(d["steps"]) - 1, "deadline": serve_at, "helper": None,
             "left": sum(map(step_minutes, d["steps"]))} for d in dishes if d["steps"]]
    placed = []

    def able_for(safety, text):
        able = [h["name"] for h in crew if not (h["beginner"] and safety)]
        if not able:
            raise ValueError(f"\"{text}\" has a safety warning; add a helper who is not a beginner")
        return able

    def commit(ps, end, helper, dish, step_id, safety, split, kind=None):
        for n, (p, os, oe) in enumerate(_spans(ps)):
            s, e = end - timedelta(minutes=os), end - timedelta(minutes=oe)
            for r in p["res"]:
                used[r].append((s, e))
            if not p["passive"]:
                busy[helper].append((s, e))
                load[helper] += p["minutes"]
            placed.append({"id": f"{dish['id']}:{step_id}:{n}", "step_id": step_id,
                           "dish_id": dish["id"], "dish": dish["title"], "label": f"{dish['title']}: {p['what']}",
                           "what": p["what"], "helper": helper, "start_at": s, "end_at": e, "minutes": p["minutes"],
                           "passive": p["passive"], "kind": kind or p["part"], "split_of": step_id if split else None,
                           "resource": p["res"], "safety": safety,
                           "timer": {"name": f"{dish['title']}: {p['timer']}", "minutes": p["minutes"]} if p["timer"] else None})

    while open_ := [t for t in todo if t["k"] >= 0]:
        t = max(open_, key=pick or (lambda x: (x["deadline"], x["left"])))
        step = t["dish"]["steps"][t["k"]]
        ps, safety = parts(step), bool(step["safety"])
        able = able_for(safety, step["text_en"])
        if all(p["passive"] for p in ps):
            end = _latest(ps, t["deadline"], used, caps, None)
            helper = t["helper"] if t["helper"] in able else min(able, key=load.get)
        else:
            ends = {h: _latest(ps, t["deadline"], used, caps, busy[h]) for h in able}
            end = max(ends.values())
            tied = [h for h in able if ends[h] == end]
            least = min(load[h] for h in tied)
            helper = (t["helper"] if t["helper"] in tied and load[t["helper"]] - least <= BALANCE_SLACK_MIN
                      else min(tied, key=load.get))
        start = end - timedelta(minutes=sum(p["minutes"] for p in ps))
        if at_night and ps[0]["part"] == "start" and ps[1]["stretch"] and _night(start, tz):
            # a soak may run longer: put it to soak the evening before instead of in the night
            first = _latest(ps[:1], _evening(start, tz), used, caps, busy[helper])
            longer = int((end - first).total_seconds() // 60) - sum(p["minutes"] for p in ps[2:])
            word = ps[1]["timer"]
            ps = [ps[0], {**ps[1], "minutes": longer, "what": f"{word} (passive, ≈ {fmt(longer)}, from the evening)"},
                  *ps[2:]]
            start = first - timedelta(minutes=START_MIN)
        commit(ps, end, helper, t["dish"], step["id"], safety, len(ps) > 1)
        if t["k"] == len(t["dish"]["steps"]) - 1:
            t["ready_at"] = end
        t.update(k=t["k"] - 1, deadline=start, helper=helper, left=t["left"] - step_minutes(step))

    for t in todo:  # prep ahead: its lead time before its step, never at night
        for p in t["dish"].get("prep_ahead", []):
            mine = [x for x in placed if x["dish_id"] == t["dish"]["id"] and x["step_id"] == p["step_id"]]
            first = min(mine or [x for x in placed if x["dish_id"] == t["dish"]["id"]], key=lambda x: x["start_at"])
            deadline = first["start_at"] - timedelta(minutes=p["lead_min"])
            if _night(deadline - timedelta(minutes=PREP_MIN), tz):
                deadline = _evening(deadline - timedelta(minutes=PREP_MIN), tz)
            ps = [{"part": "prep", "what": f"{_lower(p['text_en'].strip().rstrip('.'))} (at least {fmt(p['lead_min'])} before)",
                   "minutes": PREP_MIN, "passive": False, "res": [], "timer": None, "stretch": False}]
            helper = first["helper"]
            end = _latest(ps, deadline, used, caps, busy[helper])
            commit(ps, end, helper, t["dish"], p["id"], False, False, "prep")
            placed[-1].update(for_step=p["step_id"], lead_min=p["lead_min"])

    placed.sort(key=lambda p: (p["start_at"], p["end_at"]))
    cooking = [p for p in placed if p["kind"] != "prep"]
    start_at = cooking[0]["start_at"] if cooking else serve_at
    warnings = []
    if now and placed and placed[0]["start_at"] < now:
        late = [p for p in placed if p["start_at"] < now]
        warnings.append(f"The plan starts at {hm(placed[0]['start_at'], tz)}, "
                        f"{fmt(int((now - placed[0]['start_at']).total_seconds() // 60))} ago ({len(late)} step{'s' if len(late) > 1 else ''} already due): start now and follow"
                        " the live plan, or move the serving time.")
    night = [p for p in placed if at_night and not p["passive"] and _night(p["start_at"], tz)]
    if night:
        warnings.append(f"{len(night)} hands-on step{'s' if len(night) > 1 else ''} fall between {NIGHT_FROM}:00 and "
                        f"0{NIGHT_TO}:00, the first at {hm(night[0]['start_at'], tz)} ({night[0]['label']}).")
    for t in todo:
        early = int((serve_at - t["ready_at"]).total_seconds() // 60)
        if early >= KEEP_WARM_MIN:
            warnings.append(f"{t['dish']['title']} is ready at {hm(t['ready_at'], tz)}, {fmt(early)} before serving:"
                            " keep it covered and warm, or reheat gently.")

    timeline = [{**p, "start_at": p["start_at"].isoformat(), "end_at": p["end_at"].isoformat()} for p in placed]
    return {"timeline": timeline,
            "perHelper": {h["name"]: [p for p in timeline if p["helper"] == h["name"]] for h in crew},
            "dishes": [{"id": t["dish"]["id"], "title": t["dish"]["title"], "ready_at": t["ready_at"].isoformat()}
                       for t in todo],
            "start_at": start_at.isoformat(), "serve_at": serve_at.isoformat(), "equipment": equipment,
            "crew": crew, "warnings": warnings}
