"""A scripted model, for testing everything without calling a real API."""

import json
from pathlib import Path
from typing import Any

from bugfix.agent import Reply, ToolCall
from bugfix.workspace import changed_files


class FakeModel:
    """Gives prepared replies in order."""

    def __init__(self, replies: list[Reply]):
        self.requests = 0
        self._replies = iter(replies)

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Reply:
        self.requests += 1
        return next(self._replies)


def say(text: str, input_tokens: int = 0, output_tokens: int = 0) -> Reply:
    return Reply({"role": "assistant", "content": text}, [], input_tokens, output_tokens)


def use(tool: str, *, input_tokens: int = 0, output_tokens: int = 0, **arguments: str) -> Reply:
    """A reply that calls one tool."""
    call = ToolCall(f"call_{tool}", tool, json.dumps(arguments))
    message = {
        "role": "assistant",
        "tool_calls": [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": call.arguments},
            }
        ],
    }
    return Reply(message, [call], input_tokens, output_tokens)


def replay_fix(project: Path, fix: Path) -> FakeModel:
    """A model that applies a known fix, then runs the tests."""
    replies = [use("list_files")]
    for path in changed_files(project, fix):
        old = project / path
        if old.is_file():
            replies.append(use("read_file", path=path))
        replies.append(
            use(
                "edit_file",
                path=path,
                old_text=old.read_text() if old.is_file() else "",
                new_text=(fix / path).read_text(),
            )
        )
    replies += [use("run_tests"), say("The known fix did not make the tests pass.")]
    return FakeModel(replies)
