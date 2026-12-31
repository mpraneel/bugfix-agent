import pytest

from paginate import get_page, page_count


@pytest.mark.parametrize(
    "total, per_page, pages", [(0, 5, 0), (1, 5, 1), (5, 5, 1), (6, 5, 2), (3, 1, 3), (100, 10, 10)]
)
def test_page_count(total, per_page, pages):
    assert page_count(total, per_page) == pages


def test_page_after_the_last_full_page_does_not_exist():
    with pytest.raises(IndexError):
        get_page([1, 2, 3, 4], 3, 2)


def test_empty_list_has_no_first_page():
    with pytest.raises(IndexError):
        get_page([], 1, 10)


def test_per_page_must_be_positive():
    with pytest.raises(ValueError):
        page_count(3, 0)
