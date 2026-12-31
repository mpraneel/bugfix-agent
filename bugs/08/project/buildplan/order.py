"""Work out the order in which to build things."""


class CycleError(Exception):
    pass


def build_order(targets: dict[str, list[str]]) -> list[str]:
    """Return every name once, each after everything it depends on.

    Names that are only mentioned as dependencies are included. Otherwise the order of
    the build file is kept.
    """
    order = []
    in_progress = set()

    def visit(name: str) -> None:
        if name in order:
            return
        if name in in_progress:
            raise CycleError(name)
        in_progress.add(name)
        for dependency in targets.get(name, []):
            visit(dependency)
        order.append(name)

    for name in targets:
        visit(name)
    return order
