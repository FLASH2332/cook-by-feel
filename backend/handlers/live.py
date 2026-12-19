"""Live cooking workers (media image): read each recorded segment as it arrives, and join them at the end.

Per-segment speech and observations are stored in segment time; a segment's place in the session is only
certain once every earlier segment is done (they finish out of order), so offsets are applied when read.
"""
import json
import os
import tempfile
import time
from pathlib import Path

from andaaz import live
from handlers import bedrock
from handlers.models import client as _model_client
from handlers.pipeline import _listen, _store, observe


class SegmentsPending(Exception):
    """Raised by stitch while segments or audio answers are still being processed; Step Functions retries."""


def _upload(store, path, key: str, content_type: str) -> str:
    store.s3.upload_file(str(path), store.bucket, key, ExtraArgs={"ContentType": content_type})
    return key


def _read(store, rid: str, index: int, src: Path, tmp: str) -> dict:
    from media.app import prepare, to_mp4
    store.s3.download_file(store.bucket, f"live/{rid}/{src.name}", str(src))
    mp4 = Path(tmp) / "in.mp4"
    to_mp4(src, mp4)
    result = prepare(mp4, Path(tmp) / "out")
    prefix = f"work/{rid}/seg-{index:03}"
    info = {"duration_s": result["duration_s"],
            "playback_key": _upload(store, result["playback"], f"{prefix}/playback.mp4", "video/mp4"),
            "speech_key": f"{prefix}/speech.json", "watch_key": f"{prefix}/watch.json", "resplit": False}
    speech, seen, client = [], [], _model_client()
    for c in result["chunks"]:   # a 45-60 s segment is one chunk
        if c["audio"]:
            audio_key = _upload(store, c["audio"], f"{prefix}/chunk-{c['index']:02}.wav", "audio/wav")
            speech += _listen(store, rid, {"audio_key": audio_key, "index": index * 10 + c["index"],
                                           "start_s": c["start_s"]})
        observations, resplit = observe(client, Path(c["video"]), c["start_s"], c["end_s"], tmp)
        seen += observations
        info["resplit"] |= resplit
    store.put_json(info["speech_key"], speech)
    store.put_json(info["watch_key"], seen)
    return info


def _timeline(state: dict):
    """(index, offset, segment) for each readable segment, in order. Failed segments take no time;
    segments still being processed are given a nominal length until they are done."""
    segments = state.get("segments", {})
    durations = {i: segments[str(i)]["duration_s"] if str(i) in segments else None for i in state.get("uploaded", [])}
    offsets = live.offsets(durations)
    return [(i, offsets[i], segments[str(i)]) for i in sorted(durations)
            if str(i) in segments and not segments[str(i)].get("failed")]


def _so_far(store, state: dict) -> tuple[list, list]:
    observations, speech = [], []
    for _, offset, seg in _timeline(state):
        observations += live.shift(store.get_json(seg["watch_key"]), offset)
        speech += live.shift(store.get_json(seg["speech_key"]), offset)
    return observations, speech


def segment(event, context):
    """Async worker for one uploaded segment: {"id", "index", "name"}."""
    store, rid, index = _store(), event["id"], event["index"]
    with tempfile.TemporaryDirectory() as tmp:
        try:
            info = _read(store, rid, index, Path(tmp) / event["name"], tmp)
        except Exception as e:   # one bad segment must not stop the session; it is left out of the recording
            print(f"segment {index} failed: {e!r}")
            info = {"failed": True, "duration_s": 0}

    def record(state):
        state.setdefault("segments", {})[str(index)] = info

    _, state = store.mutate_live(rid, record)
    if info.get("failed") or store.get(rid)["status"] != "LIVE":
        return {}
    try:   # questions are a bonus: a model hiccup here must not make Lambda re-run the whole segment
        observations, speech = _so_far(store, state)
        already = [q["text_en"] for q in state.get("questions", [])]
        candidates = bedrock.live_questions(_model_client(), os.environ["TEXT_MODEL_ID"], observations, speech, already)
    except Exception as e:
        print(f"segment {index}: no questions this time: {e!r}")
        return {"questions": 0}
    store.mutate_live(rid, lambda s: live.add(s, candidates, time.time()))
    return {"questions": len(candidates)}


def stitch(event, context):
    """Step Functions task for a finished live session: one playback.mp4 and per-segment results for merge."""
    from media.app import concat
    store, rid = _store(), event["id"]
    state = json.loads(store.get(rid)["live"])
    if set(map(str, state.get("uploaded", []))) - set(state.get("segments", {})) or live.pending_answers(state, time.time()):
        raise SegmentsPending("Some parts of the recording are still being processed")
    store.update(rid, stage="Joining the recording")
    timeline = _timeline(state)
    if not timeline:
        raise ValueError("Nothing usable was recorded")
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for n, (index, offset, seg) in enumerate(timeline):
            speech_key, watch_key = f"work/{rid}/speech-{n:02}.json", f"work/{rid}/watch-{n:02}.json"
            store.put_json(speech_key, live.shift(store.get_json(seg["speech_key"]), offset))
            store.put_json(watch_key, live.shift(store.get_json(seg["watch_key"]), offset))
            results.append([{"speech_key": speech_key}, {"watch_key": watch_key, "resplit": seg["resplit"]}])
            parts.append(Path(tmp) / f"{index:03}.mp4")
            store.s3.download_file(store.bucket, seg["playback_key"], str(parts[-1]))
        concat(parts, Path(tmp) / "playback.mp4")
        _upload(store, Path(tmp) / "playback.mp4", f"work/{rid}/playback.mp4", "video/mp4")
    last = timeline[-1]
    return {"id": rid, "live": True, "duration_s": last[1] + last[2]["duration_s"], "results": results,
            "questions": state.get("questions", [])}
