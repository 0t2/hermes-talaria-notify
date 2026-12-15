"""The relay, dashboard and new registrations can all live in different processes."""
import json
import logging
import threading

import pytest

from talaria_notify import delivery, relay as relay_module, store
from helpers import Device

OK = delivery.Result(True, "HTTP 201")
GONE = delivery.Result(False, "HTTP 410", gone=True)
PHONE = "phone-0001"


@pytest.fixture
def relay():
    relay = relay_module.Relay()
    yield relay
    relay.stop()


def register(agent="default", device=PHONE):
    store.put(agent, device, Device().target("https://push.test/private-path"))
    return store.devices(agent)[device]


def test_status_copies_each_level_without_serializing_or_rereading_unchanged_registrations(
        relay, monkeypatch, caplog):
    target = register()
    register("other")
    caplog.set_level(logging.INFO, logger="talaria-notify")
    monkeypatch.setattr(relay._sender, "send", lambda target, body: OK if body == b"{}" else GONE)
    relay.deliver("default", b"{}")
    relay.deliver("other", b'{"title":"private-message"}')
    monkeypatch.setattr(relay_module, "json", None)
    first = relay.status()
    output = json.dumps(first) + caplog.text
    for private in ("private-path", "private-message", target["auth"], target["p256dh"], str(target["registration"])):
        assert private not in output
    monkeypatch.setattr(store, "_read", lambda path: pytest.fail("unchanged file was read again"))
    first["last"]["default"][PHONE]["ok"] = False
    first["last"]["other"][PHONE]["reason"] = "changed"
    first["last"]["default"].clear()
    first["last"].clear()
    again = relay.status()
    assert again["last"]["default"][PHONE]["ok"]
    assert again["last"]["other"][PHONE]["reason"] == "HTTP 410"
    assert (again["sent"], again["failed"]) == (1, 1)


@pytest.mark.parametrize("late", [OK, GONE, delivery.Result(False, "HTTP 403")], ids=["success", "gone", "failure"])
def test_late_results_cannot_change_a_replacement_at_the_same_address(relay, monkeypatch, late):
    monkeypatch.setattr(store.time, "time", lambda: 1800000000)
    original = register()
    relay._note("default", PHONE, original, OK, final=True)
    replacement = register()
    assert relay.status()["last"] == {}
    relay._note("default", PHONE, replacement, delivery.Result(False, "HTTP 507"), final=True)
    before = store.devices("default")
    relay._note("default", PHONE, original, late, final=True)
    assert store.devices("default") == before
    assert relay.status()["last"]["default"][PHONE]["reason"] == "HTTP 507"


def test_removals_have_a_separate_budget_and_profiles_keep_their_own_results(relay, monkeypatch):
    monkeypatch.setattr(relay_module, "MAX_REMOVED", 2)
    relay._note("active", PHONE, register("active"), OK, final=True)
    for agent in ("first", "second", "third"):
        relay._note(agent, PHONE, register(agent), GONE, final=True)
    last = relay.status()["last"]
    assert set(last) == {"active", "second", "third"}
    assert last["active"][PHONE]["ok"]
    assert all(last[agent][PHONE]["removed"] for agent in ("second", "third"))
    register("second")
    store.remove("active", PHONE)
    assert set(relay.status()["last"]) == {"third"}
    assert not relay._last and len(relay._removed) == 1


def test_an_unreadable_store_does_not_discard_history(relay, data_dir, caplog):
    relay._note("default", PHONE, register(), OK, final=True)
    assert relay.status()["last"]
    path = data_dir / store.FILENAME
    intact = path.read_bytes()
    path.write_bytes(b"private-invalid-content")
    assert relay.status()["last"] == {}
    assert "could not check the registrations" in caplog.text
    assert "private-invalid-content" not in caplog.text
    path.write_bytes(intact)
    assert relay.status()["last"]["default"][PHONE]["ok"]


def test_a_status_check_in_progress_cannot_prune_a_new_removal(relay, monkeypatch):
    relay._note("default", PHONE, register(), GONE, final=True)
    replacement = register()
    registrations = store.registrations

    def remove_again(revision):
        current = registrations(revision)
        assert not relay._lock.locked()
        relay._note("default", PHONE, replacement, delivery.Result(False, "HTTP 404", gone=True), final=True)
        return current

    with monkeypatch.context() as patch:
        patch.setattr(store, "registrations", remove_again)
        assert relay.status()["last"] == {}
    assert relay.status()["last"]["default"][PHONE]["reason"] == "HTTP 404"


