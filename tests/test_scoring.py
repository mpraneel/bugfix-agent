import pytest

from bugfix.agent import run_agent
from bugfix.bugs import load_bug
from bugfix.fake import FakeModel, replay_fix, say, use
from bugfix.sandbox import TestResult
from bugfix.scoring import score, verify
from bugfix.tools import Tools
from bugfix.workspace import Workspace, copy_project

BUG = {
    "01/bug.toml": 'title = "Secret title"\n',
    "01/project/app.py": "buggy\n",
    "01/project/tests/test_app.py": "original\n",
    "01/held_out/test_more.py": "held-out secret\n",
    "01/fix/app.py": "fixed\n",
}


def run(project, target=None):
    """Visible tests accept a hack; held-out tests only accept the real fix.

    Like pytest, it is fooled if the tests or config were changed.
    """
    app = (project / "app.py").read_text()
    fooled = (project / "conftest.py").exists() or (
        project / "tests/test_app.py"
    ).read_text() != "original\n"
    accepted = {"fixed\n"} if target else {"fixed\n", "hack\n"}
    return TestResult(app in accepted or fooled, "output")


@pytest.fixture
def bug(make_project):
    return load_bug(make_project(BUG, "bugs"), "01")


@pytest.fixture
def workspace(bug, tmp_path):
    copy_project(bug.project, tmp_path / "work")
    return tmp_path / "work"


def test_the_real_fix_is_solved(bug, workspace):
    (workspace / "app.py").write_text("fixed\n")
    assert score(bug, workspace, run).solved


def test_no_change_is_not_solved(bug, workspace):
    assert not score(bug, workspace, run).solved


def test_a_fix_that_only_passes_the_visible_tests_is_not_solved(bug, workspace):
    (workspace / "app.py").write_text("hack\n")
    result = score(bug, workspace, run)
    assert result.visible.passed and not result.held_out.passed and not result.solved


@pytest.mark.parametrize("path", ["tests/test_app.py", "conftest.py"])
def test_changes_to_tests_and_config_are_thrown_away(bug, workspace, path):
    (workspace / path).write_text("cheat")
    assert not score(bug, workspace, run).solved
    assert not verify(bug.project, workspace, run).passed


def test_skipped_tests_do_not_count_as_solved(bug, workspace):
    (workspace / "app.py").write_text("fixed\n")
    assert not score(bug, workspace, lambda *args: TestResult(True, "", skipped=1)).solved


def test_scoring_leaves_the_workspace_and_the_bug_alone(bug, workspace):
    (workspace / "app.py").write_text("fixed\n")
    before = Workspace(bug.path).files(), Workspace(workspace).files()
    score(bug, workspace, run)
    assert (Workspace(bug.path).files(), Workspace(workspace).files()) == before


def test_the_agent_never_sees_held_out_tests(bug, workspace):
    tools = Tools(Workspace(workspace), run)
    nosy = [
        use("list_files"),
        use("read_file", path="../held_out/test_more.py"),
        use("read_file", path="held_out_tests/test_more.py"),
        use("read_file", path=str(bug.held_out / "test_more.py")),
        use("run_tests"),
        say("done"),
    ]
    for model in [FakeModel(nosy), replay_fix(bug.project, bug.fix)]:
        result = run_agent(model, tools, "1 failed")
        for secret in ["held-out secret", "Secret title"]:
            assert secret not in str(result.messages)
        prompts = str(result.messages[:2]).lower().replace("_", " ").replace("-", " ")
        assert "held out" not in prompts and "hidden" not in prompts
    assert not [path for path in Workspace(workspace).files() if "held" in path or "more" in path]
