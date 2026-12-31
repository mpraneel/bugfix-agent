# Agent instructions

`SPEC.md` is the source of truth for what to build.

## Test command

    uv run pytest

## Code rules

- Python 3.13. Manage dependencies with `uv add`.
- Keep modules small and readable: this is a portfolio project.
- No agent frameworks. The agent loop is handwritten.
- Write the failing test first, then the code.
- Never weaken a test to make it pass.
- Tests never call a real model API. Use the fake model.
- Never run a buggy project's code outside the Docker sandbox.
- Never show the agent held-out tests, or mention them to it.
- Never commit `.env` or print the API key.
