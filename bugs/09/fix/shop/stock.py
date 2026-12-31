"""Track how many of each product are left."""


class OutOfStock(Exception):
    pass


class Stock:
    def __init__(self, counts: dict[str, int]):
        self._counts = dict(counts)

    def available(self, product: str) -> int:
        return self._counts.get(product, 0)

    def take(self, product: str, quantity: int) -> None:
        """Remove items, or raise OutOfStock and change nothing."""
        if quantity < 1:
            raise ValueError("quantity must be at least 1")
        if quantity > self.available(product):
            raise OutOfStock(product)
        self._counts[product] -= quantity

    def put_back(self, product: str, quantity: int) -> None:
        self._counts[product] += quantity
