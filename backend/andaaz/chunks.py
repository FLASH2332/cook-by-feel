"""Splitting a video's timeline into chunks."""

MIN_TAIL_S = 10


def plan(duration_s: float, size_s: int = 90) -> list[tuple[float, float]]:
    spans = []
    start = 0.0
    while start < duration_s:
        spans.append((start, min(start + size_s, duration_s)))
        start += size_s
    if len(spans) > 1 and spans[-1][1] - spans[-1][0] < MIN_TAIL_S:
        _, end = spans.pop()
        spans[-1] = (spans[-1][0], end)
    return spans
