"""Settings used when the caller doesn't choose any."""

DEFAULTS = {
    "http": {"timeout": 30, "retries": {"count": 3, "delay": 1}},
    "headers": {"User-Agent": "webclient"},
}
