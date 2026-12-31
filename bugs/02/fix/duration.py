"""Read durations such as "1h30m"."""

import re

SECONDS = {"d": 86400, "h": 3600, "m": 60, "s": 1}


def parse_duration(text: str) -> int:
    """Return the number of seconds in `text`.

    A duration is one or more parts, each a whole number and a unit (d, h, m or s),
    with nothing in between. Anything else raises ValueError.
    """
    if not re.fullmatch(r"(\d+[dhms])+", text):
        raise ValueError(f"not a duration: {text!r}")
    total = 0
    for number, unit in re.findall(r"(\d+)([dhms])", text):
        total += int(number) * SECONDS[unit]
    return total
