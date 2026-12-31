"""The agent's private copy of a project, and the rules for touching it."""

import difflib
import shutil
from pathlib import Path, PurePosixPath

LEFT_OUT = shutil.ignore_patterns(
    ".env*", ".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", ".DS_Store"
)
TEST_FOLDERS = {"test", "tests"}
PYTEST_CONFIG = {
    "conftest.py", "pytest.ini", ".pytest.ini", "pytest.toml", ".pytest.toml",
    "pyproject.toml", "tox.ini", "setup.cfg",
}  # fmt: skip


class Workspace:
    def __init__(self, root: Path):
        self.root = root.resolve()

    def resolve(self, path: str) -> Path:
        """Turn a path from the model into a real one, refusing to leave the workspace."""
        full = (self.root / path).resolve()
        if not full.is_relative_to(self.root):
            raise ValueError(f"{path} is outside the project")
        if full == self.root:
            raise ValueError("path must name a file, not the project folder")
        return full

    def files(self) -> list[str]:
        return sorted(
            path.relative_to(self.root).as_posix()
            for path in self.root.rglob("*")
            if path.is_file() and not path.is_symlink()
        )


def copy_project(source: Path, destination: Path) -> None:
    """Copy a project without secrets, history or build clutter."""
    shutil.copytree(source, destination, ignore=LEFT_OUT, symlinks=True)


def is_protected(path: str) -> bool:
    """True for tests and pytest config, which the agent may not change.

    Case is ignored because `Conftest.py` and `conftest.py` are the same file on macOS.
    """
    parts = PurePosixPath(path.casefold()).parts
    name = parts[-1]
    return (
        not TEST_FOLDERS.isdisjoint(parts[:-1])
        or name in PYTEST_CONFIG
        or (name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py")))
    )


def changed_files(before: Path, after: Path) -> list[str]:
    """Files that are new or different in `after`."""
    return [
        path
        for path in Workspace(after).files()
        if not (before / path).is_file()
        or (before / path).read_bytes() != (after / path).read_bytes()
    ]


def make_diff(before: Path, after: Path) -> str:
    lines: list[str] = []
    for path in changed_files(before, after):
        is_new = not (before / path).is_file()
        lines += difflib.unified_diff(
            [] if is_new else _lines(before / path),
            _lines(after / path),
            "/dev/null" if is_new else f"a/{path}",
            f"b/{path}",
        )
    return "".join(line if line.endswith("\n") else line + "\n" for line in lines)


def _lines(path: Path) -> list[str]:
    return path.read_text(errors="replace").splitlines(keepends=True)
