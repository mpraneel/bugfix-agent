# bugfix-agent

A coding agent, built from scratch, that fixes failing Python tests inside a Docker sandbox,
plus an eval harness that measures how often it really succeeds.

There is no agent framework: the loop is under 50 lines in
[`agent.py`](src/bugfix/agent.py). It runs on a free API tier, so it costs nothing to try.

## Results

**Solved 7 of 10 finished runs (70%).**

| Bug | Title | Level | Result | Visible tests | Held-out tests | Steps | Requests | Input tokens | Output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | Page count is one too high for full pages | normal | solved | pass | pass | 5 | 5 | 3,923 | 261 |
| 02 | Only the last part of a duration counts | normal | solved | pass | pass | 5 | 5 | 3,930 | 166 |
| 03 | Shopping carts share their items | normal | solved | pass | pass | 5 | 5 | 4,061 | 169 |
| 04 | Cache evicts entries that were just used | normal | not solved | pass | fail | 5 | 5 | 4,506 | 212 |
| 05 | Merging ranges loses part of a long range | normal | solved | pass | pass | 5 | 5 | 4,054 | 224 |
| 06 | Splitting a bill loses cents | normal | solved | pass | pass | 6 | 6 | 5,601 | 741 |
| 07 | One client's settings leak into the next | hard | not solved | pass | fail | 7 | 7 | 7,210 | 444 |
| 08 | Build plan lists steps in the wrong order | hard | solved | pass | pass | 12 | 12 | 18,726 | 974 |
| 09 | A rejected order still uses up stock | hard | not solved | pass | fail | 13 | 13 | 23,982 | 866 |
| 10 | Calculator groups repeated operators wrongly | hard | solved | pass | pass | 8 | 8 | 11,197 | 348 |

Usage in finished runs: 71 requests, 87,190 input tokens, 4,405 output tokens.

Setup: `gemini-3.5-flash-lite`, at most 20 steps per run, run on 2026-12-31 at commit 1028c54.

All three failures passed the tests the agent could see, and would have counted as solved
without the held-out tests:

- **04:** reading an entry now keeps it in the cache, but overwriting one still doesn't.
- **07:** the default settings are no longer changed, but lists and dicts passed in by the
  caller are still shared, and replacing a dict with a plain value now crashes.
- **09:** each order line is checked on its own, so two lines for the same product can still
  use up stock before the order is rejected.

This is one run on 10 small, handwritten bugs. It shows what this agent does on these bugs, not
how it compares with other agents. The full transcripts and diffs are in
[`results/`](results/gemini-3.5-flash-lite).

## How it works

1. The agent gets a private copy of a buggy project and the failing test output.
2. It works through four tools: list files, read file, edit file, run tests.
3. It stops when the tests pass, when it gives up, or after 20 steps.
4. Its source changes are applied to a clean copy and scored there.

What keeps the results honest:

- **Held-out tests.** Each bug has extra tests the agent never sees. A bug only counts as
  solved if those pass too, so patching just the failing case isn't enough.
- **Tests can't be edited.** Changes to tests or pytest config are refused, and scoring uses
  the originals anyway.
- **A real sandbox.** Project code only runs in a container with no network, a read-only
  project, a non-root user, and limits on time, memory and processes.
- **Proven bugs.** `bugfix check` shows that every bug fails its tests and that a known fix
  passes them.
- **Nothing hidden.** Missing runs and infrastructure errors appear in the report.

## Try it

You need [uv](https://docs.astral.sh/uv/) and Docker (on a Mac, [OrbStack](https://orbstack.dev)
works well). These commands need no API key:

    uv sync
    uv run pytest                                  # all tests
    uv run bugfix check --all                      # prove that all 10 bugs are valid
    uv run bugfix fix bugs/01/project --fake       # watch the loop replay a known fix

To use a real model, get a free key from [Google AI Studio](https://aistudio.google.com):

    cp .env.example .env                           # then add your key to .env
    uv run bugfix fix bugs/07/project              # fix one bug
    uv run bugfix eval --out my-results            # run all 10 and write a report

If the daily quota runs out, run the same command later and it continues where it stopped.
Without `--out`, it adds to the published runs in `results/`, which already count as finished.

Google may use free-tier prompts to improve its products, so don't use it on private code.

Any OpenAI-compatible provider works: set `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY`.
Set `LLM_RPM` to your account's requests-per-minute limit.

## Find your way around

| Path | What is there |
|---|---|
| [`src/bugfix/agent.py`](src/bugfix/agent.py) | The agent loop and its prompt |
| [`src/bugfix/tools.py`](src/bugfix/tools.py) | The four tools |
| [`src/bugfix/sandbox.py`](src/bugfix/sandbox.py) | Running tests in Docker |
| [`src/bugfix/scoring.py`](src/bugfix/scoring.py) | Judging a fix on a clean copy |
| [`src/bugfix/evaluate.py`](src/bugfix/evaluate.py) | The eval, with resume |
| [`bugs/`](bugs) | The 10 bugs, 4 of them hard |
| [`SPEC.md`](SPEC.md), [`DECISIONS.md`](DECISIONS.md) | Design, limits and decisions |
