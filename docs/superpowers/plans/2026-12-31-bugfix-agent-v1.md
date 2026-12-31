# bugfix-agent v1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the agent, sandbox, 10-bug eval set and eval harness described in the spec.

**Architecture:** The agent loop runs on the host and calls an OpenAI-compatible API. Project code only ever runs in a locked-down Docker container that mounts the workspace read-only. Scoring copies the agent's source changes onto a clean project, then runs visible and held-out tests in new containers.

**Tech Stack:** Python 3.13, uv, openai SDK, python-dotenv, pytest, Docker CLI.

**Spec:** `SPEC.md`

## Global Constraints

- 20 steps per run; one step is one model reply. Retries count as requests, not steps.
- Sandbox: no network, non-root, 60 s per test run, 512 MB, process limit.
- Defaults: `gemini-3.5-flash-lite`, `https://generativelanguage.googleapis.com/v1beta/openai/`, 10 requests per minute.
- Tests never call a real API. The agent never sees or hears of held-out tests.
- Never print the API key. Fake results live in `results/fake/`, labelled fake.

## Review Focus

1. Project source calls `os._exit(0)` or skips its tests: must not count as passing (Task 1).
2. Protected files spelled in another case (`Tests/`, `Conftest.py`) on macOS: still refused (Task 3).
3. Paths or symlinks leading outside the workspace, and `.env` files in the project: never read or sent (Task 3).
4. Empty or malformed model replies and bad tool arguments: returned as errors the model can recover from, never a crash (Tasks 4, 5).
5. Ctrl-C or a crash mid-eval: finished runs survive and resume works (Task 7).

## Files

| File in `src/bugfix/` | Responsibility |
|---|---|
| `Dockerfile`, `sandbox.py` | Build the image; run pytest in a container |
| `bugs.py`, `check.py` | Load bugs; validate buggy and fixed versions |
| `workspace.py` | Safe copy, path rules, protected files, diff |
| `tools.py` | The four tools: schemas and behaviour |
| `agent.py` | The loop |
| `settings.py`, `model.py` | Settings; API client, pacing, retries |
| `fake.py` | Scripted model that replays a known fix |
| `scoring.py` | Clean-copy scoring |
| `evaluate.py`, `report.py` | Runs, resume, Markdown report |
| `cli.py` | `check`, `fix`, `eval` |

Bug layout: `bugs/NN/{bug.toml,project/,held_out/,fix/}`. `fix/` holds whole replacement files. `bug.toml` has `title` and `hard`.

## Milestone 1: `uv run bugfix check 01`

### Task 1: Sandbox

**Files:** `sandbox.py`, `Dockerfile`, `tests/test_sandbox.py`

**Interfaces:** Produces `TestResult(passed: bool, output: str, timed_out: bool)`, `SandboxError`, `run_pytest(project: Path, target: str | None = None, timeout: float = 60) -> TestResult`.

- [ ] Write tests (marked `docker`, skipped with a reason if Docker is absent): passing project passes; failing project fails with its output; a socket connection fails; `os.getuid() != 0`; an endless loop returns `timed_out` with a short timeout and leaves no container; allocating 1 GB fails; `os._exit(0)` at import, all-skipped and no-tests projects do not pass; the workspace is read-only; huge output is truncated. Without Docker: a missing `docker` binary raises `SandboxError`.
- [ ] Implement. Pass requires exit code 0 **and** a JUnit report with at least one test and no failures, errors or skips. Pytest output goes to a size-limited tmpfs and only its tail is returned.
- [ ] Run, then commit.

### Task 2: Bug 01 and check

**Files:** `bugs.py`, `check.py`, `workspace.py` (copy only), `cli.py`, `bugs/01/`, `tests/test_check.py`

**Interfaces:** Produces `Bug(id, title, hard, path)` with `.project`, `.held_out`, `.fix`; `load_bug(root, id)`, `load_bugs(root)`; `check_bug(bug, run=run_pytest) -> list[str]` (problems, empty when valid); `run_held_out(project, bug, run) -> TestResult`; `copy_project(src, dst)`.

- [ ] Write tests with a fake runner: a valid bug has no problems; a buggy version passing visible or held-out tests, a failing fix, and a fix touching a protected file are each reported.
- [ ] Implement, write bug 01, run `uv run bugfix check 01`, commit.

## Milestone 2: `uv run bugfix fix bugs/01/project --fake`

### Task 3: Workspace and tools

