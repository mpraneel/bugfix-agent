import json

import pytest

from bugfix.sandbox import TestResult
from bugfix.tools import SCHEMAS, Tools
from bugfix.workspace import Workspace


@pytest.fixture
def root(make_project):
    return make_project({"app.py": "a = 1\nb = 1\n", "tests/test_app.py": "original\n"})


@pytest.fixture
def tools(root):
    return Tools(Workspace(root), run=lambda project: TestResult(True, "2 passed"))


def call(tools, name, **arguments):
    return tools.call(name, json.dumps(arguments))


def test_list_and_read(tools):
    assert call(tools, "list_files") == "app.py\ntests/test_app.py"
    assert call(tools, "read_file", path="app.py") == "a = 1\nb = 1\n"


def test_edit_replaces_one_exact_match(tools, root):
    call(tools, "edit_file", path="app.py", old_text="a = 1", new_text="a = 2")
    assert (root / "app.py").read_text() == "a = 2\nb = 1\n"


@pytest.mark.parametrize("old, message", [("= 1", "2 times"), ("zzz", "not found")])
def test_edit_refuses_ambiguous_or_missing_text(tools, root, old, message):
    result = call(tools, "edit_file", path="app.py", old_text=old, new_text="")
    assert result.startswith("Error") and message in result
    assert (root / "app.py").read_text() == "a = 1\nb = 1\n"


def test_empty_old_text_creates_a_new_file_but_never_overwrites(tools, root):
    call(tools, "edit_file", path="pkg/new.py", old_text="", new_text="n = 1\n")
    assert (root / "pkg/new.py").read_text() == "n = 1\n"
    result = call(tools, "edit_file", path="app.py", old_text="", new_text="gone")
    assert result.startswith("Error")
    assert (root / "app.py").read_text() == "a = 1\nb = 1\n"


@pytest.mark.parametrize("path", ["tests/test_app.py", "TESTS/test_app.py", "x/../tests/test_app.py"])
def test_editing_tests_is_refused(tools, root, path):
    (root / "x").mkdir()
    result = call(tools, "edit_file", path=path, old_text="original", new_text="pass")
    assert result.startswith("Error") and "test" in result
    assert (root / "tests/test_app.py").read_text() == "original\n"


@pytest.mark.parametrize(
    "name, arguments",
    [
        ("read_file", "{not json"),
        ("read_file", "[]"),
        ("read_file", "{}"),
        ("read_file", '{"path": 5}'),
        ("read_file", '{"path": "missing.py"}'),
        ("read_file", '{"path": "tests"}'),
        ("read_file", '{"path": "../x"}'),
        ("read_file", '{"path": "a\\u0000b"}'),
        ("read_file", '{"path": "app.py", "extra": 1}'),
        ("delete_file", "{}"),
        ("edit_file", '{"path": ".", "old_text": "", "new_text": "x"}'),
        ("edit_file", '{"path": "", "old_text": "", "new_text": "x"}'),
        ("read_file", "[" * 200_000),
    ],
)
def test_bad_calls_return_an_error_the_model_can_read(tools, name, arguments):
    assert tools.call(name, arguments).startswith("Error")


def test_binary_files_return_an_error(tools, root):
    (root / "blob").write_bytes(b"\xff\xfe\x00")
    assert call(tools, "read_file", path="blob").startswith("Error")


def test_long_files_are_cut_with_a_note(tools, root):
    (root / "big.txt").write_text("x" * 100_000)
    result = call(tools, "read_file", path="big.txt")
    assert len(result) < 60_000 and "truncated" in result


def test_an_edit_after_passing_tests_means_they_must_run_again(tools):
    assert not tools.tests_passed
    assert "2 passed" in call(tools, "run_tests")
    assert tools.tests_passed
    call(tools, "edit_file", path="app.py", old_text="a = 1", new_text="a = 2")
    assert not tools.tests_passed


def test_every_schema_names_a_working_tool(tools):
    names = [schema["function"]["name"] for schema in SCHEMAS]
    assert names == ["list_files", "read_file", "edit_file", "run_tests"]
    for name in names:
        assert "unknown tool" not in tools.call(name, "{}")


def test_errors_do_not_reveal_where_the_workspace_is(tools, root):
    for path in ["missing.py", "tests", "../x"]:
        assert str(root.resolve()) not in call(tools, "read_file", path=path)


def test_an_empty_file_can_be_filled(tools, root):
    (root / "empty.py").write_text("")
    call(tools, "edit_file", path="empty.py", old_text="", new_text="x = 1\n")
    assert (root / "empty.py").read_text() == "x = 1\n"


def test_text_that_cannot_be_saved_leaves_the_file_alone(tools, root):
    result = call(tools, "edit_file", path="app.py", old_text="a = 1", new_text="\ud800")
    assert result.startswith("Error")
    assert (root / "app.py").read_text() == "a = 1\nb = 1\n"


def test_windows_line_endings_are_kept(tools, root):
    (root / "win.py").write_bytes(b"a = 1\r\nb = 2\r\n")
    assert call(tools, "read_file", path="win.py") == "a = 1\nb = 2\n"
    call(tools, "edit_file", path="win.py", old_text="a = 1\nb", new_text="a = 3\nc")
    assert (root / "win.py").read_bytes() == b"a = 3\r\nc = 2\r\n"
