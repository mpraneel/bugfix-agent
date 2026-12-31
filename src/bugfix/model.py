"""Talk to any OpenAI-compatible chat API, staying within its rate limits."""

import re
import time
from collections.abc import Callable
from typing import Any

import openai
from openai.types.chat import ChatCompletion

from bugfix.agent import Reply, RequestRejected, ToolCall
from bugfix.settings import ConfigError, Settings

MAX_ATTEMPTS = 6
FIRST_BACKOFF = 5  # seconds, doubled after each failed attempt
LONGEST_WAIT = 300  # a server asking for more than this has run out of quota


class QuotaExhausted(Exception):
    """No more requests for now. Finished work is safe; try again later."""


class ModelError(Exception):
    """The API failed for a reason that is not the agent's fault."""


class Pacer:
    """Spaces calls evenly. Share one between models that share a rate limit."""

    def __init__(
        self,
        rpm: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._gap = 60 / rpm
        self._clock = clock
        self._sleep = sleep
        self._next_call = float("-inf")

    def wait(self) -> None:
        delay = self._next_call - self._clock()
        if delay > 0:
            self._sleep(delay)
        self._next_call = self._clock() + self._gap


class ApiModel:
    def __init__(
        self, settings: Settings, pacer: Pacer, sleep: Callable[[float], None] = time.sleep
    ):
        self.requests = 0
        self._settings = settings
        self._pacer = pacer
        self._sleep = sleep
        # The SDK's own retries are off, so that every request is paced and counted.
        self._client = openai.OpenAI(
            base_url=settings.base_url, api_key=settings.api_key, max_retries=0, timeout=120
        )

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Reply:
        """Send one request, retrying when the server is busy."""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._pacer.wait()
            self.requests += 1
            try:
                response = self._client.chat.completions.create(
                    model=self._settings.model,
                    messages=messages,
                    tools=tools or openai.omit,
                )
                return _read_reply(response)
            except openai.APIError as error:
                wait = self._wait_before_retry(error, attempt)
                if attempt == MAX_ATTEMPTS:
                    if isinstance(error, openai.RateLimitError):
                        raise QuotaExhausted("still rate limited after several retries") from error
                    raise ModelError(self._describe(error)) from error
                self._sleep(wait)
        raise AssertionError("unreachable")

    def _wait_before_retry(self, error: openai.APIError, attempt: int) -> float:
        """How long to wait, or raise if retrying is pointless."""
        backoff = FIRST_BACKOFF * 2 ** (attempt - 1)
        if not isinstance(error, openai.APIStatusError):
            return backoff  # connection problem or timeout
        body = error.response.text
        if error.status_code == 429:
            wait = _requested_wait(error.response.headers.get("retry-after", ""), body)
            out_of_quota = "PerDay" in body or "insufficient_quota" in body
            if out_of_quota or (wait or 0) > LONGEST_WAIT:
                raise QuotaExhausted("the daily quota is used up") from error
            return wait or backoff
        if error.status_code >= 500 or error.status_code in (408, 409):
            return backoff
        if error.status_code == 402:
            raise QuotaExhausted("the account has no credit left") from error
        if error.status_code in (401, 403, 404) or "api key" in body.lower():
            raise ConfigError(f"The API refused the settings: {self._describe(error)}") from error
        raise RequestRejected(self._describe(error)) from error

    def _describe(self, error: openai.APIError) -> str:
        return str(error).replace(self._settings.api_key, "[key]")


def _requested_wait(header: str, body: str) -> float | None:
    """Seconds the server asked for, in a header or in one of Google's two body formats."""
    if re.fullmatch(r"\d+(\.\d+)?", header.strip()):
        return float(header)
    found = re.search(
        r'(?:"retryDelay":\s*"|retry in )(?:(\d+)h)?(?:(\d+)m)?(\d+(?:\.\d+)?)s', body
    )
    if not found:
        return None
    hours, minutes, seconds = (float(part or 0) for part in found.groups())
    return hours * 3600 + minutes * 60 + seconds


def _read_reply(response: ChatCompletion) -> Reply:
    if not isinstance(response, ChatCompletion):
        raise ConfigError("LLM_BASE_URL did not answer like an OpenAI-compatible API")
    usage = response.usage
    tokens = (usage.prompt_tokens or 0, usage.completion_tokens or 0) if usage else (0, 0)
    if not response.choices or not response.choices[0].message:
        return Reply({"role": "assistant"}, [], *tokens)
    message = response.choices[0].message
    calls = [
        ToolCall(call.id, call.function.name, call.function.arguments)
        for call in message.tool_calls or []
        if call.type == "function"
    ]
    # Keeps provider extras, such as Gemini's thought signatures, which must be sent back.
    return Reply(message.model_dump(exclude_none=True), calls, *tokens)
