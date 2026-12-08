"""The relay as the Hermes Mobile plugin meets it: over HTTP, on loopback."""
import json
import socket
import sys
import threading
import time
import urllib.error
import urllib.request

import pytest

from talaria_notify import relay as relay_module, store
from helpers import Device, PushServer


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def call(port, path, body=None, headers=None):
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=body, headers=headers or {},
                                     method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def paired(agent="default") -> str:
    """The path of the address the agent's profile is paired with."""
    return f"/p/{agent}/{store.relay_token()}"


def wait_listening(port, seconds=5):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            return call(port, "/health")
        except OSError:
            time.sleep(0.05)
    raise AssertionError("the relay did not come up")


@pytest.fixture
def port(monkeypatch):
    port = free_port()
    monkeypatch.setenv("TALARIA_NOTIFY_PORT", str(port))
    yield port
    held = getattr(sys, relay_module._HOLDER, None)
    if held is not None:
        held.stop()
        delattr(sys, relay_module._HOLDER)


def test_notify_reaches_the_device_and_other_paths_do_nothing(port):
    server, device = PushServer(), Device()
    store.put("default", "phone-0001", store.check_target(device.target(server.url("/upA")), allow_http=True))
    relay_module.start()
    assert wait_listening(port) == (200, {"status": "ok", "name": "talaria-notify", "version": relay_module.settings.VERSION})
    assert call(port, paired("default") + "/notify", b'{"kind":"reply"}') == (200, {"status": "sent", "devices": 1, "sent": 1})
    assert device.open(server.received[0][2]) == b'{"kind":"reply"}'
    assert call(port, paired("default") + "/activity", b"{}") == (200, {"status": "ignored"})
    assert call(port, paired("default") + "/devices/abc/wake", b"{}")[0] == 404
    assert call(port, f"/p/..%2Fx/{store.relay_token()}/notify", b"{}")[0] == 404
    assert call(port, "/notify", b"{}")[0] == 404
    assert call(port, paired("alice") + "/notify", b"{}")[1]["status"] == "failed"
    assert call(port, "/status")[1]["last"]["default"]["phone-0001"]["ok"] is True
    assert len(server.received) == 1
    server.close()


def test_a_request_too_large_is_refused(port):
    relay_module.start()
    wait_listening(port)
    assert call(port, paired("default") + "/notify", b"x" * (relay_module.MAX_REQUEST_BYTES + 1))[0] == 413


def test_a_newer_copy_takes_the_port_over(port):
    relay_module.start()
    wait_listening(port)
    first = getattr(sys, relay_module._HOLDER)
    relay_module.start()  # what an update without a restart does: register() of the new copy
    second = getattr(sys, relay_module._HOLDER)
    assert second is not first
    deadline = time.time() + 5
    while time.time() < deadline and second._server is None:
        time.sleep(0.05)
    assert second._server is not None and first._server is None
    assert call(port, "/health")[0] == 200


def test_a_copy_that_cannot_bind_waits_and_takes_over_when_the_port_frees(port, monkeypatch):
    monkeypatch.setattr(relay_module, "RETRY_BIND_SECONDS", 0.1)
    squatter = socket.socket()
    squatter.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    squatter.bind(("127.0.0.1", port))
    squatter.listen()
    relay = relay_module.Relay()
    thread = threading.Thread(target=relay.serve, daemon=True)
    thread.start()
    time.sleep(0.3)
    assert relay._server is None
    squatter.close()
    assert wait_listening(port)[0] == 200
    relay.stop()
    thread.join(3)
    assert not thread.is_alive()


def test_a_request_a_browser_made_is_refused(port):
    server, device = PushServer(), Device()
    store.put("default", "phone-0001", store.check_target(device.target(server.url("/upA")), allow_http=True))
    relay_module.start()
    wait_listening(port)
    refused = (403, {"status": "failed", "reason": "not a local caller"})
    # A page posting to loopback: the browser names the page.
    assert call(port, paired("default") + "/notify", b'{"kind":"reply"}', {"Origin": "https://example.com"}) == refused
    assert call(port, paired("default") + "/notify", b'{"kind":"reply"}', {"Origin": "null"}) == refused
    assert call(port, "/status", headers={"Origin": f"http://127.0.0.1:{port}"}) == refused
    # A page that reached loopback under a name of its own (DNS rebinding).
    assert call(port, "/status", headers={"Host": f"rebound.example:{port}"}) == refused
    assert call(port, "/health", headers={"Host": "127.0.0.1"}) == refused
    assert call(port, paired("default") + "/notify", b'{"kind":"reply"}', {"Host": f"127.0.0.1.example:{port}"}) == refused
    assert server.received == []
    assert call(port, "/status", headers={"Host": f"LocalHost:{port}"})[0] == 200
    assert call(port, paired("default") + "/notify", b'{"kind":"reply"}', {"Host": f"localhost:{port}"})[1]["sent"] == 1
    server.close()


