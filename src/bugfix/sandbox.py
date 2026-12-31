"""Run a project's tests in a locked-down Docker container.

This is the only place where a buggy project's code is ever executed.
"""

import hashlib
import os
import re
import subprocess
import uuid
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DOCKERFILE = Path(__file__).with_name("Dockerfile")
LABEL = "bugfix-project"
MAX_OUTPUT = 10_000  # characters of pytest output kept, from the end
GRACE = 15  # extra seconds before the container ends itself, if we are not there to stop it

# Import pytest before the project's folder is on the path, so that a project file named
# pytest.py can't take its place.
START_PYTEST = "import sys, pytest; sys.path.insert(0, '/work'); sys.exit(pytest.main(sys.argv[1:]))"

# Output goes to a size-limited tmpfs first, so a noisy test can't flood the host.
# The report after the marker shows which tests really ran.
SCRIPT = f"""
marker=$1; limit=$2; shift 2
timeout -s KILL "$limit" python -P -c "{START_PYTEST}" \\
    -q -p no:cacheprovider --junitxml=/tmp/report.xml "$@" >/tmp/output 2>&1
code=$?
tail -c {MAX_OUTPUT} /tmp/output
printf '%s' "$marker"
head -c 2000 /tmp/report.xml 2>/dev/null
exit $code
"""


class SandboxError(Exception):
    """The sandbox itself failed, so the tests say nothing about the code."""


@dataclass(frozen=True)
class TestResult:
    __test__ = False  # stop pytest from collecting this class

    passed: bool
    output: str
    timed_out: bool = False
    skipped: int = 0


def run_pytest(project: Path, target: str | None = None, timeout: float = 60) -> TestResult:
    """Run pytest on a project folder, which is mounted read-only."""
    image = prepare_sandbox()
    project = project.resolve()
    name = f"bugfix-{uuid.uuid4().hex}"
    marker = f"\n--- {uuid.uuid4().hex} ---\n"
    command = [
        "docker", "run", "--name", name, "--label", f"{LABEL}={project}",
        "--network", "none",
        "--user", f"{os.getuid() or 65534}:{os.getgid() or 65534}",
        "--memory", "512m", "--memory-swap", "512m", "--cpus", "1", "--pids-limit", "128",
        "--log-driver", "none", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--read-only", "--tmpfs", "/tmp:size=64m",
        "--env", "HOME=/tmp", "--env", "PYTHONDONTWRITEBYTECODE=1",
        "--env", "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
        "--mount", f"type=bind,source={project},target=/work,readonly",
        image, "sh", "-c", SCRIPT, "sh", marker, f"{timeout + GRACE:g}",
        *([target] if target else []),
    ]  # fmt: skip
    try:
        done = _docker(command, timeout=timeout)
        output, finished, report = done.stdout.partition(marker)
        if not finished and not _ran_out_of_memory(name):
            raise SandboxError(f"The sandbox stopped unexpectedly: {done.stderr.strip()}")
    except subprocess.TimeoutExpired:
        return TestResult(False, f"Tests timed out after {timeout:g} seconds.", timed_out=True)
    finally:
        _docker(["docker", "rm", "--force", name])

    return _read_result(done.returncode, output.strip(), report)


def _read_result(exit_code: int, output: str, report: str) -> TestResult:
    """Exit code 0 is not enough: code under test could exit early with 0."""
    counts = {
        name: int(value)
        for name, value in re.findall(r'\b(tests|failures|errors|skipped)="(\d+)"', report)
    }
    skipped = counts.get("skipped", 0)
    really_passed = counts.get("tests", 0) - skipped
    failed = counts.get("failures", 0) + counts.get("errors", 0)
    passed = exit_code == 0 and really_passed > 0 and failed == 0
    return TestResult(passed, output or f"No output (exit code {exit_code}).", skipped=skipped)


def _ran_out_of_memory(name: str) -> bool:
    state = _docker(["docker", "inspect", "--format", "{{.State.OOMKilled}}", name])
    return state.stdout.strip() == "true"


@cache
def prepare_sandbox() -> str:
    """Build the image once. Its tag changes whenever the Dockerfile does."""
    dockerfile = DOCKERFILE.read_text()
    tag = f"bugfix-sandbox:{hashlib.sha256(dockerfile.encode()).hexdigest()[:12]}"
    if _docker(["docker", "image", "inspect", tag]).returncode != 0:
        built = _docker(["docker", "build", "--tag", tag, "-"], stdin=dockerfile)
        if built.returncode != 0:
            raise SandboxError(f"Docker could not build the sandbox image: {built.stderr.strip()}")
    return tag


def _docker(
    command: list[str], timeout: float | None = None, stdin: str = ""
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command, capture_output=True, text=True, errors="replace", timeout=timeout, input=stdin
        )
    except FileNotFoundError:
        raise SandboxError("Docker is not installed. See the README for setup.") from None
