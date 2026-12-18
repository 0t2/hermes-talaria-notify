"""The relay as the Hermes Mobile plugin meets it: over HTTP, on loopback."""
import json
import socket
import sys
import threading
import time
import urllib.error
import urllib.request

import pytest

from talaria_notify import relay as relay_module, store, webpush
from helpers import Device, PushServer
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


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


def status(port) -> dict:
    """The relay's full status, asked as the plugin's own parts ask."""
    return call(port, "/status", headers={"Authorization": f"Bearer {store.status_key()}"})[1]


def raw(port, request: bytes, *, then=None) -> bytes:
    """Everything the relay answers to these bytes, sent as they are."""
    with socket.create_connection(("127.0.0.1", port), timeout=5) as caller:
        caller.sendall(request.replace(b"Host: here", b"Host: 127.0.0.1:%d" % port))
        if then is not None:
            then(caller)
        answer = b""
        while chunk := caller.recv(4096):
            answer += chunk
    return answer


@pytest.fixture(autouse=True)
def http_endpoints(monkeypatch):
    monkeypatch.setenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", "1")  # the push server here has no TLS


def paired(agent="default") -> str:
    """The path of the address the agent's profile is paired with."""
    return f"/p/{agent}/{store.relay_token()}"


def at_rest(seconds=5) -> None:
    """Waits until the relay handles no request. A caller has its answer a moment before its
    place among the `MAX_REQUESTS` is given back, so a test that counts places waits for that
    before it takes one."""
    deadline = time.time() + seconds
    while time.time() < deadline and any("process_request_thread" in thread.name for thread in threading.enumerate()):
        time.sleep(0.005)


def wait_listening(port, seconds=5):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            answer = call(port, "/health")
        except OSError:
            time.sleep(0.05)
            continue
        at_rest()
        return answer
    raise AssertionError("the relay did not come up")


