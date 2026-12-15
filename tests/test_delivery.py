import builtins
import json
import selectors
import socket
import ssl
import threading
import time
from datetime import datetime, timedelta, timezone
from ipaddress import IPv4Address
from types import SimpleNamespace

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from talaria_notify import cli, delivery, relay as relay_module, store, webpush
from helpers import Device, PushServer, RawServer


@pytest.fixture
def server():
    server = PushServer()
    yield server
    server.close()


@pytest.fixture
def https_server(tmp_path, monkeypatch):
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Loopback test server")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder()
            .subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1)).not_valid_after(now + timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(IPv4Address("127.0.0.1"))]), critical=False)
            .sign(key, hashes.SHA256()))
    cert_file, key_file = tmp_path / "cert.pem", tmp_path / "key.pem"
    cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_file.write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert_file, key_file)
    monkeypatch.setattr(delivery.urllib.request, "getproxies", lambda: {})
    server = PushServer(context)
    yield server, cert_file
    server.close()


@pytest.fixture(autouse=True)
def quick_retries(monkeypatch):
    monkeypatch.setattr(delivery, "RETRY_DELAYS", (0.05, 0.05, 0.05))


@pytest.fixture(autouse=True)
def http_endpoints(monkeypatch):
    monkeypatch.setenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", "1")  # the push server here has no TLS


def register(agent, device_id, device, endpoint, **more):
    store.put(agent, device_id, store.check_target(device.target(endpoint, **more), allow_http=True))


def wait_for(condition, seconds=3):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if condition():
            return True
        time.sleep(0.02)
    return False


NOTIFY = json.dumps({"kind": "delivery", "title": "Hermes Agent", "hermes": {"session_id": "local-1", "sealed": {"data": "AAAA"}}}).encode()


def test_the_message_opens_with_the_device_keys_and_carries_the_push_headers(server):
    device = Device()
    result = delivery.send(device.target(server.url("/upA")), NOTIFY)
    assert result.ok and result.reason == "HTTP 201"
    path, headers, body = server.received[0]
    assert path == "/upA" and headers["content-encoding"] == "aes128gcm"
    assert headers["ttl"] == "86400" and headers["urgency"] == "high"
    assert headers["user-agent"] == f"talaria-notify/{delivery.VERSION}"  # what the relay knows its own sends by
    assert len(body) <= webpush.MAX_BODY_BYTES
    assert device.open(body) == NOTIFY


def test_a_trusted_https_server_receives_the_encrypted_push(https_server, monkeypatch):
    server, cert_file = https_server
    monkeypatch.setenv("SSL_CERT_FILE", str(cert_file))
    device = Device()
    result = delivery.send(device.target(server.url("/push")), NOTIFY)
    assert result.ok and result.reason == "HTTP 201"
    (path, headers, body), = server.received
    assert path == "/push" and headers["content-encoding"] == "aes128gcm"
    assert device.open(body) == NOTIFY


def test_an_untrusted_https_server_receives_no_push(https_server):
    server, _ = https_server
    result = delivery.send(Device().target(server.url("/push")), NOTIFY)
    assert not result.ok and result.retry
    assert not server.received


def test_every_device_of_the_agent_gets_it_and_other_agents_do_not(server):
    phone, tablet, other = Device(), Device(), Device()
    register("default", "phone-0001", phone, server.url("/phone"))
    register("default", "tablet-001", tablet, server.url("/tablet"))
    register("alice", "phone-0001", other, server.url("/alice"))
    answer = relay_module.Relay().deliver("default", NOTIFY)
    assert answer == {"status": "sent", "devices": 2, "sent": 2}
    assert sorted(server.paths()) == ["/phone", "/tablet"]
    opened = {path: body for path, _, body in server.received}
    assert phone.open(opened["/phone"]) == NOTIFY and tablet.open(opened["/tablet"]) == NOTIFY


def test_no_device_is_a_failure_the_connector_logs():
    answer = relay_module.Relay().deliver("default", NOTIFY)
    assert answer["status"] == "failed" and answer["devices"] == 0


def test_an_endpoint_the_server_forgot_is_removed(server):
    register("default", "phone-0001", Device(), server.url("/gone"))
    register("default", "tablet-001", Device(), server.url("/tablet"))
    server.answers["/gone"] = [410]
    relay = relay_module.Relay()
    assert relay.deliver("default", NOTIFY)["status"] == "sent"
    assert sorted(store.devices("default")) == ["tablet-001"]
    assert relay.status()["last"]["default"]["phone-0001"]["removed"] is True


