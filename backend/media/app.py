"""Video preparation: browser-playable copy, plus small chunks for the models."""
import array
import json
import os
import subprocess
import wave
from functools import lru_cache
from pathlib import Path

from andaaz.chunks import plan

MAX_DURATION_S = 600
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


def prepare(src: Path, out_dir: Path, max_s: float = MAX_DURATION_S) -> dict:
    duration, has_audio = _probe(src)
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


def transcribe(audio: Path | None, offset_s: float, model=None) -> list[dict]:
    """Speech in a 16 kHz mono wav as segments in whole-video time."""
    # Whisper invents text on silence, so don't ask it.
    if audio is None or _is_silent(audio):
        return []
    segments, _ = (model or _whisper()).transcribe(
        str(audio), task="transcribe", multilingual=True, vad_filter=True)
    return [{"start_s": round(s.start + offset_s, 2), "end_s": round(s.end + offset_s, 2),
             "text": s.text.strip()} for s in segments if s.text.strip()]


def to_mp4(src: Path, dst: Path) -> None:
    """Re-encode a phone recording (browser webm has no duration in its header) so ffprobe can time it."""
    _ffmpeg("-i", src, "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", dst)


def concat(parts: list[Path], dst: Path) -> None:
    """Join segment playback files made by prepare() (same codecs and settings) without re-encoding."""
    listing = dst.with_suffix(".txt")
    listing.write_text("".join(f"file '{p}'\n" for p in parts))
    _ffmpeg("-f", "concat", "-safe", "0", "-i", listing, "-c", "copy", "-movflags", "+faststart", dst)


def thumbnail(src: Path, at_s: float, dst: Path, width: int = 480) -> bool:
    """One JPEG frame at at_s (fast input seek), `width` px wide. False if ffmpeg wrote nothing (past the end)."""
    # Full-range yuvj420p: newer ffmpeg (7+) refuses limited-range input to the mjpeg encoder.
    _ffmpeg("-ss", at_s, "-i", src, "-frames:v", "1",
            "-vf", f"scale={width}:-2:out_range=full,format=yuvj420p", "-q:v", "4", dst)
    return dst.exists()
