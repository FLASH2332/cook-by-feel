"""Cook several recipes at once with ONE cook: the interleaved plan.

The scheduler is together.schedule with one helper (hands never overlap, waits overlap everything) and the
kitchen's burners and cookers. We run it with a few "which dish next" rules and keep the shortest total time
(then the one where dishes finish closest to each other). It is right-justified (a hot dish does not wait),
so "start now" is the same schedule shifted to begin now, "ready by" shifted to end then.
Prep ahead (soak overnight) is not scheduled: it cannot happen when you start now; it is listed as a note.
Batching (chop the onions of both dishes in one go) is only presentational: two adjacent hands-on steps with
the same action on the same single ingredient merge into one step naming both dishes and amounts.
"""
import re
from datetime import datetime, timedelta, timezone

from andaaz.dishes import split
from andaaz.scaling import _range
from andaaz.together import EQUIPMENT, fmt, schedule

REF = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)  # a serve moment to count back from; only differences matter
YOU = [{"name": "You", "beginner": False}]
KEEP_WARM_MIN = 15
ACTION = re.compile(r"\b(chop|dice|slice|mince|peel|grate|grind|crush|wash|rinse|cut)\b", re.I)


def _rules(n: int):
    """Priority rules x dish orders: key(todo entry) -> larger is placed first (we count back from serving)."""
    rank = lambda t, rot: (t["dish"]["index"] + rot) % n  # noqa: E731
    for rot in range(n):
        yield lambda t, r=rot: (t["deadline"], t["left"], -rank(t, r))        # the usual: latest deadline, most work
        yield lambda t, r=rot: (t["deadline"], -t["left"], -rank(t, r))       # latest deadline, least work
        yield lambda t, r=rot: (t["left"], t["deadline"], -rank(t, r))        # most work left first


def _best(dishes: list[dict], equipment: dict) -> dict:
    """The shortest schedule over the rules; ties: dishes finishing closest to each other, then the first."""
    n = len(dishes)
    best = None
    for key in _rules(n):
        res = schedule(dishes, REF, YOU, equipment, pick=key, at_night=False)
        first = min(datetime.fromisoformat(p["start_at"]) for p in res["timeline"])
        ready = [datetime.fromisoformat(d["ready_at"]) for d in res["dishes"]]
        score = (REF - first, sum((REF - r for r in ready), timedelta()))
        if best is None or score < best[0]:
            best = (score, res)
    return best[1]


