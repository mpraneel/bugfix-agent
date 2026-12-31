"""One attempt by the agent at one project, in a private copy."""

from collections.abc import Callable
from pathlib import Path

from bugfix.agent import MAX_STEPS, AgentResult, Model, Reply, run_agent
from bugfix.bugs import Run
from bugfix.tools import Tools
from bugfix.workspace import Workspace, copy_project


class NothingToFix(Exception):
    """The project's tests already pass."""


def solve(
    project: Path,
    workspace: Path,
    model: Model,
    run: Run,
    max_steps: int = MAX_STEPS,
    on_step: Callable[[int, Reply], None] = lambda step, reply: None,
) -> AgentResult:
    """Copy the project to `workspace`, then let the agent work there."""
    copy_project(project, workspace)
    first = run(workspace)
    if first.passed:
        raise NothingToFix("The project's tests already pass.")
    return run_agent(model, Tools(Workspace(workspace), run), first.output, max_steps, on_step)
