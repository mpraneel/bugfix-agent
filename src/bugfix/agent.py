"""The agent loop: ask the model, run the tools it asks for, repeat."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from bugfix.tools import SCHEMAS, Tools

MAX_STEPS = 20

SYSTEM_PROMPT = """\
You fix bugs in small Python projects. Some of the project's tests are failing.

Read the relevant code, find the cause, and fix it in the source files. Fix the underlying
problem so the code does what its docstrings promise, not just what the failing test checks.
Keep changes small. You can't change tests or pytest configuration, and only the standard
library is available.

Work through the tools. Run the tests after your fix. If you can't fix the problem, reply
without calling a tool."""


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: str  # JSON text, exactly as the model wrote it


@dataclass(frozen=True)
class Reply:
    message: dict[str, Any]  # sent back unchanged on the next request
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0


class RequestRejected(Exception):
    """The API refused this conversation, for example because it became too long."""


class Model(Protocol):
    requests: int  # includes retries

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Reply: ...


@dataclass(frozen=True)
class AgentResult:
    stop_reason: str  # "tests_passed", "gave_up", "step_limit" or "request_rejected"
    steps: int
    requests: int
    input_tokens: int
    output_tokens: int
    messages: list[dict[str, Any]]


def run_agent(
    model: Model,
    tools: Tools,
    test_output: str,
    max_steps: int = MAX_STEPS,
    on_step: Callable[[int, Reply], None] = lambda step, reply: None,
) -> AgentResult:
    """Work on the project until its tests pass, the model gives up, or steps run out."""
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"The tests fail with this output:\n\n{test_output}"},
    ]
    input_tokens = output_tokens = 0
    stop_reason = "step_limit"
    step = 0

    while step < max_steps:
        try:
            reply = model.complete(messages, SCHEMAS)
        except RequestRejected:
            if step == 0:
                raise  # not caused by anything the agent did
            stop_reason = "request_rejected"
            break
        step += 1
        input_tokens += reply.input_tokens
        output_tokens += reply.output_tokens
        on_step(step, reply)

        if not reply.tool_calls and not reply.message.get("content"):
            messages.append({"role": "user", "content": "Your reply was empty. Please continue."})
            continue

        messages.append(reply.message)
        if not reply.tool_calls:
            stop_reason = "gave_up"
            break

        for call in reply.tool_calls:
            answer = tools.call(call.name, call.arguments)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": answer})
        if tools.tests_passed:
            stop_reason = "tests_passed"
            break

    return AgentResult(stop_reason, step, model.requests, input_tokens, output_tokens, messages)
