"""Grocery records in DynamoDB. The Swiggy login lives here, server-side only, one item per user."""
import hashlib
import time

STATE_SECONDS = 600
LEDGER_SECONDS = 12 * 3600


def _pk(user: str) -> str:
    return f"USER#{user}"


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _get(store, pk: str, sk: str) -> dict | None:
    return store.table.get_item(Key={"pk": pk, "sk": sk}).get("Item")


def connection(store, user: str) -> dict | None:
    """{client_id, access, refresh, expires_at}. Never put this in a response or a log line."""
    return _get(store, _pk(user), "GROCERY#CONN")


def save_connection(store, user: str, client_id: str, tokens: dict) -> None:
    store.table.put_item(Item={"pk": _pk(user), "sk": "GROCERY#CONN", "client_id": client_id, **tokens})


def drop_connection(store, user: str) -> None:
    store.table.delete_item(Key={"pk": _pk(user), "sk": "GROCERY#CONN"})


def client_id(store, redirect_uri: str) -> str | None:
    """The registered client for a redirect address (shared by every user of this deployment)."""
    item = _get(store, "GROCERY#CLIENTS", _hash(redirect_uri))
    return item["client_id"] if item else None


def save_client(store, redirect_uri: str, cid: str) -> None:
    store.table.put_item(Item={"pk": "GROCERY#CLIENTS", "sk": _hash(redirect_uri), "client_id": cid})


def save_state(store, user: str, state: str, verifier: str, redirect_uri: str, cid: str) -> None:
    store.table.put_item(Item={"pk": _pk(user), "sk": f"GROCERY#STATE#{_hash(state)}", "verifier": verifier,
                               "redirect_uri": redirect_uri, "client_id": cid,
                               "expires": int(time.time()) + STATE_SECONDS})   # TTL cleans up; checked below too


def take_state(store, user: str, state: str) -> dict | None:
    """Use a state once: the delete returns the record only to the first caller, and only for the user it was made for."""
    old = store.table.delete_item(Key={"pk": _pk(user), "sk": f"GROCERY#STATE#{_hash(state)}"},
                                  ReturnValues="ALL_OLD").get("Attributes")
    return old if old and int(old["expires"]) > time.time() else None


def ledger(store, user: str) -> dict[str, int]:
    """What Andaaz put in the person's Swiggy cart lately: spinId -> quantity. Forgotten after LEDGER_SECONDS: by then
    that cart was probably ordered, and the same product in a new cart is the person's own."""
    item = _get(store, _pk(user), "GROCERY#ADDED")
    if not item or int(item.get("at", 0)) + LEDGER_SECONDS < time.time():
        return {}
    return {k: int(v) for k, v in (item or {}).get("items", {}).items()}


def save_ledger(store, user: str, items: dict[str, int]) -> None:
    if items:
        store.table.put_item(Item={"pk": _pk(user), "sk": "GROCERY#ADDED", "items": items, "at": int(time.time())})
    else:
        store.table.delete_item(Key={"pk": _pk(user), "sk": "GROCERY#ADDED"})
