"""In-app notifications, one small item each under USER#<id>. Text is plain; links stay inside the app."""
import os
import re
import secrets
import time
from datetime import datetime, timezone

DAYS, GUEST_DAYS, LIST_MAX = 60, 7, 50
SAFE_LINK = re.compile(r"/(?!/)[^\\:\s]*")   # an in-app path: starts with one slash, no scheme, no backslash


def _pk(user: str) -> str:
    return f"USER#{user}"


def plain(text, limit: int) -> str:
    """Untrusted text (calendar titles, recipe titles) as one short line without control characters."""
    return " ".join(re.sub(r"[\x00-\x1f\x7f<>]", " ", str(text or "")).split())[:limit]


def add(store, user_id: str, kind: str, title: str, body: str, link: str, key: str | None = None) -> str | None:
    """Save a notification; returns its id, or None if `key` was already used (nothing is added twice)."""
    if not SAFE_LINK.fullmatch(link or ""):
        raise ValueError("A notification link must be a path inside the app")
    expires = int(time.time()) + (GUEST_DAYS if user_id.startswith("guest:") else DAYS) * 86400
    table = store.table
    if key:
        try:
            table.put_item(Item={"pk": _pk(user_id), "sk": f"NOTEKEY#{plain(key, 200)}", "expires": expires},
                           ConditionExpression="attribute_not_exists(pk)")
        except table.meta.client.exceptions.ConditionalCheckFailedException:
            return None
    nid = f"{datetime.now(timezone.utc).isoformat(timespec='milliseconds')}#{secrets.token_hex(3)}"
    table.put_item(Item={"pk": _pk(user_id), "sk": f"NOTE#{nid}", "kind": plain(kind, 30), "title": plain(title, 120),
                         "body": plain(body, 300), "link": link, "read": False, "expires": expires})
    return nid


def tell(store, user_id: str, kind: str, title: str, body: str, link: str, key: str | None = None) -> None:
    """add() that can never fail its caller (the pipeline must not break because a notice could not be saved)."""
    try:
        add(store, user_id, kind, title, body, link, key)
    except Exception as e:
        print(f"notification not saved: {e!r}")


def recent(store, user_id: str) -> dict:
    """Newest 50 and how many of those are unread."""
    items = store.table.query(KeyConditionExpression="pk = :pk AND begins_with(sk, :p)",
                              ExpressionAttributeValues={":pk": _pk(user_id), ":p": "NOTE#"},
                              ScanIndexForward=False, Limit=LIST_MAX)["Items"]
    notes = [{"id": i["sk"][len("NOTE#"):], "kind": i["kind"], "title": i["title"], "body": i["body"],
              "link": i["link"], "read": bool(i["read"])} for i in items]
    return {"notifications": notes, "unread": sum(not n["read"] for n in notes)}


def mark_read(store, user_id: str, ids: list[str] | None = None) -> None:
    """Mark the given notification ids read; ids None means every one of the newest 50."""
    ids = ids if ids is not None else [n["id"] for n in recent(store, user_id)["notifications"] if not n["read"]]
    for nid in ids[:LIST_MAX]:
        try:
            store.table.update_item(Key={"pk": _pk(user_id), "sk": f"NOTE#{nid}"}, UpdateExpression="SET #r = :t",
                                    ConditionExpression="attribute_exists(pk)", ExpressionAttributeNames={"#r": "read"},
                                    ExpressionAttributeValues={":t": True})
        except store.table.meta.client.exceptions.ConditionalCheckFailedException:
            pass


def recipe_outcome(store, rid: str, item: dict | None, ok: bool, asking: bool = False) -> None:
    """One notification for the recipe's owner when reading the video ended (key: once per recipe and outcome)."""
    from handlers.identity import owner_of
    try:
        item = item or store.get(rid)
        title = ((item.get("recipe") or {}).get("title")) or "Your video"
        if not ok:
            tell(store, owner_of(item), "recipe_failed", "We couldn't read your video", f"{plain(title, 60)} did not work. Try another video.",
                 f"/recipe/{rid}", key=f"recipe#{rid}#failed")
        else:
            tell(store, owner_of(item), "recipe_ready", f"{plain(title, 60)} is ready",
                 "Paati has a few questions about it." if asking else "Your recipe is ready to cook.", f"/recipe/{rid}",
                 key=f"recipe#{rid}#ready")
    except Exception as e:
        print(f"notification not saved: {e!r}")