def test_an_endpoint_that_leads_back_to_the_relay_ends_there(port):
    """However it got registered (a proxy in front of the relay, a name that resolves to loopback):
    the notification must not send itself again."""
    target = store.check_target(Device().target("https://ntfy.example/upA"), allow_http=False)
    store.put("default", "phone-0001", dict(target, endpoint=f"http://127.0.0.1:{port}/p/default/notify"))
    relay_module.start()
    wait_listening(port)
    assert call(port, paired("default") + "/notify", b'{"kind":"reply"}') == (200, {"status": "failed", "devices": 1, "sent": 0})
    time.sleep(0.5)
    status = call(port, "/status")[1]
    assert (status["sent"], status["failed"], status["waiting"]) == (0, 1, 0)
    assert status["last"]["default"]["phone-0001"]["reason"] == "HTTP 403"
    assert sorted(store.devices("default")) == ["phone-0001"]  # a 403 is not a forgotten endpoint
    sent_by_a_relay = {"User-Agent": "talaria-notify/0.0.1"}
    assert call(port, paired("default") + "/notify", b'{"kind":"reply"}', sent_by_a_relay) == (403, {"status": "failed", "reason": "sent by a relay"})
    assert call(port, paired("default") + "/activity", b"{}", sent_by_a_relay)[0] == 403


def test_only_so_many_requests_are_handled_at_once(port, monkeypatch):
    monkeypatch.setattr(relay_module, "MAX_REQUESTS", 2)
    relay_module.start()
    wait_listening(port)
    silent = [socket.create_connection(("127.0.0.1", port)) for _ in range(2)]  # connected, saying nothing
    try:
        deadline = time.time() + 5
        while time.time() < deadline and (answer := call(port, "/health"))[0] != 503:
            time.sleep(0.05)
        assert answer == (503, {"status": "failed", "reason": "busy"})
    finally:
        for held in silent:
            held.close()
    deadline = time.time() + 5
    while time.time() < deadline and call(port, "/health")[0] != 200:
        time.sleep(0.05)
    assert call(port, "/health")[0] == 200


@pytest.mark.parametrize("opening", [b"", b"POST /p/default/token/notify HTTP/1.1\r\nHost: x\r\nContent-Length: 10\r\n\r\nab"])
def test_a_caller_that_stops_talking_is_let_go(port, monkeypatch, opening):
    monkeypatch.setattr(relay_module, "REQUEST_TIMEOUT_SECONDS", 0.2)
    monkeypatch.setattr(relay_module, "MAX_REQUESTS", 1)
    relay_module.start()
    wait_listening(port)
    with socket.create_connection(("127.0.0.1", port)) as stalled:
        stalled.settimeout(5)
        if opening:
            stalled.sendall(opening.replace(b"Host: x", b"Host: 127.0.0.1:%d" % port))
        assert stalled.recv(1024) == b""  # closed by the relay, with nothing said
        assert call(port, "/health")[0] == 200  # and its place is free again


def test_a_path_without_the_token_is_not_there(port):
    server, device = PushServer(), Device()
    store.put("default", "phone-0001", store.check_target(device.target(server.url("/upA")), allow_http=True))
    token = store.relay_token()
    relay_module.start()
    wait_listening(port)
    missing = (404, {"status": "not_found"})
    for path in ("/p/default/notify",                      # the address before there was a token
                 "/p/default/activity",
                 "/p/default//notify",
                 f"/p/default/{token[:-1]}/notify",
                 f"/p/default/{token}x/notify",
                 f"/p/default/{token.swapcase()}/notify",
                 f"/p/default/{'A' * len(token)}/notify",
                 "/p/default/caf%C3%A9/notify",
                 f"/p/default/{token[:-1]}/activity",
                 f"/p/{token}/default/notify",
                 f"/p/default/{token}",
                 f"/p/default/{token}/notify/more"):
        assert call(port, path, b'{"kind":"reply"}') == missing, path.replace(token, "<token>")
    assert server.received == []
    assert call(port, f"/p/default/{token}/notify", b'{"kind":"reply"}') == (200, {"status": "sent", "devices": 1, "sent": 1})
    assert call(port, f"/p/default/{token}/notify?x=1", b'{"kind":"reply"}')[1]["sent"] == 1
    assert device.open(server.received[0][2]) == b'{"kind":"reply"}'
    server.close()


def test_the_relay_answers_never_hold_the_token(port):
    server = PushServer()
    store.put("default", "phone-0001", store.check_target(Device().target(server.url("/upA")), allow_http=True))
    token = store.relay_token()
    relay_module.start()
    wait_listening(port)
    answers = [call(port, f"/p/default/{token}/notify", b'{"kind":"reply"}'), call(port, "/p/default/wrong/notify", b"{}"),
               call(port, "/status"), call(port, "/health")]
    assert token not in json.dumps(answers)
    server.close()


def test_a_token_that_cannot_be_read_closes_the_relay_without_stopping_it(port, monkeypatch, caplog):
    relay_module.start()
    wait_listening(port)
    path = paired() + "/notify"

    def unreadable():
        raise PermissionError("relay-token")
    monkeypatch.setattr(store, "relay_token", unreadable)
    assert call(port, path, b"{}")[0] == 404
    assert "PermissionError" in caplog.text and "relay-token" not in caplog.text
    assert call(port, "/health")[0] == 200
