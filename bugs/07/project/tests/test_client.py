from webclient.client import Client


def test_defaults():
    assert Client().describe() == "timeout 30s, 3 retries"


def test_custom_timeout_only_affects_one_client():
    assert Client({"http": {"timeout": 5}}).timeout == 5
    assert Client().timeout == 30
