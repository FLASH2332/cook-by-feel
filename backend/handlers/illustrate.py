"""Pipeline task after WriteRecipe (media image): one real video frame per step, stored as step.image_key."""
import tempfile
from pathlib import Path

from andaaz.illustrate import image_key, step_frame


def illustrate(store, rid: str, thumbnail) -> int:
    """Extract and upload a frame for each step with good timestamps; returns how many were made."""
    item = store.get(rid)
    recipe = item["recipe"]
    _, observations = store.work_notes(rid)
    made = 0
    with tempfile.TemporaryDirectory() as tmp:
        video = Path(tmp) / "playback.mp4"
        store.s3.download_file(store.bucket, item["playback_key"], str(video))
        for step in recipe["steps"]:
            at = step_frame(step, observations)
            jpg = Path(tmp) / f"step-{step['id']}.jpg"
            if at is None or not thumbnail(video, at, jpg):
                continue
            key = image_key(rid, step["id"])
            store.s3.upload_file(str(jpg), store.bucket, key, ExtraArgs={"ContentType": "image/jpeg"})
            step["image_key"] = key
            made += 1
    if made:
        store.update(rid, recipe=recipe)
    return made


def handler(event, context):
    from handlers.store import Store
    from media.app import thumbnail
    illustrate(Store(), event["id"], thumbnail)
    return {}
