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


def to_absolute(start_s: float, end_s: float, chunk_start: float, chunk_end: float) -> tuple[float, float] | None:
    """Chunk-relative times as whole-video times, clamped to the chunk. None if unusable."""
    start = chunk_start + max(start_s, 0)
    end = min(chunk_start + end_s, chunk_end)
    return (start, end) if start < end else None
