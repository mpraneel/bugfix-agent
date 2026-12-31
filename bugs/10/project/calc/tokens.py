"""Split an expression into tokens."""

import re

TOKEN = re.compile(r"\s*(\d+(?:\.\d+)?|[-+*/^()])")


def tokenize(text: str) -> list[str]:
    """Return numbers, operators and brackets as text. Anything else raises ValueError."""
    text = text.rstrip()
    tokens = []
    position = 0
    while position < len(text):
        match = TOKEN.match(text, position)
        if not match:
            raise ValueError(f"unexpected text at {position}: {text[position:]!r}")
        tokens.append(match[1])
        position = match.end()
    return tokens
