from types import SimpleNamespace

from server.app import client_address


def _req(xff=None, host="10.0.0.1"):
    headers = {"x-forwarded-for": xff} if xff is not None else {}
    return SimpleNamespace(headers=headers, client=SimpleNamespace(host=host))


def test_uses_right_most_forwarded_entry_not_the_forgeable_left_one():
    assert client_address(_req("1.2.3.4, 203.0.113.9")) == "203.0.113.9"


def test_single_entry():
    assert client_address(_req("203.0.113.9")) == "203.0.113.9"


def test_falls_back_to_socket_address():
    assert client_address(_req()) == "10.0.0.1"
    assert client_address(_req(" , ")) == "10.0.0.1"
