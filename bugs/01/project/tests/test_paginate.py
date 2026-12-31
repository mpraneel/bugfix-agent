from paginate import get_page, page_count


def test_partly_filled_last_page():
    assert page_count(11, 5) == 3
    assert get_page(list("abcde"), 2, 3) == ["d", "e"]


def test_exactly_full_pages():
    assert page_count(10, 5) == 2
