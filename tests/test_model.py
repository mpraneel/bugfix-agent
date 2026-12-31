"""These tests use the real openai SDK against a local server."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from bugfix.agent import RequestRejected
from bugfix.model import ApiModel, ModelError, Pacer, QuotaExhausted
from bugfix.settings import ConfigError, Settings

KEY = "secret-key-123"
SIGNATURE = {"google": {"thought_signature": "abc"}}
OK = {
    "id": "1", "object": "chat.completion", "created": 0, "model": "m",
    "choices": [{"index": 0, "finish_reason": "stop",
                 "message": {"role": "assistant", "content": "hi"}}],
    "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10},
}  # fmt: skip
TOOL_CALL = {
    "id": "c1", "type": "function", "extra_content": SIGNATURE,
    "function": {"name": "read_file", "arguments": '{"path": "a.py"}'},
}  # fmt: skip


def with_message(message):
    return OK | {"choices": [{"index": 0, "finish_reason": "stop", "message": message}]}


class Clock:
    """Time that only moves when someone sleeps."""

    def __init__(self):
        self.now = 100.0
        self.sleeps = []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(round(seconds, 3))
        self.now += seconds


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def server():
    """Answers with `server.answers` in order: (status, body, headers)."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            server.seen.append((self.path, self.headers["Authorization"], body))
            status, answer, headers = (*server.answers.pop(0), {}, {})[:3]
            data = answer.encode() if isinstance(answer, str) else json.dumps(answer).encode()
            self.send_response(status)
            kind = "text/html" if isinstance(answer, str) else "application/json"
            for name, value in ({"Content-Type": kind, "Content-Length": len(data)} | headers).items():
                self.send_header(name, str(value))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.seen, server.answers = [], []
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def model(server, clock):
    settings = Settings(f"http://127.0.0.1:{server.server_port}/custom/", "my-model", KEY, rpm=10)
    return ApiModel(settings, Pacer(10, clock, clock.sleep), clock.sleep)


def ask(model):
    return model.complete([{"role": "user", "content": "hello"}], [])


def test_settings_alone_choose_the_provider_model_and_key(server, model):
    server.answers = [(200, OK)]
    reply = ask(model)
    path, auth, body = server.seen[0]
    assert (path, auth, body["model"]) == ("/custom/chat/completions", f"Bearer {KEY}", "my-model")
    assert reply.message["content"] == "hi"
    assert (reply.input_tokens, reply.output_tokens, model.requests) == (7, 3, 1)


def test_calls_are_spaced_to_stay_under_the_rate_limit(server, model, clock):
    server.answers = [(200, OK)] * 3
    for _ in range(3):
        ask(model)
    assert clock.sleeps == [6, 6]  # 10 per minute is one every 6 seconds


def test_models_can_share_one_pacer(clock):
    pacer = Pacer(60, clock, clock.sleep)
    pacer.wait()
    clock.now += 0.4
    pacer.wait()
    assert clock.sleeps == [0.6]


@pytest.mark.parametrize(
    "body, headers",
    [
        ([{"error": {"details": [{"retryDelay": "34.5s"}]}}], {}),
        ({"error": {"message": "Please retry in 34.5s."}}, {}),
        ({"error": {"message": "slow down"}}, {"Retry-After": "34.5"}),
    ],
)
def test_429_waits_as_long_as_the_server_asks(server, model, clock, body, headers):
    server.answers = [(429, body, headers), (200, OK)]
    assert ask(model).message["content"] == "hi"
    assert clock.sleeps[0] >= 34.5
    assert model.requests == 2


def test_429_without_a_hint_backs_off_more_each_time(server, model, clock):
    server.answers = [(429, {"error": {}})] * 3 + [(200, OK)]
    ask(model)
    backoffs = [seconds for seconds in clock.sleeps if seconds >= 5]
    assert backoffs == sorted(backoffs) and len(set(backoffs)) == 3


def test_daily_quota_stops_at_once(server, model):
    quota = {"error": {"details": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"},
                                   {"retryDelay": "20s"}]}}  # fmt: skip
    server.answers = [(429, quota)]
    with pytest.raises(QuotaExhausted):
        ask(model)
    assert model.requests == 1


def test_endless_429s_count_as_quota_exhausted(server, model):
    server.answers = [(429, {"error": {}})] * 20
    with pytest.raises(QuotaExhausted):
        ask(model)
    assert model.requests == 6


def test_server_errors_are_retried_then_reported(server, model):
    server.answers = [(503, {"error": {}}), (200, OK)]
    assert ask(model).message["content"] == "hi"
    server.answers = [(500, {"error": {}})] * 20
    with pytest.raises(ModelError):
        ask(model)


@pytest.mark.parametrize("status", [408, 409])
def test_timeouts_and_conflicts_are_retried(server, model, status):
    server.answers = [(status, {"error": {}}), (200, OK)]
    assert ask(model).message["content"] == "hi"
    assert model.requests == 2


def test_lost_connection_is_reported(model, server):
    server.shutdown()
    server.server_close()
    with pytest.raises(ModelError):
        ask(model)


@pytest.mark.parametrize(
    "answer",
    [
        (401, {"error": {"message": f"bad key {KEY}"}}),
        (403, {"error": {}}),
        (404, {"error": {"message": "no such model"}}),
        (400, [{"error": {"message": "API key not valid. Please pass a valid API key."}}]),
        (200, "<html>not an API</html>"),
    ],
)
def test_wrong_settings_are_a_config_error_without_retries(server, model, answer):
    server.answers = [answer]
    with pytest.raises(ConfigError) as error:
        ask(model)
    assert KEY not in str(error.value)
    assert model.requests == 1


def test_other_bad_requests_are_rejected_without_retries(server, model):
    server.answers = [(400, {"error": {"message": "malformed"}})]
    with pytest.raises(RequestRejected, match="malformed"):
        ask(model)
    assert model.requests == 1


def test_a_long_wait_counts_as_quota_exhausted(server, model):
    server.answers = [(429, {"error": {"message": "Please retry in 1h2m3.5s."}})]
    with pytest.raises(QuotaExhausted):
        ask(model)
    assert model.requests == 1


def test_tool_calls_keep_the_extra_fields_gemini_needs_back(server, model):
    message = {"role": "assistant", "content": None, "tool_calls": [TOOL_CALL]}
    server.answers = [(200, with_message(message)), (200, OK)]
    reply = ask(model)
    call = reply.tool_calls[0]
    assert (call.id, call.name, call.arguments) == ("c1", "read_file", '{"path": "a.py"}')
    model.complete([reply.message], [])
    assert server.seen[1][2]["messages"][0]["tool_calls"][0]["extra_content"] == SIGNATURE


@pytest.mark.parametrize(
    "body", [OK | {"choices": []}, with_message({"role": "assistant", "content": None}),
             {k: v for k, v in OK.items() if k != "usage"} | {"choices": []}],
)  # fmt: skip
def test_empty_replies_do_not_crash(server, model, body):
    server.answers = [(200, body)]
    reply = ask(model)
    assert reply.tool_calls == [] and not reply.message.get("content")
