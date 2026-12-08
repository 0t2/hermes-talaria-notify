import json
import time

import pytest

from talaria_notify import delivery, relay as relay_module, store, webpush
from helpers import Device, PushServer, RawServer


@pytest.fixture
def server():
    server = PushServer()
    yield server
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
    assert relay.deliver("default", NOTIFY) == {"status": "failed", "devices": 1, "sent": 0}
    assert server.received == []
    assert "allow_http_endpoints" in relay.status()["last"]["default"]["phone-0001"]["reason"]
    assert not delivery.send(Device().target("ftp://127.0.0.1/upA"), NOTIFY).ok  # whatever the file was made to say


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


def test_a_retry_does_not_wait_for_one_that_gets_no_answer(server, monkeypatch):
    monkeypatch.setattr(delivery, "TIMEOUT_SECONDS", 5)
    silent, results = RawServer(), []
    retrier = delivery.Retrier(lambda agent, device_id, target, result, final: results.append((device_id, result.ok)))
    assert retrier.add("default", "tablet-001", Device().target(silent.url("/silent")), NOTIFY)
    assert wait_for(lambda: silent.connections)  # that retry is on its way, and will hear nothing for 5 seconds
    started = time.monotonic()
    assert retrier.add("default", "phone-0001", Device().target(server.url("/upA")), NOTIFY)
    assert wait_for(lambda: ("phone-0001", True) in results, seconds=2)
    assert time.monotonic() - started < 2 and retrier.waiting() == 1
    silent.close()


def test_the_retries_that_wait_are_limited(monkeypatch):
    monkeypatch.setattr(delivery, "RETRY_DELAYS", (60, 60, 60))
    monkeypatch.setattr(delivery, "MAX_WAITING", 2)
    retrier, target = delivery.Retrier(lambda *args: None), Device().target("http://127.0.0.1:9/upA")
    assert retrier.add("default", "phone-0001", target, NOTIFY) and retrier.add("default", "phone-0002", target, NOTIFY)
    assert not retrier.add("default", "phone-0003", target, NOTIFY)
    assert retrier.waiting() == 2
    assert not delivery.Retrier(lambda *args: None).add("default", "phone-0001", target, NOTIFY, attempt=4)  # none left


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


def test_a_registration_that_failed_for_too_long_is_removed(server, monkeypatch):
    monkeypatch.setattr(store, "FORGET_AFTER_SECONDS", 0)
    register("default", "phone-0001", Device(), server.url("/dead"))
    server.answers["/dead"] = [403]
    relay = relay_module.Relay()
    relay.deliver("default", NOTIFY)
    assert store.devices("default") == {}
    assert relay.status()["last"]["default"]["phone-0001"]["removed"] is True
