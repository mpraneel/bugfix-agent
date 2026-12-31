# bugfix-agent


A coding agent, built from scratch, that fixes failing Python tests inside a Docker
sandbox, plus an eval harness that measures how often it succeeds.

**Status:** early development. See [SPEC.md](SPEC.md) for the design and milestones.

## Setup

Requires [uv](https://docs.astral.sh/uv/). The sandbox will also need Docker.

    uv sync
    uv run pytest
