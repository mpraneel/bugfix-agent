import pytest

from shop.orders import OrderBook
from shop.stock import OutOfStock, Stock
from shop.summary import summary


def test_accepted_order():
    book = OrderBook(Stock({"pen": 5, "pad": 2}))
    assert book.place([("pen", 2), ("pad", 1)]) == 1
    assert summary(book, ["pen", "pad"]) == "1 orders; left: pen: 3, pad: 1"


def test_rejected_order():
    book = OrderBook(Stock({"pen": 5, "pad": 0}))
    with pytest.raises(OutOfStock):
        book.place([("pen", 2), ("pad", 1)])
    assert summary(book, ["pen", "pad"]) == "0 orders; left: pen: 5, pad: 0"
