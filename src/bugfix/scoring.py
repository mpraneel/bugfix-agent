"""Judge the agent's work on a clean copy, so changed tests can't help it."""

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from bugfix.bugs import Bug, Run, run_held_out
from bugfix.sandbox import TestResult
from bugfix.workspace import changed_files, copy_project, is_protected


@dataclass(frozen=True)
class Score:
    visible: TestResult
    held_out: TestResult

    @property
    def solved(self) -> bool:
        # A skipped test proves nothing, and code under test can trigger a skip.
        return all(result.passed and not result.skipped for result in (self.visible, self.held_out))


def apply_changes(project: Path, workspace: Path, destination: Path) -> None:
    """Create a clean copy of the project with only the agent's source changes."""
    copy_project(project, destination)
    for path in changed_files(destination, workspace):
        if not is_protected(path):
            target = destination / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(workspace / path, target)


def verify(project: Path, workspace: Path, run: Run) -> TestResult:
    """Run the project's own tests against the agent's changes."""
    with tempfile.TemporaryDirectory() as folder:
        clean = Path(folder, "clean")
        apply_changes(project, workspace, clean)
        return run(clean)


def score(bug: Bug, workspace: Path, run: Run) -> Score:
    """Run the visible tests, then the held-out ones."""
    with tempfile.TemporaryDirectory() as folder:
        clean = Path(folder, "clean")
        apply_changes(bug.project, workspace, clean)
        return Score(run(clean), run_held_out(clean, bug, run))
