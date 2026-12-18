import base64
import json

from andaaz.illustrate import step_frame
from handlers.bedrock import pantry_items
from handlers.gemini import GeminiClient
from handlers.illustrate import illustrate
from handlers.library_routes import with_images
from test_gemini import FakeApi, answer


def step(start, end, flags=()):
    return {"id": "s1", "start_s": start, "end_s": end, "flags": list(flags)}


def test_frame_closest_to_the_middle_inside_the_step():
    seen = [{"frame_s": 5}, {"frame_s": 12}, {"frame_s": 19}, {"frame_s": 40}, {"what": "no frame"}]
    assert step_frame(step(10, 20), seen) == 12   # 12 and 19 are inside; 12 is nearer the middle (15)


def test_middle_when_no_observation_falls_inside():
    assert step_frame(step(10, 20), [{"frame_s": 40}]) == 15


def test_no_frame_for_bad_timestamps():
    assert step_frame(step(0, 0, ["bad_timestamp"]), [{"frame_s": 0}]) is None


def test_gemini_maps_image_blocks_to_inline_jpeg():
    api = FakeApi(answer('{"items": [{"name": "rice", "confidence": "sure"}]}'))
    assert pantry_items(GeminiClient("k", opener=api, sleep=lambda s: None), "m", b"jpeg") == [
        {"name": "rice", "confidence": "sure"}]
    parts = json.loads(api.requests[0].data)["contents"][0]["parts"]
    assert parts[0]["inline_data"] == {"mime_type": "image/jpeg", "data": base64.b64encode(b"jpeg").decode()}


class S3:
    def __init__(self):
        self.uploaded = []

    def download_file(self, bucket, key, path):
        open(path, "wb").write(b"mp4")

    def upload_file(self, path, bucket, key, ExtraArgs):
        self.uploaded.append(key)


class Store:
    bucket = "b"

    def __init__(self):
        self.s3, self.saved = S3(), None
        self.recipe = {"steps": [{**step(0, 10), "id": "s1"}, {**step(0, 0, ["bad_timestamp"]), "id": "s2"}]}

    def get(self, rid):
        return {"recipe": self.recipe, "playback_key": f"work/{rid}/playback.mp4"}

    def work_notes(self, rid):
        return [], [{"frame_s": 4}]

    def update(self, rid, recipe):
        self.saved = recipe

    def url(self, key):
        return f"https://signed/{key}"


def test_illustrate_stores_a_frame_key_per_good_step():
    store, asked = Store(), []

    def thumb(src, at, dst):
        asked.append(at)
        dst.write_bytes(b"jpg")
        return True

    assert illustrate(store, "r1", thumb) == 1
    assert asked == [4]
    assert store.s3.uploaded == ["work/r1/step-s1.jpg"]
    assert [s.get("image_key") for s in store.saved["steps"]] == ["work/r1/step-s1.jpg", None]
    urls = [s.get("imageUrl") for s in with_images(store.saved, store)["steps"]]
    assert urls == ["https://signed/work/r1/step-s1.jpg", None]
