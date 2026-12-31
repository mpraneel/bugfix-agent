"""A shopping cart."""


class Cart:
    """Holds (name, price in cents) pairs.

    A cart starts with its own copy of `items`, so later changes to the cart never
    affect the list it was created from, or any other cart.
    """

    def __init__(self, items: list[tuple[str, int]] | None = None):
        self.items = list(items or [])

    def add(self, name: str, price: int) -> None:
        self.items.append((name, price))

    def total(self) -> int:
        return sum(price for _, price in self.items)
