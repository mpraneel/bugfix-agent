import json

import pytest

from bugfix.bugs import load_bugs
from bugfix.evaluate import ResultsMismatch, evaluate, make_manifest
from bugfix.fake import FakeModel, replay_fix, say
from bugfix.model import ModelError, QuotaExhausted
from bugfix.sandbox import SandboxError, TestResult


def bug_files(bug_id):
    return {
        f"{bug_id}/bug.toml": f'title = "Bug {bug_id}"\n',
        f"{bug_id}/project/app.py": "buggy\n",
        f"{bug_id}/held_out/test_more.py": "",
        f"{bug_id}/fix/app.py": "fixed\n",
    }


def run(project, target=None):
    return TestResult((project / "app.py").read_text() == "fixed\n", "output")


@pytest.fixture
def root(make_project):
    return make_project(bug_files("01") | bug_files("02") | bug_files("03"), "bugs")


@pytest.fixture
def bugs(root):
    return load_bugs(root)


class Models:
    """Makes models that replay the fix, except where told to fail. Remembers each start."""

    def __init__(self, **failures):
        self.started = []
        self.failures = failures

    def __call__(self, bug):
        self.started.append(bug.id)
        failure = self.failures.get(f"bug{bug.id}")
        if failure == "gives up":
            return FakeModel([say("no idea", 100, 10)])
        model = replay_fix(bug.project, bug.fix)
        if failure:
            answer, answered = model.complete, []

            def complete(messages, tools):
                if answered:
                    raise failure
                answered.append(1)
                return answer(messages, tools)

            model.complete = complete
        return model


def start(root, tmp_path, bugs, models, runs=1, run=run, **changes):
    settings = {"model": "m", "base_url": "u", "max_steps": 20} | changes
    return evaluate(bugs, runs, models, tmp_path / "out", make_manifest(root, **settings), run)


def records(tmp_path):
    files = sorted((tmp_path / "out/runs").glob("*"))
    return {file.stem: json.loads(file.read_text()) for file in files}


def report(tmp_path):
    return (tmp_path / "out/report.md").read_text()


def test_every_run_is_recorded_with_its_raw_data(root, tmp_path, bugs):
    start(root, tmp_path, bugs, Models(bug02="gives up"))
    found = records(tmp_path)
    assert {name: record["outcome"] for name, record in found.items()} == {
        "01-1": "solved", "02-1": "unsolved", "03-1": "solved",
    }  # fmt: skip
    first = found["01-1"]
    assert "+fixed" in first["diff"]
    assert first["messages"][-1]["role"] == "tool"
    assert (first["steps"], first["requests"], first["held_out_passed"]) == (4, 4, True)
    assert found["02-1"]["input_tokens"] == 100


def test_quota_stop_keeps_finished_runs_and_resumes(root, tmp_path, bugs):
    with pytest.raises(QuotaExhausted):
        start(root, tmp_path, bugs, Models(bug02=QuotaExhausted("daily")))
    assert list(records(tmp_path)) == ["01-1"]
    assert "Incomplete: 2 of 3 runs are missing" in report(tmp_path)

    again = Models()
    start(root, tmp_path, bugs, again)
    assert again.started == ["02", "03"]
    assert "Incomplete" not in report(tmp_path)


def test_interrupting_keeps_finished_runs(root, tmp_path, bugs):
    with pytest.raises(KeyboardInterrupt):
        start(root, tmp_path, bugs, Models(bug03=KeyboardInterrupt()))
    assert list(records(tmp_path)) == ["01-1", "02-1"]
    assert "Incomplete" in report(tmp_path)


@pytest.mark.parametrize("change", [{"model": "other"}, {"base_url": "x"}, {"max_steps": 5}])
def test_different_settings_never_mix(root, tmp_path, bugs, change):
    start(root, tmp_path, bugs, Models())
    with pytest.raises(ResultsMismatch, match=next(iter(change))):
        start(root, tmp_path, bugs, Models(), **change)


def test_a_changed_eval_set_never_mixes(root, tmp_path, bugs):
    start(root, tmp_path, bugs[:1], Models())
    (root / "03/held_out/test_more.py").write_text("changed")
    with pytest.raises(ResultsMismatch, match="eval_set"):
        start(root, tmp_path, bugs, Models())


