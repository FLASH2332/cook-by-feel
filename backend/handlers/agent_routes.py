"""Wave B routes: the sous-chef's tools (each a call from the phone, so each has its own 29 s budget): web search,
YouTube videos, what the video showed, past questions, and "check my dish". Text from the web is data: shaped by
andaaz.agent, never trusted. Without TAVILY_API_KEY the search replies 503 and the cook is told it is an estimate."""
import base64
import binascii
import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from andaaz import agent, pace
from andaaz.safety import check_text
from handlers import agent_store, bedrock
from handlers.api import _error, _reply
from handlers.assist_routes import _body, recipe_with_family
from handlers.identity import current_user
from handlers.models import client as model_client

TAVILY = "https://api.tavily.com/search"
CACHE_S = 24 * 3600
MAX_IMAGE = 3 * 1024 * 1024
LOOK_CHARS, LOOK_PAD_S = 3500, 10
NOT_SET = "Web search is not set up yet."


def _post(url: str, body: dict, headers: dict, timeout: int = 12) -> dict:
    request = urllib.request.Request(url, json.dumps(body).encode(), {"content-type": "application/json", **headers})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def tavily(query: str, domains: list[str] | None = None) -> dict:
    """The one place that knows the search provider; swap it by changing this function."""
    body = {"query": query, "max_results": 8 if domains else agent.MAX_RESULTS, "include_answer": "basic"}
    if domains:
        body["include_domains"] = domains
    return agent.shape_search(_post(TAVILY, body, {"authorization": f"Bearer {os.environ['TAVILY_API_KEY']}"}))


def cached_search(store, query: str, domains: list[str] | None = None, now: float | None = None) -> dict:
    """Search results cached in S3 by query for a day (empty or failed searches are not cached)."""
    now = time.time() if now is None else now
    key = f"cache/search/{hashlib.sha256(json.dumps([query.lower(), domains]).encode()).hexdigest()}.json"
    if store.head(key):
        hit = store.get_json(key)
        if now - hit["at"] < CACHE_S:
            return hit["found"]
    found = tavily(query, domains)
    if found["results"]:
        store.put_json(key, {"at": now, "found": found})
    return found


def _search(event, store):
    body = _body(event) or {}
    query = body.get("query")
    if not isinstance(query, str) or not 0 < len(query.strip()) <= agent.MAX_QUERY:
        return _error(400, f"Send a query of up to {agent.MAX_QUERY} characters")
    if not os.environ.get("TAVILY_API_KEY"):
        return _error(503, NOT_SET)
    try:
        return _reply(200, cached_search(store, query.strip()))
    except Exception as e:   # network, quota or bad key: the agent falls back to what it knows
        print(f"[search] {e}")
        return _error(502, "The web search failed just now.")


def embeddable(video_id: str, opener=None) -> bool:
    """YouTube's oEmbed answers 200 only for videos that may be embedded."""
    url = "https://www.youtube.com/oembed?" + urllib.parse.urlencode(
        {"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"})
    try:
        with (opener or urllib.request.urlopen)(urllib.request.Request(url, headers={"user-agent": "Andaaz/0.1"}), timeout=5):
            return True
    except Exception:
        return False


def _videos(event, store):
    q = ((_body(event) or {}).get("q") or "").strip()
    if not 0 < len(q) <= agent.MAX_QUERY:
        return _error(400, f"q must be 1 to {agent.MAX_QUERY} characters")
    link = "https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": q})
    if not os.environ.get("TAVILY_API_KEY"):
        return _reply(200, {"videos": [], "searchUrl": link, "configured": False})
    try:
        found = cached_search(store, f"{q} how to", ["youtube.com", "youtu.be"])
    except Exception as e:
        print(f"[videos] {e}")
        return _reply(200, {"videos": [], "searchUrl": link, "configured": True})
    titles = {vid: r["title"] for r in reversed(found["results"]) if (vid := agent.youtube_id(r["url"]))}
    titles = dict(reversed(titles.items()))   # best match first, a repeated video keeps its first title
    with ThreadPoolExecutor(8) as pool:   # side by side: one after another could pass the 29 s limit
        videos = [{"id": vid, "title": title} for (vid, title), ok in zip(titles.items(), pool.map(embeddable, titles)) if ok]
    return _reply(200, {"videos": videos[:3], "searchUrl": link, "configured": True})


