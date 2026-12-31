"""The four tools the model can call.

Every problem comes back as text starting with "Error", so the model can correct itself.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bugfix.sandbox import TestResult
from bugfix.workspace import Workspace, is_protected

MAX_FILE = 50_000  # characters shown by read_file


def _schema(name: str, description: str, **parameters: str) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {
                    key: {"type": "string", "description": text} for key, text in parameters.items()
                },
                "required": list(parameters),
            },
        },
    }


SCHEMAS = [
    _schema("list_files", "List every file in the project."),
    _schema("read_file", "Read a text file.", path="Path relative to the project root."),
    _schema(
        "edit_file",
        "Replace one exact piece of text in a file, or create a new file. "
        "Tests and pytest configuration can't be changed.",
        path="Path relative to the project root.",
        old_text="Text to replace. Must appear exactly once. Leave empty to create a new file or fill an empty one.",
        new_text="Text to put in its place.",
    ),
    _schema("run_tests", "Run the project's tests and return the output."),
]


class Tools:
    def __init__(self, workspace: Workspace, run: Callable[[Path], TestResult]):
        self.workspace = workspace
        self.tests_passed = False
        self._run = run
        self._tools: dict[str, Callable[..., str]] = {
            "list_files": self._list_files,
            "read_file": self._read_file,
            "edit_file": self._edit_file,
            "run_tests": self._run_tests,
        }

    def call(self, name: str, arguments: str) -> str:
        """Run one tool. `arguments` is the JSON text written by the model."""
        if name not in self._tools:
            return f"Error: unknown tool {name}"
        try:
            values = json.loads(arguments or "{}")
            if not isinstance(values, dict) or any(type(v) is not str for v in values.values()):
                return "Error: arguments must be a JSON object with text values"
            return self._tools[name](**values)
        except (ValueError, TypeError, OSError, RecursionError) as error:
            return f"Error: {error}".replace(f"{self.workspace.root}/", "")

    def _list_files(self) -> str:
        return "\n".join(self.workspace.files())

    def _read_file(self, path: str) -> str:
        text = self.workspace.resolve(path).read_text()
        if len(text) > MAX_FILE:
            return text[:MAX_FILE] + f"\n[truncated: showing {MAX_FILE} of {len(text)} characters]"
        return text

    def _edit_file(self, path: str, old_text: str, new_text: str) -> str:
        file = self.workspace.resolve(path)
        if is_protected(file.relative_to(self.workspace.root).as_posix()):
            return f"Error: {path} is a test or pytest config file and can't be changed"
        text = file.read_bytes().decode() if file.exists() else ""
        windows = "\r\n" in text
        text = text.replace("\r\n", "\n")
        if old_text:
            count = text.count(old_text)
            if count == 0:
                return f"Error: old_text was not found in {path}"
            if count > 1:
                return f"Error: old_text appears {count} times in {path}; include more context"
            new_text = text.replace(old_text, new_text)
        elif text:
            return f"Error: {path} already exists; give the text to replace in old_text"
        data = (new_text.replace("\n", "\r\n") if windows else new_text).encode()
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        self.tests_passed = False
        return f"Saved {path}"

    def _run_tests(self) -> str:
        result = self._run(self.workspace.root)
        self.tests_passed = result.passed
        return result.output