def test_a_server_error_is_tried_again_in_the_background(server):
    register("default", "phone-0001", Device(), server.url("/flaky"))
    server.answers["/flaky"] = [503, 503]
    relay = relay_module.Relay()
    assert relay.deliver("default", NOTIFY)["status"] == "retrying"
    assert wait_for(lambda: relay.status()["last"]["default"]["phone-0001"]["ok"])
    assert server.paths() == ["/flaky"] * 3
    assert relay.status()["sent"] == 1 and relay.status()["failed"] == 0


@pytest.mark.parametrize("terminal_code", [410, 429, 507])
def test_only_the_final_retry_result_affects_a_registration(server, terminal_code):
    endpoint = server.url("/phone")
    register("default", "phone-0001", Device(), endpoint)
    store.note("default", "phone-0001", endpoint, False)
    before = store.devices("default")
    server.answers["/phone"] = [408, terminal_code]
    relay = relay_module.Relay()
    try:
        assert relay.deliver("default", NOTIFY)["status"] == "retrying"
        assert wait_for(lambda: relay.status()["failed"] == 1)
        state = relay.status()
        last = state["last"]["default"]["phone-0001"]
        assert state["waiting"] == 0 and not last["retrying"]
        assert last["reason"].startswith(f"HTTP {terminal_code}")
        assert last["removed"] == (terminal_code == 410)
        assert server.paths() == ["/phone", "/phone"]
        if terminal_code == 410:
            assert store.devices("default") == {}
        elif terminal_code == 429:
            assert store.devices("default") == before
        else:
            assert store.devices("default")["phone-0001"]["failures"] == 2
    finally:
        relay.stop()


def test_retries_stop_after_the_last_delay(server):
    register("default", "phone-0001", Device(), server.url("/down"))
    server.answers["/down"] = [500] * 10
    relay = relay_module.Relay()
    relay.deliver("default", NOTIFY)
    assert wait_for(lambda: relay.status()["failed"] == 1)
    time.sleep(0.2)
    assert len(server.received) == 1 + len(delivery.RETRY_DELAYS)
    assert sorted(store.devices("default")) == ["phone-0001"]  # a failing server does not unregister


def test_a_quota_answer_is_not_retried(server):
    register("default", "phone-0001", Device(), server.url("/full"))
    server.answers["/full"] = [429, 429]
    relay = relay_module.Relay()
    assert relay.deliver("default", NOTIFY)["status"] == "failed"
    time.sleep(0.3)
    assert len(server.received) == 1
    assert "limit" in relay.status()["last"]["default"]["phone-0001"]["reason"]


def test_a_redirect_is_not_followed(server):
    server.answers["/moved"] = [302]
    result = delivery.send(Device().target(server.url("/moved")), NOTIFY)
    assert not result.ok and server.paths() == ["/moved"]


def test_an_unreachable_server_is_worth_a_retry():
    result = delivery.send(Device().target("http://127.0.0.1:9/upA"), NOTIFY)
    assert not result.ok and result.retry and "127.0.0.1" not in result.reason


def test_a_device_gets_only_the_kinds_it_named(server):
    register("default", "phone-0001", Device(), server.url("/all"))
    register("default", "tablet-001", Device(), server.url("/reports"), kinds=["delivery"])
    relay = relay_module.Relay()
    relay.deliver("default", json.dumps({"kind": "reply"}).encode())
    assert server.paths() == ["/all"]
    relay.deliver("default", NOTIFY)
    assert sorted(server.paths()) == ["/all", "/all", "/reports"]
    relay.deliver("default", b"not json")  # an unexpected body goes to everyone
    assert len(server.received) == 5


def test_nothing_is_sent_when_no_device_wants_the_kind(server):
    register("default", "tablet-001", Device(), server.url("/reports"), kinds=["delivery"])
    assert relay_module.Relay().deliver("default", json.dumps({"kind": "reply"}).encode())["status"] == "skipped"
    assert server.received == []


def test_a_message_too_long_for_one_push_keeps_only_its_kind(server):
    device = Device()
    long = json.dumps({"kind": "delivery", "event_id": "e1", "hermes": {"session_id": "local-9", "source": "cron", "sealed": {"data": "A" * 6000}}}).encode()
    assert delivery.send(device.target(server.url("/upA")), long).ok
    body = server.received[0][2]
    assert len(body) <= webpush.MAX_BODY_BYTES
    assert json.loads(device.open(body)) == {"kind": "delivery", "trimmed": True}


@pytest.mark.parametrize("long", [
    b"x" * (webpush.MAX_PLAINTEXT_BYTES + 1),
    json.dumps(["a" * 6000]).encode(),
    json.dumps({"kind": 7, "pad": "a" * 6000}).encode(),
    json.dumps({"kind": "k" * 6000}).encode(),
    b"\xff" * 6000,
])
def test_a_long_message_that_names_no_kind_is_only_marked_trimmed(long):
    assert delivery.fit(long) == b'{"trimmed":true}'


