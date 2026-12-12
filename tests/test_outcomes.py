"""The relay, dashboard and new registrations can all live in different processes."""
import json
import logging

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
