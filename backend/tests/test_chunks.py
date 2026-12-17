from andaaz.chunks import plan


def test_splits_into_90_second_chunks():
    assert plan(200) == [(0, 90), (90, 180), (180, 200)]


def test_short_tail_joins_previous_chunk():
    assert plan(95) == [(0, 95)]


def test_video_shorter_than_one_chunk():
    assert plan(6) == [(0, 6)]


def test_no_duration_no_chunks():
    assert plan(0) == []
