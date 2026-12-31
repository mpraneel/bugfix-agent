from bugfix.bugs import Bug
from bugfix.report import render_report

MANIFEST = {"model": "gemini-x", "base_url": "u", "max_steps": 20, "fake": False}


def record(bug, run, outcome="solved", **changes):
    return {
        "bug": bug, "run": run, "outcome": outcome, "visible_passed": True,
        "held_out_passed": outcome == "solved", "steps": 4, "requests": 5,
        "input_tokens": 1000, "output_tokens": 50, "date": "2027-01-01", "commit": "abc1234",
        "errors": [],
    } | changes  # fmt: skip


def bug(bug_id, tmp_path, hard=False):
    return Bug(bug_id, f"Title {bug_id}", hard, tmp_path)


def test_one_run_per_bug(tmp_path):
    text = render_report(
        MANIFEST,
        [bug("01", tmp_path), bug("02", tmp_path, hard=True)],
        [record("01", 1), record("02", 1, "unsolved", requests=9)],
        missing=0,
    )
    assert "| 01 | Title 01 | normal | solved | pass | pass | 4 | 5 | 1,000 | 50 |" in text
    assert "| 02 | Title 02 | hard | not solved | pass | fail | 4 | 9 | 1,000 | 50 |" in text
    assert "**Solved 1 of 2 finished runs (50%).**" in text
    assert "14 requests" in text and "2,000 input" in text and "100 output" in text
    for detail in ["gemini-x", "20 steps", "abc1234", "2027-01-01"]:
        assert detail in text
    assert "fake" not in text.lower()


def test_several_runs_are_averaged(tmp_path):
    records = [record("01", 1), record("01", 2, steps=7), record("01", 3, "unsolved")]
    text = render_report(MANIFEST, [bug("01", tmp_path)], records, missing=0)
    assert "| 01 | Title 01 | normal | solved 2 of 3 | 3 of 3 | 2 of 3 | 5.0 | 5.0 | 1,000 | 50 |" in text


def test_every_commit_used_is_listed(tmp_path):
    records = [record("01", 1), record("01", 2, commit="def5678")]
    text = render_report(MANIFEST, [bug("01", tmp_path)], records, missing=0)
    assert "abc1234, def5678" in text


def test_fake_results_say_so(tmp_path):
    text = render_report(MANIFEST | {"fake": True}, [bug("01", tmp_path)], [record("01", 1)], 0)
    assert "FAKE MODEL" in text


def test_nothing_finished_yet(tmp_path):
    text = render_report(MANIFEST, [bug("01", tmp_path)], [], missing=1)
    assert "not run" in text and "Solved 0 of 0" in text


def test_rejected_conversations_are_pointed_out(tmp_path):
    records = [record("01", 1, "unsolved", stop_reason="request_rejected")]
    text = render_report(MANIFEST, [bug("01", tmp_path)], records, missing=0)
    assert "1 run ended because the API rejected the conversation" in text
