"""Video preparation: browser-playable copy, plus small chunks for the models."""
import array
import json
import os
import subprocess
import wave
from functools import lru_cache
from pathlib import Path

from andaaz.chunks import plan
from andaaz.limits import max_video_minutes

SILENCE_PEAK = 500  # of 32767; below this there is nothing to transcribe


def _ffmpeg(*args) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, args)], check=True)


def _probe(path: Path) -> tuple[float, bool]:
    out = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
        "-of", "json", str(path),
    ]))
    has_audio = any(s["codec_type"] == "audio" for s in out["streams"])
    return float(out["format"]["duration"]), has_audio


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
    _ffmpeg("-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-vf", _fit(1280),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-movflags", "+faststart", playback)

    chunks = []
    for index, (start, end) in enumerate(plan(duration)):
        video = out_dir / f"chunk-{index:02}.mp4"
        cut = ["-ss", start, "-t", end - start, "-i", playback]
        _ffmpeg(*cut, "-vf", _fit(854), "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "30", "-maxrate", "900k", "-bufsize", "1800k",
                "-c:a", "aac", "-b:a", "48k", "-ac", "1", "-movflags", "+faststart", video)
        audio = None
        if has_audio:
            audio = out_dir / f"chunk-{index:02}.wav"
            _ffmpeg(*cut, "-vn", "-ac", "1", "-ar", "16000", audio)
        chunks.append({"index": index, "start_s": start, "end_s": end,
                       "video": str(video), "audio": str(audio) if audio else None})

    return {"duration_s": duration, "playback": str(playback), "chunks": chunks}


# Uploads (up to 30 minutes) are prepared in two steps so no Lambda runs near its 15-minute limit:
# split() copies the source into ~90 s parts without re-encoding (seconds, I/O bound), then cut() re-encodes one
# part per Map item, in parallel. join() puts the playback parts back together, again without re-encoding.

def split(src: Path, out_dir: Path, max_s: float | None = None) -> dict:
    """Source parts at keyframes near the chunk plan's boundaries; times are the parts' real durations."""
    duration, has_audio = _probe(src)
    max_s = max_s or max_video_minutes() * 60
    if duration > max_s:
        raise ValueError(f"Video is longer than {max_s:.0f} seconds")
    out_dir.mkdir(parents=True, exist_ok=True)
    cuts = ",".join(f"{start:g}" for start, _ in plan(duration)[1:])
    # .mov keeps any codec a phone or camera writes (HEVC, PCM audio) and the rotation flag.
    _ffmpeg("-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy", "-f", "segment",
            *(["-segment_times", cuts] if cuts else ["-segment_time", duration + 1]),
            "-reset_timestamps", "1", "-segment_format", "mov", out_dir / "source-%02d.mov")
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
    _ffmpeg("-i", part, "-filter_complex", f"[0:v:0]split=2[a][b];[a]{_fit(1280)}[p];[b]{_fit(854)}[m]",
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
    """Paati's words as Whisper's initial_prompt; WHISPER_PROMPT overrides it, an empty one turns it off."""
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
    _ffmpeg("-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", dst)


def concat(parts: list[Path], dst: Path) -> None:
    """Join segment playback files made by prepare() (same codecs and settings) without re-encoding."""
    listing = dst.with_suffix(".txt")
    # Forward slashes: Windows backslashes are escape characters in ffmpeg's concat list.
    listing.write_text("".join(f"file '{Path(p).as_posix()}'\n" for p in parts))
    _ffmpeg("-f", "concat", "-safe", "0", "-i", listing, "-c", "copy", "-movflags", "+faststart", dst)


def thumbnail(src: Path, at_s: float, dst: Path, width: int = 480) -> bool:
    """One JPEG frame at at_s (fast input seek), `width` px wide. False if ffmpeg wrote nothing (past the end)."""
    # Full-range yuvj420p: newer ffmpeg (7+) refuses limited-range input to the mjpeg encoder.
    _ffmpeg("-ss", at_s, "-i", src, "-frames:v", "1",
            "-vf", f"scale={width}:-2:out_range=full,format=yuvj420p", "-q:v", "4", dst)
    return dst.exists()
