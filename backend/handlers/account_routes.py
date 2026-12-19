"""Wave B routes: account."""
import json

from handlers.api import _error, _reply
from handlers.identity import GUEST_ID, account


def _claim_guest(event, store):
    """A guest signed in: their recipes and family data become the account's. Safe to repeat."""
    user = account(event)
    if not user:
        return _error(401, "Sign in to keep your guest recipes")
    try:
        guest = json.loads(event.get("body") or "{}").get("guestId")
    except (json.JSONDecodeError, AttributeError):
        guest = None
    if not isinstance(guest, str) or not GUEST_ID.fullmatch(guest):
        return _error(400, "guestId must be the 32 letters and digits the app made for this browser")
    return _reply(200, {"moved": store.claim_guest(f"guest:{guest}", user["id"])})


RECIPE: dict = {}
OTHER: dict = {"POST /account/claim-guest": _claim_guest}
KEYLESS: set = set()