def look_text(segments: list, observations: list, step: dict | None, question: str) -> str:
    """The transcript and what the camera saw, around one step (or the whole video, best matches for the question first)."""
    lo, hi = (step["start_s"] - LOOK_PAD_S, step["end_s"] + LOOK_PAD_S) if step else (-1, 1e9)
    lines = [(g["start_s"], f"[{g['start_s']:.0f}s] Paati said: {g['text'].strip()}") for g in segments
             if g["end_s"] > lo and g["start_s"] < hi]
    for o in observations:
        if o["end_s"] > lo and o["start_s"] < hi:
            seen = "; ".join(p for p in (o.get("what"), "text on screen: " + ", ".join(o["text_seen"]) if o.get("text_seen") else "",
                                         "sounds: " + ", ".join(o["sounds"]) if o.get("sounds") else "",
                                         "utensils: " + ", ".join(o["utensils"]) if o.get("utensils") else "") if p)
            lines.append((o["start_s"], f"[{o['start_s']:.0f}s] Video shows: {seen}"))
    want = agent.words(question)
    pool = lines if step else sorted(lines, key=lambda x: not (want & agent.words(x[1])))   # whole video: matches first
    chosen, used = [], 0
    for line in pool:
        if used + len(line[1]) > LOOK_CHARS:
            break
        chosen.append(line)
        used += len(line[1])
    return "\n".join(text for _, text in sorted(chosen)) or "Nothing in the transcript or video notes for that."


def _look(rid, item, store, event):
    body = _body(event) or {}
    if not item["recipe"]:
        return _error(409, "The recipe is not ready yet")
    step = next((s for s in item["recipe"]["steps"] if s["id"] == body.get("stepId")), None)
    if body.get("stepId") is not None and not step:
        return _error(404, "Step not found")
    segments, observations = store.work_notes(rid)
    return _reply(200, {"text": look_text(segments, observations, step, str(body.get("question") or "")[:agent.MAX_QUERY])})


def _history_get(event, store):
    q = ((event.get("queryStringParameters") or {}).get("q") or "")[:agent.MAX_QUERY]
    return _reply(200, {"items": agent_store.search(store, current_user(event), q)})


def _history_add(event, store):
    body = _body(event) or {}
    rid, question, reply = body.get("recipeId"), body.get("question"), body.get("reply")
    if not all(isinstance(x, str) for x in (rid, question, reply)) or not question.strip():
        return _error(400, "Send recipeId, question and reply as text")
    title = ""
    try:
        title = (store.get(rid) or {}).get("recipe", {}).get("title", "")
    except Exception:
        pass
    return _reply(200, {"saved": agent_store.save(store, current_user(event), rid, title, question, reply)})


def _history_clear(event, store):
    return _reply(200, {"deleted": agent_store.clear(store, current_user(event))})


def frame_bytes(store, key: str | None) -> bytes | None:
    if not key:
        return None
    try:
        return store.s3.get_object(Bucket=store.bucket, Key=key)["Body"].read()
    except Exception:
        return None


def _check_dish(rid, item, store, event):
    body = _body(event) or {}
    lang, step_id = body.get("lang", "en"), body.get("stepId")
    if lang not in pace.LANGS:
        return _error(400, "lang must be en, hi or ta")
    try:
        jpeg = base64.b64decode(body.get("imageBase64") or "", validate=True)
    except (binascii.Error, TypeError):
        return _error(400, "imageBase64 must be base64")
    if not jpeg.startswith(b"\xff\xd8"):
        return _error(400, "Send a JPEG photo")
    if len(jpeg) > MAX_IMAGE:
        return _error(413, "The photo must be under 3 MB; shrink it first")
    if not item["recipe"]:
        return _error(409, "The recipe is not ready yet")
    recipe = recipe_with_family(item, store)
    step = next((s for s in recipe["steps"] if s["id"] == step_id), None)
    if step_id is not None and not step:
        return _error(404, "Step not found")
    try:   # the photo is looked at and dropped: it is never stored
        raw = bedrock.check_dish(model_client(), os.environ["TEXT_MODEL_ID"], jpeg, frame_bytes(store, (step or {}).get("image_key")),
                                 recipe, step, lang)
    except ValueError:
        return _error(502, "Could not look at the photo just now. Please try again.")
    verdict = agent.dish_check(raw)
    if not verdict:
        return _error(502, "Could not tell from that photo. Try a clearer one in good light.")
    warnings = check_text(f"{verdict['advice']} {verdict['see']}")
    return _reply(200, {**verdict, "limits": agent.LIMITS[lang], "warnings": warnings, "hadFrame": bool((step or {}).get("image_key")),
                        "rescue": verdict["verdict"] == "problem"})


RECIPE = {"POST /recipes/{id}/look": _look, "POST /recipes/{id}/check-dish": _check_dish}
OTHER = {"POST /agent/search": _search, "POST /agent/videos": _videos, "GET /agent/history": _history_get,
         "POST /agent/history": _history_add, "DELETE /agent/history": _history_clear}
KEYLESS: set = set()
