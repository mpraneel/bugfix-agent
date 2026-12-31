"""The eval set: one folder per bug.

    bugs/01/bug.toml    title, and whether it is one of the hard ones
    bugs/01/project/    the buggy project; the only part the agent ever gets
    bugs/01/held_out/   extra tests, used only for scoring
    bugs/01/fix/        corrected versions of the files that contain the bug
"""

import shutil
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from bugfix.sandbox import TestResult
from bugfix.workspace import copy_project

HELD_OUT_FOLDER = "held_out_tests"

Run = Callable[..., TestResult]


@dataclass(frozen=True)
class Bug:
    id: str
    title: str
    hard: bool
    path: Path

    @property
    def project(self) -> Path:
        return self.path / "project"

    @property
    def held_out(self) -> Path:
        return self.path / "held_out"

    @property
    def fix(self) -> Path:
        return self.path / "fix"


def load_bug(root: Path, bug_id: str) -> Bug:
    config = root / bug_id / "bug.toml"
    if not config.is_file():
        raise ValueError(f"No bug {bug_id} in {root}")
    data = tomllib.loads(config.read_text())
    return Bug(bug_id, data["title"], data.get("hard", False), config.parent)


def load_bugs(root: Path) -> list[Bug]:
    return [load_bug(root, config.parent.name) for config in sorted(root.glob("*/bug.toml"))]


def run_held_out(project: Path, bug: Bug, run: Run) -> TestResult:
    """Add the held-out tests to a project and run only those."""
    folder = project / HELD_OUT_FOLDER
    shutil.rmtree(folder, ignore_errors=True)
    copy_project(bug.held_out, folder)
    return run(project, HELD_OUT_FOLDER)
