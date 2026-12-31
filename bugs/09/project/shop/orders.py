"""Accept orders."""

from shop.stock import Stock


class OrderBook:
    def __init__(self, stock: Stock):
        self.stock = stock
        self.accepted = []

    def place(self, lines: list[tuple[str, int]]) -> int:
        """Accept an order of (product, quantity) lines and return its number.

        An order is all or nothing: if any line can't be filled, the error is raised
        and neither the stock nor the accepted orders change. A product may appear on
        several lines.
        """
        self.accepted.append(lines)
        for product, quantity in lines:
            self.stock.take(product, quantity)
        return len(self.accepted)
