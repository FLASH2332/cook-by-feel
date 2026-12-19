"""Wave B routes: account."""
import json

from handlers.api import _error, _reply
from handlers.identity import GUEST_ID, OWNER, account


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


def _sample(rid, item, store, event):
    """Only the app's owner can offer a recipe to everyone (api.py already checked that it is theirs)."""
    if account(event)["id"] != OWNER:
        return _error(403, "Only the app's owner can share samples")
    try:
        on = json.loads(event.get("body") or "{}").get("sample")
    except (json.JSONDecodeError, AttributeError):
        on = None
    if not isinstance(on, bool):
        return _error(400, "sample must be true or false")
    store.set_sample(rid, on)
    return _reply(200, {"sample": on})


RECIPE: dict = {"PATCH /recipes/{id}/sample": _sample}
OTHER: dict = {"POST /account/claim-guest": _claim_guest}
KEYLESS: set = set()