def answers_again(port, seconds=5) -> bool:
    """Whether the relay takes a request within `seconds`: a place that was held is free again.
    One answer settles it; asking once more at once could meet the place of the request before."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        if call(port, "/health")[0] == 200:
            return True
        time.sleep(0.05)
    return False


@pytest.fixture
def port(monkeypatch):
    port = free_port()
    monkeypatch.setenv("TALARIA_NOTIFY_PORT", str(port))
    yield port
    held = getattr(sys, relay_module._HOLDER, None)
    if held is not None:
        held.stop()
        delattr(sys, relay_module._HOLDER)


def test_activity_is_opt_in_and_separate_from_alerts(port):
    server, device = PushServer(), Device()
    try:
        for suffix, enabled in (("0001", False), ("0002", True), ("0003", "yes")):
            target = device.target(server.url("/up" + suffix))
            target.update(activity=enabled, kinds=["reply"])
            store.put("default", "phone-" + suffix, store.check_target(target, allow_http=True))
        relay_module.start()
        wait_listening(port)
        url = paired("default")
        body = b'{"v":1,"agents":[]}'
        assert call(port, url + "/activity", body)[1]["sent"] == 1
        path, headers, data = server.received[0]
        assert path == "/up0002"
        assert headers["ttl"] == "300" and headers["urgency"] == "low"
        opened = device.open(data)
        assert opened.startswith(b"talaria.activity.v1.") and opened.endswith(b"." + body)
        assert call(port, url + "/notify", opened)[1]["status"] == "ignored"
        assert call(port, url + "/activity", b"x" * webpush.MAX_PLAINTEXT_BYTES)[1]["status"] == "ignored"
        assert len(server.received) == 1
    finally:
        server.close()


def test_notify_reaches_the_device_and_other_paths_do_nothing(port):
    server, device = PushServer(), Device()
    store.put("default", "phone-0001", store.check_target(device.target(server.url("/upA")), allow_http=True))
    relay_module.start()
    assert wait_listening(port) == (200, {"status": "ok", "name": "talaria-notify", "version": relay_module.settings.VERSION,
                                          "build": relay_module.settings.BUILD})
    assert call(port, paired("default") + "/notify", b'{"kind":"reply"}') == (200, {"status": "sent", "devices": 1, "sent": 1})
    assert device.open(server.received[0][2]) == b'{"kind":"reply"}'
    assert call(port, paired("default") + "/activity", b"{}") == (200, {"status": "ignored"})
    assert call(port, paired("default") + "/devices/abc/wake", b"{}")[0] == 404
    assert call(port, f"/p/..%2Fx/{store.relay_token()}/notify", b"{}")[0] == 404
    assert call(port, "/notify", b"{}")[0] == 404
    assert call(port, paired("alice") + "/notify", b"{}")[1]["status"] == "failed"
    assert status(port)["last"]["default"]["phone-0001"]["ok"] is True
    assert len(server.received) == 1
    server.close()


@pytest.mark.parametrize("size", [webpush.MAX_PLAINTEXT_BYTES, webpush.MAX_PLAINTEXT_BYTES + 1])
def test_the_relay_applies_the_push_limit_to_utf8_bytes(port, size):
    server, device = PushServer(), Device()
    try:
        target = device.target(server.url("/phone"), kinds=["delivery"])
        store.put("default", "phone-0001", store.check_target(target, allow_http=True))
        relay_module.start()
        wait_listening(port)
        # Both messages fit by character count. Only the first fits after encoding.
        prefix = '{"kind": "delivery", "body": "通知'.encode()
        body = prefix + b"x" * (size - len(prefix) - 2) + b'"}'
        assert call(port, paired() + "/notify", body) == (200, {"status": "sent", "devices": 1, "sent": 1})
        (_, _, sealed), = server.received
        if size == webpush.MAX_PLAINTEXT_BYTES:
            assert len(sealed) == webpush.MAX_BODY_BYTES and device.open(sealed) == body
        else:
            assert json.loads(device.open(sealed)) == {"kind": "delivery", "trimmed": True}
    finally:
        server.close()


def test_the_largest_request_is_trimmed_and_one_extra_byte_is_refused(port):
    server, device = PushServer(), Device()
    try:
        store.put("default", "phone-0001", store.check_target(device.target(server.url("/upA")), allow_http=True))
        relay_module.start()
        wait_listening(port)
        body = b'{"kind":"reply"}'.ljust(relay_module.MAX_REQUEST_BYTES)
        assert call(port, paired() + "/notify", body)[1]["sent"] == 1
        assert call(port, paired() + "/notify", body + b" ")[0] == 413
        (_, _, sealed), = server.received
        assert json.loads(device.open(sealed)) == {"kind": "reply", "trimmed": True}
    finally:
        server.close()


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
    # However the page's name is left out or doubled, what is there decides.
    assert call(port, paired("default") + "/notify", b'{"kind":"reply"}', {"Origin": ""}) == refused
    for hosts in (b"Host: rebound.example\r\nHost: here", b"Host: here.\r\nHost: here"):
        answer = raw(port, b"POST " + paired().encode() + b"/notify HTTP/1.1\r\n" + hosts + b"\r\nContent-Length: 2\r\n\r\n{}")
        assert answer.startswith(b"HTTP/1.0 403 ")
    # A preflight is not answered in any way a browser takes for a yes.
    answer = raw(port, b"OPTIONS " + paired().encode() + b"/notify HTTP/1.1\r\nHost: here\r\nOrigin: https://example.com\r\n"
                       b"Access-Control-Request-Method: POST\r\n\r\n")
    assert answer.startswith(b"HTTP/1.0 501 ") and b"access-control" not in answer.lower()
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
    now = status(port)
    assert (now["sent"], now["failed"], now["waiting"]) == (0, 1, 0)
    assert now["last"]["default"]["phone-0001"]["reason"] == "HTTP 403"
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
    assert answers_again(port)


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
        assert answers_again(port)  # and its place is free again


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
               call(port, "/status"), call(port, "/health"), status(port)]
    assert token not in json.dumps(answers) and store.status_key() not in json.dumps(answers)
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


def test_a_request_a_proxy_passed_on_is_refused(port):
    """Behind a proxy every caller looks local, and the proxy may name this address as Host."""
    server = PushServer()
    store.put("default", "phone-0001", store.check_target(Device().target(server.url("/upA")), allow_http=True))
    relay_module.start()
    wait_listening(port)
    refused = (403, {"status": "failed", "reason": "not a local caller"})
    for header in ({"X-Forwarded-For": "203.0.113.9"}, {"x-forwarded-host": "hermes.example"}, {"X-Forwarded-Proto": "https"},
                   {"Forwarded": "for=203.0.113.9"}, {"Via": "1.1 proxy"}):
        assert call(port, paired() + "/notify", b'{"kind":"reply"}', header) == refused, header
        assert call(port, "/status", headers=dict(header, Authorization=f"Bearer {store.status_key()}")) == refused, header
        assert call(port, "/health", headers=header) == refused, header
    assert server.received == []
    server.close()


def test_how_the_pushes_went_is_told_only_to_the_plugin_itself(port):
    server = PushServer()
    store.put("default", "phone-0001", store.check_target(Device().target(server.url("/upA")), allow_http=True))
    relay_module.start()
    here = wait_listening(port)[1]
    assert call(port, paired() + "/notify", b'{"kind":"reply"}')[1]["sent"] == 1
    for headers in ({}, {"Authorization": "Bearer wrong"}, {"Authorization": f"Bearer {store.relay_token()}"},
                    {"Authorization": f"Basic {store.status_key()}"}, {"Authorization": "Bearer"}):
        assert call(port, "/status", headers=headers) == (200, here), headers  # that it is there, as /health says
    full = status(port)
    assert full["last"]["default"]["phone-0001"]["host"] == "127.0.0.1" and full["sent"] == 1 and full["pid"] > 0
    assert full["build"] == relay_module.settings.BUILD and full["protocol"] == 1
    server.close()


def test_a_body_without_its_length_is_not_forwarded_as_an_empty_one(port):
    server = PushServer()
    store.put("default", "phone-0001", store.check_target(Device().target(server.url("/upA")), allow_http=True))
    relay_module.start()
    wait_listening(port)
    post = b"POST " + paired().encode() + b"/notify HTTP/1.1\r\nHost: here\r\n"
    chunked = raw(port, post + b'Transfer-Encoding: chunked\r\n\r\n10\r\n{"kind":"reply"}\r\n0\r\n\r\n')
    assert chunked.startswith(b"HTTP/1.0 411 ") and b'"length required"' in chunked
    assert raw(port, post + b"\r\n").startswith(b"HTTP/1.0 411 ")
    # A caller that hangs up half-way gets no answer, and what it sent goes nowhere.
    assert raw(port, post + b'Content-Length: 16\r\n\r\n{"kind":', then=lambda caller: caller.shutdown(socket.SHUT_WR)) == b""
    assert server.received == []
    assert call(port, paired() + "/notify", b"")[1]["sent"] == 1  # an empty body that says it is empty passes
    server.close()


@pytest.mark.parametrize("at_once, slowly", [
    (b"", b"POST /p/default/token/notify HTTP/1.1\r\n"),            # cut off in its first line
    (b"GET /status HTTP/1.1\r\n", b"X-Padding: more\r\n" * 4),     # in its headers
    (b"POST /p/default/token/notify HTTP/1.1\r\nHost: here\r\nContent-Length: 40\r\n\r\n", b"x" * 40),  # in its body
])
def test_a_request_that_comes_a_byte_at_a_time_is_let_go(port, monkeypatch, at_once, slowly):
    """Each byte comes within the timeout of one read; the request as a whole has its own."""
    monkeypatch.setattr(relay_module, "REQUEST_TIMEOUT_SECONDS", 0.6)
    monkeypatch.setattr(relay_module, "MAX_REQUESTS", 1)
    relay_module.start()
    wait_listening(port)
    with socket.create_connection(("127.0.0.1", port)) as slow:
        slow.settimeout(5)
        started, said = time.monotonic(), b"?"
        try:
            slow.sendall(at_once.replace(b"Host: here", b"Host: 127.0.0.1:%d" % port))
            for byte in slowly:
                slow.sendall(bytes([byte]))
                time.sleep(0.2)
                if time.monotonic() - started > 1.5:
                    break
            said = slow.recv(1024)
        except ConnectionError:
            said = b""  # the relay hung up while more was being sent
        assert said == b"" and time.monotonic() - started < 4  # closed, with nothing said
    assert answers_again(port)  # its place is free again


def test_a_copy_told_to_stop_while_it_takes_the_port_lets_go_of_it(port, monkeypatch):
    relay = relay_module.Relay()
    real = relay_module.settings.port

    def stopped_meanwhile():
        relay.stop()  # after the listener saw it was not stopping, before it holds the port
        return real()
    monkeypatch.setattr(relay_module.settings, "port", stopped_meanwhile)
    thread = threading.Thread(target=relay.serve, daemon=True)
    thread.start()
    thread.join(5)
    assert not thread.is_alive() and relay._server is None
    monkeypatch.setattr(relay_module.settings, "port", real)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", port))  # nothing was left listening
    relay.stop()  # and asking again is harmless


def test_the_port_has_one_owner(port):
    relay_module.start()
    wait_listening(port)
    server = getattr(sys, relay_module._HOLDER)._server
    assert server.allow_reuse_port is False
    second = relay_module.Relay()
    thread = threading.Thread(target=second.serve, daemon=True)
    thread.start()
    time.sleep(0.6)
    assert second._server is None
    second.stop()
    thread.join(3)
    assert not thread.is_alive()


def test_a_stranger_on_the_port_is_said_once_in_the_log(port, monkeypatch, caplog):
    monkeypatch.setattr(relay_module, "RETRY_BIND_SECONDS", 0.05)
    monkeypatch.setattr(relay_module, "HANDOVER_TRIES", 1)

    class Stranger(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *args):
            pass

    stranger = ThreadingHTTPServer(("127.0.0.1", port), Stranger)
    threading.Thread(target=stranger.serve_forever, daemon=True).start()
    relay = relay_module.Relay()
    thread = threading.Thread(target=relay.serve, daemon=True)
    with caplog.at_level("WARNING", logger="talaria-notify"):
        thread.start()
        time.sleep(2)
    assert caplog.text.count("does not answer as this plugin's relay") == 1 and str(port) in caplog.text
    stranger.shutdown()
    stranger.server_close()
    assert wait_listening(port)[0] == 200  # and the port is taken as soon as it is free
    relay.stop()
    thread.join(3)


def test_another_copy_of_the_relay_on_the_port_is_no_stranger(port, monkeypatch, caplog):
    monkeypatch.setattr(relay_module, "RETRY_BIND_SECONDS", 0.05)
    monkeypatch.setattr(relay_module, "HANDOVER_TRIES", 1)
    relay_module.start()
    wait_listening(port)
    waiting = relay_module.Relay()
    thread = threading.Thread(target=waiting.serve, daemon=True)
    with caplog.at_level("WARNING", logger="talaria-notify"):
        thread.start()
        time.sleep(1)
    assert "does not answer" not in caplog.text
    waiting.stop()
    thread.join(3)
