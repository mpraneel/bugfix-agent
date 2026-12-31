"""Command line entry point."""

import argparse
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

from bugfix.agent import MAX_STEPS, Reply, RequestRejected
from bugfix.bugs import load_bug, load_bugs
from bugfix.check import check_bug
from bugfix.evaluate import ResultsMismatch, evaluate, make_manifest
from bugfix.fake import replay_fix
from bugfix.model import ApiModel, ModelError, Pacer, QuotaExhausted
from bugfix.sandbox import SandboxError, prepare_sandbox, run_pytest
from bugfix.scoring import verify
from bugfix.settings import ConfigError, load_settings
from bugfix.solve import NothingToFix, solve
from bugfix.workspace import make_diff

BUGS = Path("bugs")
RESULTS = Path("results")

# Exit codes: 0 success, 1 not fixed or not valid, 2 setup problem, 3 out of quota.


def main(argv: list[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    try:
        return arguments.command(arguments)
    except (ConfigError, ModelError, RequestRejected, ResultsMismatch, SandboxError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    except QuotaExhausted as error:
        print(f"Stopped: {error}. Run the same command again later.", file=sys.stderr)
        return 3


def check(arguments: argparse.Namespace) -> int:
    bugs = load_bugs(BUGS) if arguments.all else [load_bug(BUGS, i) for i in arguments.bugs]
    prepare_sandbox()
    valid = 0
    for bug in bugs:
        problems = check_bug(bug, run_pytest)
        valid += not problems
        print(f"{bug.id} {bug.title}")
        for problem in problems:
            print(f"   PROBLEM: {problem}")
        if not problems:
            print("   buggy version: fails visible and held-out tests")
            print("   known fix:     passes visible and held-out tests")
    print(f"\n{valid} of {len(bugs)} bugs valid")
    return 0 if valid == len(bugs) else 1


def fix(arguments: argparse.Namespace) -> int:
    project = arguments.project
    if not project.is_dir():
        raise ValueError(f"{project} is not a folder")
    if arguments.fake:
        known_fix = project.resolve().parent / "fix"
        if not known_fix.is_dir():
            raise ValueError("--fake needs a project from bugs/, which comes with a known fix")
        model = replay_fix(project, known_fix)
    else:
        settings = load_settings(arguments.model)
        model = ApiModel(settings, Pacer(settings.rpm))
    prepare_sandbox()

    with tempfile.TemporaryDirectory() as folder:
        workspace = Path(folder, "workspace")
        try:
            result = solve(project, workspace, model, run_pytest, arguments.steps, _print_step)
        except NothingToFix as nothing:
            print(nothing)
            return 0
        final = verify(project, workspace, run_pytest)
        print("\n" + (make_diff(project, workspace) or "No changes were made.\n"))
    print("Tests pass." if final.passed else f"Tests still fail:\n{final.output}")
    print(
        f"Stopped because: {result.stop_reason}. Used {result.steps} steps, "
        f"{result.requests} requests, {result.input_tokens:,} input tokens, "
        f"{result.output_tokens:,} output tokens."
    )
    return 0 if final.passed else 1


def run_eval(arguments: argparse.Namespace) -> int:
    bugs = [load_bug(BUGS, i) for i in arguments.bugs] if arguments.bugs else load_bugs(BUGS)
    if not bugs:
        raise ValueError(f"No bugs found in {BUGS}/. Run this from the repository root.")
    if arguments.fake:
        if arguments.out:
            raise ValueError("--fake always writes to results/fake, so it can't use --out")
        name, base_url, out = "fake", "none", RESULTS / "fake"

        def make_model(bug):
            return replay_fix(bug.project, bug.fix)
    else:
        settings = load_settings(arguments.model)
        name, base_url = settings.model, settings.base_url
        out = arguments.out or RESULTS / re.sub(r"[^\w.-]+", "-", name)
        pacer = Pacer(settings.rpm)  # shared: the rate limit covers all runs together

        def make_model(bug):
            return ApiModel(settings, pacer)

    prepare_sandbox()
    if arguments.fake:
        shutil.rmtree(out, ignore_errors=True)  # free to repeat, so never resumed
    manifest = make_manifest(BUGS, name, base_url, arguments.steps, arguments.fake)
    missing = evaluate(bugs, arguments.runs, make_model, out, manifest, run_pytest, _log)
    print("\n" + (out / "report.md").read_text())
    print(f"Saved in {out}/")
    if missing:
        print("Some runs are missing. Run the same command again to retry.", file=sys.stderr)
    return 1 if missing else 0


def _log(line: str) -> None:
    print(line, flush=True)


def _print_step(step: int, reply: Reply) -> None:
    actions = []
    for call in reply.tool_calls:
        try:
            path = json.loads(call.arguments).get("path", "")
        except (ValueError, AttributeError):
            path = "(unreadable arguments)"
        actions.append(f"{call.name} {path}".strip())
    text = ", ".join(actions) or (reply.message.get("content") or "(empty reply)")
    print(f"{step}. {text}", flush=True)


def _positive(text: str) -> int:
    number = int(text)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bugfix", description="Fix failing Python tests in a sandbox."
    )
    commands = parser.add_subparsers(required=True, metavar="command")

    command = commands.add_parser("check", help="prove that bugs are real and fixable")
    which = command.add_mutually_exclusive_group(required=True)
    which.add_argument("bugs", nargs="*", default=[], help="bug numbers, such as 01")
    which.add_argument("--all", action="store_true", help="check every bug")
    command.set_defaults(command=check)

    command = commands.add_parser("fix", help="let the agent fix one project")
    command.add_argument("project", type=Path, help="folder with at least one failing test")
    _add_agent_options(command)
    command.set_defaults(command=fix)

    command = commands.add_parser("eval", help="run the agent on the eval set, or resume")
    command.add_argument("--bugs", nargs="+", help="only these bug numbers")
    command.add_argument("--runs", type=_positive, default=1, help="runs per bug (default 1)")
    command.add_argument("--out", type=Path, help="results folder (default results/<model>)")
    _add_agent_options(command)
    command.set_defaults(command=run_eval)
    return parser


def _add_agent_options(command: argparse.ArgumentParser) -> None:
    command.add_argument("--fake", action="store_true", help="replay the known fix, without an API")
    command.add_argument("--model", help="model ID (default: LLM_MODEL)")
    command.add_argument(
        "--steps", type=_positive, default=MAX_STEPS, help=f"step limit (default {MAX_STEPS})"
    )
