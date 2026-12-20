"""Your rewrites over the cook's recipe, feedback after cooking, and the adjustments it proposes."""
import json
from datetime import datetime, timezone

from andaaz import credits, edits, feedback
from handlers.api import _error, _reply
from handlers.identity import current_user, owner_of


def _now():
    return datetime.now(timezone.utc)


def _body(event):
    try:
        return json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return None


def personalise(recipe, item, store):
    """After family measures: your edits, then accepted adjustments. Used by GET recipe, plan, chat and audio."""
    if not recipe:
        return recipe
    doc = json.loads(item.get("overrides") or "{}")
    mine = edits.apply_edits(recipe, doc.get("edits", []))
    return credits.at_read(feedback.apply_adjustments(mine, store.learned(owner_of(item)), _now()), doc.get("edits", []))


def _edit(rid, item, store, event):
    body = _body(event)
    if not isinstance(body, dict):
        return _error(400, "Body must be a JSON object")
    if not item["recipe"]:
        return _error(409, "The recipe is not ready yet")
    target, oid, field, value = (body.get(k) for k in ("target", "id", "field", "value"))
    value = value if target != "ingredient" or isinstance(value, dict) else {}
    why = edits.problem(item["recipe"], target, oid, field, value)
    if why:
        return _error(400, why)
    edit = store.mutate_overrides(rid, lambda doc: edits.record(doc, target, oid, field, value, _now().isoformat()))
    return _reply(200, edit)


def _revert(rid, item, store, event):
    eid = (event.get("pathParameters") or {}).get("editId", "")
    edit = store.mutate_overrides(rid, lambda doc: edits.revert(doc, eid, _now().isoformat()))
    return _reply(200, edit) if edit else _error(404, "No such edit")


def _feedback(rid, item, store, event):
    body = _body(event)
    if not isinstance(body, dict):
        return _error(400, "Body must be a JSON object")
    if not item["recipe"]:
        return _error(409, "The recipe is not ready yet")
    aspects, text = body.get("aspects") or [], body.get("text") or ""
    if not isinstance(text, str):
        return _error(400, "text must be text")
    text = text.strip()
    if not isinstance(aspects, list) or any(not isinstance(a, str) or a not in feedback.ASPECTS for a in aspects):
        return _error(400, f"aspects must be some of {', '.join(feedback.ASPECTS)}")
    if not (aspects or text) or len(text) > feedback.MAX_TEXT:
        return _error(400, f"Pick how it turned out or write up to {feedback.MAX_TEXT} characters")
    now = _now()
    from handlers.assist_routes import recipe_with_family
    proposals = feedback.propose(recipe_with_family(item, store), aspects, store.learned(owner_of(item)), now)
    for p in proposals:
        store.put_learned(owner_of(item), p)

    def save(doc):
        doc.setdefault("feedback", []).append(
            {"at": now.isoformat(), "aspects": aspects, "text": text, "proposals": [p["id"] for p in proposals]})
    store.mutate_overrides(rid, save)
    return _reply(201, {"proposals": proposals})


def _learned(event, store):
    now, user = _now(), current_user(event)
    items = [{**a, "status": a["status"] if now < datetime.fromisoformat(a["expires_at"]) else "expired"}
             for a in (store.learned(user["id"]) if user else [])]
    return _reply(200, sorted(items, key=lambda a: a["created_at"], reverse=True))


def _learned_edit(event, store):
    body = _body(event)
    aid = (event.get("pathParameters") or {}).get("id", "")
    uid = current_user(event)["id"]
    adj = next((a for a in store.learned(uid) if a["id"] == aid), None)
    if not adj:
        return _error(404, "No such adjustment")
    if not isinstance(body, dict) or not {"status", "pct"} & body.keys():
        return _error(400, "Send a status and/or pct")
    if "status" in body and body["status"] not in feedback.STATUSES:
        return _error(400, "status must be proposed, accepted or rejected")
    pct = body.get("pct", adj["pct"])
    if type(pct) is not int or not 0 < abs(pct) <= feedback.CAP:
        return _error(400, f"pct must be a whole number from -{feedback.CAP} to {feedback.CAP}, not 0")
    now = _now()
    adj = {**adj, "pct": pct, "status": body.get("status", adj["status"])}
    if body.get("status") == "accepted":  # accepting (again) starts a fresh expiry window
        adj.update(accepted_at=now.isoformat(), expires_at=feedback.expires(now))
    store.put_learned(uid, adj)
    return _reply(200, adj)


RECIPE = {
    "PATCH /recipes/{id}/edits": _edit,
    "POST /recipes/{id}/edits/{editId}/revert": _revert,
    "POST /recipes/{id}/feedback": _feedback,
}
OTHER = {
    "GET /family/learned": _learned,
    "PATCH /family/learned/{id}": _learned_edit,
}
