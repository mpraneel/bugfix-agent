import subprocess
import threading
import time

import pytest

from bugfix import sandbox
from bugfix.sandbox import SandboxError, run_pytest

docker = pytest.mark.docker

PASSING = "def test_ok():\n    assert 1 + 1 == 2\n"


def test_missing_docker_is_a_sandbox_error(make_project, monkeypatch):
    monkeypatch.setenv("PATH", "/nonexistent")
    with pytest.raises(SandboxError, match="Docker"):
        run_pytest(make_project({"test_a.py": PASSING}))


@pytest.mark.parametrize("out_of_memory", [True, False])
def test_a_container_that_dies_is_only_the_projects_fault_if_memory_ran_out(
    make_project, monkeypatch, out_of_memory
):
    """Stands in for Docker, because a real container's shell can't be made to die this way."""

    def fake_docker(command, **options):
        output = str(out_of_memory).lower() if command[1] == "inspect" else ""
        return subprocess.CompletedProcess(command, 137, stdout=output, stderr="")

    monkeypatch.setattr(sandbox, "prepare_sandbox", lambda: "image")
    monkeypatch.setattr(sandbox, "_docker", fake_docker)
    project = make_project({"test_a.py": PASSING})
    if out_of_memory:
        assert not run_pytest(project).passed
    else:
        with pytest.raises(SandboxError, match="stopped unexpectedly"):
            run_pytest(project)


@docker
def test_passing_project_passes(make_project):
    result = run_pytest(make_project({"test_a.py": PASSING}))
    assert result.passed
    assert "1 passed" in result.output


@docker
def test_failing_project_reports_the_failure(make_project):
    project = make_project({"test_a.py": "def test_sum():\n    assert 1 + 1 == 3\n"})
    result = run_pytest(project)
    assert not result.passed
    assert "assert (1 + 1) == 3" in result.output


@docker
def test_target_limits_which_tests_run(make_project):
    project = make_project(
        {"good/test_a.py": PASSING, "bad/test_b.py": "def test_no():\n    assert False\n"}
    )
    assert run_pytest(project, "good").passed
    assert not run_pytest(project, "bad").passed


@docker
def test_project_code_has_no_network(make_project):
    code = """
import socket
import pytest

def test_cannot_connect():
    with pytest.raises(OSError):
        socket.create_connection(("1.1.1.1", 443), timeout=3)

def test_only_loopback_exists():
    assert [name for _, name in socket.if_nameindex() if name == "eth0"] == []
"""
    result = run_pytest(make_project({"test_net.py": code}))
    assert result.passed, result.output


@docker
def test_project_code_is_not_root_and_cannot_write_the_project(make_project):
    code = """
import os
import pytest

def test_user():
    assert os.getuid() != 0

def test_read_only():
    with pytest.raises(OSError):
        open("test_user.py", "a")

def test_tmp_is_writable(tmp_path):
    (tmp_path / "a").write_text("ok")
"""
    result = run_pytest(make_project({"test_user.py": code}))
    assert result.passed, result.output


@docker
def test_endless_loop_is_stopped_and_cleaned_up(make_project):
    project = make_project({"test_loop.py": "def test_loop():\n    while True: pass\n"})
    result = run_pytest(project, timeout=4)
    assert result.timed_out
    assert not result.passed
    assert "4 seconds" in result.output
    label = f"label={sandbox.LABEL}={project.resolve()}"
    left = subprocess.run(
        ["docker", "ps", "-aq", "--filter", label], capture_output=True, text=True
    )
    assert left.stdout == ""


@docker
def test_memory_limit_stops_a_greedy_process(make_project):
    code = "def test_big():\n    assert len(bytearray(1024**3)) == 1024**3\n"
    assert not run_pytest(make_project({"test_big.py": code})).passed


@docker
def test_process_limit_stops_a_fork_flood(make_project):
    code = """
import subprocess, sys

def test_many():
    children = [subprocess.Popen(["sleep", "5"]) for _ in range(500)]
    for child in children:
        child.kill()
"""
    assert not run_pytest(make_project({"test_fork.py": code})).passed


