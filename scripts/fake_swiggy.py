"""A fake Swiggy Instamart (OAuth + MCP over streamable HTTP) with a small catalogue, to try groceries with no Swiggy account.

    uv run scripts/fake_swiggy.py          # http://localhost:8030
    # .env: SWIGGY_MCP_URL=http://localhost:8030/im

/auth/authorize sends the browser straight back with a code (no phone or OTP). The cart lives in memory;
update_cart replaces it, like the real one. The tool list has no checkout. Replies alternate between JSON and SSE.
"""
import json
import secrets
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def p(name, pack, price, spin, brand="Fake", stock=True, mx=5):
    return {"displayName": name, "brand": brand, "productId": "p-" + spin, "inStock": stock, "isAvail": True, "variations": [{
        "spinId": spin, "skuId": "sku-" + spin, "quantityDescription": pack, "displayName": name, "brandName": brand,
        "price": {"mrp": price + 10, "offerPrice": price}, "isInStockAndAvailable": stock, "maxQuantity": mx,
        "imageUrl": "https://placehold.co/80x80?text=" + urllib.parse.quote(name[:12])}]}


CATALOG = {
    "rice": [p("Sona Masoori Rice", "1 kg", 80, "rice1"), p("Sona Masoori Rice", "5 kg", 380, "rice5"), p("Basmati Rice", "1 kg", 140, "bas1")],
    "moong dal": [p("Moong Dal Split", "500 g", 70, "moong")],
    "jaggery": [p("Jaggery Powder", "500 g", 60, "jagp"), p("Jaggery Block", "500 g", 55, "jagb")],
    "ghee": [p("Cow Ghee", "200 ml", 140, "ghee200"), p("Cow Ghee", "1 L", 640, "ghee1l"), p("Ghee Biscuits", "100 g", 30, "gbis")],
    "salt": [p("Iodised Salt", "1 kg", 28, "salt")],
    "cashew": [p("Cashew Nuts", "100 g", 110, "cash"), p("Roasted Salted Cashew", "100 g", 120, "cashr")],
    "cardamom": [p("Cardamom Pods", "50 g", 180, "card", stock=False)],
    "turmeric": [p("Turmeric Haldi for Puja", "50 g", 15, "tpuja"), p("Turmeric Powder", "100 g", 35, "turm")],
}
CART: dict[str, int] = {}
TOKENS = {"access": "fake-access", "refresh": "fake-refresh"}
STATE = {"calls": 0}


def tool(name: str, args: dict) -> dict:
    if name == "get_addresses":
        return {"success": True, "data": {"addresses": [{"id": "addr1", "addressLine": "12 Fake Street, Chennai", "addressTag": "Home"},
                                                        {"id": "addr2", "addressLine": "Office, Fake Tower", "addressTag": "Work"}],
                                          "resolution": {"defaultAddressId": "addr1"}}}
    if name == "search_products":
        q = str(args.get("query", "")).lower()
        return {"success": True, "data": {"products": CATALOG.get(q, []), "nextOffset": "0"}}
    if name == "update_cart":
        for i in args["items"]:   # a real cart caps quantities and drops out-of-stock items
            CART[i["spinId"]] = i["quantity"]
        keep = {i["spinId"] for i in args["items"]}
        for s in list(CART):
            if s not in keep:
                del CART[s]
    if name in ("get_cart", "update_cart"):
        return {"success": True, "data": {"cartTotalAmount": "0", "items": [
            {"spinId": s, "skuId": "sku-" + s.removeprefix("sku-"), "itemName": s, "quantity": q} for s, q in CART.items()]}}
    return {"success": False, "error": {"message": f"Unknown tool {name}"}}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, ctype="application/json", extra=None):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(data)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        if u.path == "/auth/authorize":
            q = urllib.parse.parse_qs(u.query)
            back = q["redirect_uri"][0] + ("&" if "?" in q["redirect_uri"][0] else "?") + urllib.parse.urlencode(
                {"code": secrets.token_hex(8), "state": q["state"][0]})
            self._send(302, "", extra={"location": back})
        else:
            self._send(404, "{}")

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("content-length") or 0))
        body = json.loads(raw or b"{}")
        path = urllib.parse.urlsplit(self.path).path
        if path == "/auth/register":
            return self._send(201, json.dumps({"client_id": "fake-client", "redirect_uris": body.get("redirect_uris")}))
        if path == "/auth/token":
            return self._send(200, json.dumps({"access_token": TOKENS["access"], "refresh_token": TOKENS["refresh"],
                                               "token_type": "Bearer", "expires_in": 432000, "scope": "mcp:tools"}))
        if path == "/auth/logout":
            return self._send(200, "{}")
        if path != "/im":
            return self._send(404, "{}")
        if self.headers.get("authorization") != f"Bearer {TOKENS['access']}":
            return self._send(401, json.dumps({"error": "unauthorized"}))
        if "id" not in body:
            return self._send(202, "")
        STATE["calls"] += 1
        if body["method"] == "initialize":
            result = {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "fake-instamart"}}
        elif body["method"] == "tools/call":
            result = {"structuredContent": tool(body["params"]["name"], body["params"].get("arguments") or {})}
        else:
            result = {}
        msg = json.dumps({"jsonrpc": "2.0", "id": body["id"], "result": result})
        if STATE["calls"] % 2:   # both reply styles get exercised
            return self._send(200, msg, extra={"mcp-session-id": "fake-session"})
        self._send(200, f"event: message\ndata: {msg}\n\n", "text/event-stream", {"mcp-session-id": "fake-session"})

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    print("Fake Swiggy on http://localhost:8030 (set SWIGGY_MCP_URL=http://localhost:8030/im)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8030), Handler).serve_forever()
