"""Prove that a bug is real and that it can be fixed."""

import shutil
import tempfile
from pathlib import Path

from bugfix.bugs import Bug, Run, run_held_out
from bugfix.sandbox import run_pytest
from bugfix.workspace import changed_files, copy_project, is_protected


def check_bug(bug: Bug, run: Run = run_pytest) -> list[str]:
    """Return what is wrong with a bug. An empty list means it is valid."""
    problems = []
    with tempfile.TemporaryDirectory() as folder:
        buggy, fixed = Path(folder, "buggy"), Path(folder, "fixed")
        copy_project(bug.project, buggy)
        copy_project(bug.project, fixed)
        shutil.copytree(bug.fix, fixed, dirs_exist_ok=True)

        changed = changed_files(buggy, fixed)
        if not changed:
            problems.append("the fix changes nothing")
        problems += [f"the fix changes a test file: {path}" for path in changed if is_protected(path)]

        for name, project, should_pass in [("buggy", buggy, False), ("fixed", fixed, True)]:
            results = {"visible": run(project), "held-out": run_held_out(project, bug, run)}
            for kind, result in results.items():
                if result.passed and not should_pass:
                    problems.append(f"the {name} version passes its {kind} tests")
                if should_pass and (not result.passed or result.skipped):
                    problems.append(f"the {name} version fails its {kind} tests:\n{result.output}")
    return problems
