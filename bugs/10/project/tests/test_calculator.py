import pytest

from calc.calculator import calculate


@pytest.mark.parametrize(
    "text, value", [("1 + 2 * 3", 7), ("(1 + 2) * 3", 9), ("2 ^ 3 ^ 2", 512), ("-2 ^ 2", -4)]
)
def test_strength(text, value):
    assert calculate(text) == value


def test_repeated_minus():
    assert calculate("10 - 4 - 3") == 3
