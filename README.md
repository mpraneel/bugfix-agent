# bugfix-agent

A coding agent, built from scratch, that fixes failing Python tests inside a Docker sandbox,
plus an eval harness that measures how often it really succeeds.

There is no agent framework: the loop is about 60 lines in
[`agent.py`](src/bugfix/agent.py). It runs on a free API tier, so it costs nothing to try.

## Results

Not run yet. The final eval on 10 bugs comes next.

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
    uv run bugfix eval                             # run all 10 and write a report

If the daily quota runs out, run `eval` again later and it continues where it stopped.
Results already in `results/` count as finished, so use `--out my-results` for a fresh run.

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
