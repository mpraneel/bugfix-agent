"""Daily figures."""

from shop.orders import OrderBook


def summary(book: OrderBook, products: list[str]) -> str:
    left = ", ".join(f"{product}: {book.stock.available(product)}" for product in products)
    return f"{len(book.accepted)} orders; left: {left}"
