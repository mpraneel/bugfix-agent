from bill import split_bill


def test_even_split():
    assert split_bill(900, 3) == [300, 300, 300]


def test_leftover_cent():
    assert split_bill(100, 3) == [34, 33, 33]
