from ranges import merge_ranges


def test_separate_ranges_stay_separate():
    assert merge_ranges([(5, 6), (1, 2)]) == [(1, 2), (5, 6)]


def test_overlapping_ranges():
    assert merge_ranges([(1, 4), (3, 6)]) == [(1, 6)]


def test_range_inside_another():
    assert merge_ranges([(1, 10), (2, 3)]) == [(1, 10)]