def _span_min(res: dict) -> int:
    first = min(datetime.fromisoformat(p["start_at"]) for p in res["timeline"])
    return -(-int((REF - first).total_seconds()) // 60)


def one_by_one_min(dishes: list[dict], equipment: dict) -> int:
    """Total minutes if each dish were cooked alone, one after the other (each at its own best)."""
    return sum(_span_min(schedule([d], REF, YOU, equipment, at_night=False)) for d in dishes)


def _key(step: dict, names: dict) -> tuple | None:
    """(action, ingredient) when the step is plain prep of one ingredient, else None."""
    ids = step["ingredient_ids"]
    m = ACTION.search(step["text_en"])
    if len(ids) != 1 or not m or ids[0] not in names:
        return None
    return m.group(1).lower(), names[ids[0]]


def _rid(dish_id: str) -> str:
    return dish_id.split(":")[0]


def batch(timeline: list[dict], recipes: dict) -> list[dict]:
    """Merge adjacent hands-on prep steps of two dishes that do the same to the same ingredient.
    recipes: {rid: scaled recipe}; a dish id is `<rid>:<dish>`. The first step stays (longer, with `batch` = who and how much); the second goes."""
    info = {}
    for rid, r in recipes.items():
        names = {i["id"]: (i["canonical"] or i["name"]).lower().rstrip("s") for i in r["ingredients"]}
        amts = {i["id"]: _range(i["amount"]["min"], i["amount"]["max"], i["amount"]["unit"] or "").strip()
                if i["amount"]["min"] is not None else i["amount"]["phrase"] or "" for i in r["ingredients"]}
        for s in r["steps"]:
            if k := _key(s, names):
                info[(rid, s["id"])] = (k, amts[s["ingredient_ids"][0]])
    at = datetime.fromisoformat
    hands = [p for p in timeline if not p["passive"]]
    drop = set()
    for a, b in zip(hands, hands[1:]):
        ka, kb = info.get((_rid(a["dish_id"]), a["step_id"])), info.get((_rid(b["dish_id"]), b["step_id"]))
        if a["id"] in drop or not ka or not kb or ka[0] != kb[0] or a["dish_id"] == b["dish_id"] \
                or a["kind"] != "step" or b["kind"] != "step" or a["resource"] or b["resource"]:
            continue
        new_end = at(a["start_at"]) + timedelta(minutes=a["minutes"] + b["minutes"])
        before_b = [at(p["end_at"]) for p in timeline if p["dish_id"] == b["dish_id"] and at(p["end_at"]) <= at(b["start_at"]) and p is not b]
        in_the_way = [p for p in timeline if p["dish_id"] == a["dish_id"] and p is not a and at(a["end_at"]) <= at(p["start_at"]) < new_end]
        if (before_b and max(before_b) > at(a["start_at"])) or in_the_way:
            continue
        a.setdefault("batch", [{"dish": a["dish"], "dish_id": a["dish_id"], "step_id": a["step_id"], "amount": ka[1]}])
        a["batch"].append({"dish": b["dish"], "dish_id": b["dish_id"], "step_id": b["step_id"], "amount": kb[1]})
        a["minutes"] += b["minutes"]
        a["end_at"] = new_end.isoformat()
        a["what"] = f"{ka[0][0]} {ka[0][1]} for " + " and ".join(f"{x['dish']} ({x['amount']})" if x["amount"] else x["dish"] for x in a["batch"])
        a["label"] = f"{' + '.join(x['dish'] for x in a['batch'])}: {a['what']}"
        drop.add(b["id"])
    return [p for p in timeline if p["id"] not in drop]


def plan(recipes: list[dict], equipment: dict, now: datetime, ready_by: datetime | None = None) -> dict:
    """recipes: [{id, recipe (scaled)}]; every dish of a recipe is planned on its own (dish id `<id>:<dish>`).
    Start now unless ready_by is given.
    Returns {timeline, dishes, start_at, serve_at, total_min, one_by_one_min, saved_min, feasible, warnings, prep_notes}."""
    equipment = {**EQUIPMENT, **equipment}
    titles = {}
    dishes = []
    for r in recipes:
        for d in split(r["recipe"]):
            titles[d["title"]] = titles.get(d["title"], 0) + 1
            dishes.append({"id": f"{r['id']}:{d['id']}", "steps": d["steps"], "index": len(dishes), "prep": d["prep_ahead"],
                           "title": d["title"] if titles[d["title"]] == 1 else f"{d['title']} ({titles[d['title']]})"})
    res = _best(dishes, equipment)
    total, alone = _span_min(res), one_by_one_min(dishes, equipment)
    tz = now.tzinfo
    start = REF - timedelta(minutes=total)
    serve = ready_by if ready_by else now + timedelta(minutes=total)
    delta = serve - REF
    late = ready_by is not None and ready_by - timedelta(minutes=total) < now
    shift = lambda iso: (datetime.fromisoformat(iso) + delta).astimezone(tz).isoformat()  # noqa: E731
    timeline = batch(res["timeline"], {r["id"]: r["recipe"] for r in recipes})
    timeline = [{**p, "start_at": shift(p["start_at"]), "end_at": shift(p["end_at"]),
                 **({"batch": p["batch"]} if "batch" in p else {})} for p in timeline]
    out_dishes = [{"id": d["id"], "title": d["title"], "ready_at": shift(d["ready_at"])} for d in res["dishes"]]
    hm = lambda t: f"{t.astimezone(tz):%H:%M}"  # noqa: E731
    warnings = []
    if late:
        avail = int((ready_by - now).total_seconds() // 60)
        warnings.append(f"This needs {fmt(total)} but only {fmt(max(avail, 0))} are left before {hm(ready_by)}: "
                        f"start now and it is ready at {hm(now + timedelta(minutes=total))}, or move the time later.")
    for d in out_dishes:
        early = int((serve - datetime.fromisoformat(d["ready_at"])).total_seconds() // 60)
        if early >= KEEP_WARM_MIN:
            warnings.append(f"{d['title']} is ready {fmt(early)} before the rest: keep it covered and warm.")
    return {"timeline": timeline, "dishes": out_dishes, "start_at": (start + delta).astimezone(tz).isoformat(),
            "serve_at": serve.astimezone(tz).isoformat(), "total_min": total, "one_by_one_min": alone,
            "saved_min": max(0, alone - total), "feasible": not late, "equipment": equipment,
            "start_now_ready_at": (now + timedelta(minutes=total)).isoformat(), "warnings": warnings,
            "prep_notes": [f"{d['title']}: {p['text_en'].strip()} (at least {fmt(p['lead_min'])} before)"
                           for d in dishes for p in d["prep"]]}


def merged_recipe(contexts: list[dict], recipes: dict[str, dict]) -> dict:
    """One recipe for the sous-chef's prompt while several dishes are cooked at once. contexts: [{id, dish, stepIds}]
    in the phone's ids (`<recipe id>:<step id>:<part>`); recipes: {id: (scaled) recipe}. Every step says its dish."""
    steps, ingredients, allergens, utensils = [], [], [], []
    for c in contexts:
        r, rid, dish = recipes[c["id"]], c["id"], c["dish"]
        by_id = {s["id"]: s for s in r["steps"]}
        for sid in c["stepIds"]:
            s = by_id.get(sid.rsplit(":", 2)[-2]) if sid.count(":") >= 3 else None  # `<rid>:<dish>:<step>:<part>`
            if s and sid.startswith(f"{rid}:"):
                steps.append({**s, "id": sid, "text_en": f"[{dish}] {s['text_en']}",
                              "ingredient_ids": [f"{rid}:{x}" for x in s["ingredient_ids"]]})
        ingredients += [{**i, "id": f"{rid}:{i['id']}", "name": f"{i['name']} ({dish})"} for i in r["ingredients"]]
        allergens += [{**a, "ingredient_ids": [f"{rid}:{x}" for x in a["ingredient_ids"]]} for a in r["allergens"]]
        utensils += r["utensils"]
    first = recipes[contexts[0]["id"]]
    return {**first, "title": " + ".join(c["dish"] for c in contexts), "steps": steps, "ingredients": ingredients,
            "allergens": allergens, "utensils": utensils, "dishes": [], "prep_ahead": []}
