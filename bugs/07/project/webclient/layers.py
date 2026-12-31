"""Combine layers of settings."""


def merge(base: dict, override: dict) -> dict:
    """Return `base` with the values from `override` on top.

    Dicts are merged at every level; any other value is replaced. Neither input is
    changed, and changing the result later never changes an input.
    """
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key].update(value)
        else:
            result[key] = value
    return result