def test_a_long_message_is_sent_trimmed_when_it_is_not_json(server):
    device = Device()
    assert delivery.send(device.target(server.url("/upA")), b"x" * 6000).ok
    assert json.loads(device.open(server.received[0][2])) == {"trimmed": True}


def test_the_largest_message_that_fits_is_sent_whole(server):
    device = Device()
    body = b"x" * webpush.MAX_PLAINTEXT_BYTES
    assert delivery.send(device.target(server.url("/upA")), body).ok
    assert len(server.received[0][2]) == webpush.MAX_BODY_BYTES and device.open(server.received[0][2]) == body


def test_a_device_that_answers_late_does_not_undo_the_others(server, monkeypatch):
    monkeypatch.setattr(relay_module, "FIRST_ATTEMPT_WAIT_SECONDS", 0.3)
    register("default", "phone-0001", Device(), server.url("/quick"))
    register("default", "tablet-001", Device(), server.url("/slow"))
    server.delays["/slow"] = 1
    relay = relay_module.Relay()
    assert relay.deliver("default", NOTIFY) == {"status": "sent", "devices": 2, "sent": 1}
    assert relay.status()["last"]["default"]["phone-0001"]["ok"] is True
    assert "tablet-001" not in relay.status()["last"]["default"]
    # The late one was not given up on: it is noted when it ends.
    assert wait_for(lambda: relay.status()["last"]["default"].get("tablet-001", {}).get("ok"))
    assert relay.status()["sent"] == 2


def test_only_late_devices_is_a_failure_for_now(server, monkeypatch):
    monkeypatch.setattr(relay_module, "FIRST_ATTEMPT_WAIT_SECONDS", 0.1)
    register("default", "tablet-001", Device(), server.url("/slow"))
    server.delays["/slow"] = 0.5
    relay = relay_module.Relay()
    assert relay.deliver("default", NOTIFY) == {"status": "failed", "devices": 1, "sent": 0}
    assert wait_for(lambda: relay.status()["sent"] == 1)


def test_sends_beyond_what_may_wait_are_dropped_and_said_so(server, monkeypatch):
    monkeypatch.setattr(relay_module, "MAX_SENDS", 1)
    register("default", "phone-0001", Device(), server.url("/phone"))
    register("default", "tablet-001", Device(), server.url("/tablet"))
    relay = relay_module.Relay()
    assert relay.deliver("default", NOTIFY) == {"status": "sent", "devices": 2, "sent": 1}
    assert len(server.received) == 1
    reasons = sorted(last["reason"] for last in relay.status()["last"]["default"].values())
    assert reasons == ["HTTP 201", "too many sends are waiting"]
    assert relay.deliver("default", NOTIFY)["sent"] == 1  # the room is given back


def test_one_set_of_threads_serves_every_notification(server):
    for n in range(4):
        register("default", f"device-{n:04d}", Device(), server.url(f"/up{n}"))
    relay = relay_module.Relay()
    for _ in range(5):
        assert relay.deliver("default", NOTIFY)["sent"] == 4
    assert len(relay._pool._threads) <= relay_module.SEND_WORKERS


def test_status_never_holds_an_endpoint_or_a_key(server):
    device = Device()
    register("default", "phone-0001", device, server.url("/secret-topic"))
    relay = relay_module.Relay()
    relay.deliver("default", NOTIFY)
    text = json.dumps(relay.status())
    assert "secret-topic" not in text and device.target("x")["auth"] not in text
    assert relay.status()["last"]["default"]["phone-0001"]["host"] == "127.0.0.1"


def test_an_http_endpoint_is_not_sent_to_once_the_switch_is_off(server, monkeypatch):
    register("default", "phone-0001", Device(), server.url("/upA"))
    monkeypatch.setenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", "0")
    relay = relay_module.Relay()
    for _ in range(store.QUIET_AFTER_FAILURES + 1):
        assert relay.deliver("default", NOTIFY) == {"status": "failed", "devices": 1, "sent": 0}
    assert server.received == []
    assert "allow_http_endpoints" in relay.status()["last"]["default"]["phone-0001"]["reason"]
    assert "failures" not in store.devices("default")["phone-0001"]
    assert not delivery.send(Device().target("ftp://127.0.0.1/upA"), NOTIFY).ok  # whatever the file was made to say


