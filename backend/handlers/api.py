"""HTTP API: create a recipe, start processing it, read it back."""
import hmac
import json
import os
import uuid

MAX_BYTES = 500 * 1024 * 1024
EXTENSIONS = (".mp4", ".mov")


def _reply(status: int, body: dict) -> dict:
    return {"statusCode": status, "headers": {"content-type": "application/json"},
            "body": json.dumps(body, ensure_ascii=False)}


def _error(status: int, message: str) -> dict:
    return _reply(status, {"error": message})


def _has_key(event: dict) -> bool:
    expected = os.environ.get("APP_KEY", "")
    given = (event.get("headers") or {}).get("x-andaaz-key", "")
    return bool(expected) and hmac.compare_digest(given.encode(), expected.encode())


def _create(event: dict, store) -> dict:
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return _error(400, "Body must be JSON")
    if not isinstance(body, dict) or body.get("consent") is not True:
        return _error(400, "The family's consent is needed before uploading")
    filename, size = body.get("filename"), body.get("size")
    extension = os.path.splitext(filename)[1].lower() if isinstance(filename, str) else ""
    if extension not in EXTENSIONS:
        return _error(400, "Upload an .mp4 or .mov video")
    if type(size) is not int or not 0 < size <= MAX_BYTES:
        return _error(400, "Videos can be up to 500 MB")
    rid = uuid.uuid4().hex
    # The client's filename never becomes part of the key; only its extension does.
    return _reply(201, {"id": rid, "uploadUrl": store.create(rid, f"source{extension}")})


def _process(rid: str, item: dict, store) -> dict:
    uploaded = store.head(item["upload_key"])
    if not uploaded:
        return _error(409, "The video has not finished uploading")
    if uploaded["size"] > MAX_BYTES:
        return _error(400, "Videos can be up to 500 MB")
    if not store.claim(rid):
        return _error(409, "This video is already being processed")
    if not store.reuse_cached(rid, uploaded["etag"]):
        store.start(rid, uploaded["etag"])
    return _reply(202, {})


def handler(event, context, store=None):
    if store is None:
        from handlers.store import Store
        store = Store()
    route = event.get("routeKey", "")
    if route.startswith("POST ") and not _has_key(event):
        return _error(401, "Wrong or missing app key")
    if route == "POST /recipes":
        return _create(event, store)

    rid = (event.get("pathParameters") or {}).get("id", "")
    item = store.get(rid)
    if not item:
        return _error(404, "Recipe not found")
    if route == "POST /recipes/{id}/process":
        return _process(rid, item, store)
    if route == "GET /recipes/{id}":
        ready = item["status"] in ("READY", "ASKING")
        return _reply(200, {"status": item["status"], "stage": item["stage"], "recipe": item["recipe"],
                            "videoUrl": store.video_url(rid) if ready else None})
    return _error(404, "Not found")
