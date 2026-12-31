"""Combine overlapping number ranges."""


def merge_ranges(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Merge (start, end) ranges that overlap or touch, and sort the result.

    (1, 3) and (3, 5) touch, so they become (1, 5). The input can be in any order and
    is not changed.
    """
    merged = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged
