import shutil
import subprocess

import pytest


def docker_is_running() -> bool:
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


def pytest_collection_modifyitems(items):
    docker_tests = [item for item in items if item.get_closest_marker("docker")]
    if docker_tests and not docker_is_running():
        for item in docker_tests:
            item.add_marker(pytest.mark.skip(reason="Docker is not running"))


@pytest.fixture
def make_project(tmp_path):
    """Create a project folder from {relative path: text}."""

    def make(files: dict[str, str], name: str = "project"):
        root = tmp_path / name
        for relative, text in files.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        return root

    return make
