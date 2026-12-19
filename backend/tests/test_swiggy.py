"""The Swiggy MCP client with a fake network: allowlist, JSON and SSE replies, 401, 429, token hygiene."""
import json

import pytest

from handlers import swiggy
from handlers.swiggy import Client, SwiggyError

TOKEN = "tok-SECRET-123"


class Net:
    """Scripted replies for swiggy._send; records every request."""

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append((url, headers, json.loads(body) if body else None))
        return self.replies.pop(0) if self.replies else self.default(json.loads(body))

    @staticmethod
    def default(req):
        if req["method"] == "tools/call":
            return 200, {}, json.dumps({"jsonrpc": "2.0", "id": req["id"], "result": {"structuredContent": {"success": True, "data": {"ok": req["params"]["name"]}}}})
        return 200, {"mcp-session-id": "s1"}, json.dumps({"jsonrpc": "2.0", "id": req.get("id"), "result": {}})


@pytest.fixture
def net(monkeypatch):
    n = Net()
    monkeypatch.setattr(swiggy, "_send", n)
    return n


def test_only_four_tools_can_be_called(net):
    c = Client(TOKEN)
    for bad in ("checkout", "get_payment_options", "place_order", "apply_coupon", "clear_cart", "track_order", "report_error", ""):
        with pytest.raises(SwiggyError) as e:
            c.tool(bad, {})
        assert e.value.kind == "blocked"
    assert net.calls == []   # nothing even left the machine
    assert Client(TOKEN).tool("get_cart", {}) == {"ok": "get_cart"}
    assert {"get_addresses", "search_products", "get_cart", "update_cart"} == swiggy.ALLOWED


def test_session_id_is_sent_back_and_token_is_a_bearer(net):
    Client(TOKEN).tool("get_cart", {})
    methods = [c[2].get("method") for c in net.calls]
    assert methods == ["initialize", "notifications/initialized", "tools/call"]
    assert net.calls[2][1]["mcp-session-id"] == "s1" and net.calls[2][1]["authorization"] == f"Bearer {TOKEN}"


def test_sse_reply_is_read(monkeypatch):
    def sse(method, url, headers, body, timeout):
        req = json.loads(body)
        if req["method"] != "tools/call":
            return 200, {}, json.dumps({"id": req.get("id"), "result": {}})
        msg = {"jsonrpc": "2.0", "id": req["id"], "result": {"structuredContent": {"data": {"items": []}}}}
        return 200, {"content-type": "text/event-stream"}, f"event: message\ndata: {json.dumps({'jsonrpc': '2.0', 'method': 'ping'})}\n\nevent: message\ndata: {json.dumps(msg)}\n\n"
    monkeypatch.setattr(swiggy, "_send", sse)
    assert Client(TOKEN).tool("get_cart", {}) == {"items": []}


def test_401_means_connect_again_and_does_not_leak_the_token(monkeypatch):
    monkeypatch.setattr(swiggy, "_send", lambda *a: (401, {}, f"bad {TOKEN}"))
    with pytest.raises(SwiggyError) as e:
        Client(TOKEN).tool("get_cart", {})
    assert e.value.kind == "auth" and TOKEN not in str(e.value)


def test_rpc_error_32001_is_auth(monkeypatch):
    monkeypatch.setattr(swiggy, "_send", lambda m, u, h, b, t: (200, {}, json.dumps({"id": json.loads(b)["id"], "error": {"code": -32001, "message": "x"}})))
    with pytest.raises(SwiggyError) as e:
        Client(TOKEN).tool("get_cart", {})
    assert e.value.kind == "auth"


def test_429_waits_the_retry_after_once_then_works(monkeypatch):
    slept, seen = [], []

    def send(method, url, headers, body, timeout):
        seen.append(1)
        return (429, {"retry-after": "2"}, "") if len(seen) == 1 else Net.default(json.loads(body))
    monkeypatch.setattr(swiggy, "_send", send)
    assert Client(TOKEN, sleep=slept.append).tool("get_cart", {}) == {"ok": "get_cart"}
    assert slept == [2]


def test_429_with_a_long_wait_is_not_waited_for(monkeypatch):
    slept = []
    monkeypatch.setattr(swiggy, "_send", lambda *a: (429, {"retry-after": "120"}, ""))
    with pytest.raises(SwiggyError) as e:
        Client(TOKEN, sleep=slept.append).tool("get_cart", {})
    assert e.value.kind == "rate" and e.value.retry_after == 120 and slept == []


def test_429_twice_gives_up(monkeypatch):
    monkeypatch.setattr(swiggy, "_send", lambda *a: (429, {"retry-after": "1"}, ""))
    with pytest.raises(SwiggyError) as e:
        Client(TOKEN, sleep=lambda s: None).tool("get_cart", {})
    assert e.value.kind == "rate"


def test_tool_failure_envelope_and_is_error(monkeypatch):
    for result in ({"isError": True, "content": [{"type": "text", "text": "x"}]},
                   {"structuredContent": {"success": False, "error": {"message": "Out of area"}}}):
        def send(m, u, h, b, t, result=result):
            req = json.loads(b)
            return 200, {}, json.dumps({"id": req.get("id"), "result": result if req["method"] == "tools/call" else {}})
        monkeypatch.setattr(swiggy, "_send", send)
        with pytest.raises(SwiggyError) as e:
            Client(TOKEN).tool("get_cart", {})
        assert e.value.kind == "tool"


def test_text_json_content_is_used_when_there_is_no_structured_content(monkeypatch):
    def send(m, u, h, b, t):
        req = json.loads(b)
        res = {"content": [{"type": "text", "text": json.dumps({"success": True, "data": {"a": 1}})}]}
        return 200, {}, json.dumps({"id": req.get("id"), "result": res if req["method"] == "tools/call" else {}})
    monkeypatch.setattr(swiggy, "_send", send)
    assert Client(TOKEN).tool("get_cart", {}) == {"a": 1}


def test_staging_url_sets_the_oauth_origin(monkeypatch):
    monkeypatch.setenv("SWIGGY_MCP_URL", "https://mcp-staging.swiggy.com/im")
    assert swiggy.origin() == "https://mcp-staging.swiggy.com"
    assert swiggy.authorize_url("c", "http://localhost:5173/", "ch", "swiggy.x").startswith("https://mcp-staging.swiggy.com/auth/authorize?")


def test_pkce_challenge_matches_verifier():
    import base64, hashlib
    v, c = swiggy.pkce()
    assert c == base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode() and len(v) >= 43
