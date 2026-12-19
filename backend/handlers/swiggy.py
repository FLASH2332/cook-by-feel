"""A small client for Swiggy's Instamart MCP server (JSON-RPC over streamable HTTP) and its OAuth endpoints.

Only four tools can ever be called (ALLOWED). Tokens are never put in an error, a log line or a return value.
"""
import base64
import hashlib
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

ALLOWED = frozenset({"get_addresses", "search_products", "get_cart", "update_cart"})   # no checkout, payment, orders
DEFAULT_URL = "https://mcp.swiggy.com/im"
PROTOCOL = "2025-03-26"
MAX_WAIT = 10   # longest Retry-After we sit through, seconds


class SwiggyError(Exception):
    """kind: auth (connect again), rate, input, upstream, tool (Swiggy said no), shape, blocked."""

    def __init__(self, kind: str, message: str, retry_after: int | None = None):
        super().__init__(message)
        self.kind, self.retry_after = kind, retry_after


def mcp_url() -> str:
    return os.environ.get("SWIGGY_MCP_URL") or DEFAULT_URL


def origin() -> str:
    p = urllib.parse.urlsplit(mcp_url())
    return f"{p.scheme}://{p.netloc}"


def _send(method: str, url: str, headers: dict, body: bytes | None, timeout: float) -> tuple[int, dict, str]:
    """One HTTP call -> (status, lower-case headers, text). Tests replace this."""
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as r:   # noqa: S310 (https URLs from settings)
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise SwiggyError("upstream", "Swiggy could not be reached just now.") from None


def _events(text: str) -> list:
    """The JSON messages in a reply: a plain JSON body, or server-sent events (data: lines)."""
    text = text.strip()
    if not text:
        return []
    if text[0] in "{[":
        out = json.loads(text)
        return out if isinstance(out, list) else [out]
    messages, data = [], []
    for line in text.splitlines() + [""]:
        if line.startswith("data:"):
            data.append(line[5:].lstrip())
        elif not line.strip() and data:
            try:
                messages.append(json.loads("\n".join(data)))
            except json.JSONDecodeError:
                pass
            data = []
    return messages


def _retry_after(headers: dict) -> int | None:
    try:
        return max(0, int(float(headers.get("retry-after", ""))))
    except ValueError:
        return None


