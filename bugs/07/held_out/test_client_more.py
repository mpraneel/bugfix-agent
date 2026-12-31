from copy import deepcopy

from webclient.client import Client
from webclient.defaults import DEFAULTS
from webclient.layers import merge


def test_headers_belong_to_one_client():
    first = Client()
    first.set_header("X-Id", "1")
    assert "X-Id" not in Client().settings["headers"]


def test_deep_values_are_merged():
    client = Client({"http": {"retries": {"count": 5}}})
    assert client.settings["http"]["retries"] == {"count": 5, "delay": 1}
    assert client.describe() == "timeout 30s, 5 retries"


def test_inputs_are_never_changed():
    base = {"a": {"b": {"c": 1}}, "list": [1]}
    override = {"a": {"b": {"d": 2}}, "new": {"x": [1]}}
    before = deepcopy((base, override))
    result = merge(base, override)
    assert result == {"a": {"b": {"c": 1, "d": 2}}, "list": [1], "new": {"x": [1]}}
    result["a"]["b"]["c"] = 9
    result["new"]["x"].append(2)
    result["list"].append(2)
    assert (base, override) == before


def test_defaults_survive_many_clients():
    before = deepcopy(DEFAULTS)
    for number in range(3):
        Client({"http": {"timeout": number}, "headers": {"n": str(number)}})
    assert DEFAULTS == before


def test_other_values_are_replaced():
    assert merge({"a": {"b": 1}, "c": 2}, {"a": 5, "c": {"d": 1}}) == {"a": 5, "c": {"d": 1}}
