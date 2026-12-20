"""Video preparation: browser-playable copy, plus small chunks for the models."""
import array
import json
import os
import re
import subprocess
import wave
from functools import lru_cache
from pathlib import Path

from andaaz.chunks import plan
from andaaz.limits import max_video_minutes

SILENCE_PEAK = 500  # of 32767; below this there is nothing to transcribe


def _run(tool: str, args, stdout=None) -> str:
    """Run ffmpeg or ffprobe. A failure raises RuntimeError with the tool's own last words (paths shortened to file
    names), because that is all a FAILED recipe's status and the Step Functions error can show."""
    done = subprocess.run([tool, *map(str, args)], stdout=stdout, stderr=subprocess.PIPE, text=True,
                          errors="replace")
    if done.returncode:
        tail = re.sub(r"(?:[A-Za-z]:)?(?:[/\\][^\s/\\'\":]+)+[/\\]", "", done.stderr).strip().replace("\n", " | ")[-600:]
        raise RuntimeError(f"{tool} failed (exit {done.returncode}): {tail}")
    return done.stdout


def ffmpeg(*args) -> None:
    _run("ffmpeg", ["-y", "-loglevel", "error", *args])


def ffprobe(*args) -> str:
    return _run("ffprobe", ["-v", "error", *args], stdout=subprocess.PIPE)


def _streams(path: Path) -> dict:
    return json.loads(ffprobe("-show_entries",
                              "format=duration:stream=codec_type,codec_name,width,height,sample_rate,channels",
                              "-of", "json", path))


def _probe(path: Path) -> tuple[float, bool]:
    out = _streams(path)
    kinds = [s["codec_type"] for s in out["streams"]]
    if "video" not in kinds:
        raise ValueError("The file has no video track")
    return float(out["format"]["duration"]), "audio" in kinds


def _fit(long_side: int) -> str:
    # Shrink so the longer side is at most `long_side`; keep both sides even for H.264.
    return (f"scale='if(gt(iw,ih),min({long_side},iw),-2)':'if(gt(iw,ih),-2,min({long_side},ih))',"
            "scale=trunc(iw/2)*2:trunc(ih/2)*2")


