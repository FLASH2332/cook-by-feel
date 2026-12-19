"""Calendar settings and the Nylas connection, one item per user: pk=USER#<id>, sk=CALENDAR. The grant id stays here.
CALENDAR#users lists the users with settings, for the daily job."""
import secrets
import time
from decimal import Decimal

STATE_LIFE = 600
DEFAULTS = {"lead_days": [7, 1], "festivals": True, "email_opt_in": False}
INDEX = "CALENDAR#users"


def _key(user: str) -> dict:
    return {"pk": f"USER#{user}", "sk": "CALENDAR"}


def new_state(store, user: str, redirect_uri: str, provider: str) -> str:
    """A one-time sign-in state, tied to this user and redirect address, good for 10 minutes."""
    state = f"nylas.{secrets.token_urlsafe(24)}"
    now = int(time.time())
    store.table.put_item(Item={"pk": f"USER#{user}", "sk": f"CALSTATE#{state}", "redirect": redirect_uri, "provider": provider,
                               "until": now + STATE_LIFE, "expires": now + STATE_LIFE + 3600})
    return state


def take_state(store, user: str, state: str) -> tuple[str, str] | None:
    """(redirect address, provider) for a valid state of this user; the state is used up either way. None if wrong, used or old."""
    try:
        old = store.table.delete_item(Key={"pk": f"USER#{user}", "sk": f"CALSTATE#{state}"}, ReturnValues="ALL_OLD",
                                      ConditionExpression="attribute_exists(pk)").get("Attributes")
    except store.table.meta.client.exceptions.ConditionalCheckFailedException:
        return None
    return (old["redirect"], old["provider"]) if old and int(old["until"]) >= time.time() else None


def get(store, user: str) -> dict:
    """The stored settings (defaults filled in); `grant_id` is None when no calendar is connected."""
    item = store.table.get_item(Key=_key(user)).get("Item") or {}
    return {"grant_id": item.get("grant_id"), "email": item.get("email"), "provider": item.get("provider"),
            "expired": bool(item.get("expired")), "calendar_id": item.get("calendar_id"), "calendar_name": item.get("calendar_name"),
            "lead_days": [int(d) for d in item.get("lead_days", DEFAULTS["lead_days"])],
            "festivals": item.get("festivals", DEFAULTS["festivals"]), "email_opt_in": item.get("email_opt_in", False),
            "email_to": item.get("email_to"), "email_status": item.get("email_status")}


def save(store, user: str, **fields) -> None:
    """Change some fields (creating the item and the user's place in the index if new). None removes a field."""
    sets = {k: (Decimal(v) if isinstance(v, int) and not isinstance(v, bool) else [Decimal(d) for d in v] if k == "lead_days" else v)
            for k, v in fields.items() if v is not None}
    gone = [k for k, v in fields.items() if v is None]
    expr = ("SET " + ", ".join(f"#{k} = :{k}" for k in sets) if sets else "") + (" REMOVE " + ", ".join(f"#{k}" for k in gone) if gone else "")
    if not expr:
        return
    store.table.update_item(Key=_key(user), UpdateExpression=expr.strip(),
                            ExpressionAttributeNames={f"#{k}": k for k in fields},
                            **({"ExpressionAttributeValues": {f":{k}": v for k, v in sets.items()}} if sets else {}))
    store.table.put_item(Item={"pk": INDEX, "sk": user})


def enrol(store, user: str) -> None:
    """Put a signed-in person in the daily job, so festival reminders need no settings first."""
    store.table.put_item(Item={"pk": INDEX, "sk": user})


def users(store):
    """Every user id with calendar settings, page by page."""
    start = {}
    while True:
        page = store.table.query(KeyConditionExpression="pk = :p", ExpressionAttributeValues={":p": INDEX}, **start)
        yield from (i["sk"] for i in page["Items"])
        if "LastEvaluatedKey" not in page:
            return
        start = {"ExclusiveStartKey": page["LastEvaluatedKey"]}
