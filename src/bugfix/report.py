"""Turn saved runs into a Markdown report."""

from typing import Any

from bugfix.bugs import Bug

COLUMNS = [
    "Bug", "Title", "Level", "Result", "Visible tests", "Held-out tests",
    "Steps", "Requests", "Input tokens", "Output tokens",
]  # fmt: skip


def render_report(
    manifest: dict[str, Any], bugs: list[Bug], records: list[dict[str, Any]], missing: int
) -> str:
    finished = [record for record in records if record["outcome"] != "error"]
    solved = sum(record["outcome"] == "solved" for record in finished)
    percent = f" ({solved / len(finished):.0%})" if finished else ""
    lines = [f"**Solved {solved} of {len(finished)} finished runs{percent}.**", ""]
    if manifest.get("fake"):
        lines = ["**FAKE MODEL: this replays known fixes and measures nothing.**", "", *lines]
    if missing:
        total = len(finished) + missing
        lines += [f"**Incomplete: {missing} of {total} runs are missing.**", ""]

    lines += [_row(COLUMNS), _row(["---"] * len(COLUMNS))]
    lines += [_row(_cells(bug, [r for r in finished if r["bug"] == bug.id])) for bug in bugs]
    lines += [
        "",
        f"Usage in finished runs: {_total(finished, 'requests')} requests, "
        f"{_total(finished, 'input_tokens')} input tokens, "
        f"{_total(finished, 'output_tokens')} output tokens.",
        "",
        f"Setup: `{manifest['model']}`, at most {manifest['max_steps']} steps per run, "
        f"run on {_distinct(records, 'date')} at commit {_distinct(records, 'commit')}.",
    ]
    rejected = sum(record.get("stop_reason") == "request_rejected" for record in finished)
    if rejected:
        runs = "1 run" if rejected == 1 else f"{rejected} runs"
        lines += ["", f"Note: {runs} ended because the API rejected the conversation."]
    errors = [(r["bug"], r["run"], error) for r in records for error in r["errors"]]
    if errors:
        lines += ["", "Infrastructure errors (not counted as runs, retried on resume):", ""]
        lines += [f"- Bug {bug}, run {run}: {' '.join(text.split())}" for bug, run, text in errors]
    return "\n".join(lines) + "\n"


def _cells(bug: Bug, runs: list[dict[str, Any]]) -> list[str]:
    start = [bug.id, bug.title, "hard" if bug.hard else "normal"]
    if not runs:
        return [*start, "not run", *["-"] * 6]
    visible = sum(run["visible_passed"] for run in runs)
    held_out = sum(run["held_out_passed"] for run in runs)
    solved = sum(run["outcome"] == "solved" for run in runs)
    if len(runs) == 1:
        results = ["solved" if solved else "not solved", *("pass" if n else "fail" for n in (visible, held_out))]
    else:
        results = [f"solved {solved} of {len(runs)}", *(f"{n} of {len(runs)}" for n in (visible, held_out))]

    def average(key: str) -> float:
        return sum(run[key] for run in runs) / len(runs)

    small = "{:.0f}" if len(runs) == 1 else "{:.1f}"
    return [
        *start,
        *results,
        small.format(average("steps")),
        small.format(average("requests")),
        f"{average('input_tokens'):,.0f}",
        f"{average('output_tokens'):,.0f}",
    ]


def _row(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def _total(records: list[dict[str, Any]], key: str) -> str:
    return f"{sum(record[key] for record in records):,}"


def _distinct(records: list[dict[str, Any]], key: str) -> str:
    return ", ".join(sorted({record[key] for record in records})) or "-"
