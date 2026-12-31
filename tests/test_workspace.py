import pytest

from bugfix.workspace import (
    Workspace,
    changed_files,
    copy_project,
    is_protected,
    make_diff,
)


def test_copy_leaves_out_secrets_and_clutter(make_project, tmp_path):
    source = make_project(
        {
            "app.py": "x = 1\n",
            "pkg/mod.py": "y = 2\n",
            ".env": "KEY=secret",
            ".env.local": "KEY=secret",
            ".git/config": "",
            ".venv/lib/a.py": "",
            "pkg/__pycache__/mod.pyc": "",
        }
    )
    copy_project(source, tmp_path / "copy")
    assert Workspace(tmp_path / "copy").files() == ["app.py", "pkg/mod.py"]


@pytest.mark.parametrize("path", ["../secret.txt", "/etc/passwd", "pkg/../../secret.txt", "link"])
def test_paths_outside_the_workspace_are_refused(make_project, tmp_path, path):
    (tmp_path / "secret.txt").write_text("secret")
    root = make_project({"app.py": ""})
    (root / "link").symlink_to(tmp_path / "secret.txt")
    with pytest.raises(ValueError, match="outside"):
        Workspace(root).resolve(path)


def test_symlinks_are_not_listed(make_project, tmp_path):
    (tmp_path / "secret.txt").write_text("secret")
    root = make_project({"app.py": ""})
    (root / "link").symlink_to(tmp_path / "secret.txt")
    assert Workspace(root).files() == ["app.py"]


@pytest.mark.parametrize(
    "path",
    [
        "tests/helpers.py", "Tests/helpers.py", "pkg/tests/data.json", "test/a.py",
        "test_app.py", "pkg/app_test.py", "TEST_app.py",
        "conftest.py", "pkg/Conftest.py",
        "pytest.ini", ".pytest.ini", "pytest.toml", ".pytest.toml",
        "pyproject.toml", "tox.ini", "setup.cfg",
    ],
)  # fmt: skip
def test_tests_and_pytest_config_are_protected(path):
    assert is_protected(path)


@pytest.mark.parametrize("path", ["app.py", "pkg/latest.py", "contest.py", "pkg/testing.py"])
def test_source_files_are_not_protected(path):
    assert not is_protected(path)


def test_changes_and_diff_cover_edited_and_new_files(make_project):
    before = make_project({"a.py": "x = 1\n", "same.py": "s\n"}, "before")
    after = make_project({"a.py": "x = 2\n", "same.py": "s\n", "new.py": "n\n"}, "after")
    assert changed_files(before, after) == ["a.py", "new.py"]
    diff = make_diff(before, after)
    assert "-x = 1\n+x = 2\n" in diff
    assert "+++ b/new.py" in diff
    assert "same.py" not in diff
