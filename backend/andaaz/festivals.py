"""Festivals to cook for in the year from 2026-12-17, plus a weekly Sunday family lunch.

Dates were cross-checked against the `holidays` package (India, 0.111) and, for Karthigai Deepam,
drikpanchang.com / prokerala.com. Lunar festivals can shift a day by region or moon sighting:
those are marked approx=True (kept internal, not sent to the app).
"""
from datetime import date, datetime, time, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
SERVE_TIME = time(12, 30, tzinfo=IST)

# (id, name, date, defaultServings, dishes, approx)
FESTIVALS = [
    ("christmas-2026", "Christmas", date(2026, 12, 25), 8, ["plum cake", "biryani", "kulkuls"], False),
    ("pongal-2027", "Thai Pongal / Makar Sankranti", date(2027, 1, 15), 10,
     ["sakkarai pongal", "ven pongal", "medu vada", "tilgul"], False),
    ("holi-2027", "Holi", date(2027, 3, 23), 12, ["gujiya", "thandai", "dahi vada"], False),
    ("eid-al-fitr-2027", "Eid al-Fitr", date(2027, 3, 10), 15, ["sheer khurma", "biryani", "haleem"], True),
    ("ugadi-2027", "Ugadi / Gudi Padwa", date(2027, 4, 7), 8, ["ugadi pachadi", "obbattu", "puran poli"], False),
    ("puthandu-2027", "Tamil New Year (Puthandu)", date(2027, 4, 14), 8,
     ["mango pachadi", "vadai", "payasam"], False),
    ("raksha-bandhan-2027", "Raksha Bandhan", date(2027, 8, 17), 8, ["kheer", "ghevar", "kaju katli"], False),
    ("janmashtami-2027", "Janmashtami", date(2027, 8, 25), 8,
     ["panjiri", "makhan mishri", "seedai", "aval payasam"], True),
    ("ganesh-chaturthi-2027", "Ganesh Chaturthi", date(2027, 9, 4), 10,
     ["modak", "kozhukattai", "sundal"], False),
    ("onam-2027", "Onam (Thiruvonam)", date(2027, 9, 12), 15, ["sadya", "avial", "sambar", "ada pradhaman"], False),
    ("dussehra-2027", "Navratri / Dussehra", date(2027, 10, 9), 10,
     ["sundal", "kesari", "puri", "chana"], False),
    ("diwali-2027", "Diwali", date(2027, 10, 29), 12, ["murukku", "laddu", "mysore pak", "gulab jamun"], False),
    ("karthigai-deepam-2027", "Karthigai Deepam", date(2027, 12, 11), 8, ["nei appam", "pori urundai", "adai"], True),
]
SUNDAY = ("sunday-lunch", "Sunday family lunch", 6, ["sambar", "rasam", "poriyal", "payasam"])


def _view(fid, name, day, servings, dishes) -> dict:
    return {"id": fid, "name": name, "date": day.isoformat(), "defaultServings": servings, "dishes": dishes}


def upcoming(today: date) -> list[dict]:
    """Festivals from today to a year ahead, by date, with the next Sunday lunch first among equals."""
    sunday = today + timedelta(days=(6 - today.weekday()) % 7)
    found = [_view(f[0], f[1], f[2], f[3], f[4]) for f in FESTIVALS if today <= f[2] < today + timedelta(days=365)]
    return sorted([_view(SUNDAY[0], SUNDAY[1], sunday, *SUNDAY[2:]), *found], key=lambda f: f["date"])


def find(fid: str, today: date) -> dict | None:
    return next((f for f in upcoming(today) if f["id"] == fid), None)


def serve_at(festival: dict) -> datetime:
    return datetime.combine(date.fromisoformat(festival["date"]), SERVE_TIME)


# Words in a calendar title that mean a festival, to the id prefix above.
ALIASES = {"diwali": "diwali", "deepavali": "diwali", "pongal": "pongal", "sankranti": "pongal", "onam": "onam", "holi": "holi",
           "eid": "eid-al-fitr", "christmas": "christmas", "xmas": "christmas", "navratri": "dussehra", "dussehra": "dussehra",
           "dasara": "dussehra", "ganesh": "ganesh", "chaturthi": "ganesh", "ugadi": "ugadi", "gudi padwa": "ugadi",
           "puthandu": "puthandu", "janmashtami": "janmashtami", "raksha bandhan": "raksha", "rakhi": "raksha",
           "karthigai": "karthigai"}


def dishes_named_in(title: str) -> tuple[str, list[str]] | None:
    """(festival name, its dishes) if a calendar title names one of the festivals above."""
    low = f" {' '.join(title.casefold().split())} "
    for word, prefix in ALIASES.items():
        if f" {word} " in low or f" {word}'s " in low:
            f = next(f for f in FESTIVALS if f[0].startswith(prefix))
            return f[1], f[4]
    return None
