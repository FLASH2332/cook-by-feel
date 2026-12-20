"""Run the whole Andaaz backend on this computer, for testing before deploying.

    uv run --group local scripts/local.py            # API on http://localhost:8000
    uv run --group local --group media scripts/local.py   # same, with Whisper for speech

Then, in web/:  VITE_API_URL=http://localhost:8000 npm run dev
For a phone (camera needs HTTPS): PUBLIC_URL=/ here and VITE_API_URL=/api there, behind a tunnel; see docs/LOCAL.md.

The real handlers and Store run unchanged. Only the AWS layer is swapped:
  S3, DynamoDB   moto, in memory; saved to .local/ on Ctrl+C and loaded on the next start
  Step Functions the same states, run by `run_pipeline` below in a background thread
  Lambda async   a background thread
  Transcribe     Whisper (SPEECH_PROVIDER=whisper) or no speech (none)
  Polly          none: the web app falls back to the browser's voice
  presigned URLs http://localhost:8000/files/<key>

Settings come from .env at the repo root (see docs/LOCAL.md).
"""
import json
import os
import sys
import threading
import time
import traceback
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
STATE = ROOT / ".local"
PORT = int(os.environ.get("PORT", "8000"))
BASE = f"http://localhost:{PORT}"   # where presigned /files/ URLs point; PUBLIC_URL overrides (see _settings)


def _settings() -> None:
    env = {}
    if (ROOT / ".env").exists():
        for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"')
    env.update(os.environ)   # the shell wins over .env
    global BASE
    # PUBLIC_URL=/ gives same-origin "/files/..." URLs, for the web app's dev proxy (phone over an HTTPS tunnel).
    BASE = env.get("PUBLIC_URL", BASE).rstrip("/")
    try:
        import faster_whisper  # noqa: F401
        speech = "whisper"
    except ImportError:
        speech = "none"
    provider = env.get("LLM_PROVIDER") or ("gemini" if env.get("GEMINI_API_KEY") else "openai")
    default_model = "gemini-flash-lite-latest" if provider == "gemini" else ""
    os.environ.update({
        "AWS_REGION": "us-east-1", "AWS_DEFAULT_REGION": "us-east-1", "AWS_ACCESS_KEY_ID": "local",
        "AWS_SECRET_ACCESS_KEY": "local", "BUCKET": "andaaz-local", "TABLE": "andaaz-local",
        # No aws-chunked checksums: moto reads them a few bytes at a time (a 2 GB upload took many minutes).
        "AWS_REQUEST_CHECKSUM_CALCULATION": "when_required",
        "STATE_MACHINE_ARN": "local", "LIVE_WORKER": "live-segment", "ANSWER_WORKER": "ask-task",
        "TAVILY_API_KEY": env.get("TAVILY_API_KEY", ""),
        "NYLAS_API_KEY": env.get("NYLAS_API_KEY", ""), "NYLAS_CLIENT_ID": env.get("NYLAS_CLIENT_ID", ""),
        "NYLAS_API_URI": env.get("NYLAS_API_URI", "https://api.us.nylas.com"), "APP_URLS": env.get("APP_URLS", "http://localhost:5173/"),
        "MAIL_FROM": "",   # no email from a laptop
        "SWIGGY_MCP_URL": env.get("SWIGGY_MCP_URL", "https://mcp.swiggy.com/im"),
        "LOCAL_AUTH": "1", "OWNER_EMAIL": env.get("OWNER_EMAIL", ""),
        "APP_KEY": env.get("ANDAAZ_APP_KEY", "local-dev-key-0000"),
        "LLM_PROVIDER": provider, "GEMINI_API_KEY": env.get("GEMINI_API_KEY", ""),
        "LLM_BASE_URL": env.get("LLM_BASE_URL", "http://localhost:11434/v1"), "LLM_API_KEY": env.get("LLM_API_KEY", ""),
        "TEXT_MODEL_ID": env.get("TEXT_MODEL_ID", default_model),
        "VIDEO_MODEL_ID": env.get("VIDEO_MODEL_ID") or env.get("TEXT_MODEL_ID", default_model),
        "BEDROCK_REGION": env.get("BEDROCK_REGION", "us-east-1"),
        "SPEECH_PROVIDER": env.get("SPEECH_PROVIDER", speech), "WHISPER_MODEL": env.get("WHISPER_MODEL", "small"),
        "WHISPER_DOWNLOAD": "1", "WHISPER_DEVICE": env.get("WHISPER_DEVICE", "cpu"),
        "PHOTO_PROVIDER": env.get("PHOTO_PROVIDER", ""), "GROQ_API_KEY": env.get("GROQ_KEY", ""), "SARVAM_API_KEY": env.get("SARVAM_API_KEY", ""),
        "PHOTO_LLM_BASE_URL": env.get("PHOTO_LLM_BASE_URL", ""), "PHOTO_LLM_API_KEY": env.get("PHOTO_LLM_API_KEY", ""),
        "PHOTO_MODEL_ID": env.get("PHOTO_MODEL_ID", ""), "PHOTO_LLM_RPM": env.get("PHOTO_LLM_RPM", ""),
        "LLM_EXTRA_BODY": env.get("LLM_EXTRA_BODY", ""), "VIDEO_MAX_FRAMES": env.get("VIDEO_MAX_FRAMES", "30"),
        "MODEL_CACHE": env.get("MODEL_CACHE", "on"), "LLM_RPM": env.get("LLM_RPM", ""),
        "PIPELINE_CONCURRENCY": env.get("PIPELINE_CONCURRENCY", "2"),
        "ASK_TIMEOUT_S": env.get("ASK_TIMEOUT_S", "86400"),
        "MAX_VIDEO_MINUTES": env.get("MAX_VIDEO_MINUTES", "30"), "MAX_UPLOAD_MB": env.get("MAX_UPLOAD_MB", "2048"),
        "PREFETCH_REFERENCES": env.get("PREFETCH_REFERENCES", "off"),
        "MERGE_MAX_TOKENS": env.get("MERGE_MAX_TOKENS", "8000"),
        "MERGE_RETRY_MAX_TOKENS": env.get("MERGE_RETRY_MAX_TOKENS", "16000"),
    })


