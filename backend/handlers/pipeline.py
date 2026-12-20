"""Step Functions task handlers. prepare, cut, transcribe, watch and join run in the media image; merge and fail are zip
functions."""
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import andaaz.chunks as chunks
from andaaz import credits
from andaaz.answers import attach_live
from andaaz.grounding import finalise
from andaaz.references import prefetch as prefetch_references
from handlers import bedrock, notify_store
from handlers.identity import owner_of
from handlers.models import client as _model_client
from media.app import ffmpeg


def watch_with_resplit(path, chunk_start: float, chunk_end: float, watch, split) -> tuple[list[dict], bool]:
    """Observations for one chunk in whole-video time. A cut-off answer is retried once as two halves."""
    result = watch(path, chunk_end - chunk_start)
    if result["resplit"]:
        middle = (chunk_start + chunk_end) / 2
        first, second = split(path, middle - chunk_start)
        parts = [(first, chunk_start, middle, watch(first, middle - chunk_start)),
                 (second, middle, chunk_end, watch(second, chunk_end - middle))]
    else:
        parts = [(path, chunk_start, chunk_end, result)]

    out = []
    for _, start, end, part in parts:
        for o in part["observations"]:
            try:
                span = chunks.to_absolute(float(o["start_s"]), float(o["end_s"]), start, end)
                frame = min(start + float(o["frame_s"]), end) if "frame_s" in o else None
            except (KeyError, TypeError, ValueError):
                continue
            if span:
                moved = {**o, "start_s": span[0], "end_s": span[1]}
                if frame is not None:
                    moved["frame_s"] = frame
                out.append(moved)
    return out, result["resplit"]


def _store():
    from handlers.store import Store
    return Store()


def _upload(store, path, key: str, content_type: str) -> str:
    store.s3.upload_file(str(path), store.bucket, key, ExtraArgs={"ContentType": content_type})
    return key


def prepare(event, context):
    """Split the upload into ~90 s source parts without re-encoding; the Map's Cut step re-encodes each one."""
    from media.app import split
    store, rid = _store(), event["id"]
    store.update(rid, stage="Getting the video ready")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / Path(event["upload_key"]).name
        store.s3.download_file(store.bucket, event["upload_key"], str(src))
        src_parts = Path(tmp) / "parts"
        result = split(src, src_parts)
        src.unlink()   # room in /tmp: the parts are as big as the source
        parts = [{"index": p["index"], "start_s": p["start_s"], "end_s": p["end_s"], "has_audio": result["has_audio"],
                  "source_key": _upload(store, p["path"], f"work/{rid}/source-{p['index']:02}.mov", "video/quicktime")}
                 for p in result["parts"]]
    # Progress counts one unit per cut, listen and watch task, so 3 per chunk.
    store.update(rid, stage="Listening and watching", chunks_total=3 * len(parts), chunks_done=0)
    return {**event, "duration_s": result["duration_s"], "chunks": parts}


def cut(event, context):
    """One Map item: re-encode its source part into a playback piece, a small model video and speech audio."""
    from media.app import cut as run
    store, rid, chunk = _store(), event["id"], event["chunk"]
    n = chunk["index"]
    with tempfile.TemporaryDirectory() as tmp:
        part = Path(tmp) / "source.mov"
        store.s3.download_file(store.bucket, chunk["source_key"], str(part))
        out = run(part, Path(tmp) / "out", n, chunk["has_audio"])
        keys = {"playback_key": _upload(store, out["playback"], f"work/{rid}/part-{n:02}.mp4", "video/mp4"),
                "video_key": _upload(store, out["video"], f"work/{rid}/chunk-{n:02}.mp4", "video/mp4"),
                "audio_key": _upload(store, out["audio"], f"work/{rid}/chunk-{n:02}.wav", "audio/wav")
                if out["audio"] else None}
    store.add(rid, chunks_done=1)
    return {"id": rid, "chunk": {"index": n, "start_s": chunk["start_s"], "end_s": chunk["end_s"], **keys}}


def join(event, context):
    """The playback pieces as one playback.mp4 (stream copy, no re-encoding)."""
    from media.app import concat
    store, rid = _store(), event["id"]
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for c in event["chunks"]:
            parts.append(Path(tmp) / f"part-{c['index']:02}.mp4")
            store.s3.download_file(store.bucket, f"work/{rid}/part-{c['index']:02}.mp4", str(parts[-1]))
        concat(parts, Path(tmp) / "playback.mp4")
        _upload(store, Path(tmp) / "playback.mp4", f"work/{rid}/playback.mp4", "video/mp4")
    return {}


def _listen(store, rid: str, chunk: dict) -> list[dict]:
    if os.environ.get("SPEECH_PROVIDER") == "none":   # local testing without a speech model
        return []
    if os.environ.get("SPEECH_PROVIDER") == "gemini":
        from handlers import gemini_speech
        return gemini_speech.transcribe(store, chunk["audio_key"], chunk["start_s"])
    if os.environ.get("SPEECH_PROVIDER") == "groq":
        from handlers import groq
        return groq.transcribe(store, chunk["audio_key"], chunk["start_s"])
    if os.environ.get("SPEECH_PROVIDER") == "whisper":
        from media.app import transcribe as run
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp) / "audio.wav"
            store.s3.download_file(store.bucket, chunk["audio_key"], str(audio))
            return run(audio, chunk["start_s"])
    import boto3

    from handlers.speech import transcribe_job
    return transcribe_job(boto3.client("transcribe"), store.get_json, bucket=store.bucket,
                          audio_key=chunk["audio_key"], recipe_id=rid, index=chunk["index"],
                          offset_s=chunk["start_s"])