def test_devices_registered_by_an_older_copy_still_report_outcomes(relay, data_dir):
    old = Device().target("https://push.test/old", registered_at=1700000000)
    data_dir.mkdir(exist_ok=True)
    (data_dir / store.FILENAME).write_text(json.dumps({"default": {PHONE: old}}))
    relay._note("default", PHONE, old, OK, final=True)
    assert relay.status()["last"]["default"][PHONE]["ok"]
    assert store.devices("default")[PHONE]["last_ok_at"] > 0
    register()
    relay._note("default", PHONE, old, GONE, final=True)
    assert relay.status()["last"] == {} and PHONE in store.devices("default")


@pytest.mark.parametrize("changed", ["registered_at", "p256dh", "auth", "kinds", "endpoint"])
def test_older_dashboard_replacements_ignore_late_pushes_and_removals(relay, changed, caplog):
    original = Device().target("https://push.test/old", registered_at=1700000000)

    def older_put(target):
        store._change(lambda data: data.update(default={PHONE: target}) or True)

    older_put(original)
    relay._note("default", PHONE, original, OK, final=True)
    assert relay.status()["last"]["default"][PHONE]["ok"]
    other = Device().target("https://push.test/new", registered_at=1700000001, kinds=["delivery"])
    replacement = dict(original, **{changed: other[changed]})
    older_put(replacement)
    assert relay.status()["last"] == {}
    relay._note("default", PHONE, replacement, delivery.Result(False, "HTTP 507"), final=True)
    for late in (OK, GONE):
        relay._note("default", PHONE, original, late, final=True)
    assert store.devices("default")[PHONE]["failures"] == 1
    state = relay.status()
    assert state["last"]["default"][PHONE]["reason"] == "HTTP 507"
    output = json.dumps(state) + caplog.text
    assert all(target[field] not in output for target in (original, replacement) for field in ("endpoint", "p256dh", "auth"))


@pytest.mark.parametrize("change", ["remove", "replace", "legacy", "rest", "unreadable"])
def test_a_queued_retry_checks_its_registration_and_returns_the_slot(relay, monkeypatch, change, caplog):
    monkeypatch.setattr(delivery, "RETRY_DELAYS", (0,))
    monkeypatch.setattr(delivery, "MAX_WAITING", 1)
    original = register()
    if change == "legacy":
        store._change(lambda data: data["default"][PHONE].pop("registration") is not None)
    monkeypatch.setattr(relay._sender, "send", lambda *args: delivery.Result(False, "HTTP 503", retry=True))
    retry = relay._retrier
    calls = []
    monkeypatch.setattr(retry._sender, "send", lambda *args: calls.append(1) or OK)
    started, resume, done = threading.Event(), threading.Event(), threading.Event()
    attempt = retry._attempt

    def hold(*args):
        started.set()
        if resume.wait(5):
            attempt(*args)
            done.set()

    monkeypatch.setattr(retry, "_attempt", hold)
    read = store.registrations
    try:
        assert relay.deliver("default", b"{}")["status"] == "retrying"
        assert started.wait(2) and retry.waiting() == 1
        if change == "remove":
            store.remove("default", PHONE)
        elif change == "replace":
            store.put("default", PHONE, original)
        elif change == "legacy":
            store._change(lambda data: data["default"][PHONE].update(auth=Device().target("unused")["auth"]) or True)
        elif change == "rest":
            # Other outstanding notifications have now failed, starting a quiet period.
            for _ in range(store.QUIET_AFTER_FAILURES):
                relay._note("default", PHONE, original, delivery.Result(False, "HTTP 507"), final=True)
        else:
            def fail(revision):
                raise store.Unreadable("private-detail")
            monkeypatch.setattr(store, "registrations", fail)
        resume.set()
        assert done.wait(2) and retry.waiting() == 0 and calls == []
        if change == "unreadable":
            monkeypatch.setattr(store, "registrations", read)
            assert "could not check a registration" in caplog.text and "private-detail" not in caplog.text
            assert not relay.status()["last"]["default"][PHONE]["retrying"]
        elif change == "rest":
            assert relay.status()["last"]["default"][PHONE]["reason"] == "HTTP 507"
            assert store.devices("default")[PHONE]["failures"] == store.QUIET_AFTER_FAILURES
        else:
            assert relay.status()["last"] == {}
        # The same id under another profile can use the one available slot immediately.
        done.clear()
        assert retry.add("other", PHONE, register("other"), b"{}")
        assert done.wait(2) and calls == [1] and retry.waiting() == 0
        assert relay.status()["last"]["other"][PHONE]["ok"]
    finally:
        resume.set()
