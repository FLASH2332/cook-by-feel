"""Video preparation: browser-playable copy, plus small chunks for the models."""
import json
import subprocess
from pathlib import Path

from andaaz.chunks import plan

MAX_DURATION_S = 600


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