@pytest.mark.parametrize("problem", ["http_disabled", "cryptography_missing"])
def test_a_local_problem_cannot_age_out_a_registration(server, monkeypatch, capsys, problem):
    endpoint = server.url("/push")
    register("default", "phone-0001", Device(), endpoint)
    store.note("default", "phone-0001", endpoint, ok=False)
    previous = store.devices("default")
    monkeypatch.setattr(store, "FORGET_AFTER_SECONDS", 0)
    if problem == "http_disabled":
        monkeypatch.setenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", "0")
        reason = "allow_http_endpoints is off"
    else:
        original = builtins.__import__

        def missing(name, *args, **kwargs):
            if name.split(".")[0] == "cryptography":
                raise ModuleNotFoundError
            return original(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", missing)
        reason = "could not encrypt (ModuleNotFoundError)"

    relay = relay_module.Relay()
    assert relay.deliver("default", NOTIFY)["status"] == "failed"
    assert store.devices("default") == previous and not server.received
    assert reason in relay.status()["last"]["default"]["phone-0001"]["reason"]
    monkeypatch.setattr(cli, "ask_relay", lambda: dict(relay.status(), pid=1))
    assert cli.doctor(True) == (problem == "cryptography_missing")
    assert reason in capsys.readouterr().out


def test_an_attempt_ends_after_its_time_however_slowly_the_answer_comes(monkeypatch):
    """The timeout of one read starts again with every byte; the attempt as a whole has one too."""
    monkeypatch.setattr(delivery, "TIMEOUT_SECONDS", 0.6)

    def a_byte_at_a_time(connection):
        try:
            for byte in b"HTTP/1.1 201 Created\r\nContent-Length: 0\r\n\r\n":
                time.sleep(0.2)
                connection.sendall(bytes([byte]))
        except OSError:
            pass

    slow = RawServer(a_byte_at_a_time)
    started = time.monotonic()
    result = delivery.send(Device().target(slow.url("/upA")), NOTIFY)
    assert time.monotonic() - started < 3
    assert (result.ok, result.reason, result.retry) == (False, "TimeoutError", True)
    slow.close()


@pytest.mark.parametrize("silent_addresses", [1, 3])
def test_a_silent_address_leaves_time_for_the_next_address(server, monkeypatch, silent_addresses):
    monkeypatch.setattr(delivery, "TIMEOUT_SECONDS", 0.6)
    dead = ("192.0.2.1", server.port)  # simulated below, so no packet leaves this machine
    live = ("127.0.0.1", server.port)

    class Socket(socket.socket):
        silent = False

        def connect(self, address):
            if address != dead:
                return super().connect(address)
            self.silent = True
            if self.gettimeout() == 0:
                raise BlockingIOError
            time.sleep(self.gettimeout())
            raise TimeoutError

    class Selector(selectors.DefaultSelector):
        def select(self, timeout):
            if any(key.fileobj.silent for key in self.get_map().values()):
                time.sleep(timeout)
                return []
            return super().select(timeout)

    def resolve(host, port, *args):
        assert host == "push.example"
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", address)
                for address in [dead] * silent_addresses + [live]]

    monkeypatch.setattr(socket, "socket", Socket)
    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    monkeypatch.setattr(selectors, "DefaultSelector", Selector)
    monkeypatch.setattr(delivery.urllib.request, "getproxies", lambda: {})
    started = time.monotonic()
    result = delivery.send(Device().target(f"http://push.example:{server.port}/push"), NOTIFY)
    elapsed = time.monotonic() - started
    assert result.ok and len(server.received) == 1
    assert elapsed < 0.8


def test_name_resolution_uses_the_attempt_deadline(server, monkeypatch):
    monkeypatch.setattr(delivery, "TIMEOUT_SECONDS", 0.2)
    monkeypatch.setattr(delivery.urllib.request, "getproxies", lambda: {})
    release, finished = threading.Event(), threading.Event()

    def resolve(host, port, *args):
        release.wait(1.5)
        finished.set()
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", server.port))]

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    try:
        started = time.monotonic()
        result = delivery.send(Device().target(f"http://push.example:{server.port}/push"), NOTIFY)
        assert time.monotonic() - started < 0.7
        assert not finished.is_set() and not server.received
        assert (result.ok, result.reason, result.retry) == (False, "TimeoutError", True)
    finally:
        release.set()
        assert finished.wait(1)


def test_a_full_lookup_pool_is_retried_without_counting_against_the_device(server, monkeypatch):
    slots = threading.BoundedSemaphore(1)
    assert slots.acquire(blocking=False)
    monkeypatch.setattr(delivery, "_LOOKUPS", slots)
    register("default", "phone-0001", Device(), server.url("/push"))
    previous = store.devices("default")
    relay = relay_module.Relay()
    try:
        assert relay.deliver("default", NOTIFY) == {"status": "retrying", "devices": 1, "sent": 0}
        assert wait_for(lambda: relay.status()["failed"] == 1)
        last = relay.status()["last"]["default"]["phone-0001"]
        assert last["reason"] == "too many name lookups are in progress" and not last["retrying"]
        assert store.devices("default") == previous and not server.received
    finally:
        relay.stop()
        slots.release()


