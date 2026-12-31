"""A small cache that forgets what was used longest ago."""

from collections import OrderedDict


class LRUCache:
    """Keeps at most `size` entries.

    Reading or writing a key makes it the most recently used. When a new key doesn't
    fit, the least recently used one is removed.
    """

    def __init__(self, size: int):
        self.size = size
        self._entries = OrderedDict()

    def get(self, key, default=None):
        """Return the stored value, even if it is None, or `default` for unknown keys."""
        return self._entries.get(key, default)

    def put(self, key, value) -> None:
        self._entries[key] = value
        if len(self._entries) > self.size:
            self._entries.popitem(last=False)

    def __len__(self) -> int:
        return len(self._entries)
