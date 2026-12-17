"""Run one video through the deployed pipeline and print the recipe.

    uv run scripts/e2e.py <api-url> <video.mp4>

Reads ANDAAZ_APP_KEY from .env.
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

api, video = sys.argv[1].rstrip("/"), Path(sys.argv[2])
env_file = Path(__file__).resolve().parent.parent / ".env"
env = dict(line.split("=", 1) for line in env_file.read_text(encoding="utf-8-sig").splitlines() if "=" in line)
headers = {"x-andaaz-key": env["ANDAAZ_APP_KEY"].strip(), "content-type": "application/json"}


def call(method, path, body=None):
    request = urllib.request.Request(api + path, method=method, headers=headers,
                                     data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


data = video.read_bytes()
created = call("POST", "/recipes", {"consent": True, "filename": video.name, "size": len(data)})
rid = created["id"]
urllib.request.urlopen(urllib.request.Request(created["uploadUrl"], data=data, method="PUT"), timeout=300)
call("POST", f"/recipes/{rid}/process", {})
print("recipe id:", rid)

start, last = time.time(), None
while time.time() - start < 540:
    state = call("GET", f"/recipes/{rid}")
    now = (state["status"], state["stage"])
    if now != last:
        print(f"{time.time() - start:5.0f}s  {state['status']:10} {state['stage']}", flush=True)
        last = now
    if state["status"] in ("READY", "FAILED"):
        if state["recipe"]:
            print(json.dumps(state["recipe"], ensure_ascii=False, indent=1))
        sys.exit(0 if state["status"] == "READY" else 1)
    time.sleep(3)
sys.exit("Timed out after 9 minutes")
