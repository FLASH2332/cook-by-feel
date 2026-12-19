"""Who is calling: the owner (app key, scripts), a signed-in account, a guest, or nobody. See the wave B design."""
import hmac
import os
import re

OWNER = "default"   # the owner's id keeps the keys the app used before it had accounts
GUEST_ID = re.compile(r"[0-9a-f]{32}")


def _user(uid: str, email: str | None = None, guest: bool = False) -> dict:
    return {"id": uid, "email": email, "guest": guest}


def by_email(email: str, uid: str) -> dict:
    owner = os.environ.get("OWNER_EMAIL", "").strip().lower()
    return _user(OWNER if owner and email.lower() == owner else uid, email)


def current_user(event: dict) -> dict | None:
    headers = event.get("headers") or {}
    key, expected = headers.get("x-andaaz-key", ""), os.environ.get("APP_KEY", "")
    if expected and hmac.compare_digest(key.encode(), expected.encode()):
        return _user(OWNER)
    bearer = headers.get("authorization", "").removeprefix("Bearer ").strip()
    if bearer.startswith("dev:") and os.environ.get("LOCAL_AUTH") == "1":   # scripts/local.py only
        email = bearer[4:].strip().lower()
        return by_email(email, f"dev-{email}") if "@" in email else None
    # wave-b/login: Cognito access tokens
    guest = headers.get("x-guest-id", "")
    return _user(f"guest:{guest}", guest=True) if GUEST_ID.fullmatch(guest) else None


def account(event: dict) -> dict | None:
    """The signed-in user, or None for a guest or a stranger."""
    user = current_user(event)
    return None if not user or user["guest"] else user
