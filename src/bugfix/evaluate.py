"""Run the agent over the eval set, saving every run so an eval can be resumed.

    results/<name>/manifest.json   the setup; runs from another setup are refused
    results/<name>/planned.json    every run ever asked for, so gaps always show
    results/<name>/runs/01-1.json  raw data for bug 01, run 1
    results/<name>/report.md       the summary
"""

import hashlib
import json
import subprocess
import tempfile
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from bugfix.agent import Model, RequestRejected
from bugfix.bugs import Bug, Run, load_bugs
from bugfix.model import ModelError
from bugfix.report import render_report
from bugfix.sandbox import SandboxError
from bugfix.scoring import score
from bugfix.solve import solve
from bugfix.workspace import Workspace, make_diff

FINISHED = ("solved", "unsolved")


class ResultsMismatch(Exception):
    """The results folder holds runs from a different setup."""


def make_manifest(
    bugs_root: Path, model: str, base_url: str, max_steps: int, fake: bool = False
) -> dict[str, Any]:
    return {
        "model": model,
        "base_url": base_url,
        "max_steps": max_steps,
        "fake": fake,
        "eval_set": _fingerprint(bugs_root),
    }


def evaluate(
    bugs: list[Bug],
    runs: int,
    make_model: Callable[[Bug], Model],
    out: Path,
    manifest: dict[str, Any],
    run: Run,
    log: Callable[[str], None] = lambda line: None,
) -> int:
    """Do every run that isn't finished yet. Return how many are still missing.

    The report is written even when the eval is cut short by the quota or Ctrl-C.
    """
    _open_results(out, manifest)
    _add_to_plan(out, [[bug.id, number] for bug in bugs for number in range(1, runs + 1)])
    try:
        for number in range(1, runs + 1):
            for bug in bugs:
                file = _run_file(out, bug.id, number)
                earlier = _read(file)
                if earlier.get("outcome") in FINISHED:
                    log(f"bug {bug.id}, run {number}: {earlier['outcome']} (already done)")
                    continue
                record = {"bug": bug.id, "run": number, "date": date.today().isoformat()}
                record |= {"commit": _commit(), "errors": earlier.get("errors", [])}
                model = make_model(bug)
                try:
                    record |= _run_once(bug, model, manifest["max_steps"], run)
                except (ModelError, RequestRejected, SandboxError) as error:
                    record |= {"outcome": "error", "requests": model.requests}
                    record |= {"errors": [*record["errors"], str(error)]}
                _write(file, record)
                log(f"bug {bug.id}, run {number}: {record['outcome']}")
    finally:
        missing = _write_report(out, manifest, load_bugs(bugs[0].path.parent))
    return missing


def _run_once(bug: Bug, model: Model, max_steps: int, run: Run) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as folder:
        workspace = Path(folder, "workspace")
        result = solve(bug.project, workspace, model, run, max_steps)
        scored = score(bug, workspace, run)
        return {
            "outcome": "solved" if scored.solved else "unsolved",
            "visible_passed": scored.visible.passed,
            "held_out_passed": scored.held_out.passed,
            "stop_reason": result.stop_reason,
            "steps": result.steps,
            "requests": result.requests,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "diff": make_diff(bug.project, workspace),
            "messages": result.messages,
        }


def _open_results(out: Path, manifest: dict[str, Any]) -> None:
    saved = _read(out / "manifest.json")
    if not saved:
        (out / "runs").mkdir(parents=True, exist_ok=True)
        _write(out / "manifest.json", manifest)
        return
    different = [key for key in manifest if manifest[key] != saved.get(key)]
    if different:
        raise ResultsMismatch(
            f"{out} holds runs with a different {', '.join(different)}. "
            "Use --out to start a new results folder."
        )


def _add_to_plan(out: Path, runs: list[list]) -> None:
    file = out / "planned.json"
    planned = json.loads(file.read_text()) if file.is_file() else []
    _write(file, sorted(planned + [run for run in runs if run not in planned]))


def _write_report(out: Path, manifest: dict[str, Any], bugs: list[Bug]) -> int:
    """Cover everything ever planned, not just this call, so no gap or result is hidden."""
    planned = {(bug, number) for bug, number in json.loads((out / "planned.json").read_text())}
    records = [_read(file) for file in sorted((out / "runs").glob("*.json"))]
    done = {(r["bug"], r["run"]) for r in records if r["outcome"] in FINISHED}
    missing = len(planned - done)
    shown = [bug for bug in bugs if bug.id in {bug_id for bug_id, _ in planned}]
    (out / "report.md").write_text(render_report(manifest, shown, records, missing))
    return missing


def _run_file(out: Path, bug_id: str, number: int) -> Path:
    return out / "runs" / f"{bug_id}-{number}.json"


def _read(file: Path) -> dict[str, Any]:
    return json.loads(file.read_text()) if file.is_file() else {}


def _write(file: Path, data: Any) -> None:
    """Write to a temporary name first, so a crash can't leave half a file."""
    temporary = file.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(file)


def _fingerprint(bugs_root: Path) -> str:
    digest = hashlib.sha256()
    for path in Workspace(bugs_root).files():
        if "__pycache__" not in path and not path.endswith(".DS_Store"):
            digest.update(f"{path}\0".encode() + (bugs_root / path).read_bytes() + b"\0")
    return digest.hexdigest()[:16]


def _commit() -> str:
    """The current git commit, marked if the agent or the bugs have uncommitted changes."""

    def git(*arguments: str) -> str:
        done = subprocess.run(["git", *arguments], capture_output=True, text=True)
        return done.stdout.strip() if done.returncode == 0 else ""

    commit = git("rev-parse", "--short", "HEAD") or "unknown"
    return commit + ("-modified" if git("status", "--porcelain", "--", "src", "bugs") else "")
