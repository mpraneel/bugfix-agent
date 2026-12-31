"""Split a bill between people."""


def split_bill(total: int, people: int) -> list[int]:
    """Split `total` cents into one share per person.

    The shares always add up to `total` and differ by at most one cent. Larger shares
    come first. A refund is a negative total and follows the same rules.
    """
    if people < 1:
        raise ValueError("people must be at least 1")
    share, left_over = divmod(total, people)
    return [share + 1] * left_over + [share] * (people - left_over)
