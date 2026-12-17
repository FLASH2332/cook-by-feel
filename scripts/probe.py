"""Check what this AWS account allows before building on it (plan, Task 0).

    uv run --with boto3 scripts/probe.py --app-region ap-southeast-2

Creates a few resources named andaaz-probe-* and deletes them again.
"""
import argparse
import io
import json
import subprocess
import tempfile
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import boto3

NAME = "andaaz-probe"
NOVA = "amazon.nova-pro-v1:0"
PEGASUS = "twelvelabs.pegasus-1-2-v1:0"


def check(label, fn):
    try:
        detail = fn()
        print(f"PASS  {label}" + (f"  ({detail})" if detail else ""))
    except Exception as e:  # the raw error is the point of this script
        print(f"FAIL  {label}\n        {type(e).__name__}: {e}")


def client(service, region):
    return boto3.client(service, region_name=region)


def sample_clip():
    path = Path(tempfile.mkdtemp()) / "clip.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "testsrc=size=320x240:rate=5:duration=5", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path.read_bytes()


def converse(region, content):
    client("bedrock-runtime", region).converse(
        modelId=NOVA, messages=[{"role": "user", "content": content}], inferenceConfig={"maxTokens": 20})


def pegasus(clip):
    import base64
    client("bedrock-runtime", "us-west-2").invoke_model(modelId=PEGASUS, body=json.dumps({
        "inputPrompt": "Describe this clip.",
        "mediaSource": {"base64String": base64.b64encode(clip).decode()},
        "maxOutputTokens": 50,
    }))


def polly(region):
    client("polly", region).synthesize_speech(
        Text="नमस्ते", VoiceId="Kajal", Engine="neural", LanguageCode="hi-IN", OutputFormat="mp3")


def lambda_memory(region, mb=3008):
    iam, lam = client("iam", region), client("lambda", region)
    trust = {"Version": "2012-10-17", "Statement": [{"Effect": "Allow",
             "Principal": {"Service": "lambda.amazonaws.com"}, "Action": "sts:AssumeRole"}]}
    arn = iam.create_role(RoleName=NAME, AssumeRolePolicyDocument=json.dumps(trust))["Role"]["Arn"]
    created = False
    try:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("index.py", "def handler(e, c): return 1")
        for attempt in range(6):
            time.sleep(5)  # new roles take a moment to become assumable
            try:
                lam.create_function(FunctionName=NAME, Runtime="python3.12", Role=arn, Handler="index.handler",
                                    Code={"ZipFile": buf.getvalue()}, MemorySize=mb)
                created = True
                break
            except lam.exceptions.InvalidParameterValueException as e:
                if "assumed" not in str(e) or attempt == 5:
                    raise
        limits = lam.get_account_settings()["AccountLimit"]
        return f"{mb} MB ok, concurrency {limits['ConcurrentExecutions']}"
    finally:
        if created:
            lam.delete_function(FunctionName=NAME)
        iam.delete_role(RoleName=NAME)


def ecr(region):
    c = client("ecr", region)
    c.create_repository(repositoryName=NAME)
    c.delete_repository(repositoryName=NAME, force=True)


def scheduler(region):
    iam, c = client("iam", region), client("scheduler", region)
    trust = {"Version": "2012-10-17", "Statement": [{"Effect": "Allow",
             "Principal": {"Service": "scheduler.amazonaws.com"}, "Action": "sts:AssumeRole"}]}
    role = f"{NAME}-scheduler"
    arn = iam.create_role(RoleName=role, AssumeRolePolicyDocument=json.dumps(trust))["Role"]["Arn"]
    try:
        time.sleep(10)
        when = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S")
        account = client("sts", region).get_caller_identity()["Account"]
        c.create_schedule(Name=NAME, ScheduleExpression=f"at({when})", FlexibleTimeWindow={"Mode": "OFF"},
                          State="DISABLED", Target={"RoleArn": arn,
                          "Arn": f"arn:aws:lambda:{region}:{account}:function:{NAME}"})
        c.delete_schedule(Name=NAME)
    finally:
        iam.delete_role(RoleName=role)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-region", required=True)
    region = parser.parse_args().app_region

    check("credentials", lambda: client("sts", region).get_caller_identity()["Arn"].split(":")[-1])
    clip = sample_clip()
    for r in dict.fromkeys(["us-east-1", "us-west-2", region]):
        check(f"bedrock text   {NOVA}  {r}", lambda r=r: converse(r, [{"text": "Say ok"}]))
        check(f"bedrock video  {NOVA}  {r}", lambda r=r: converse(r, [
            {"video": {"format": "mp4", "source": {"bytes": clip}}}, {"text": "Describe this clip."}]))
    check(f"bedrock video  {PEGASUS}  us-west-2", lambda: pegasus(clip))
    check(f"polly Kajal hi-IN  {region}", lambda: polly(region))
    check(f"lambda memory + concurrency  {region}", lambda: lambda_memory(region))
    check(f"ecr  {region}", lambda: ecr(region))
    check(f"eventbridge scheduler  {region}", lambda: scheduler(region))
    check(f"transcribe (expected to fail on Free plan)  {region}",
          lambda: client("transcribe", region).list_transcription_jobs(MaxResults=1) and None)


if __name__ == "__main__":
    main()
