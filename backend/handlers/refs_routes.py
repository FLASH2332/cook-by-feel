"""GET /references?q=&kind=: pictures of an ingredient or utensil (Wikimedia Commons), cached in S3."""
from andaaz import references
from handlers.api import _error, _reply


def _get(event, store):
    params = event.get("queryStringParameters") or {}
    q, kind = (params.get("q") or "").strip(), params.get("kind", "ingredient")
    if not 0 < len(q) <= references.MAX_Q:
        return _error(400, f"q must be 1 to {references.MAX_Q} characters")
    if kind not in references.KINDS:
        return _error(400, "kind must be ingredient or utensil")
    try:
        return _reply(200, references.lookup(store, q, kind))
    except Exception as e:
        print(f"[references] {q}: {e}")
        return _error(502, "Could not reach Wikimedia Commons just now")


OTHER = {"GET /references": _get}
