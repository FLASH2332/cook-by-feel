"""Step Functions task handlers. prepare, transcribe and watch run in the media image; merge and fail are zip functions."""
import os
import subprocess
import tempfile
from pathlib import Path

import andaaz.chunks as chunks
from andaaz.answers import attach_live
from andaaz.grounding import finalise
from handlers import bedrock
from handlers.models import client as _model_client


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


def prepare(event, context):
    from media.app import prepare as run
    store, rid = _store(), event["id"]
    store.update(rid, stage="Getting the video ready")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / Path(event["upload_key"]).name
        store.s3.download_file(store.bucket, event["upload_key"], str(src))
        result = run(src, Path(tmp) / "out")

        def upload(path, content_type):
            key = f"work/{rid}/{Path(path).name}"
            store.s3.upload_file(path, store.bucket, key, ExtraArgs={"ContentType": content_type})
            return key

        upload(result["playback"], "video/mp4")
        parts = [{"index": c["index"], "start_s": c["start_s"], "end_s": c["end_s"],
                  "video_key": upload(c["video"], "video/mp4"),
                  "audio_key": upload(c["audio"], "audio/wav") if c["audio"] else None}
                 for c in result["chunks"]]
    # Progress counts one unit per listen and per watch task, so 2 per chunk.
    store.update(rid, stage="Listening and watching", chunks_total=2 * len(parts), chunks_done=0)
    return {**event, "duration_s": result["duration_s"], "chunks": parts}


def _listen(store, rid: str, chunk: dict) -> list[dict]:
    if os.environ.get("SPEECH_PROVIDER") == "none":   # local testing without a speech model
        return []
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
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *cut, "-i", str(path),
                            "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", str(out)], check=True)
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
                      segments, family=store.family_accepted())
    if not recipe["steps"]:
        raise ValueError("No cooking steps were found in this video")
    if live:
        recipe = attach_live(recipe, asked)
    open_ = [q["id"] for q in recipe["questions"] if q["status"] == "open"]
    store.update(rid, recipe=recipe, status="ASKING" if open_ else "READY",
                 stage="Waiting for Paati's answers" if open_ else "")
    store.list_recipe(rid, recipe)   # library entry: title, servings, ingredient names
    if event.get("etag"):
        store.remember(event["etag"], rid)
    return {"id": rid, "open": open_}


def fail(event, context):
    print(event.get("error"))
    _store().update(event["id"], status="FAILED", stage="We could not read this video. Please try another one.")
    return {}
