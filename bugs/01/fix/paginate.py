"""Split a list of items into numbered pages."""


def page_count(total: int, per_page: int) -> int:
    """How many pages are needed to show `total` items. No items need no pages."""
    if per_page < 1:
        raise ValueError("per_page must be at least 1")
    return (total + per_page - 1) // per_page


def get_page(items: list, number: int, per_page: int) -> list:
    """Return page `number`, counting from 1. Unknown pages raise IndexError."""
    if not 1 <= number <= page_count(len(items), per_page):
        raise IndexError(f"no page {number}")
    start = (number - 1) * per_page
    return items[start : start + per_page]