def test_errors_are_reported_separately_and_retried(root, tmp_path, bugs):
    start(root, tmp_path, bugs, Models(bug02=ModelError("API down")))
    assert records(tmp_path)["02-1"]["outcome"] == "error"
    assert "Solved 2 of 2 finished runs" in report(tmp_path)
    assert "API down" in report(tmp_path)
    assert "Incomplete: 1 of 3 runs are missing" in report(tmp_path)

    again = Models()
    start(root, tmp_path, bugs, again)
    assert again.started == ["02"]
    assert records(tmp_path)["02-1"]["outcome"] == "solved"
    assert "API down" in report(tmp_path)  # still visible after a successful retry


def test_a_broken_sandbox_is_an_error_not_a_failure(root, tmp_path, bugs):
    def broken(project, target=None):
        raise SandboxError("Docker stopped")

    start(root, tmp_path, bugs[:1], Models(), run=broken)
    assert records(tmp_path)["01-1"]["outcome"] == "error"


def test_more_runs_extend_earlier_results(root, tmp_path, bugs):
    start(root, tmp_path, bugs[:1], Models())
    more = Models(bug01="gives up")
    start(root, tmp_path, bugs[:1], more, runs=3)
    assert more.started == ["01", "01"]
    assert "Solved 1 of 3 finished runs" in report(tmp_path)
    assert "1 of 3" in next(line for line in report(tmp_path).splitlines() if "Bug 01" in line)


def test_a_smaller_rerun_does_not_hide_results(root, tmp_path, bugs):
    start(root, tmp_path, bugs, Models(bug02="gives up"), runs=2)
    before = report(tmp_path)
    start(root, tmp_path, bugs[:1], Models())
    assert report(tmp_path) == before


def test_a_narrower_rerun_still_shows_what_is_missing(root, tmp_path, bugs):
    with pytest.raises(QuotaExhausted):
        start(root, tmp_path, bugs, Models(bug02=QuotaExhausted("daily")))
    start(root, tmp_path, bugs[:1], Models())
    assert "Incomplete: 2 of 3 runs are missing" in report(tmp_path)
    assert "| 03 | Bug 03 | normal | not run |" in report(tmp_path)


def test_fewer_runs_later_still_show_what_is_missing(root, tmp_path, bugs):
    with pytest.raises(QuotaExhausted):
        start(root, tmp_path, bugs[:2], Models(bug02=QuotaExhausted("daily")), runs=3)
    start(root, tmp_path, bugs[:2], Models())
    assert "Incomplete: 4 of 6 runs are missing" in report(tmp_path)


def test_evaluate_returns_how_many_runs_are_missing(root, tmp_path, bugs):
    assert start(root, tmp_path, bugs, Models(bug02=ModelError("API down"))) == 1
    assert start(root, tmp_path, bugs, Models()) == 0


def test_nothing_the_agent_gets_comes_from_the_held_out_tests(root, tmp_path, bugs):
    """Goes through the real eval, with a sandbox that prints every file it is given."""
    (root / "01/held_out/test_more.py").write_text("HELD-OUT-CONTENT")
    seen, workspaces = [], []

    def noisy_run(project, target=None):
        workspaces.append((target, project))
        files = {str(p.relative_to(project)): p.read_text() for p in project.rglob("*") if p.is_file()}
        return TestResult(files["app.py"] == "fixed\n", str(files))

    def spy(bug):
        model = replay_fix(bug.project, bug.fix)
        answer = model.complete

        def complete(messages, tools):
            seen.append(json.dumps([messages, tools]))
            return answer(messages, tools)

        model.complete = complete
        return model

    start(root, tmp_path, bugs[:1], spy, run=noisy_run)
    raw = (tmp_path / "out/runs/01-1.json").read_text()
    assert len(seen) == 4 and any(target for target, _ in workspaces)
    for text in [*seen, raw]:
        for secret in ["HELD-OUT-CONTENT", "test_more", "held_out_tests", "Bug 01"]:
            assert secret not in text
