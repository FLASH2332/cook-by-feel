from andaaz.chunks import plan


def test_splits_into_90_second_chunks():
    assert plan(200) == [(0, 90), (90, 180), (180, 200)]


def test_short_tail_joins_previous_chunk():
    assert plan(95) == [(0, 95)]


def test_video_shorter_than_one_chunk():
    assert plan(6) == [(0, 6)]


def test_no_duration_no_chunks():
    assert plan(0) == []


from andaaz.chunks import to_absolute  # noqa: E402


def test_chunk_relative_times_are_offset():
    assert to_absolute(5, 20, 90, 180) == (95, 110)


def test_times_past_the_chunk_are_clamped():
    assert to_absolute(80, 400, 90, 180) == (170, 180)


def test_reversed_times_are_rejected():
    assert to_absolute(40, 10, 90, 180) is None


def test_times_entirely_outside_the_chunk_are_rejected():
    assert to_absolute(200, 210, 90, 180) is None
