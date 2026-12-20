"""Change the live app's settings from .env without a build or deploy (about 20 seconds).

    uv run scripts/env.py           # show what would change (names only), change nothing
    uv run scripts/env.py --apply   # change it

Only variables a function already has are changed, and only those .env mentions; an empty value ("KEY=") clears one.
A new setting, or APP_URLS / ALLOWED_ORIGIN (they also live outside the functions), still needs scripts/deploy.ps1.
Uses the AWS CLI with your AWS_PROFILE.
"""
import base64
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RENAMED = {"ANDAAZ_APP_KEY": "APP_KEY", "GROQ_KEY": "GROQ_API_KEY", "AWS_SPEECH": "SPEECH_PROVIDER"}
DEPLOY_ONLY = {"APP_URLS", "ALLOWED_ORIGIN", "SPEECH_PROVIDER", "AWS_PROFILE"}   # SPEECH_PROVIDER in .env is local mode's


def read_env(text: str) -> dict[str, str]:
    """.env lines as the functions' variables, the way deploy.ps1 passes them."""
    given = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.lstrip().startswith("#"):
            value = value.strip()
            given[key.strip()] = value[1:-1] if len(value) > 1 and value[0] == value[-1] == '"' else value
    out = {RENAMED.get(k, k): v for k, v in given.items() if k not in DEPLOY_ONLY}
    if "LLM_EXTRA_BODY" in out:
        out["LLM_EXTRA_BODY_B64"] = base64.b64encode(out.pop("LLM_EXTRA_BODY").encode()).decode()
    if given.get("LLM_PROVIDER") == "openai" and not given.get("VIDEO_MODEL_ID") and given.get("TEXT_MODEL_ID"):
        out["VIDEO_MODEL_ID"] = given["TEXT_MODEL_ID"]
    if out.get("SPEECH_PROVIDER") == "":
        del out["SPEECH_PROVIDER"]
    return out


def changes(current: dict, wanted: dict) -> dict:
    return {k: v for k, v in wanted.items() if k in current and current[k] != v}


def aws(*args: str) -> dict:
    done = subprocess.run(["aws", *args, "--region", "us-east-1", "--output", "json"], capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        sys.exit(f"AWS said: {done.stderr.strip()[:400]}")
    return json.loads(done.stdout or "{}")


def main() -> None:
    apply = "--apply" in sys.argv
    wanted = read_env((ROOT / ".env").read_text(encoding="utf-8-sig"))
    total = 0
    for fn in aws("lambda", "list-functions")["Functions"]:
        name = fn["FunctionName"]
        if not name.startswith("andaaz-"):
            continue
        current = fn.get("Environment", {}).get("Variables", {})
        new = changes(current, wanted)
        if not new:
            continue
        total += 1
        print(f"{name.split('-')[1]}: {', '.join(sorted(new))}")
        if apply:   # the whole set is replaced, so send the old ones too; a file keeps secrets off the command line
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
                json.dump({"FunctionName": name, "Environment": {"Variables": {**current, **new}}}, f)
            try:
                aws("lambda", "update-function-configuration", "--cli-input-json", f"file://{f.name}")
            finally:
                os.remove(f.name)
    print(f"{total} functions {'updated' if apply else 'would change (run again with --apply)'}" if total else "Nothing to change.")


if __name__ == "__main__":
    main()
