import pytest

from bugfix.bugs import load_bug, load_bugs
from bugfix.check import check_bug
from bugfix.sandbox import TestResult

BUG = {
    "01/bug.toml": 'title = "Wrong sum"\nhard = true\n',
    "01/project/app.py": "buggy\n",
    "01/project/tests/test_app.py": "",
    "01/held_out/test_more.py": "",
    "01/fix/app.py": "fixed\n",
}


def fake_run(broken_when_fixed=(), passes_when_buggy=()):
    """Stands in for the sandbox: the fixed app passes, the buggy one fails."""

    def run(project, target=None):
        kind = "held_out" if target else "visible"
        if kind == "held_out":
            assert (project / target / "test_more.py").exists()
        fixed = (project / "app.py").read_text() == "fixed\n"
        passed = kind not in broken_when_fixed if fixed else kind in passes_when_buggy
        return TestResult(passed, "output")

    return run


def test_bugs_load_in_order(make_project):
    root = make_project(BUG | {"02/bug.toml": 'title = "Other"\n', "notes.txt": ""}, "bugs")
    bugs = load_bugs(root)
    assert [(bug.id, bug.title, bug.hard) for bug in bugs] == [
        ("01", "Wrong sum", True),
        ("02", "Other", False),
    ]


def test_unknown_bug_is_an_error(make_project):
    with pytest.raises(ValueError, match="99"):
        load_bug(make_project(BUG, "bugs"), "99")


def test_valid_bug_has_no_problems(make_project):
    bug = load_bug(make_project(BUG, "bugs"), "01")
    assert check_bug(bug, fake_run()) == []


@pytest.mark.parametrize("kind", ["visible", "held_out"])
def test_invalid_bugs_are_reported(make_project, kind):
    bug = load_bug(make_project(BUG, "bugs"), "01")
    assert len(check_bug(bug, fake_run(broken_when_fixed=[kind]))) == 1
    assert len(check_bug(bug, fake_run(passes_when_buggy=[kind]))) == 1


def test_a_fix_may_not_touch_tests(make_project):
    root = make_project(BUG | {"01/fix/tests/test_app.py": "changed"}, "bugs")
    problems = check_bug(load_bug(root, "01"), fake_run())
    assert any("tests/test_app.py" in problem for problem in problems)


def test_a_fix_that_changes_nothing_is_reported(make_project):
    root = make_project(BUG | {"01/fix/app.py": "buggy\n"}, "bugs")
    problems = check_bug(load_bug(root, "01"), fake_run())
    assert any("changes nothing" in problem for problem in problems)