def prepare(src: Path, out_dir: Path, max_s: float | None = None) -> dict:
    duration, has_audio = _probe(src)
    max_s = max_s or max_video_minutes() * 60
    if duration > max_s:
        raise ValueError(f"Video is longer than {max_s:.0f} seconds")
    out_dir.mkdir(parents=True, exist_ok=True)

    playback = out_dir / "playback.mp4"
    ffmpeg("-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-vf", _fit(1280),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-movflags", "+faststart", playback)

    chunks = []
    for index, (start, end) in enumerate(plan(duration)):
        video = out_dir / f"chunk-{index:02}.mp4"
        cut = ["-ss", start, "-t", end - start, "-i", playback]
        ffmpeg(*cut, "-vf", _fit(854), "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "30", "-maxrate", "900k", "-bufsize", "1800k",
                "-c:a", "aac", "-b:a", "48k", "-ac", "1", "-movflags", "+faststart", video)
        audio = None
        if has_audio:
            audio = out_dir / f"chunk-{index:02}.wav"
            ffmpeg(*cut, "-vn", "-ac", "1", "-ar", "16000", audio)
        chunks.append({"index": index, "start_s": start, "end_s": end,
                       "video": str(video), "audio": str(audio) if audio else None})

    return {"duration_s": duration, "playback": str(playback), "chunks": chunks}


# Uploads (up to 30 minutes) are prepared in two steps so no Lambda runs near its 15-minute limit:
# split() copies the source into ~90 s parts without re-encoding (seconds, I/O bound), then cut() re-encodes one
# part per Map item, in parallel. join() puts the playback parts back together, again without re-encoding.

MOV_VIDEO = {"h264", "hevc", "mpeg4", "mjpeg", "prores"}   # codecs a .mov part can hold as they are
MOV_AUDIO = {"aac", "mp3", "alac", "ac3", "pcm_s16le", "pcm_s16be", "pcm_s24le"}
MAX_PART_S = 150   # a copied part longer than this (sparse keyframes) is re-cut with new keyframes


def split(src: Path, out_dir: Path, max_s: float | None = None) -> dict:
    """Source parts at keyframes near the chunk plan's boundaries; times are the parts' real durations."""
    duration, has_audio = _probe(src)
    max_s = max_s or max_video_minutes() * 60
    if duration > max_s:
        raise ValueError(f"Video is longer than {max_s:.0f} seconds")
    out_dir.mkdir(parents=True, exist_ok=True)
    cuts = ",".join(f"{start:g}" for start, _ in plan(duration)[1:])
    codecs = {}
    for stream in _streams(src)["streams"]:   # first of each kind, as the -map picks; a data track has no codec name
        codecs.setdefault(stream["codec_type"], stream.get("codec_name"))
    pattern = out_dir / "source-%02d.mov"
    where = ["-segment_times", cuts] if cuts else ["-segment_time", duration + 1]
    copy = codecs["video"] in MOV_VIDEO and codecs.get("audio", "aac") in MOV_AUDIO
    if copy:
        # .mov keeps any codec a phone or camera writes (HEVC, PCM audio) and the rotation flag.
        ffmpeg("-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy", "-f", "segment", *where,
               "-reset_timestamps", "1", "-segment_format", "mov", pattern)
        lengths = [_probe(p)[0] for p in sorted(out_dir.glob("source-*.mov"))]
    if not copy or max(lengths) > MAX_PART_S:
        # webm/VP9, Opus, AV1... can't go into .mov, and a clip with few keyframes can't be cut by copying: re-encode
        # once at 1280 px (what Cut keeps anyway), with a keyframe at every cut.
        for old in out_dir.glob("source-*.mov"):
            old.unlink()
        ffmpeg("-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-vf", _fit(1280), "-c:v", "libx264",
               "-preset", "superfast", "-crf", "24", "-pix_fmt", "yuv420p", "-c:a", "aac",
               *(["-force_key_frames", cuts] if cuts else []), "-f", "segment", *where,
               "-reset_timestamps", "1", "-segment_format", "mov", pattern)
    parts, start = [], 0.0
    for index, path in enumerate(sorted(out_dir.glob("source-*.mov"))):
        length = _probe(path)[0]
        parts.append({"index": index, "start_s": round(start, 3), "end_s": round(start + length, 3), "path": str(path)})
        start += length
    parts[-1]["end_s"] = round(duration, 3)
    return {"duration_s": duration, "has_audio": has_audio, "parts": parts}


def cut(part: Path, out_dir: Path, index: int, has_audio: bool) -> dict:
    """One source part: a browser-playable playback piece, a small video for the model and 16 kHz speech audio."""
    out_dir.mkdir(parents=True, exist_ok=True)
    playback, video, audio = (out_dir / f"part-{index:02}.mp4", out_dir / f"chunk-{index:02}.mp4",
                              out_dir / f"chunk-{index:02}.wav")
    sound = ["-map", "0:a:0"] if has_audio else []
    # One decode feeds both encodes (the expensive part is decoding a 1080p/4K phone video).
    ffmpeg("-i", part, "-filter_complex", f"[0:v:0]split=2[a][b];[a]{_fit(1280)}[p];[b]{_fit(854)}[m]",
            "-map", "[p]", *sound, "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-movflags", "+faststart", playback,
            "-map", "[m]", *sound, "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-maxrate", "900k",
            "-bufsize", "1800k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "48k", "-ac", "1",
            "-movflags", "+faststart", video,
            *(["-map", "0:a:0", "-ac", "1", "-ar", "16000", audio] if has_audio else []))
    return {"playback": str(playback), "video": str(video), "audio": str(audio) if has_audio else None}


@lru_cache(maxsize=1)
def _whisper():
    from faster_whisper import WhisperModel
    # WHISPER_DEVICE=cuda for an NVIDIA GPU (int8_float16 keeps it near 1 GB of GPU memory); Lambda is CPU.
    device = os.environ.get("WHISPER_DEVICE", "cpu")
    return WhisperModel(os.environ.get("WHISPER_MODEL", "large-v3-turbo"), device=device,
                        compute_type=os.environ.get("WHISPER_COMPUTE", "int8_float16" if device == "cuda" else "int8"),
                        # Lambda has the weights baked in; local mode (WHISPER_DOWNLOAD=1) fetches them once.
                        local_files_only=os.environ.get("WHISPER_DOWNLOAD") != "1")


def _is_silent(audio: Path) -> bool:
    with wave.open(str(audio), "rb") as f:
        samples = array.array("h", f.readframes(f.getnframes()))
    return not samples or max(max(samples), -min(samples)) < SILENCE_PEAK


def _prompt() -> str:
    """Kitchen words as Whisper's initial_prompt; WHISPER_PROMPT overrides it, an empty one turns it off."""
    from andaaz import vocabulary
    return os.environ.get("WHISPER_PROMPT", vocabulary.whisper_prompt())


def transcribe(audio: Path | None, offset_s: float, model=None) -> list[dict]:
    """Speech in a 16 kHz mono wav as segments in whole-video time."""
    # Whisper invents text on silence, so don't ask it.
    if audio is None or _is_silent(audio):
        return []
    segments, _ = (model or _whisper()).transcribe(
        str(audio), task="transcribe", multilingual=True, vad_filter=True, initial_prompt=_prompt() or None)
    return [{"start_s": round(s.start + offset_s, 2), "end_s": round(s.end + offset_s, 2),
             "text": s.text.strip()} for s in segments if s.text.strip()]


def to_mp4(src: Path, dst: Path) -> None:
    """Re-encode a phone recording (browser webm has no duration in its header) so ffprobe can time it."""
    ffmpeg("-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", dst)


def _spec(path: Path) -> tuple:
    kinds = {s["codec_type"]: (s.get("width"), s.get("height"), s.get("sample_rate"), s.get("channels"))
             for s in _streams(path)["streams"]}
    return kinds["video"], kinds.get("audio")


def concat(parts: list[Path], dst: Path) -> None:
    """Join playback files. Parts made by prepare() from one recording are alike and are copied; live segments can
    differ (portrait then landscape, a segment without sound, webm Opus at 48 kHz next to AAC at 44.1), and the
    concat demuxer would write the first part's headers over all of them, so those are re-encoded to one format."""
    if len({_spec(p) for p in parts}) == 1:
        listing = dst.with_suffix(".txt")
        # Forward slashes: Windows backslashes are escape characters in ffmpeg's concat list.
        listing.write_text("".join(f"file '{Path(p).as_posix()}'\n" for p in parts), encoding="utf-8")
        ffmpeg("-f", "concat", "-safe", "0", "-i", listing, "-c", "copy", "-movflags", "+faststart", dst)
        return
    (w, h, *_), _ = _spec(parts[0])
    sound = any(_spec(p)[1] for p in parts)
    graph = []
    for i, p in enumerate(parts):
        graph.append(f"[{i}:v:0]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,"
                     f"setsar=1,fps=30,format=yuv420p[v{i}]")
        if sound:
            graph.append(f"[{i}:a:0]aresample=44100,aformat=channel_layouts=stereo[a{i}]" if _spec(p)[1] else
                         f"anullsrc=r=44100:cl=stereo,atrim=duration={_probe(p)[0]}[a{i}]")
    joined = "".join(f"[v{i}]" + (f"[a{i}]" if sound else "") for i in range(len(parts)))
    graph.append(f"{joined}concat=n={len(parts)}:v=1:a={int(sound)}[v]" + ("[a]" if sound else ""))
    ffmpeg(*(x for p in parts for x in ("-i", p)), "-filter_complex", ";".join(graph), "-map", "[v]",
           *(["-map", "[a]", "-c:a", "aac"] if sound else []), "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
           "-movflags", "+faststart", dst)


def thumbnail(src: Path, at_s: float, dst: Path, width: int = 480) -> bool:
    """One JPEG frame at at_s (fast input seek), `width` px wide. False if ffmpeg wrote nothing (past the end)."""
    # Full-range yuvj420p: newer ffmpeg (7+) refuses limited-range input to the mjpeg encoder.
    ffmpeg("-ss", at_s, "-i", src, "-frames:v", "1",
            "-vf", f"scale={width}:-2:out_range=full,format=yuvj420p", "-q:v", "4", dst)
    return dst.exists()
