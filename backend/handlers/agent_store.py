"""The sous-chef's memory: each cook's questions and the replies, across sessions, under pk USER#<id>.
Guests get memory too, by their guest id, that expires after a week (`expires`, epoch seconds)."""
import secrets
import time
from datetime import datetime, timezone

from andaaz import agent

GUEST_DAYS, SCAN, MAX_Q, MAX_REPLY = 7, 200, 500, 1500


def _pk(user: dict) -> str:
    return f"USER#{user['id']}"


def save(store, user: dict | None, recipe_id: str, title: str, question: str, reply: str, now: float | None = None) -> bool:
    if not user or not question.strip():
        return False
    now = time.time() if now is None else now
    at = datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    item = {"pk": _pk(user), "sk": f"CHAT#{at}#{secrets.token_hex(3)}", "recipe_id": recipe_id[:64], "title": title[:120],
            "question": question.strip()[:MAX_Q], "reply": reply.strip()[:MAX_REPLY], "at": at}
    if user.get("guest"):
        item["expires"] = int(now) + GUEST_DAYS * 86400
    store.table.put_item(Item=item)
    return True


def search(store, user: dict | None, q: str = "", limit: int = 10, now: float | None = None) -> list[dict]:
    """Newest first, those with a word of q (all when q is empty), at most `limit`, from the latest SCAN."""
    if not user:
        return []
    now = time.time() if now is None else now
    items = store.table.query(KeyConditionExpression="pk = :pk AND begins_with(sk, :p)", ScanIndexForward=False, Limit=SCAN,
                              ExpressionAttributeValues={":pk": _pk(user), ":p": "CHAT#"})["Items"]
    keep = [i for i in items if int(i.get("expires", now + 1)) > now and agent.matches(i, q)]
    return [{k: i[k] for k in ("at", "recipe_id", "title", "question", "reply")} for i in keep[:limit]]


def claim(store, guest: str, user: str) -> int:
    """A guest signed in: their questions become the account's, and no longer expire."""
    n = 0
    for i in store.table.query(KeyConditionExpression="pk = :pk AND begins_with(sk, :p)", Limit=500,
                               ExpressionAttributeValues={":pk": f"USER#{guest}", ":p": "CHAT#"})["Items"]:
        store.table.put_item(Item={k: v for k, v in {**i, "pk": f"USER#{user}"}.items() if k != "expires"})
        store.table.delete_item(Key={"pk": i["pk"], "sk": i["sk"]})
        n += 1
    return n


def clear(store, user: dict | None) -> int:
    if not user:
        return 0
    n = 0
    while True:
        items = store.table.query(KeyConditionExpression="pk = :pk AND begins_with(sk, :p)", Limit=100,
                                  ExpressionAttributeValues={":pk": _pk(user), ":p": "CHAT#"})["Items"]
        for i in items:
            store.table.delete_item(Key={"pk": i["pk"], "sk": i["sk"]})
        n += len(items)
        if not items:
            return n
