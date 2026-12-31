# Decisions

Review findings that were not fixed, and choices the spec left open.

## Review of milestones 1 to 4

| Finding | Decision | Why |
|---|---|---|
| Code under test can call `pytest.exit(returncode=0)` and end the tests early with success, or forge the report | Not fixed; listed under "Known limits" in the spec | The code under test runs in the same process as pytest, so deliberate forgery can't be fully ruled out. Every diff is saved, so it can be audited. |
| Code writing directly to the container's main output bypasses the output limit | Not fixed | It would use host memory for at most 60 seconds, and only if the model did it on purpose. The reviewer could not reproduce it. |

The other 16 findings were valid and are fixed.

## Choices

- **One combined review for milestones 1 to 4.** Docker was not available at first, so the
  code was written ahead and reviewed together.
- **No Codex reviews.** The Codex CLI is not installed.
- **Skipped tests.** `fix` accepts them, because real projects skip tests for good reasons.
  Scoring does not, because the agent's code could cause a skip.
- **Rejected conversations.** If the API refuses a conversation after the first step, the run
  counts as unsolved and the report says so. Retrying it would favour the agent.

## Review of the fixes and final results

All four findings were valid and are fixed. The reviewer re-scored every saved diff in Docker
and got the same 7 of 10. The one code change to `src/` made after the eval (retrying HTTP 408
and 409) doesn't affect the results: no run had such an error.