# ---- Step Functions, Lambda async invoke and Polly, in-process -------------------------------------------------

class TaskTimedOut(Exception):
    """Named like Step Functions' error, so handlers.ask_routes maps it to 409."""


class LocalSfn:
    """Task tokens for the after-cooking questions: run_pipeline waits on them, send_task_success wakes it."""
    waiting: dict[str, dict] = {}

    def start_execution(self, stateMachineArn, name, input):
        threading.Thread(target=run_pipeline, args=(json.loads(input),), daemon=True).start()

    def send_task_success(self, taskToken, output):
        slot = self.waiting.get(taskToken)
        if not slot or slot["event"].is_set():
            raise TaskTimedOut(taskToken)
        slot["output"] = json.loads(output)
        slot["event"].set()

    def send_task_failure(self, taskToken, **_):
        self.send_task_success(taskToken, "null")


def _workers():
    from handlers import ask, live
    return {"live-segment": live.segment, "ask-task": ask.task}


def _in_thread(name: str, fn, *args):
    def go():
        try:
            fn(*args)
        except Exception:
            print(f"[{name}] failed:\n{traceback.format_exc()}", flush=True)
    threading.Thread(target=go, daemon=True).start()


def _patch_store():
    import handlers.store as store_module
    real_init = store_module.Store.__init__

    def init(self):
        real_init(self)
        self.sfn = LocalSfn()
        # One GET per download: moto reads the whole object for every ranged part, so a 2 GB video in 8 MB
        # parts would read hundreds of GB.
        from boto3.s3.transfer import TransferConfig
        download = self.s3.download_file
        self.s3.download_file = lambda *args, **kw: download(*args, Config=TransferConfig(multipart_threshold=1 << 40), **kw)
        self.s3.generate_presigned_url = lambda op, Params, ExpiresIn: \
            f"{BASE}/files/{urllib.parse.quote(Params['Key'])}"

    store_module.Store.__init__ = init
    store_module.Store.invoke = lambda self, function_name, payload: \
        _in_thread(function_name, _workers()[function_name], payload, None)


