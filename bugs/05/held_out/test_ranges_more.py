import pytest

from ranges import merge_ranges


@pytest.mark.parametrize(
    "ranges, expected",
    [
        ([], []),
        ([(1, 3), (3, 5)], [(1, 5)]),
        ([(1, 10), (2, 3), (4, 5), (9, 12)], [(1, 12)]),
        ([(4, 5), (1, 10)], [(1, 10)]),
        ([(1, 2), (3, 4)], [(1, 2), (3, 4)]),
        ([(1, 2), (1, 2)], [(1, 2)]),
    ],
)
def test_merging(ranges, expected):
    before = list(ranges)
    assert merge_ranges(ranges) == expected
    assert ranges == before