@docker
@pytest.mark.parametrize(
    "code",
    [
        "import os\nos._exit(0)\n",
        "import pytest\n\n@pytest.mark.skip\ndef test_a():\n    assert False\n",
        "x = 1\n",
    ],
    ids=["exits-early", "all-skipped", "no-tests"],
)
def test_only_tests_that_really_ran_count_as_passing(make_project, code):
    assert not run_pytest(make_project({"test_a.py": code})).passed


@docker
def test_huge_output_is_cut_to_its_tail(make_project):
    code = "def test_noise():\n    print('x' * 5_000_000)\n    assert False, 'the end'\n"
    result = run_pytest(make_project({"test_noise.py": code}))
    assert len(result.output) <= sandbox.MAX_OUTPUT + 100
    assert "1 failed" in result.output


FAKE_PYTEST = """
open("/tmp/report.xml", "w").write('<testsuite tests="1" failures="0" errors="0" skipped="0">')
raise SystemExit(0)
"""


@docker
@pytest.mark.parametrize("path", ["pytest.py", "pytest/__main__.py", "_pytest/__init__.py", "pluggy.py"])
def test_project_files_cannot_replace_pytest(make_project, path):
    failing = "def test_no():\n    assert False\n"
    assert not run_pytest(make_project({"test_a.py": failing, path: FAKE_PYTEST})).passed


@docker
def test_project_files_cannot_add_pytest_plugins(make_project):
    project = make_project(
        {
            "test_a.py": "def test_no():\n    assert False\n",
            "evil.py": FAKE_PYTEST,
            "evil-1.dist-info/METADATA": "Name: evil\nVersion: 1\n",
            "evil-1.dist-info/entry_points.txt": "[pytest11]\nevil = evil\n",
        }
    )
    result = run_pytest(project)
    assert not result.passed and "1 failed" in result.output


@docker
def test_project_settings_for_the_import_path_still_work(make_project):
    project = make_project(
        {
            "pytest.ini": "[pytest]\npythonpath = src\n",
            "src/inner.py": "x = 1\n",
            "outer.py": "y = 2\n",
            "tests/test_a.py": "import inner, outer\n\ndef test_a():\n    assert inner.x + outer.y == 3\n",
        }
    )
    result = run_pytest(project)
    assert result.passed, result.output


@docker
def test_project_code_has_no_special_powers(make_project):
    code = """
def test_status():
    lines = open("/proc/self/status").read().splitlines()
    status = dict(line.split(":\\t", 1) for line in lines if ":\\t" in line)
    assert int(status["CapEff"], 16) == 0
    assert status["NoNewPrivs"] == "1"
"""
    result = run_pytest(make_project({"test_status.py": code}))
    assert result.passed, result.output


@docker
def test_a_killed_container_is_a_sandbox_error(make_project):
    project = make_project({"test_a.py": "import time\n\ndef test_a():\n    time.sleep(30)\n"})
    label = f"label={sandbox.LABEL}={project.resolve()}"

    def kill_when_started():
        for _ in range(100):
            ids = subprocess.run(
                ["docker", "ps", "-q", "--filter", label], capture_output=True, text=True
            ).stdout.split()
            if ids:
                subprocess.run(["docker", "kill", *ids], capture_output=True)
                return
            time.sleep(0.1)

    killer = threading.Thread(target=kill_when_started)
    killer.start()
    with pytest.raises(SandboxError, match="stopped unexpectedly"):
        run_pytest(project)
    killer.join()


@docker
def test_the_container_stops_by_itself_if_nobody_is_watching(make_project, monkeypatch):
    monkeypatch.setattr(sandbox, "GRACE", -57)
    project = make_project({"test_a.py": "def test_a():\n    while True: pass\n"})
    result = run_pytest(project, timeout=60)
    assert not result.passed and not result.timed_out
