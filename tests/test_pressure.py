"""Offline resource checks. Run python -m pytest --no-skips -s tests/test_pressure.py for counts."""
import logging
from types import SimpleNamespace

import pytest

from talaria_notify import delivery, relay as relay_module, store
from helpers import Device


@pytest.fixture
def relay(caplog):
    # Do not let pytest retain a separate log record per synthetic failure.
    caplog.set_level(logging.ERROR, logger="talaria-notify")
    relay = relay_module.Relay()
    yield relay
    relay.stop()


def test_many_notifications_keep_one_result_per_device(relay, monkeypatch):
    target = Device().target("https://push.test/device")
    for device in range(16):
        store.put("default", f"device-{device:04d}", target)
    monkeypatch.setattr(store, "time", SimpleNamespace(time=lambda: 1800000000))
    monkeypatch.setattr(relay._sender, "send", lambda target, body: delivery.Result(True, "HTTP 201"))
    writes = 0
    write = store._write

    def count_write(path, text):
        nonlocal writes
        writes += 1
        write(path, text)

    monkeypatch.setattr(store, "_write", count_write)
    for n in range(256):
        result = relay.deliver("default", b'{"kind":"delivery"}')
        assert result["sent"] == 16
        if n % 16 == 0:
            assert len(relay.status()["last"]["default"]) == 16
    state = relay.status()
    assert (state["sent"], state["failed"], state["waiting"]) == (4096, 0, 0)
    assert len(relay._last) == writes == 16
    print(f"Healthy deliveries {state['sent']}, retained results {len(relay._last)}, registration writes {writes}")


def test_registration_churn_is_bounded_even_without_status_requests(relay, monkeypatch):
    target = Device().target("https://push.test/device")
    store.put("active", "phone-0001", target)
    monkeypatch.setattr(relay._sender, "send", lambda target, body: delivery.Result(True, "HTTP 201"))
    assert relay.deliver("active", b"{}")["sent"] == 1
    peak = 0
    # Each successful delivery already has a recent last_ok_at to avoid an extra disk sync.
    recent = dict(target, last_ok_at=int(store.time.time()))
    for n in range(2112):
        agent, device = f"p-{n % 63}", f"phone-{n:04d}"
        store.put(agent, device, recent)
        assert relay.deliver(agent, b"{}")["sent"] == 1
        assert store.remove(agent, device) == 0
        peak = max(peak, len(relay._last))
    assert peak <= 1056
    monkeypatch.setattr(relay._sender, "send", lambda target, body: delivery.Result(False, "HTTP 410", gone=True))
    for n in range(64):
        store.put("expired", f"device-{n:04d}", target)
        assert relay.deliver("expired", b"{}")["status"] == "failed"
        assert len(relay._removed) <= 32
    state = relay.status()
    assert state["sent"] == 2113 and state["failed"] == 64
    assert set(state["last"]) == {"active", "expired"}
    assert state["last"]["active"]["phone-0001"]["ok"]
    assert set(state["last"]["expired"]) == {f"device-{n:04d}" for n in range(32, 64)}
    assert len(relay._last) == 1 and len(relay._removed) == 32
    print(f"Manual removals 2112, peak results {peak}, active {len(relay._last)}, recent removals {len(relay._removed)}")


def test_full_retry_queue_keeps_only_trimmed_bodies_and_unloads_cleanly(relay, monkeypatch):
    store.put("default", "phone-0001", Device().target("https://push.test/device"))
    # No elapsed-time checks. The timer sleeps until stop wakes it.
    monkeypatch.setattr(delivery, "RETRY_DELAYS", (3600,))
    monkeypatch.setattr(relay._sender, "send", lambda target, body: delivery.Result(False, "HTTP 503", retry=True))
    for n in range(257):
        start = b'{"kind":"delivery","id":%d,"padding":"' % n
        body = start.ljust(relay_module.MAX_REQUEST_BYTES - 2, b"x") + b'"}'
        assert relay.deliver("default", body)["status"] == ("retrying" if n < 256 else "failed")
    state = relay.status()
    assert (state["waiting"], state["failed"]) == (256, 1)
    retrier = relay._retrier
    with retrier._wake:
        assert len(retrier._heap) == 256
        assert all(job[-1] == b'{"kind":"delivery","trimmed":true}' for job in retrier._heap)
        retained = sum(len(job[-1]) for job in retrier._heap)
    assert retained <= 9 * 1024
    relay.stop()
    assert retrier.waiting() == 0 and not retrier._heap
    print(f"Retries 256, input bytes {256 * len(body)}, queued body bytes {retained}, waiting after unload 0")