def test_the_tls_handshake_uses_the_time_left_after_resolution(monkeypatch):
    monkeypatch.setattr(delivery, "TIMEOUT_SECONDS", 0.7)
    monkeypatch.setattr(delivery.urllib.request, "getproxies", lambda: {})
    hello, release = threading.Event(), threading.Event()

    def silent_handshake(connection):
        with connection:
            if connection.recv(4096):
                hello.set()
                release.wait(2)

    server = RawServer(silent_handshake)

    def resolve(host, port, *args):
        time.sleep(0.45)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", server.port))]

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    try:
        started = time.monotonic()
        result = delivery.send(Device().target(f"https://push.example:{server.port}/push"), NOTIFY)
        assert time.monotonic() - started < 1 and hello.is_set()
        assert (result.ok, result.reason, result.retry) == (False, "TimeoutError", True)
    finally:
        release.set()
        server.close()


def test_stopping_interrupts_active_sends_and_drops_queued_work(monkeypatch):
    monkeypatch.setattr(delivery, "TIMEOUT_SECONDS", 5)
    monkeypatch.setattr(delivery, "RETRY_DELAYS", (0,))
    monkeypatch.setattr(delivery, "RETRY_WORKERS", 1)
    monkeypatch.setattr(relay_module, "SEND_WORKERS", 1)
    closed = []

    def no_answer(connection):
        with connection:
            while connection.recv(4096):
                pass
        closed.append(connection)

    server = RawServer(no_answer)
    relay = relay_module.Relay()
    try:
        before = set(threading.enumerate())
        for device_id in ("phone-0001", "tablet-001"):
            register("default", device_id, Device(), server.url("/push"))
            target = store.devices("default")[device_id]
            assert relay._retrier.add("default", device_id, target, NOTIFY)
        answers = []
        caller = threading.Thread(target=lambda: answers.append(relay.deliver("default", NOTIFY)), daemon=True)
        caller.start()
        assert wait_for(lambda: len(server.connections) == 2)
        workers = {thread for thread in threading.enumerate()
                   if thread not in before and thread.name in ("talaria-notify-send", "talaria-notify-retry")}
        relay.stop()
        caller.join(1)
        assert answers == [{"status": "failed", "devices": 2, "sent": 0}]
        assert wait_for(lambda: len(closed) == 2 and not any(t.is_alive() for t in workers), seconds=1)
        assert len(server.connections) == 2 and relay.status()["waiting"] == 0
        assert all("failures" not in target for target in store.devices("default").values())
    finally:
        relay.stop()
        server.close()


def test_a_retry_does_not_wait_for_one_that_gets_no_answer(server, monkeypatch):
    monkeypatch.setattr(delivery, "TIMEOUT_SECONDS", 5)
    silent, results = RawServer(), []
    retrier = delivery.Retrier(lambda agent, device_id, target, result, final: results.append((device_id, result.ok)))
    register("default", "tablet-001", Device(), silent.url("/silent"))
    register("default", "phone-0001", Device(), server.url("/upA"))
    targets = store.devices("default")
    assert retrier.add("default", "tablet-001", targets["tablet-001"], NOTIFY)
    assert wait_for(lambda: silent.connections)  # that retry is on its way, and will hear nothing for 5 seconds
    started = time.monotonic()
    assert retrier.add("default", "phone-0001", targets["phone-0001"], NOTIFY)
    assert wait_for(lambda: ("phone-0001", True) in results, seconds=2)
    assert time.monotonic() - started < 2 and retrier.waiting() == 1
    silent.close()
    retrier.stop()


def test_the_retries_that_wait_are_limited(monkeypatch):
    monkeypatch.setattr(delivery, "RETRY_DELAYS", (60, 60, 60))
    monkeypatch.setattr(delivery, "MAX_WAITING", 2)
    retrier, target = delivery.Retrier(lambda *args: None), Device().target("http://127.0.0.1:9/upA")
    assert retrier.add("default", "phone-0001", target, NOTIFY) and retrier.add("default", "phone-0002", target, NOTIFY)
    assert not retrier.add("default", "phone-0003", target, NOTIFY)
    assert retrier.waiting() == 2
    assert not delivery.Retrier(lambda *args: None).add("default", "phone-0001", target, NOTIFY, attempt=4)  # none left


