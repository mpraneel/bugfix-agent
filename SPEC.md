# bugfix-agent: v1 spec

A coding agent, written from scratch, that fixes failing Python tests inside a
sandbox, plus an eval harness that measures how often it succeeds and how many requests
and tokens it uses. Building and running it costs $0.

**Purpose:** portfolio. The reader is an engineer or hiring manager with about five
minutes. When goals conflict, readable code and credible results win over features.

## Input and output

**`bugfix fix <project>`**
- Input: a folder with a small Python project that has at least one failing pytest
  test. It may use only the standard library and pytest, since the sandbox is offline.
- Output: a diff of the fix, whether the tests pass, and the steps, requests and tokens
  used. The input folder is never modified.

**`bugfix eval [--runs N]`**
- Input: the bugs in `bugs/`. Each runs once unless `--runs` says otherwise.
- Output: a results table (Markdown) and the raw data for every run (JSON) in `results/`.

## How it works

1. **Agent loop.** Handwritten, on the plain Chat Completions API. Four tools: list
   files, read file, edit file, run tests. It stops when the visible tests pass, the
   model gives up, or it reaches 20 steps. One step is one model reply. Retries count as
   requests, not steps.
2. **Sandbox.** Every run gets a fresh copy of the project. All project code runs in a
   Docker container with no network, a non-root user, and limits on time (60 s per test
   run), memory (512 MB) and processes. Model calls happen outside the container, so
   the API key never enters it.
3. **Eval set.** 10 small Python bugs, about 4 of them hard: spread over several files,
   or with a failing test that points away from the cause. Each bug has:
   - the buggy project, with a visible failing test
   - held-out tests
   - a known fix, proving the bug is solvable
4. **Scoring.** Happens after the agent stops, in a new container. Only the agent's
   changes to source files are applied to a clean copy, with the original tests and
   pytest config. Then the visible and held-out tests run.
5. **Fake model.** A scripted stand-in, chosen with `--fake`, replays a bug's known fix
   through the real loop, sandbox and scoring. Everything is built and tested with it
   before any real API call. Its results are labelled as fake and kept apart from real ones.

### Model settings

Any OpenAI-compatible provider works. Settings come from the environment or `.env`:

| Setting | Default |
|---|---|
| `LLM_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| `LLM_MODEL` (or `--model`) | `gemini-3.5-flash-lite` |
| `LLM_API_KEY` | none, required for real runs |
| `LLM_RPM` | 10 requests per minute |

Google doesn't publish Flash-Lite's free limits; AI Studio shows them per account. The
default is a cautious guess, to be adjusted to the account's real limit.

### Rate limits and resuming

- Calls are spaced out to stay under `LLM_RPM`.
- On a 429, wait as long as the server asks, or back off exponentially, then retry.
- If the daily quota is gone, or retries run out, `eval` stops cleanly and says how to
  resume. Running the same command again skips finished runs.
- A run cut off by the quota is discarded and restarted from the beginning.
- Resuming with a different model, step limit or eval set is refused, so results from
  different setups never mix.

### Rules that keep the results honest

- The agent never sees held-out tests: they are not in its workspace, and neither their
  existence nor their output is mentioned to it.
- **Solved** means all visible tests and all held-out tests pass in the scoring container.
- Edits to tests or pytest config are refused, and would be discarded at scoring anyway.
- The final eval runs each bug once. Every finished run is reported, including failures.
- Infrastructure errors (API outage, Docker crash) are reported separately, never
  silently dropped or counted as solved.

### What the report shows

- Per bug: solved or not, steps, requests and tokens. With `--runs` above 1: solved runs
  out of N, with averages.
- Overall: solve rate, total requests and total tokens (input and output).
- The model ID, limits, date and git commit, so the run can be reproduced.

## Stack

| Piece | Choice |
|---|---|
| Language | Python 3.13, managed with `uv` |
| Model access | `openai` SDK, Chat Completions, pointed at Gemini's OpenAI-compatible endpoint |
| Model | `gemini-3.5-flash-lite` on the free tier |
| Sandbox | Docker, through its command line (OrbStack on macOS) |
| Tests | `pytest` |

**Why:** the bugs are Python, so one language covers the agent, the harness and the
eval set. We use no agent framework or tool runner, because the loop is the thing being
shown. Gemini's free tier makes the project cost $0, and its OpenAI-compatible endpoint
means DeepSeek or another provider needs only new settings. The tradeoffs: a weaker model
than the paid options, daily quotas, and Google may use free-tier prompts to improve its
products. That is fine here, because the code sent is public.

**Alternative rejected:** running tests in a plain subprocess instead of Docker. It
needs no install and starts faster, but model-written code would have access to the
host's files and network.

## Milestones

Each ends with one command that shows it working.

| # | Milestone | Command | What you see | Needs |
|---|---|---|---|---|
| 0 | Project setup | `uv run pytest` | One passing test | - |
| 1 | Sandbox and first bug | `uv run bugfix check 01` | The bug fails its tests in Docker; the known fix passes them | Docker |
| 2 | Agent loop | `uv run bugfix fix bugs/01/project --fake` | The agent's steps, its diff, passing tests, and usage | Docker |
| 3 | Scoring, report, resume | `uv run bugfix eval --bugs 01 --fake` | A one-row results table that includes held-out tests | Docker |
| 4 | All 10 bugs | `uv run bugfix check --all` | 10 of 10 bugs validated | Docker |
| 5 | Final results | `uv run bugfix eval` | The full table, copied into the README | Docker, API key |

## Definition of done

v1 is done when all of these are true:

- [ ] `uv run pytest` passes without an API key, using a fake model.
- [ ] `uv run bugfix check --all` shows that, for all 10 bugs, the buggy version fails
      both its visible and held-out tests, and the known fix passes all of them.
- [ ] Tests prove that the sandbox has no network, and that the time and memory limits
      stop a runaway process.
- [ ] A test proves that an agent that edits the tests is not scored as solved.
- [ ] A test proves that a fix passing only the visible tests is not scored as solved.
- [ ] A test proves that the agent's workspace and messages contain no held-out tests.
- [ ] A test proves that a run stops at its step limit.
- [ ] Tests prove that calls are paced, that a 429 is retried, and that an eval stopped by
      the quota resumes without repeating finished runs.
- [ ] A test proves that base URL, model and key can all be changed by settings alone.
- [ ] `uv run bugfix eval --fake` completes all 10 bugs.
- [ ] `uv run bugfix eval` completes all 10 bugs with the real model and writes the report.
- [ ] The README shows that report, and explains how to reproduce it from a fresh clone.

There is deliberately no target solve rate. The result is reported whatever it is.

## Cut from v1

| Cut | Why |
|---|---|
| SWE-bench | Heavy setup and costly runs. The best v2 upgrade, because its scores are comparable with other agents. |
| Languages other than Python | Each needs its own test runner and image, without showing a new skill. |
| Projects with third-party dependencies | Needs an image per project. |
| Testing other model providers | Switching is supported by settings, but only Gemini is tested. |
| Dollar costs | The free tier costs nothing, so requests and tokens are reported instead. |
| Web UI, opening GitHub PRs | Polish that distracts from the agent and the eval. |
| Multi-agent, planning, memory | Not justified until the eval shows the simple loop failing. |

## Known limits

- 10 handwritten bugs is a small set. The solve rate shows that this agent works on
  these bugs, not how it compares with other agents.
- One run per bug can't separate skill from luck. Use `--runs` for a steadier number.
- Agent-written code runs in the same process as pytest, so code that deliberately forges
  test results can't be fully ruled out. Every diff is saved, so results can be audited.
