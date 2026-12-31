"""Turn tokens into a tree of (operator, left, right) tuples.

From weakest to strongest: + and -, then * and /, then a minus sign, then ^.
Operators of equal strength group from the left, except ^, which groups from the right.
"""


class Parser:
    def __init__(self, tokens: list[str]):
        self.tokens = tokens
        self.position = 0

    def parse(self):
        tree = self.sum()
        if self.peek() is not None:
            raise ValueError(f"unexpected {self.peek()!r}")
        return tree

    def peek(self) -> str | None:
        return self.tokens[self.position] if self.position < len(self.tokens) else None

    def next(self) -> str:
        token = self.peek()
        if token is None:
            raise ValueError("the expression ends too early")
        self.position += 1
        return token

    def sum(self):
        left = self.product()
        while self.peek() in ("+", "-"):
            left = (self.next(), left, self.product())
        return left

    def product(self):
        left = self.sign()
        while self.peek() in ("*", "/"):
            left = (self.next(), left, self.sign())
        return left

    def sign(self):
        if self.peek() == "-":
            self.next()
            return ("-", 0.0, self.sign())
        return self.power()

    def power(self):
        base = self.atom()
        if self.peek() == "^":
            return (self.next(), base, self.sign())
        return base

    def atom(self):
        token = self.next()
        if token == "(":
            tree = self.sum()
            if self.next() != ")":
                raise ValueError("missing )")
            return tree
        return float(token)
