"""Read a build file."""


def read_targets(text: str) -> dict[str, list[str]]:
    """Return each target and the names it depends on.

    Every line looks like `target: first, second`. Spaces and tabs around names don't
    matter, and neither do blank lines or extra commas. Text after `#` is ignored.
    """
    targets = {}
    for line in text.splitlines():
        line = line.partition("#")[0]
        if not line.strip():
            continue
        target, _, names = line.partition(":")
        targets[target.strip()] = [name.strip() for name in names.split(",") if name.strip()]
    return targets
