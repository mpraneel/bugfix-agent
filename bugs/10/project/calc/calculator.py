"""Calculate the value of an expression."""

import operator

from calc.parser import Parser
from calc.tokens import tokenize

OPERATORS = {
    "+": operator.add,
    "-": operator.sub,
    "*": operator.mul,
    "/": operator.truediv,
    "^": operator.pow,
}


def calculate(text: str) -> float:
    """Return the value of `text`, such as "2 * (3 + 4)"."""
    return _value(Parser(tokenize(text)).parse())


def _value(tree) -> float:
    if isinstance(tree, float):
        return tree
    symbol, left, right = tree
    return OPERATORS[symbol](_value(left), _value(right))
