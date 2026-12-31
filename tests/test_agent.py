import json

import pytest

from bugfix.agent import Reply, RequestRejected, ToolCall, run_agent
from bugfix.fake import FakeModel, replay_fix, say, use
from bugfix.sandbox import TestResult
from bugfix.tools import Tools
from bugfix.workspace import Workspace


@pytest.fixture
def tools(make_project):
    """A project whose tests pass once app.py says "fixed"."""
    root = make_project({"app.py": "buggy\n"})

    def run(project):
        fixed = (project / "app.py").read_text() == "fixed\n"
        return TestResult(fixed, "1 passed" if fixed else "1 failed")

    return Tools(Workspace(root), run)


def test_replaying_the_known_fix_solves_the_project(tools, make_project):
    fix = make_project({"app.py": "fixed\n", "pkg/new.py": "n = 1\n"}, "fix")
    result = run_agent(replay_fix(tools.workspace.root, fix), tools, "1 failed")
    assert result.stop_reason == "tests_passed"
    assert tools.workspace.files() == ["app.py", "pkg/new.py"]


def test_first_message_shows_the_failing_output(tools):
    result = run_agent(FakeModel([say("bye")]), tools, "1 failed: boom")
    assert "1 failed: boom" in result.messages[1]["content"]


def test_stops_after_exactly_the_step_limit(tools):
    model = FakeModel([use("run_tests")] * 50)
    result = run_agent(model, tools, "1 failed")
    assert (result.stop_reason, result.steps, model.requests) == ("step_limit", 20, 20)


def test_answering_without_a_tool_call_means_giving_up(tools):
    result = run_agent(FakeModel([say("I can't fix this")]), tools, "1 failed")
    assert (result.stop_reason, result.steps) == ("gave_up", 1)


def test_an_empty_reply_is_not_giving_up(tools):
    result = run_agent(FakeModel([say(""), say("done")]), tools, "1 failed")
    assert (result.stop_reason, result.steps) == ("gave_up", 2)


def test_every_tool_call_in_a_reply_is_answered(tools):
    calls = [ToolCall("a", "list_files", "{}"), ToolCall("b", "nonsense", "{}")]
    message = {"role": "assistant", "tool_calls": [{"id": "a"}, {"id": "b"}]}
    result = run_agent(FakeModel([Reply(message, calls), say("done")]), tools, "1 failed")
    answers = [m for m in result.messages if m["role"] == "tool"]
    assert [(a["tool_call_id"], a["content"][:5]) for a in answers] == [("a", "app.p"), ("b", "Error")]


def test_usage_is_added_up(tools):
    replies = [use("list_files", input_tokens=10, output_tokens=2), say("x", 20, 3)]
    result = run_agent(FakeModel(replies), tools, "1 failed")
    assert (result.requests, result.input_tokens, result.output_tokens) == (2, 30, 5)


def test_tools_are_offered_and_arguments_are_passed_on(tools):
    model = FakeModel([use("read_file", path="app.py"), say("done")])
    result = run_agent(model, tools, "1 failed")
    assert json.loads(result.messages[2]["tool_calls"][0]["function"]["arguments"]) == {
        "path": "app.py"
    }
    assert result.messages[3]["content"] == "buggy\n"


class RejectsAfter(FakeModel):
    """Like an API that refuses the conversation once it has gone on for a while."""

    def complete(self, messages, tools):
        try:
            return super().complete(messages, tools)
        except StopIteration:
            raise RequestRejected("context too long") from None


def test_a_conversation_the_api_rejects_ends_the_run(tools):
    result = run_agent(RejectsAfter([use("list_files")]), tools, "1 failed")
    assert (result.stop_reason, result.steps, result.requests) == ("request_rejected", 1, 2)


def test_a_rejected_first_request_is_not_the_agents_fault(tools):
    with pytest.raises(RequestRejected):
        run_agent(RejectsAfter([]), tools, "1 failed")
