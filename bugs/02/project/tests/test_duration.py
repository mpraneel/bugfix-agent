import pytest

from duration import parse_duration


def test_single_unit():
    assert parse_duration("45s") == 45


def test_two_units():
    assert parse_duration("1h30m") == 5400


def test_unknown_unit():
    with pytest.raises(ValueError):
        parse_duration("5x")
