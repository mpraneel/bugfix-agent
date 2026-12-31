"""The client that applications create."""

from webclient.defaults import DEFAULTS
from webclient.layers import merge


class Client:
    def __init__(self, settings: dict | None = None):
        self.settings = merge(DEFAULTS, settings or {})

    @property
    def timeout(self) -> int:
        return self.settings["http"]["timeout"]

    def set_header(self, name: str, value: str) -> None:
        """Send an extra header with this client's requests."""
        self.settings["headers"][name] = value

    def describe(self) -> str:
        retries = self.settings["http"]["retries"]["count"]
        return f"timeout {self.timeout}s, {retries} retries"