**Files:** `workspace.py`, `tools.py`, `tests/test_workspace.py`, `tests/test_tools.py`

**Interfaces:** Produces `Workspace(root)` with `resolve(path) -> Path`, `files() -> list[str]`; `is_protected(rel: str) -> bool`; `changed_files(before, after) -> list[str]`; `make_diff(before, after) -> str`; `Tools(workspace, run)` with `SCHEMAS`, `call(name, arguments_json) -> str`, `tests_passed: bool`.

- [ ] Write tests: `../x`, absolute paths and escaping symlinks refused; `.env`, `.git`, `.venv` not copied; `tests/a.py`, `Tests/a.py`, `test_x.py`, `Conftest.py`, `pytest.ini`, `pyproject.toml` protected; edit needs exactly one match; empty `old_text` creates a new file only; invalid JSON and unknown tools return an error string; an edit after a passing run clears `tests_passed`.
- [ ] Implement, run, commit.

### Task 4: Agent loop and fake model

**Files:** `agent.py`, `fake.py`, `tests/test_agent.py`

**Interfaces:** Produces `ToolCall(id, name, arguments)`, `Reply(message, tool_calls, input_tokens, output_tokens)`; a model has `complete(messages, tools) -> Reply` and `requests: int`; `run_agent(model, tools, first_output, max_steps=20, on_step=None) -> AgentResult(stop_reason, steps, requests, input_tokens, output_tokens, messages)`; `FakeModel(replies)`, `replay_fix(project, fix) -> FakeModel`. Stop reasons: `tests_passed`, `gave_up`, `step_limit`.

- [ ] Write tests: replayed fix passes; stops at exactly 20 replies; a text-only reply is `gave_up`; an empty reply is nudged; every tool call gets an answer; token totals add up.
- [ ] Implement, run, commit.

### Task 5: Settings, API client, `fix`

**Files:** `settings.py`, `model.py`, `cli.py`, `tests/test_model.py`, `tests/test_cli.py`

**Interfaces:** Produces `Settings(base_url, model, api_key, rpm)`, `load_settings(model=None)`; `ApiModel(settings, clock, sleep)`; `QuotaExhausted`, `ConfigError`, `ModelError`.

- [ ] Write tests against a local HTTP server through the real `openai` SDK: base URL, model and key come from settings; calls are spaced 60/rpm seconds; a 429 waits for the server's delay then retries; a per-day 429 or exhausted retries raises `QuotaExhausted`; 5xx retries then `ModelError`; 401 raises `ConfigError`; extra tool-call fields (Gemini thought signatures) are sent back; the key is absent from `repr`.
- [ ] Implement, run the milestone command, confirm the input folder is unchanged, commit.

## Milestone 3: `uv run bugfix eval --bugs 01 --fake`

### Task 6: Scoring

**Files:** `scoring.py`, `tests/test_scoring.py`

**Interfaces:** Produces `score(bug, workspace, run) -> Score(visible, held_out)` with `.solved`.

- [ ] Write tests: known fix solved; edited tests or new `conftest.py` discarded and not solved; a fix passing only visible tests not solved; no held-out filename or content appears in the workspace or messages.
- [ ] Implement, run, commit.

### Task 7: Eval, resume, report

**Files:** `evaluate.py`, `report.py`, `cli.py`, `tests/test_evaluate.py`, `tests/test_report.py`

**Interfaces:** Produces `evaluate(bugs, runs, make_model, out, manifest, run)`; `render_report(out, bugs, runs) -> str`. Each run is written atomically to `runs/<bug>-<n>.json`.

- [ ] Write tests: quota stop then resume does not repeat finished runs and restarts the cut-off run; changed model, step limit or eval set refused; infrastructure errors are listed, retried on resume, and never counted as solved; partial results are labelled incomplete; fake results are labelled.
- [ ] Implement, run the milestone command, commit.

## Milestone 4: `uv run bugfix check --all`

### Task 8: Bugs 02 to 10

- [ ] Write 9 more bugs, 4 of the 10 hard. Held-out tests check only behaviour stated in docstrings. No comment in a project hints at the bug.
- [ ] Run `check --all` and `eval --fake`; both must show 10 of 10. Commit.

## Milestone 5: `uv run bugfix eval`

### Task 9: Real results

- [ ] Needs `LLM_API_KEY`. Try one bug with `fix`, then run the full eval.
- [ ] Copy the report into the README with steps to reproduce it from a fresh clone. Commit.