def test_an_active_retry_holds_its_slot_until_it_finishes(server, monkeypatch):
    monkeypatch.setattr(delivery, "MAX_WAITING", 1)
    register("alice", "phone-0001", Device(), server.url("/first"))
    register("bob", "phone-0002", Device(), server.url("/second"))
    server.answers["/first"] = [503, 201]
    server.answers["/second"] = [503, 503, 201]
    relay = relay_module.Relay()
    started, resume = threading.Event(), threading.Event()
    send = relay._retrier._sender.send

    def hold_retry(target, body):
        started.set()
        resume.wait(5)
        return send(target, body)

    monkeypatch.setattr(relay._retrier._sender, "send", hold_retry)
    try:
        assert relay.deliver("alice", NOTIFY)["status"] == "retrying"
        assert started.wait(2) and relay.status()["waiting"] == 1
        assert relay.deliver("bob", NOTIFY)["status"] == "failed"
        assert store.devices("bob")["phone-0002"]["failures"] == 1
        resume.set()
        assert wait_for(lambda: relay.status()["sent"] == 1)
        assert relay.deliver("bob", NOTIFY)["status"] == "retrying"
        assert wait_for(lambda: relay.status()["sent"] == 2)
        assert relay.status()["waiting"] == 0 and relay.status()["failed"] == 1
        assert "failures" not in store.devices("bob")["phone-0002"]
        assert server.paths() == ["/first", "/second", "/first", "/second", "/second"]
    finally:
        resume.set()
        relay.stop()


def test_a_full_retry_queue_makes_the_first_failure_the_last(server, monkeypatch):
    monkeypatch.setattr(delivery, "MAX_WAITING", 0)
    register("default", "phone-0001", Device(), server.url("/flaky"))
    server.answers["/flaky"] = [503]
    relay = relay_module.Relay()
    assert relay.deliver("default", NOTIFY)["status"] == "failed"
    assert relay.status()["failed"] == 1 and relay.status()["last"]["default"]["phone-0001"]["retrying"] is False
    time.sleep(0.3)
    assert len(server.received) == 1


def test_a_topic_without_a_subscriber_is_not_asked_again_at_once(server):
    """ntfy's 507 for a UnifiedPush topic nobody listens to now: not a reason to forget the device."""
    register("default", "phone-0001", Device(), server.url("/nobody"))
    server.answers["/nobody"] = [507, 507]
    relay = relay_module.Relay()
    assert relay.deliver("default", NOTIFY)["status"] == "failed"
    time.sleep(0.3)
    assert len(server.received) == 1
    assert store.devices("default")["phone-0001"]["failures"] == 1


def test_a_quota_answer_says_nothing_about_the_device(server):
    register("default", "phone-0001", Device(), server.url("/full"))
    server.answers["/full"] = [429]
    relay_module.Relay().deliver("default", NOTIFY)
    assert "failures" not in store.devices("default")["phone-0001"]


def test_a_device_that_keeps_failing_is_tried_once_in_a_while_until_it_answers(server, monkeypatch):
    monkeypatch.setattr(store, "QUIET_AFTER_FAILURES", 2)
    register("default", "phone-0001", Device(), server.url("/phone"))
    register("default", "tablet-001", Device(), server.url("/tablet"))
    server.answers["/tablet"] = [403, 403]
    relay = relay_module.Relay()
    for _ in range(2):
        assert relay.deliver("default", NOTIFY) == {"status": "sent", "devices": 2, "sent": 1}
    tablet = store.devices("default")["tablet-001"]
    assert tablet["failures"] == 2 and tablet["failing_since"] <= tablet["failed_at"] and store.resting(tablet)
    assert "failures" not in store.devices("default")["phone-0001"]

    # Left out for now: the others still get theirs, and the answer still counts it.
    assert relay.deliver("default", NOTIFY) == {"status": "sent", "devices": 2, "sent": 1}
    assert server.paths().count("/tablet") == 2
    store.remove("default", "phone-0001")
    answer = relay.deliver("default", NOTIFY)
    assert answer["status"] == "failed" and "tried again later" in answer["reason"] and server.paths().count("/tablet") == 2

    # Its turn has come: one attempt, and no retries while it is failing.
    monkeypatch.setattr(store, "PROBE_SECONDS", 0)
    server.answers["/tablet"] = [503]
    assert relay.deliver("default", NOTIFY) == {"status": "failed", "devices": 1, "sent": 0}
    time.sleep(0.3)
    assert server.paths().count("/tablet") == 3 and store.devices("default")["tablet-001"]["failures"] == 3

    # It answers again: back to normal.
    assert relay.deliver("default", NOTIFY)["status"] == "sent"
    tablet = store.devices("default")["tablet-001"]
    assert "failures" not in tablet and "failing_since" not in tablet and tablet["last_ok_at"] > 0
    assert not store.failing(tablet)


