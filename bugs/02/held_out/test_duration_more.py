import pytest

from duration import parse_duration


@pytest.mark.parametrize(
    "text, seconds",
    [("2h", 7200), ("1d2h3m4s", 93784), ("1m1m", 120), ("0h5s", 5), ("1s1h", 3601)],
)
def test_parts_add_up(text, seconds):
    assert parse_duration(text) == seconds


@pytest.mark.parametrize("text", ["", "10", "h", "1h 30m", "1h30", "-5s"])
def test_invalid_text(text):
    with pytest.raises(ValueError):
        parse_duration(text)
