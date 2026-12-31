import pytest

from bugfix import cli
from bugfix.cli import main
from bugfix.sandbox import SandboxError, TestResult
from bugfix.workspace import Workspace

BUG = {
    "bugs/01/bug.toml": 'title = "Wrong"\n',
    "bugs/01/project/app.py": "buggy\n",
    "bugs/01/held_out/test_more.py": "",
    "bugs/01/fix/app.py": "fixed\n",
}


@pytest.fixture
def folder(make_project, monkeypatch):
    """A folder with one bug, and a sandbox that only accepts the fixed file."""
    root = make_project(BUG)
    monkeypatch.chdir(root)
    for name in ["LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL", "LLM_RPM"]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(cli, "prepare_sandbox", lambda: None)
    monkeypatch.setattr(
        cli,
        "run_pytest",
        lambda project, target=None: TestResult((project / "app.py").read_text() == "fixed\n", "out"),
    )
    return root


def test_help_describes_the_tool(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])
    assert exit_info.value.code == 0
    assert "Fix failing Python tests" in capsys.readouterr().out


def test_check(folder, capsys):
    assert main(["check", "01"]) == 0
    assert "1 of 1 bugs valid" in capsys.readouterr().out
    (folder / "bugs/01/fix/app.py").write_text("still broken\n")
    assert main(["check", "--all"]) == 1
    assert "0 of 1 bugs valid" in capsys.readouterr().out


def test_check_needs_a_bug(folder):
    with pytest.raises(SystemExit):
        main(["check"])


def test_fix_shows_steps_diff_result_and_usage_without_touching_the_input(folder, capsys):
    before = {p: (folder / p).read_bytes() for p in Workspace(folder).files()}
    assert main(["fix", "bugs/01/project", "--fake"]) == 0
    out = capsys.readouterr().out
    for text in ["1. list_files", "3. edit_file app.py", "+fixed", "Tests pass", "4 steps", "4 requests"]:
        assert text in out
    assert before == {p: (folder / p).read_bytes() for p in Workspace(folder).files()}


def test_fix_with_nothing_to_fix(folder, capsys):
    (folder / "bugs/01/project/app.py").write_text("fixed\n")
    assert main(["fix", "bugs/01/project", "--fake"]) == 0
    assert "already pass" in capsys.readouterr().out


@pytest.mark.parametrize(
    "arguments, message",
    [
        (["fix", "nowhere", "--fake"], "nowhere"),
        (["fix", "bugs", "--fake"], "known fix"),
        (["fix", "bugs/01/project"], "LLM_API_KEY"),
        (["eval"], "LLM_API_KEY"),
        (["eval", "--fake", "--bugs", "77"], "77"),
        (["eval", "--fake", "--out", "elsewhere"], "--out"),
        (["check", "77"], "77"),
    ],
)
def test_setup_problems_are_explained_without_a_traceback(folder, capsys, arguments, message):
    assert main(arguments) == 2
    assert message in capsys.readouterr().err


def test_missing_docker_stops_before_anything_runs(folder, capsys, monkeypatch):
    def broken():
        raise SandboxError("Docker is not installed")

    monkeypatch.setattr(cli, "prepare_sandbox", broken)
    assert main(["eval", "--fake"]) == 2
    assert "Docker is not installed" in capsys.readouterr().err
    assert not (folder / "results").exists()


def test_fake_eval_can_be_repeated_and_stays_apart(folder, capsys):
    for _ in range(2):
        assert main(["eval", "--fake", "--bugs", "01"]) == 0
        out = capsys.readouterr().out
        assert "bug 01, run 1: solved" in out
        assert "FAKE MODEL" in out
    assert [p.name for p in (folder / "results").iterdir()] == ["fake"]


def test_quota_stop_says_how_to_resume(folder, capsys, monkeypatch):
    from bugfix.model import ApiModel, QuotaExhausted

    def out_of_quota(self, messages, tools):
        raise QuotaExhausted("the daily quota is used up")

    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setattr(ApiModel, "complete", out_of_quota)
    assert main(["eval"]) == 3
    captured = capsys.readouterr()
    assert "daily quota" in captured.err and "same command" in captured.err
    assert (folder / "results/gemini-3.5-flash-lite/report.md").exists()


@pytest.mark.parametrize("value", ["0", "-1", "x"])
def test_runs_must_be_positive(folder, value):
    with pytest.raises(SystemExit):
        main(["eval", "--fake", "--runs", value])


def test_eval_shares_one_rate_limit_between_bugs_and_reports_errors(folder, capsys, monkeypatch):
    from bugfix.model import ModelError

    (folder / "bugs/02").mkdir()
    for path in ["bug.toml", "project/app.py", "held_out/test_more.py", "fix/app.py"]:
        target = folder / "bugs/02" / path
        target.parent.mkdir(exist_ok=True)
        target.write_bytes((folder / "bugs/01" / path).read_bytes())
    pacers = []

    class Broken:
        requests = 0

        def __init__(self, settings, pacer):
            pacers.append(pacer)

        def complete(self, messages, tools):
            raise ModelError("API down")

    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setattr(cli, "ApiModel", Broken)
    assert main(["eval"]) == 1
    assert len(pacers) == 2 and pacers[0] is pacers[1]
    assert "same command" in capsys.readouterr().err
