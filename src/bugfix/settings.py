"""Which model to use, and how. Read from the environment or a .env file."""

import math
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

DEFAULTS = {
    "LLM_BASE_URL": "https://generativelanguage.googleapis.com/v1beta/openai/",
    "LLM_MODEL": "gemini-3.5-flash-lite",
    "LLM_RPM": "10",
}


class ConfigError(Exception):
    """The settings are missing or wrong. Retrying won't help."""


@dataclass(frozen=True)
class Settings:
    base_url: str
    model: str
    api_key: str = field(repr=False)
    rpm: float


def load_settings(model: str | None = None, env_file: Path = Path(".env")) -> Settings:
    """Later sources win: defaults, .env file, environment, `model` argument."""
    values = dict(DEFAULTS)
    for source in (dotenv_values(env_file), os.environ):
        values |= {key: value for key, value in source.items() if value}
    if not values.get("LLM_API_KEY"):
        raise ConfigError("LLM_API_KEY is not set. Copy .env.example to .env and add your key.")
    try:
        rpm = float(values["LLM_RPM"])
    except ValueError:
        rpm = 0
    if not (math.isfinite(rpm) and rpm > 0):
        raise ConfigError("LLM_RPM must be a number above 0")
    return Settings(
        base_url=values["LLM_BASE_URL"],
        model=model or values["LLM_MODEL"],
        api_key=values["LLM_API_KEY"],
        rpm=rpm,
    )
