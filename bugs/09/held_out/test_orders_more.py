import pytest

from shop.orders import OrderBook
from shop.stock import OutOfStock, Stock


def state(book):
    return book.stock.available("pen"), book.stock.available("pad"), len(book.accepted)


@pytest.fixture
def book():
    return OrderBook(Stock({"pen": 5, "pad": 2}))


@pytest.mark.parametrize(
    "lines, error",
    [
        ([("pen", 3), ("pen", 3)], OutOfStock),
        ([("pad", 1), ("pen", 4), ("pad", 2)], OutOfStock),
        ([("pen", 1), ("unknown", 1)], OutOfStock),
        ([("pen", 1), ("pad", 0)], ValueError),
        ([("pen", 1), ("pad", -1)], ValueError),
    ],
)
def test_rejected_orders_change_nothing(book, lines, error):
    with pytest.raises(error):
        book.place(lines)
    assert state(book) == (5, 2, 0)


def test_repeated_product_that_fits(book):
    assert book.place([("pen", 3), ("pen", 2)]) == 1
    assert state(book) == (0, 2, 1)


def test_numbers_have_no_gaps_after_a_rejection(book):
    assert book.place([("pen", 1)]) == 1
    with pytest.raises(OutOfStock):
        book.place([("pen", 99)])
    assert book.place([("pen", 1)]) == 2