def _retried(fn, event, bad_reply=False):
    """The state machine's Retry rules: throttling gets 5 more tries, 5 s apart, doubling; for the tasks that call
    the model (`bad_reply`), a reply that was not JSON gets one more try after 2 s."""
    tries = {"ThrottlingException": 5, **({"ValueError": 1, "JSONDecodeError": 1} if bad_reply else {})}
    while True:
        try:
            return fn(event, None)
        except Exception as e:
            name = type(e).__name__
            if not tries.get(name):
                raise
            tries[name] -= 1
            time.sleep(2 if name != "ThrottlingException" else 5 * 2 ** (5 - tries[name] - 1))


def run_pipeline(payload: dict) -> None:
    """statemachine/pipeline.asl.json, state by state."""
    from concurrent.futures import ThreadPoolExecutor

    from handlers import ask, illustrate, live, pipeline
    rid = payload["id"]
    try:
        if payload.get("live"):
            for _ in range(120):   # Stitch: retry while segments / answers are still being processed
                try:
                    state = live.stitch(payload, None)
                    break
                except live.SegmentsPending:
                    time.sleep(5)
            else:
                raise RuntimeError("Live segments never finished processing")
        else:
            state = pipeline.prepare(payload, None)

            def chunk(c):
                event = pipeline.cut({"id": rid, "chunk": c}, None)
                with ThreadPoolExecutor(2) as both:
                    heard = both.submit(_retried, pipeline.transcribe, event)
                    seen = both.submit(_retried, pipeline.watch, event, True)
                    return [heard.result(), seen.result()]

            with ThreadPoolExecutor(int(os.environ["PIPELINE_CONCURRENCY"])) as pool:
                state["results"] = list(pool.map(chunk, state["chunks"]))
            pipeline.join(state, None)
        state = _retried(pipeline.merge, state, True)
        try:
            illustrate.handler({"id": rid}, None)
        except Exception:
            print(f"[illustrate] skipped:\n{traceback.format_exc()}", flush=True)
        for qid in state["open"]:
            token, ev = uuid.uuid4().hex, {"id": rid, "questionId": qid}
            LocalSfn.waiting[token] = slot = {"event": threading.Event(), "output": None}
            try:
                ask.task({"action": "register", **ev, "taskToken": token}, None)
                if slot["event"].wait(float(os.environ["ASK_TIMEOUT_S"])) and slot["output"]:
                    ask.task({"action": "apply", **ev, "answer": slot["output"]["answer"]}, None)
                else:
                    slot["event"].set()   # timed out: a late answer gets 409, as on AWS
                    ask.task({"action": "skip", **ev}, None)
            except Exception:
                print(f"[ask {qid}] skipped:\n{traceback.format_exc()}", flush=True)
                ask.task({"action": "skip", **ev}, None)
        ask.task({"action": "done", "id": rid}, None)
        print(f"[pipeline] {rid} done", flush=True)
    except Exception as e:
        print(f"[pipeline] {rid} failed:\n{traceback.format_exc()}", flush=True)
        pipeline.fail({"id": rid, "error": {"Error": type(e).__name__, "Cause": str(e)}}, None)


# ---- AWS resources (moto) and saving them between runs ---------------------------------------------------------

