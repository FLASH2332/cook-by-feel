import math
import struct
import wave
from types import SimpleNamespace as NS

from media.app import transcribe


def wav(path, amplitude, seconds=5, rate=16000):
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, rate, 0, "NONE", "none"))
        f.writeframes(b"".join(
            struct.pack("<h", int(amplitude * math.sin(i / 5))) for i in range(seconds * rate)))
    return path


class StubModel:
    def __init__(self, *segments):
        self.segments = segments

    def transcribe(self, path, **options):
        return iter(self.segments), None


def test_no_audio_track():
    assert transcribe(None, 90.0) == []


def test_silent_audio_never_reaches_the_model(tmp_path):
    hallucinating = StubModel(NS(start=0.0, end=5.0, text="Thanks for watching"))
    assert transcribe(wav(tmp_path / "s.wav", 0), 0.0, model=hallucinating) == []


def test_segments_are_shifted_to_whole_video_time(tmp_path):
    model = StubModel(NS(start=2.0, end=4.0, text=" konjam ghee podunga "))
    assert transcribe(wav(tmp_path / "v.wav", 8000), 90.0, model=model) == [
        {"start_s": 92.0, "end_s": 94.0, "text": "konjam ghee podunga"}]


def test_blank_segments_are_dropped(tmp_path):
    model = StubModel(NS(start=0.0, end=1.0, text="   "))
    assert transcribe(wav(tmp_path / "v.wav", 8000), 0.0, model=model) == []
