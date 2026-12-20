"""Daily caps on what guests can spend. Guest ids are free to make, so there is a per-guest and an all-guests cap."""
import os
import time
from datetime import datetime, timezone

# Routes that cost money (model, speech or video work) -> which allowance they use. Add new costly routes here.
COSTLY = {
    "POST /recipes": "uploads", "POST /live": "uploads",
    "POST /recipes/{id}/chat": "calls", "POST /recipes/{id}/assist": "calls", "POST /recipes/{id}/rescue": "calls",
    "POST /pantry": "calls", "POST /speak": "calls", "POST /recipes/{id}/check-dish": "calls", "POST /agent/search": "calls", "POST /agent/videos": "calls",
    "POST /grocery/needs": "calls", "POST /grocery/search": "calls",
}
DEFAULTS = {"GUEST_DAILY_CALLS": 60, "GUEST_DAILY_UPLOADS": 2, "GUESTS_DAILY_CALLS": 600, "GUESTS_DAILY_UPLOADS": 10}
MESSAGE = "Guest limit reached for today. Sign in to keep going."


def _limit(name: str) -> int:
    try:
        return int(os.environ.get(name, DEFAULTS[name]))
    except ValueError:
        return DEFAULTS[name]


def over_limit(store, user: dict, route: str) -> bool:
    """Count this call against the guest's day; True if it is over (nothing is allowed then)."""
    kind = COSTLY.get(route)
    if not user["guest"] or not kind:
        return False
    day, expires = datetime.now(timezone.utc).date().isoformat(), int(time.time()) + 3 * 86400
    # shortcut: two separate counters, so a call refused by the shared cap still uses one of the guest's own.
    return not (store.count(f"{day}#{user['id']}#{kind}", _limit(f"GUEST_DAILY_{kind.upper()}"), expires)
                and store.count(f"{day}#guests#{kind}", _limit(f"GUESTS_DAILY_{kind.upper()}"), expires))
