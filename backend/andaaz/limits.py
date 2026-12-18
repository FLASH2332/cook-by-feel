"""Upload limits, from the environment so the API, the media Lambda and the web app (GET /config) agree."""
import os


def max_video_minutes() -> float:
    return float(os.environ.get("MAX_VIDEO_MINUTES", "30"))


def max_upload_mb() -> int:
    return int(os.environ.get("MAX_UPLOAD_MB", "2048"))


def config() -> dict:
    return {"maxVideoMinutes": max_video_minutes(), "maxUploadMb": max_upload_mb()}
