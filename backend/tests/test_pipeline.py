from handlers.pipeline import watch_with_resplit


def test_observations_are_in_whole_video_time():
    def watch(path, length):
        return {"resplit": False, "observations": [{"start_s": 5, "end_s": 20, "frame_s": 10, "what": "pours ghee"}]}
    obs, resplit = watch_with_resplit("c.mp4", 90, 180, watch, split=None)
    assert obs == [{"start_s": 95, "end_s": 110, "frame_s": 100, "what": "pours ghee"}]
    assert resplit is False


def test_truncated_chunk_is_retried_as_two_halves():
    def watch(path, length):
        if path == "c.mp4":
            return {"resplit": True, "observations": []}
        return {"resplit": False, "observations": [{"start_s": 1, "end_s": 2, "what": path}]}
    obs, resplit = watch_with_resplit("c.mp4", 90, 180, watch, split=lambda p, at: ("a.mp4", "b.mp4"))
    assert [(o["what"], o["start_s"]) for o in obs] == [("a.mp4", 91), ("b.mp4", 136)]
    assert resplit is True


def test_a_half_that_is_still_truncated_is_not_split_again():
    calls = []
    def watch(path, length):
        calls.append(path)
        return {"resplit": True, "observations": []}
    obs, _ = watch_with_resplit("c.mp4", 0, 90, watch, split=lambda p, at: ("a.mp4", "b.mp4"))
    assert obs == [] and calls == ["c.mp4", "a.mp4", "b.mp4"]


def test_observations_with_unusable_times_are_dropped():
    def watch(path, length):
        return {"resplit": False, "observations": [{"start_s": "soon", "end_s": 3}, {"start_s": 9, "end_s": 2}]}
    assert watch_with_resplit("c.mp4", 0, 90, watch, split=None) == ([], False)
