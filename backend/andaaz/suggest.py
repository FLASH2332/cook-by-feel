"""Calendar and festival reminders: which events are about food, which dishes to suggest, and when a reminder is due.
Pure: no AWS, no network, no model. Titles come from other people's calendars, so they are only ever treated as text."""
import re
from datetime import date

from andaaz import festivals
from andaaz.names import canonical, key

LEAD_DEFAULT = [7, 1]
SKIP = ("meeting", "standup", "stand-up", "sync", "dentist", "doctor", "appointment", "interview", "flight", "call with",
        "review", "1:1", "one on one", "webinar", "class", "gym", "deadline", "exam")
STRONG = {"birthday": "birthday", "bday": "birthday", "anniversary": "anniversary", "puja": "puja", "pooja": "puja",
          "housewarming": "party", "house warming": "party", "party": "party", "potluck": "party", "get together": "guests",
          "get-together": "guests", "guests": "guests", "baby shower": "party", "wedding": "party", "engagement": "party",
          "festival": "festival", "satyanarayan": "puja", "griha pravesh": "puja"}
WEAK = {"dinner": "dinner", "lunch": "lunch", "brunch": "lunch", "feast": "party", "bbq": "party", "cookout": "party",
        "supper": "dinner", "family visit": "guests", "visiting": "guests"}
DISHES = {"birthday": ["payasam", "biryani", "gulab jamun"], "anniversary": ["biryani", "paneer butter masala", "kheer"],
          "puja": ["sundal", "payasam", "pongal"], "party": ["samosa", "biryani", "gulab jamun"],
          "guests": ["biryani", "paneer butter masala", "payasam"], "dinner": ["dal tadka", "paneer butter masala", "jeera rice"],
          "lunch": ["sambar", "rasam", "poriyal"], "festival": ["payasam", "vadai", "laddu"]}
SERVINGS = {"birthday": 10, "anniversary": 4, "puja": 8, "party": 12, "guests": 6, "dinner": 4, "lunch": 4, "festival": 8}
LONG_PREP_MIN = 240   # a matched recipe with prep this far ahead (soaking overnight) gets a "start ahead" line


def clean(text, limit: int = 80) -> str:
    """Untrusted text as one short plain line."""
    return " ".join(re.sub(r"[\x00-\x1f\x7f<>]", " ", str(text or "")).split())[:limit]


def _has(low: str, word: str) -> bool:
    return f" {word} " in low or f" {word}s " in low


def classify(title: str) -> dict | None:
    """{kind, name, dishes, servings} for an event about food or a gathering; None for meetings, dentists and the like."""
    title = clean(title)
    low = " " + re.sub(r"[^\w:'-]+", " ", title.casefold()) + " "
    if named := festivals.dishes_named_in(title):
        return {"kind": "festival", "name": clean(title), "dishes": named[1], "servings": 8}
    strong = next((v for k, v in STRONG.items() if _has(low, k)), None)
    if strong:
        return {"kind": strong, "name": title, "dishes": DISHES[strong], "servings": SERVINGS[strong]}
    weak = next((v for k, v in WEAK.items() if _has(low, k)), None)
    if weak and not any(s in low for s in SKIP):
        return {"kind": weak, "name": title, "dishes": DISHES[weak], "servings": SERVINGS[weak]}
    return None


def lead_due(days_until: int, leads: list[int]) -> int | None:
    """The reminder this day belongs to: the smallest lead that is still >= days away (so 7 and 1 never go together)."""
    return min((d for d in leads if d >= days_until >= 0), default=None)


def _match(dish: str, library: list[dict]) -> dict | None:
    want = key(dish)
    words = want.split()
    ready = [r for r in library if r.get("status") in ("READY", "ASKING") and r.get("title")]
    ready.sort(key=lambda r: bool(r.get("demo")))   # your own recipes before the samples
    for r in ready:
        if all(w in key(r["title"]).split() for w in words):
            return r
    canon = canonical(dish)
    for r in ready:
        if canon and canon in (r.get("ingredients") or []):
            return r
    return None


def suggestions(dishes: list[str], library: list[dict], prep_of=lambda rid: [], limit: int = 3) -> list[dict]:
    """Up to `limit` dishes: from your library, then the samples, else just the name to search or upload.
    prep_of(recipe_id) -> that recipe's prep_ahead list, asked only for matched recipes."""
    out = []
    for dish in dishes:
        if len(out) == limit:
            break
        r = _match(dish, library)
        prep = None
        if r:
            long = [p for p in prep_of(r["id"]) if int(p.get("lead_min") or 0) >= LONG_PREP_MIN]
            if long:
                p = max(long, key=lambda p: p["lead_min"])
                prep = f"Start ahead: {clean(p.get('text_en'), 60)} (about {round(p['lead_min'] / 60)} hours before)"
        out.append({"dish": dish, "recipeId": r["id"] if r else None, "title": r["title"] if r else None,
                    "sample": bool(r and r.get("demo")), "prep": prep})
    return out


def plan_link(recipe_id: str | None, day: date, servings: int, festival_id: str | None = None) -> str:
    """Where "Plan this" goes: the recipe's plan page with date and servings filled in, else the upload page."""
    if not recipe_id:
        return "/upload"
    q = f"?date={day.isoformat()}&servings={servings}" + (f"&festival={festival_id}" if festival_id else "")
    return f"/recipe/{recipe_id}/plan{q}"


def words(name: str, day: date, days_until: int, sugg: list[dict]) -> tuple[str, str]:
    """(title, body) of a reminder: what, when, the suggested dishes, prep-ahead. Plain text."""
    when = "today" if days_until == 0 else "tomorrow" if days_until == 1 else f"in {days_until} days"
    title = f"{clean(name, 60)} is {when}"
    dishes = ", ".join(s["title"] or s["dish"] for s in sugg)
    body = f"{day.strftime('%a %d %b')}. " + (f"How about {dishes}?" if dishes else "")
    prep = next((s["prep"] for s in sugg if s["prep"]), None)
    return title, clean(f"{body} {prep or ''}", 300)
