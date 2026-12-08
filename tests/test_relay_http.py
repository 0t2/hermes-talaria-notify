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


def call(port, path, body=None):
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=body, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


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
    assert call(port, "/p/default/notify", b'{"kind":"reply"}') == (200, {"status": "sent", "devices": 1, "sent": 1})
    assert device.open(server.received[0][2]) == b'{"kind":"reply"}'
    assert call(port, "/p/default/activity", b"{}") == (200, {"status": "ignored"})
    assert call(port, "/p/default/devices/abc/wake", b"{}")[0] == 404
    assert call(port, "/p/..%2Fx/notify", b"{}")[0] == 404
    assert call(port, "/notify", b"{}")[0] == 404
    assert call(port, "/p/alice/notify", b"{}")[1]["status"] == "failed"
    assert call(port, "/status")[1]["last"]["default"]["phone-0001"]["ok"] is True
    assert len(server.received) == 1
    server.close()


def test_a_request_too_large_is_refused(port):
    relay_module.start()
    wait_listening(port)
    assert call(port, "/p/default/notify", b"x" * (relay_module.MAX_REQUEST_BYTES + 1))[0] == 413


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
