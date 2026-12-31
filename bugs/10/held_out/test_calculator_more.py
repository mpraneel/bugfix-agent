import pytest

from calc.calculator import calculate


@pytest.mark.parametrize(
    "text, value",
    [
        ("100 / 10 / 2", 5),
        ("8 / 4 * 2", 4),
        ("2 - 3 + 4", 3),
        ("20 - 2 * 3 - 4 - 5", 5),
        ("1 - 2 - 3 - 4", -8),
        ("10 - (4 - 3)", 9),
        ("2 ^ 3 ^ 2", 512),
        ("2 ^ -1", 0.5),
        ("-2 - -3", 1),
        ("6 / -2 / 3", -1),
        ("2 * 3 ^ 2 / 9", 2),
        ("1.5 + 1.5", 3),
    ],
)
def test_values(text, value):
    assert calculate(text) == value


@pytest.mark.parametrize("text", ["", "1 +", "(1", "1 2", "1 + x", ")"])
def test_invalid_expressions(text):
    with pytest.raises(ValueError):
        calculate(text)