class Client:
    def __init__(self, token: str, budget: float = 25.0, sleep=time.sleep):
        self._token, self._session, self._ready, self._id = token, None, False, 0
        self._end, self._sleep = time.monotonic() + budget, sleep

    def _post(self, payload: dict) -> list:
        headers = {"content-type": "application/json", "accept": "application/json, text/event-stream",
                   "authorization": f"Bearer {self._token}"}
        if self._session:
            headers["mcp-session-id"] = self._session
        for attempt in (0, 1):
            left = self._end - time.monotonic()
            if left < 2:
                raise SwiggyError("upstream", "Swiggy is taking too long. Please try again.")
            status, got, text = _send("POST", mcp_url(), headers, json.dumps(payload).encode(), left)
            if status == 429:
                wait = _retry_after(got)
                if attempt == 0 and wait is not None and wait <= MAX_WAIT and wait + 3 < left:
                    self._sleep(wait)   # the request was refused, so asking again cannot double anything
                    continue
                raise SwiggyError("rate", "Swiggy asks us to slow down. Try again in a minute.", wait)
            break
        if status == 401:
            raise SwiggyError("auth", "Connect Swiggy again.")
        if status == 400:
            raise SwiggyError("input", "Swiggy did not accept that request.")
        if status in (502, 503, 504) or status >= 500:
            raise SwiggyError("upstream", "Swiggy had a problem just now. Please try again.")
        if status >= 300:
            raise SwiggyError("upstream", f"Swiggy answered {status}.")
        self._session = got.get("mcp-session-id") or self._session
        try:
            return _events(text)
        except json.JSONDecodeError:
            raise SwiggyError("shape", "Swiggy's answer was not understood.") from None

    def _rpc(self, method: str, params: dict) -> dict:
        self._id += 1
        replies = [m for m in self._post({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params})
                   if isinstance(m, dict) and m.get("id") == self._id]
        if not replies:
            raise SwiggyError("shape", "Swiggy's answer was not understood.")
        reply = replies[-1]
        if (err := reply.get("error")) is not None:
            code = err.get("code") if isinstance(err, dict) else None
            if code == -32001:
                raise SwiggyError("auth", "Connect Swiggy again.")
            if code == -32000:
                raise SwiggyError("rate", "Swiggy asks us to slow down. Try again in a minute.")
            raise SwiggyError("upstream", "Swiggy had a problem just now. Please try again.")
        return reply.get("result") if isinstance(reply.get("result"), dict) else {}

    def _start(self) -> None:
        self._rpc("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                 "clientInfo": {"name": "andaaz", "version": "1"}})
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self._ready = True

    def tool(self, name: str, arguments: dict) -> dict:
        """The `data` of a tool's answer. Raises SwiggyError for anything else."""
        if name not in ALLOWED:
            raise SwiggyError("blocked", f"{name} is not something Andaaz may do.")
        if not self._ready:
            self._start()
        result = self._rpc("tools/call", {"name": name, "arguments": arguments})
        body = result.get("structuredContent")
        if not isinstance(body, dict):
            try:
                body = json.loads(next(c["text"] for c in result.get("content") or [] if c.get("type") == "text"))
            except (StopIteration, KeyError, TypeError, json.JSONDecodeError):
                body = None
        if result.get("isError") or (isinstance(body, dict) and body.get("success") is False):
            err = body.get("error") if isinstance(body, dict) else None
            msg = str(err.get("message") if isinstance(err, dict) else "")[:200]
            raise SwiggyError("tool", msg or "Swiggy could not do that.")
        if not isinstance(body, dict):
            raise SwiggyError("shape", "Swiggy's answer was not understood.")
        data = body.get("data", body)
        return data if isinstance(data, dict) else {}


# ---- OAuth 2.1 with PKCE (Swiggy's own page takes the phone number and OTP) ------------------------------------

def _json_post(path: str, body: dict) -> dict:
    status, _, text = _send("POST", origin() + path, {"content-type": "application/json", "accept": "application/json"},
                            json.dumps(body).encode(), 15)
    try:
        data = json.loads(text) if text.strip() else {}
    except json.JSONDecodeError:
        data = {}
    if status >= 300 or not isinstance(data, dict):
        # Only the OAuth error code is repeated, never anything that could hold a token.
        code = data.get("error") if isinstance(data, dict) and isinstance(data.get("error"), str) else ""
        raise SwiggyError("auth" if status in (400, 401) else "upstream", f"Swiggy refused ({status}) {code[:40]}".strip())
    return data


def register(redirect_uri: str) -> str:
    """Dynamic client registration (RFC 7591): the client id for this redirect address."""
    data = _json_post("/auth/register", {
        "client_name": "Andaaz", "redirect_uris": [redirect_uri], "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"], "token_endpoint_auth_method": "none", "scope": "mcp:tools"})
    cid = data.get("client_id")
    if not isinstance(cid, str) or not cid:
        raise SwiggyError("shape", "Swiggy's answer was not understood.")
    return cid


def pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    return verifier, base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


def authorize_url(client_id: str, redirect_uri: str, challenge: str, state: str) -> str:
    return origin() + "/auth/authorize?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": client_id, "redirect_uri": redirect_uri, "code_challenge": challenge,
        "code_challenge_method": "S256", "state": state, "scope": "mcp:tools"})


def _tokens(data: dict) -> dict:
    access, refresh = data.get("access_token"), data.get("refresh_token")
    if not isinstance(access, str) or not access:
        raise SwiggyError("shape", "Swiggy's answer was not understood.")
    try:
        ttl = int(data.get("expires_in") or 432000)
    except (TypeError, ValueError):
        ttl = 432000
    return {"access": access, "refresh": refresh if isinstance(refresh, str) else "", "expires_at": int(time.time()) + ttl}


def exchange(code: str, verifier: str, redirect_uri: str, client_id: str) -> dict:
    return _tokens(_json_post("/auth/token", {"grant_type": "authorization_code", "code": code,
                                              "code_verifier": verifier, "redirect_uri": redirect_uri, "client_id": client_id}))


def refresh(refresh_token: str, client_id: str) -> dict:
    return _tokens(_json_post("/auth/token", {"grant_type": "refresh_token", "refresh_token": refresh_token,
                                              "client_id": client_id}))


def logout(token: str) -> None:
    """Best effort: end the session at Swiggy too."""
    try:
        _send("POST", origin() + "/auth/logout", {"authorization": f"Bearer {token}", "content-type": "application/json"},
              b"{}", 10)
    except SwiggyError:
        pass