def _resources():
    import boto3
    from botocore.exceptions import ClientError
    s3, db = boto3.client("s3"), boto3.client("dynamodb")
    s3.create_bucket(Bucket=os.environ["BUCKET"])
    try:
        db.create_table(TableName=os.environ["TABLE"], BillingMode="PAY_PER_REQUEST",
                        AttributeDefinitions=[{"AttributeName": n, "AttributeType": "S"} for n in ("pk", "sk")],
                        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}])
    except ClientError:
        pass
    return s3, db


def load(s3, db) -> None:
    if (STATE / "table.json").exists():
        for item in json.loads((STATE / "table.json").read_text(encoding="utf-8")):
            db.put_item(TableName=os.environ["TABLE"], Item=item)
    files = STATE / "s3"
    types = json.loads((STATE / "s3-types.json").read_text(encoding="utf-8")) if (STATE / "s3-types.json").exists() else {}
    for path in files.rglob("*") if files.exists() else []:
        if path.is_file():
            key = path.relative_to(files).as_posix()
            s3.put_object(Bucket=os.environ["BUCKET"], Key=key, Body=path.read_bytes(),
                          ContentType=types.get(key, "application/octet-stream"))


def save(s3, db) -> None:
    STATE.mkdir(exist_ok=True)
    items = [i for page in db.get_paginator("scan").paginate(TableName=os.environ["TABLE"]) for i in page["Items"]]
    (STATE / "table.json").write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    types = {}
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=os.environ["BUCKET"]):
        for o in page.get("Contents", []):
            got = s3.get_object(Bucket=os.environ["BUCKET"], Key=o["Key"])
            path = STATE / "s3" / o["Key"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(got["Body"].read())
            types[o["Key"]] = got.get("ContentType", "application/octet-stream")
    (STATE / "s3-types.json").write_text(json.dumps(types), encoding="utf-8")
    print(f"Saved {len(items)} records and {len(types)} files to {STATE}", flush=True)


def _reminders() -> None:
    """EventBridge's daily job, here at startup and then every hour (also: POST /calendar/check for one user)."""
    from handlers import remind
    from handlers.store import Store
    while True:
        try:
            remind.run_all(Store())
        except Exception:
            print(f"[reminders] failed:\n{traceback.format_exc()}", flush=True)
        time.sleep(3600)


# ---- HTTP: API Gateway routes and the /files/ stand-in for presigned S3 URLs ------------------------------------

def _routes() -> list[tuple[str, list[str]]]:
    from handlers import api
    keys = [*api.RECIPE_ROUTES, *api.OTHER_ROUTES]
    # Literal segments win over {params}: /family/learned before /family/{name}.
    return sorted(((k, k.split(" ", 1)[1].strip("/").split("/")) for k in keys), key=lambda r: r[0].count("{"))


def _match(method: str, path: str, routes) -> tuple[str, dict] | None:
    parts = path.strip("/").split("/")
    for key, template in routes:
        if not key.startswith(method + " ") or len(template) != len(parts):
            continue
        params = {}
        for t, p in zip(template, parts):
            if t.startswith("{"):
                params[t[1:-1]] = urllib.parse.unquote(p)
            elif t != p:
                break
        else:
            return key, params
    return None


class Handler(BaseHTTPRequestHandler):
    routes: list = []

    def _send(self, status: int, body: bytes, content_type="application/json", extra=None):
        self.send_response(status)
        for k, v in {"content-type": content_type, "content-length": str(len(body)),
                     "access-control-allow-origin": "*", "access-control-allow-headers": "content-type, x-andaaz-key, authorization, x-guest-id",
                     "access-control-allow-methods": "GET, POST, PATCH, PUT, DELETE, OPTIONS", **(extra or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(204, b"")

    def _body(self) -> bytes:
        return self.rfile.read(int(self.headers.get("content-length") or 0))

    def _files(self, method: str, key: str):
        import boto3
        s3, bucket = boto3.client("s3"), os.environ["BUCKET"]
        if method == "PUT":
            s3.put_object(Bucket=bucket, Key=key, Body=self._body(),
                          ContentType=self.headers.get("content-type", "application/octet-stream"))
            return self._send(200, b"")
        wanted = self.headers.get("range", "")
        if wanted.startswith("bytes="):   # video seeking needs range requests
            # A browser asks for "bytes=N-" (to the end); 8 MB at a time keeps a long video out of memory.
            start, _, end = wanted[6:].partition("-")
            wanted = f"bytes={start}-{end or int(start or 0) + 8 * 1024 * 1024 - 1}"
        try:
            got = s3.get_object(Bucket=bucket, Key=key, **({"Range": wanted} if wanted else {}))
        except s3.exceptions.NoSuchKey:
            return self._send(404, b"")
        data, kind = got["Body"].read(), got.get("ContentType", "application/octet-stream")
        if got.get("ContentRange"):
            return self._send(206, data, kind, {"content-range": got["ContentRange"], "accept-ranges": "bytes"})
        self._send(200, data, kind, {"accept-ranges": "bytes"})

    def _api(self, method: str):
        from handlers import api
        url = urllib.parse.urlsplit(self.path)
        if url.path.startswith("/files/"):
            return self._files(method, urllib.parse.unquote(url.path[len("/files/"):]))
        found = _match(method, url.path, self.routes)
        if not found:
            return self._send(404, b'{"error": "Not found"}')
        key, params = found
        event = {"routeKey": key, "rawPath": url.path, "pathParameters": params,
                 "queryStringParameters": dict(urllib.parse.parse_qsl(url.query)) or None,
                 "headers": {k.lower(): v for k, v in self.headers.items()},
                 "body": self._body().decode() or None, "isBase64Encoded": False}
        try:
            reply = api.handler(event, None)
        except Exception:
            print(traceback.format_exc(), flush=True)
            return self._send(500, b'{"error": "Server error (see the local.py console)"}')
        self._send(reply["statusCode"], reply["body"].encode(), reply["headers"].get("content-type", "application/json"))

    def do_GET(self):
        self._api("GET")

    def do_POST(self):
        self._api("POST")

    def do_PATCH(self):
        self._api("PATCH")

    def do_PUT(self):
        self._api("PUT")

    def do_DELETE(self):
        self._api("DELETE")

    def log_message(self, fmt, *args):
        if "/live/" not in self.path or self.command != "GET":   # the live page polls every 3 s
            print(f"{self.command} {self.path} -> {args[1] if len(args) > 1 else ''}", flush=True)


def main() -> None:
    _settings()
    from moto import mock_aws
    with mock_aws():
        s3, db = _resources()
        load(s3, db)
        _patch_store()
        from handlers import api
        # Polly: no local voice; {"url": null} makes the web app use the browser's voice.
        real = api.RECIPE_ROUTES["GET /recipes/{id}/steps/{stepId}/audio"]   # the Tamil voice works locally
        api.RECIPE_ROUTES["GET /recipes/{id}/steps/{stepId}/audio"] = \
            lambda rid, item, store, event: real(rid, item, store, event) \
            if (event.get("queryStringParameters") or {}).get("lang") == "ta" else api._reply(200, {"url": None})
        Handler.routes = _routes()
        threading.Thread(target=_reminders, daemon=True).start()
        server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
        print(f"Andaaz local API on http://localhost:{PORT}, files at {BASE or '(same origin)'}/files/  (model: {os.environ['LLM_PROVIDER']} "
              f"{os.environ['VIDEO_MODEL_ID'] or '(set VIDEO_MODEL_ID)'}, speech: {os.environ['SPEECH_PROVIDER']}, "
              f"app key: {'local-dev-key-0000' if os.environ['APP_KEY'] == 'local-dev-key-0000' else 'from .env'})",
              flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
            save(s3, db)


if __name__ == "__main__":
    main()
