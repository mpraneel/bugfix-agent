"""Show the build plan to people."""

from buildplan.order import build_order
from buildplan.reader import read_targets


def show_plan(text: str) -> str:
    """Return a numbered list of steps for a build file."""
    steps = build_order(read_targets(text))
    return "\n".join(f"{number}. {name}" for number, name in enumerate(steps, start=1))
