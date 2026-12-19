"""Wave B routes: notifications (the bell and the inbox). Guests have them too."""
import json

from handlers import notify_store
from handlers.api import _error, _reply
from handlers.identity import current_user


def _list(event, store):
    user = current_user(event)
    return _reply(200, notify_store.recent(store, user["id"])) if user else _error(401, "Sign in, or use the app as a guest")


def _read(event, store):
    try:
        body = json.loads(event.get("body") or "{}")
        ids = body.get("ids")
    except (json.JSONDecodeError, AttributeError):
        return _error(400, "Body must be JSON")
    if not body.get("all") and not (isinstance(ids, list) and all(isinstance(i, str) for i in ids)):
        return _error(400, "Send ids (a list) or all: true")
    notify_store.mark_read(store, current_user(event)["id"], None if body.get("all") else ids)
    return _reply(200, notify_store.recent(store, current_user(event)["id"]))


RECIPE: dict = {}
OTHER: dict = {"GET /notifications": _list, "POST /notifications/read": _read}
KEYLESS: set = set()