def test_a_failed_probe_restarts_the_quiet_period_and_success_restores_retries(server, monkeypatch):
    now = 1_800_000_000
    monkeypatch.setattr(store, "time", SimpleNamespace(time=lambda: now))
    endpoint = server.url("/phone")
    register("default", "phone-0001", Device(), endpoint)
    for _ in range(store.QUIET_AFTER_FAILURES):
        store.note("default", "phone-0001", endpoint, False)
    server.answers["/phone"] = [503, 201, 503, 201]
    relay = relay_module.Relay()
    try:
        for expected in ("failed", "sent"):
            now += store.PROBE_SECONDS - 1
            assert "tried again later" in relay.deliver("default", NOTIFY)["reason"]
            now += 1
            assert relay.deliver("default", NOTIFY)["status"] == expected
            assert relay.status()["waiting"] == 0
        assert server.paths() == ["/phone", "/phone"]
        assert relay.deliver("default", NOTIFY)["status"] == "retrying"
        assert wait_for(lambda: relay.status()["sent"] == 2)
        assert server.paths() == ["/phone"] * 4
        assert "failures" not in store.devices("default")["phone-0001"]
    finally:
        relay.stop()


def test_a_registration_that_failed_for_too_long_is_removed(server, monkeypatch):
    monkeypatch.setattr(store, "FORGET_AFTER_SECONDS", 0)
    register("default", "phone-0001", Device(), server.url("/dead"))
    server.answers["/dead"] = [403]
    relay = relay_module.Relay()
    relay.deliver("default", NOTIFY)
    assert store.devices("default") == {}
    assert relay.status()["last"]["default"]["phone-0001"]["removed"] is True


def test_oversized_messages_are_trimmed_once_before_sends_and_retries(server, monkeypatch):
    phone, tablet = Device(), Device()
    register("default", "phone-0001", phone, server.url("/phone"), kinds=["delivery"])
    register("default", "tablet-001", tablet, server.url("/tablet"))
    register("default", "other-0001", Device(), server.url("/other"), kinds=["reply"])
    server.answers["/phone"] = [503, 503]
    relay = relay_module.Relay()
    parsed, queued = [], []
    read_kind, add = delivery.kind_of, relay._retrier.add

    def count(body):
        parsed.append(len(body))
        return read_kind(body)

    def record(agent, device_id, target, body, attempt=1):
        queued.append(body)
        return add(agent, device_id, target, body, attempt)

    monkeypatch.setattr(delivery, "kind_of", count)
    monkeypatch.setattr(relay._retrier, "add", record)
    body = json.dumps({"kind": "delivery", "pad": "x" * 60000}).encode()
    try:
        assert relay.deliver("default", body)["devices"] == 2
        assert wait_for(lambda: relay.status()["sent"] == 2)
        assert parsed == [len(body)]
        assert len(queued) == 2 and queued[0] == queued[1]
        assert json.loads(queued[0]) == {"kind": "delivery", "trimmed": True}
        assert sorted(server.paths()) == ["/phone", "/phone", "/phone", "/tablet"]
        assert len({sealed for _, _, sealed in server.received}) == 4
        for path, _, sealed in server.received:
            assert (phone if path == "/phone" else tablet).open(sealed) == queued[0]
    finally:
        relay.stop()


def test_oversized_kind_still_filters_before_it_is_left_out(server):
    register("default", "phone-0001", Device(), server.url("/phone"), kinds=["delivery"])
    body = json.dumps({"kind": "k" * 6000}).encode()
    assert relay_module.Relay().deliver("default", body)["status"] == "skipped"
    assert not server.received


def test_a_device_due_for_a_probe_gets_just_one_while_other_devices_get_each_push(monkeypatch):
    monkeypatch.setattr(store, "QUIET_AFTER_FAILURES", 1)
    monkeypatch.setattr(store, "PROBE_SECONDS", 0)
    monkeypatch.setattr(relay_module, "MAX_SENDS", 3)
    phone, tablet = "https://push.example/phone", "https://push.example/tablet"
    register("default", "phone-0001", Device(), phone)
    register("default", "tablet-001", Device(), tablet)
    store.note("default", "tablet-001", tablet, False)
    started, finish = threading.Event(), threading.Event()
    calls, answers = [], []
    relay = relay_module.Relay()

    def send(target, body):
        calls.append(target["endpoint"])
        if target["endpoint"] == tablet and not started.is_set():
            started.set()
            finish.wait(5)
            return delivery.Result(False, "HTTP 503", retry=True)
        return delivery.Result(True, "HTTP 201")

    monkeypatch.setattr(relay._sender, "send", send)
    first = threading.Thread(target=lambda: answers.append(relay.deliver("default", NOTIFY)), daemon=True)
    first.start()
    try:
        assert started.wait(2)
        for _ in range(4):
            assert relay.deliver("default", NOTIFY) == {"status": "sent", "devices": 2, "sent": 1}
        assert calls.count(tablet) == 1
        # A device can have the same ID and endpoint in two profiles. Only one is busy.
        register("other", "tablet-001", Device(), tablet)
        store.note("other", "tablet-001", tablet, False)
        assert relay.deliver("other", NOTIFY)["sent"] == 1
        assert not store.failing(store.devices("other")["tablet-001"])
        finish.set()
        first.join(2)
        assert answers == [{"status": "sent", "devices": 2, "sent": 1}]
        assert calls.count(phone) == 5 and relay.status()["waiting"] == 0
        assert store.devices("default")["tablet-001"]["failures"] == 2
        # The reservation is gone. The next probe succeeds and normal delivery resumes.
        assert relay.deliver("default", NOTIFY)["sent"] == 2
        assert not store.failing(store.devices("default")["tablet-001"])
    finally:
        finish.set()
        first.join(2)
        relay.stop()