def transcribe(event, context):
    store, chunk = _store(), event["chunk"]
    segments = _listen(store, event["id"], chunk) if chunk["audio_key"] else []
    key = f"work/{event['id']}/speech-{chunk['index']:02}.json"
    store.put_json(key, segments)
    store.add(event["id"], chunks_done=1)
    return {"speech_key": key}


def observe(client, video: Path, start_s: float, end_s: float, tmp: str) -> tuple[list[dict], bool]:
    """Watch one video file covering start_s..end_s (resplitting a cut-off answer)."""
    def split(path, at):
        halves = Path(tmp) / "a.mp4", Path(tmp) / "b.mp4"
        for out, cut in zip(halves, (["-t", str(at)], ["-ss", str(at)])):
            ffmpeg(*cut, "-i", path, "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", out)
        return halves

    def look(path, length):
        return bedrock.watch_chunk(client, os.environ["VIDEO_MODEL_ID"], Path(path).read_bytes(), length)

    return watch_with_resplit(video, start_s, end_s, look, split)


def watch(event, context):
    store, chunk = _store(), event["chunk"]
    with tempfile.TemporaryDirectory() as tmp:
        video = Path(tmp) / "chunk.mp4"
        store.s3.download_file(store.bucket, chunk["video_key"], str(video))
        observations, resplit = observe(_model_client(), video, chunk["start_s"], chunk["end_s"], tmp)
    key = f"work/{event['id']}/watch-{chunk['index']:02}.json"
    store.put_json(key, observations)
    store.add(event["id"], chunks_done=1)
    return {"watch_key": key, "resplit": resplit}


def merge(event, context):
    store, rid, live = _store(), event["id"], event.get("live", False)
    store.update(rid, stage="Writing the recipe")
    item = store.get(rid)
    owner = owner_of(item)   # their measures, their library
    segments, observations, notices = [], [], []
    for index, (speech, seen) in enumerate(event["results"]):
        segments += store.get_json(speech["speech_key"])
        observations += store.get_json(seen["watch_key"])
        if seen["resplit"]:
            notices.append(f"resplit:{index}")
    asked = event.get("questions", [])   # live sessions: the queue from andaaz.live
    answers = [{"question": q["text_en"], "ingredient": q["ingredient"], "answer": q["answer"]}
               for q in asked if q["status"] == "answered" and q.get("answer")]
    raw = bedrock.merge(_model_client(), os.environ["TEXT_MODEL_ID"], observations, segments, event["duration_s"],
                        answers=answers)
    recipe = finalise({**raw, "id": rid, "notices": notices, "mode": "live" if live else "upload"},
                      segments, family=store.family_accepted(owner))
    if not recipe["steps"]:
        raise ValueError("No cooking steps were found in this video")
    if live:
        recipe = attach_live(recipe, asked)
    recipe["credits"] = credits.build(recipe, item.get("cook_name"), datetime.now(timezone.utc).date().isoformat())
    references = prefetch_references(recipe, store)   # PREFETCH_REFERENCES=on only
    if references:
        recipe["references"] = references
    open_ = [q["id"] for q in recipe["questions"] if q["status"] == "open"]
    store.update(rid, recipe=recipe, status="ASKING" if open_ else "READY",
                 stage="Waiting for Paati's answers" if open_ else "")
    store.list_recipe(owner, rid, recipe)   # library entry: title, servings, ingredient names
    if event.get("etag"):
        store.remember(event["etag"], rid)
    notify_store.recipe_outcome(store, rid, {**item, "recipe": recipe}, True, bool(open_))
    return {"id": rid, "open": open_}


def fail(event, context):
    """Mark a recipe FAILED with the failing step's message. Called by the state machine's MarkFailed, and by an
    EventBridge rule when an execution ends without reaching it (States.DataLimitExceeded and States.Runtime
    can't be caught); then the recipe is only marked if it is still PROCESSING."""
    ended = event.get("detail")
    rid = ended["name"] if ended else event["id"]
    error = {"Error": ended.get("error") or ended["status"], "Cause": ended.get("cause") or ""} if ended \
        else event.get("error") or {}
    print(error)
    # Name the failing step's error, so a failed run can be fixed without digging through logs.
    cause = str(error.get("Cause") or "")
    try:   # Step Functions wraps a Lambda error as JSON: {"errorMessage", "errorType", ...}
        cause = json.loads(cause).get("errorMessage", cause)
    except ValueError:
        pass
    if tool := re.match(r"Command '\[.?'([^']+)'", cause):   # a bare CalledProcessError: its command line says nothing to a cook
        cause = f"{os.path.basename(tool[1])} could not process the file; it may be damaged or not a video"
    # Keep the end: for ffmpeg errors the reason is last, the head only says which command ran.
    detail = f" ({error.get('Error', 'Error')}: {cause if len(cause) <= 240 else cause[:40] + ' ... ' + cause[-195:]})" if error else ""
    store = _store()
    if not ended or store.claim(rid, old="PROCESSING", new="FAILED"):
        store.update(rid, status="FAILED", stage=f"We could not read this video{detail}. Please try another one.")
        notify_store.recipe_outcome(store, rid, None, False)
    return {}
