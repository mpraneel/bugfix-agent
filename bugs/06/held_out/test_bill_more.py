import pytest

from bill import split_bill


@pytest.mark.parametrize("total", [0, 1, 2, 99, 100, 101, 1000, -1, -100, -101])
@pytest.mark.parametrize("people", [1, 2, 3, 7, 12])
def test_shares_are_fair_and_complete(total, people):
    shares = split_bill(total, people)
    assert len(shares) == people
    assert sum(shares) == total
    assert max(shares) - min(shares) <= 1
    assert shares == sorted(shares, reverse=True)


def test_nobody_to_pay():
    with pytest.raises(ValueError):
        split_bill(100, 0)