@pytest.mark.parametrize("change", ["remove", "replace", "rest", "recover", "rest again"])
def test_a_queued_first_attempt_checks_the_current_registration_and_quiet_period(change, monkeypatch):
    now = 1800000000
    monkeypatch.setattr(store, "time", SimpleNamespace(time=lambda: now))
    monkeypatch.setattr(store, "QUIET_AFTER_FAILURES", 1)
    monkeypatch.setattr(relay_module, "SEND_WORKERS", 1)
    monkeypatch.setattr(relay_module, "FIRST_ATTEMPT_WAIT_SECONDS", 0)
    endpoint = "https://push.example/phone"
    device = Device().target(endpoint)
    store.put("default", "phone-0001", device)
    if change in ("recover", "rest again"):
        store.note("default", "phone-0001", endpoint, False)
        now += store.PROBE_SECONDS
    original = store.devices("default")["phone-0001"]
    relay = relay_module.Relay()
    calls, resume = [], threading.Event()
    monkeypatch.setattr(relay._sender, "send", lambda *args: calls.append(1) or delivery.Result(True, "HTTP 201"))
    relay._pool.submit(resume.wait, 5)
    try:
        assert relay.deliver("default", NOTIFY)["sent"] == 0
        assert bool(relay._probing) == (change in ("recover", "rest again"))
        if change == "remove":
            store.remove("default", "phone-0001")
        elif change == "replace":
            # Same endpoint, keys and registration time, but a new registration.
            store.put("default", "phone-0001", device)
        else:
            # A successful dashboard test clears failures without replacing the registration.
            store.note("default", "phone-0001", endpoint, change == "recover", target=original)
        resume.set()
        relay._pool.submit(lambda: None).result(timeout=2)
        assert calls == ([1] if change == "recover" else [])
        assert not relay._probing
        assert relay.status()["waiting"] == 0
    finally:
        resume.set()
        relay.stop()


@pytest.mark.parametrize("change", ["stop", "register", "unreadable", "send error"])
def test_a_queued_probe_releases_its_reservation_even_if_it_cannot_finish(change, monkeypatch, caplog):
    monkeypatch.setattr(store, "QUIET_AFTER_FAILURES", 1)
    monkeypatch.setattr(store, "PROBE_SECONDS", 0)
    monkeypatch.setattr(relay_module, "SEND_WORKERS", 1)
    monkeypatch.setattr(relay_module, "MAX_SENDS", 1)
    endpoint = "https://push.example/phone"
    register("default", "phone-0001", Device(), endpoint)
    store.note("default", "phone-0001", endpoint, False)
    relay = relay_module.Relay()
    calls, resume = [], threading.Event()

    def send(target, body):
        calls.append(target)
        if change == "send error" and len(calls) == 1:
            raise OSError
        return delivery.Result(True, "HTTP 201")

    def unreadable(revision):
        raise store.Unreadable

    monkeypatch.setattr(relay._sender, "send", send)
    # Hold the sole worker so the caller times out while the probe is still queued.
    relay._pool.submit(resume.wait, 5)
    try:
        with monkeypatch.context() as queued:
            queued.setattr(relay_module, "FIRST_ATTEMPT_WAIT_SECONDS", 0)
            assert relay.deliver("default", NOTIFY)["sent"] == 0
            assert relay._probing == {("default", "phone-0001")}
            if change == "stop":
                relay.stop()
            else:
                if change == "register":
                    # Even the same endpoint can now have new keys.
                    register("default", "phone-0001", Device(), endpoint)
                elif change == "unreadable":
                    queued.setattr(store, "registrations", unreadable)
                resume.set()
                relay._pool.submit(lambda: None).result(timeout=2)  # all earlier work is done
        assert not relay._probing
        assert relay._room.acquire(blocking=False)
        relay._room.release()
        assert len(calls) == (1 if change == "send error" else 0)
        if change == "unreadable":
            assert "could not check the registration" in caplog.text
        current = store.devices("default")["phone-0001"]
        assert current.get("failures", 0) == (0 if change == "register" else 1)
        if change != "stop":
            assert relay.deliver("default", NOTIFY)["sent"] == 1
            assert calls[-1] == current
    finally:
        resume.set()
        relay.stop()
