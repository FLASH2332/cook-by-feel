"""Who is calling: the owner (app key, scripts), a signed-in account, a guest, or nobody. See the wave B design."""
import base64
import hashlib
import hmac
import json
import os
import re
import time

OWNER = "default"   # the owner's id keeps the keys the app used before it had accounts
GUEST_ID = re.compile(r"[0-9a-f]{32}")
CACHE_SECONDS, CACHE_SIZE = 300, 256
_verified: dict[str, tuple[float, dict]] = {}   # sha256(token) -> (valid until, user)


def _user(uid: str, email: str | None = None, guest: bool = False) -> dict:
    return {"id": uid, "email": email, "guest": guest}


def by_email(email: str, uid: str, verified: bool = True) -> dict:
    owner = os.environ.get("OWNER_EMAIL", "").strip().lower()
    # An unverified address is not kept: it may be someone else's, and reminders are emailed to it.
    return _user(OWNER if verified and owner and email.lower() == owner else uid, email if verified else None)


def owner_of(item: dict) -> str:
    """Whose recipe this is. Recipes saved before accounts belong to the owner."""
    return item.get("owner") or OWNER


def _payload(token: str) -> dict:
    """The claims inside a JWT. Not a signature check: Cognito's GetUser is that (see _cognito)."""
    try:
        part = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (IndexError, ValueError):
        return {}
    return claims if isinstance(claims, dict) else {}


def _get_user(token: str) -> dict:
    import boto3
    return boto3.client("cognito-idp").get_user(AccessToken=token)


def _cognito(token: str) -> dict | None:
    pool, client = os.environ.get("COGNITO_POOL_ID", ""), os.environ.get("COGNITO_CLIENT_ID", "")
    now, digest = time.time(), hashlib.sha256(token.encode()).hexdigest()
    if (hit := _verified.get(digest)) and hit[0] > now:
        return hit[1]
    claims = _payload(token)
    exp = claims.get("exp")
    # GetUser accepts a token from any user pool, so make sure it is ours and an access token.
    if not (pool and client and claims.get("client_id") == client and claims.get("token_use") == "access"
            and claims.get("iss") == f"https://cognito-idp.{pool.split('_')[0]}.amazonaws.com/{pool}"
            and isinstance(exp, (int, float)) and exp > now):
        return None
    try:
        reply = _get_user(token)
    except Exception:   # expired, revoked, signed out, or Cognito unreachable: not signed in
        return None
    attrs = {a["Name"]: a["Value"] for a in reply.get("UserAttributes", [])}
    user = by_email(attrs.get("email", ""), attrs.get("sub") or reply["Username"],
                    attrs.get("email_verified") == "true")
    if len(_verified) >= CACHE_SIZE:
        _verified.pop(next(iter(_verified)))
    _verified[digest] = (min(now + CACHE_SECONDS, exp), user)
    return user


def current_user(event: dict) -> dict | None:
    if "_user" in event:   # api.handler looks it up once per request
        return event["_user"]
    event["_user"] = user = _lookup(event.get("headers") or {})
    return user


def _lookup(headers: dict) -> dict | None:
    headers = {k: v or "" for k, v in headers.items()}
    key, expected = headers.get("x-andaaz-key", ""), os.environ.get("APP_KEY", "")
    if expected and hmac.compare_digest(key.encode(), expected.encode()):
        return _user(OWNER)
    if bearer := headers.get("authorization", "").removeprefix("Bearer ").strip():
        if bearer.startswith("dev:") and os.environ.get("LOCAL_AUTH") == "1":   # scripts/local.py only
            email = bearer[4:].strip().lower()
            return by_email(email, f"dev-{email}") if "@" in email else None
        return _cognito(bearer)   # a bad token is never a guest
    guest = headers.get("x-guest-id", "")
    return _user(f"guest:{guest}", guest=True) if GUEST_ID.fullmatch(guest) else None


def account(event: dict) -> dict | None:
    """The signed-in user, or None for a guest or a stranger."""
    user = current_user(event)
    return None if not user or user["guest"] else user
