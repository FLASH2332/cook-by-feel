"""Drive every backend flow through a running local API (scripts/local.py) and report what works.

    uv run scripts/local_smoke.py [video.mp4]      # without a video, a 12 s test clip is made with ffmpeg

Checks: upload → recipe → the cook's after-cooking answer → READY, step pictures, plan, chat, family measures,
edits, feedback, library, pantry, cook together, and a live session with a question answered while cooking.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

API = os.environ.get("API", "http://localhost:8000")
KEY = os.environ.get("ANDAAZ_APP_KEY", "local-dev-key-0000")
results: list[tuple[str, bool, str]] = []


def call(method, path, body=None, key=True, headers=None):
    headers = {"content-type": "application/json", **({"x-andaaz-key": KEY} if key else {}), **(headers or {})}
    request = urllib.request.Request(API + path, method=method, headers=headers,
                                     data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(request, timeout=120) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def put(url, data, kind="video/mp4"):
    urllib.request.urlopen(urllib.request.Request(url, data=data, method="PUT", headers={"content-type": kind}))


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}", flush=True)


def wait(rid, until, limit=900):
    start = time.time()
    while time.time() - start < limit:
        _, state = call("GET", f"/recipes/{rid}")
        if state["status"] in until:
            return state
        time.sleep(2)
    return state


def clip(seconds=12) -> bytes:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "clip.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=size=640x360:rate=15:duration={seconds}",
                        "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-pix_fmt", "yuv420p",
                        "-shortest", str(out)], check=True)
        return out.read_bytes()


def main():
    video = Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else clip()

    # Upload → recipe
    status, created = call("POST", "/recipes", {"consent": True, "filename": "clip.mp4", "size": len(video)})
    check("create recipe", status == 201, str(status))
    rid = created["id"]
    put(created["uploadUrl"], video)
    check("start processing", call("POST", f"/recipes/{rid}/process")[0] == 202)
    state = wait(rid, ("ASKING", "READY", "FAILED"))
    check("recipe written", state["status"] in ("ASKING", "READY"), f"{state['status']} {state['stage']}")
    recipe = state["recipe"] or {}
    check("steps and metric amounts", recipe.get("steps") and any(i["amount"]["metric_min"] for i in recipe["ingredients"]))

    # The cook answers an after-cooking question through her link
    if state["status"] == "ASKING":
        for _ in range(20):
            if state.get("askLinks"):
                break
            time.sleep(1)
            _, state = call("GET", f"/recipes/{rid}")
        token = state["askLinks"][0]["token"]
        check("the cook's question page", call("GET", f"/ask/{token}", key=False)[0] == 200)
        check("the cook answers", call("POST", f"/ask/{token}", {"text": "2 spoon"}, key=False)[0] == 202)
        check("second tap is refused", call("POST", f"/ask/{token}", {"text": "3"}, key=False)[0] == 409)
        for _ in range(10):   # remaining questions: answer each new link as it appears
            state = wait(rid, ("ASKING", "READY", "FAILED"), 30)
            if state["status"] != "ASKING":
                break
            links = [link for link in state.get("askLinks") or [] if link["token"] != token]
            if links:
                token = links[0]["token"]
                call("POST", f"/ask/{token}", {"text": "1 pinch"}, key=False)
            time.sleep(2)
        state = wait(rid, ("READY", "FAILED"), 120)
    check("recipe READY", state["status"] == "READY", state["status"])
    if state["status"] != "READY":
        sys.exit("Stopping: the recipe did not finish (see the local.py console for the error).")
    recipe = state["recipe"]
    check("answer applied (source paati)", any(i["amount"]["source"] == "paati" for i in recipe["ingredients"]))
    check("step pictures", any(s.get("imageUrl") for s in recipe["steps"]))
    check("video served with range requests",
          urllib.request.urlopen(urllib.request.Request(state["videoUrl"], headers={"range": "bytes=0-99"})).status == 206)

    # Everything else on a ready recipe
    check("festivals", len(call("GET", "/festivals")[1]) > 0)
    status, plan = call("POST", f"/recipes/{rid}/plan", {"servings": 18, "serveAt": "2027-01-15T12:30:00+05:30",
                                                         "appliance": "open_pot"})
    check("festival plan", status == 200 and plan["timeline"], str(status))
    status, chat = call("POST", f"/recipes/{rid}/chat", {"text": "How long do I stir?", "lang": "en"})
    check("follower chat", status == 200 and chat.get("answer"), str(status))
    check("step audio falls back to the browser", call("GET", f"/recipes/{rid}/steps/{recipe['steps'][0]['id']}/audio?lang=en")[1].get("url") is None)
    check("family measure", call("POST", "/family", {"name": "katori", "ml": 150})[0] == 201
          and call("PATCH", "/family/katori", {"status": "accepted"})[0] == 200)
    ing = recipe["ingredients"][0]["id"]
    check("your edit", call("PATCH", f"/recipes/{rid}/edits",
                            {"target": "ingredient", "id": ing, "field": "amount", "value": {"min": 2, "max": 2, "unit": "cup"}})[0] == 200)
    check("feedback → proposals", call("POST", f"/recipes/{rid}/feedback", {"aspects": ["too_sweet"]})[0] == 201)
    check("library", any(r["id"] == rid for r in call("GET", "/recipes")[1]))
    check("cook together", call("POST", f"/recipes/{rid}/together",
                                {"serveAt": "2027-01-15T12:30:00+05:30", "crew": [{"name": "Asha"}, {"name": "Ravi"}]})[0] == 200)
    with tempfile.TemporaryDirectory() as tmp:
        jpg = Path(tmp) / "p.jpg"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=320x240", "-frames:v", "1",
                        "-vf", "format=yuvj420p", str(jpg)], check=True)
        import base64
        status, pantry = call("POST", "/pantry", {"imageBase64": base64.b64encode(jpg.read_bytes()).decode()})
    check("pantry from a photo", status == 200 and pantry.get("found") is not None, str(status))

    # Live: two segments, a question while cooking, answered, then finished
    status, started = call("POST", "/live", {"consent": True})
    check("live session", status == 201, str(status))
    lid = started["id"]
    for index in range(2):
        _, seg = call("POST", f"/live/{lid}/segments", {"index": index, "type": "video/mp4"})
        put(seg["uploadUrl"], clip(8))
        call("POST", f"/live/{lid}/segments/{index}/done")
    question = None
    for _ in range(300):
        _, live = call("GET", f"/live/{lid}")
        if live.get("question"):
            question = live["question"]
            break
        time.sleep(2)
    check("question shown while cooking", question, question["text_en"] if question else "none in 10 min")
    if question:
        check("answer while cooking", call("POST", f"/live/{lid}/answer", {"questionId": question["id"], "text": "2 spoon"})[0] == 202)
    time.sleep(3)
    check("finish cooking", call("POST", f"/live/{lid}/finish")[0] == 202)
    state = wait(lid, ("ASKING", "READY", "FAILED"))
    check("live recipe written", state["status"] in ("ASKING", "READY"), state["status"])

    # Accounts and guests (the app key above is the owner)
    guest = {"x-guest-id": "ab" * 16}
    seen = lambda: any(r["id"] == rid and r["demo"] for r in call("GET", "/recipes", key=False, headers=guest)[1])
    check("guest does not see the owner's private recipes", not seen())
    check("owner offers a sample", call("PATCH", f"/recipes/{rid}/sample", {"sample": True})[0] == 200)
    check("guest sees the sample", seen())
    check("guest cannot change the owner's recipe",
          call("POST", f"/recipes/{rid}/feedback", {"aspects": ["salty"]}, key=False, headers=guest)[0] == 403)
    check("a bad token is not a guest", call("POST", "/recipes", {}, key=False, headers={**guest, "authorization": "Bearer junk"})[0] == 401)
    made = call("POST", "/recipes", {"consent": True, "filename": "c.mp4", "size": 10}, key=False, headers=guest)
    check("guest can add a recipe", made[0] == 201)
    dev = {"authorization": "Bearer dev:smoke@example.com"}
    check("claim needs an account", call("POST", "/account/claim-guest", {"guestId": "ab" * 16}, key=False, headers=guest)[0] == 401)
    check("signing in moves the guest's recipe",
          call("POST", "/account/claim-guest", {"guestId": "ab" * 16}, key=False, headers=dev)[1].get("moved") == 1
          and any(r["id"] == made[1]["id"] and not r["demo"] for r in call("GET", "/recipes", key=False, headers=dev)[1]))
    check("claiming again moves nothing", call("POST", "/account/claim-guest", {"guestId": "ab" * 16}, key=False, headers=dev)[1].get("moved") == 0)

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
