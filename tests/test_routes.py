"""The routes as the app calls them. Hermes puts its sign-in in front; that part is Hermes' own."""
import importlib.util
import os
import sys
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from helpers import Device, PushServer, lock_away  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def client(monkeypatch):
    # As Hermes does: the file alone, by path.
    spec = importlib.util.spec_from_file_location("talaria_notify_plugin_api_under_test", ROOT / "dashboard" / "plugin_api.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.cli, "ask_relay", lambda *args, **kwargs: None)
    app = fastapi.FastAPI()
    app.include_router(module.router, prefix="/api/plugins/talaria-notify")
    client = TestClient(app)
    client.module = module
    return client


BASE = "/api/plugins/talaria-notify/agents"


def test_no_route_parameter_is_called_profile(client):
    """Hermes routes a request with a `profile` parameter to that profile's own plugins."""
    for route in client.module.router.routes:
        assert "{profile}" not in route.path
        assert "profile" not in {param.name for param in route.dependant.query_params}


def test_register_list_and_remove(client):
    phone, tablet = Device(), Device()
    answer = client.put(f"{BASE}/default/devices/phone-0001", json=phone.target("https://ntfy.sh/upSECRET"))
    assert answer.status_code == 200
    token = client.module.store.relay_token()
    assert len(token) >= 32
    assert answer.json() == {"devices": 1, "relay_url": f"http://127.0.0.1:8377/p/default/{token}"}
    assert client.put(f"{BASE}/default/devices/tablet-001", json=tablet.target("https://ntfy.sh/upB", kinds=["delivery"])).json()["devices"] == 2

    status = client.get(f"{BASE}/default/status")
    assert status.status_code == 200
    body = status.json()
    assert body["protocol"] == 1 and body["relay_url"] == f"http://127.0.0.1:8377/p/default/{token}"
    assert body["relay"] == {"listening": False, "version": None, "build": None, "restart_needed": False}
    assert body["build"] == client.module.settings.BUILD and body["registrations"] == "ok"
    assert [(d["id"], d["host"], d["kinds"]) for d in body["devices"]] == [("phone-0001", "ntfy.sh", None), ("tablet-001", "ntfy.sh", ["delivery"])]
    assert [(d["failures"], d["failing_since"], d["last_ok_at"], d["resting"]) for d in body["devices"]] == [(0, None, None, False)] * 2
    assert "upSECRET" not in status.text and phone.target("x")["auth"] not in status.text

    alice = client.get(f"{BASE}/alice/status").json()
    assert alice["devices"] == [] and alice["relay_url"] == f"http://127.0.0.1:8377/p/alice/{token}"
    assert client.delete(f"{BASE}/default/devices/phone-0001").json() == {"devices": 1}
    assert client.delete(f"{BASE}/default/devices/tablet-001").json() == {"devices": 0}


def test_status_reports_the_relay_and_a_version_that_needs_a_restart(client, monkeypatch):
    module = client.module
    monkeypatch.setattr(module.cli, "ask_relay", lambda *a, **k: {
        "name": "talaria-notify", "version": "0.0.9", "last": {"default": {"phone-0001": {"ok": True, "reason": "HTTP 201"}}}})
    client.put(f"{BASE}/default/devices/phone-0001", json=Device().target("https://ntfy.sh/upA"))
    body = client.get(f"{BASE}/default/status").json()
    assert body["relay"] == {"listening": True, "version": "0.0.9", "build": None, "restart_needed": True}
    assert body["devices"][0]["last"] == {"ok": True, "reason": "HTTP 201"}
    # The same version from another copy of the code: Hermes installs the repository's HEAD.
    here = {"name": "talaria-notify", "version": module.settings.VERSION}
    for build, needed in ((module.settings.BUILD, False), ("0123456789ab", True), (None, True)):
        monkeypatch.setattr(module.cli, "ask_relay", lambda *a, **k: dict(here, build=build))
        assert client.get(f"{BASE}/default/status").json()["relay"] == {
            "listening": True, "version": module.settings.VERSION, "build": build, "restart_needed": needed}
    monkeypatch.setattr(module.cli, "ask_relay", lambda *a, **k: {"name": "something-else"})
    assert client.get(f"{BASE}/default/status").json()["relay"]["listening"] is False


def test_status_does_not_attach_a_push_to_a_device_replaced_during_the_request(client, monkeypatch):
    module = client.module
    module.store.put("default", "phone-0001", Device().target("https://old.test/private"))

    def replace():
        module.store.put("default", "phone-0001", Device().target("https://new.test/private"))
        return {"name": "talaria-notify", "last": {"default": {"phone-0001": {"ok": True, "host": "old.test"}}}}

    monkeypatch.setattr(module.cli, "ask_relay", replace)
    device = client.get(f"{BASE}/default/status").json()["devices"][0]
    assert device["host"] == "new.test" and device["last"] is None
    assert "registration" not in device


def test_a_late_test_push_cannot_delete_a_replacement(client, monkeypatch):
    module = client.module
    target = Device().target("https://push.test/private")
    module.store.put("default", "phone-0001", target)

    def replace(sent_to, body):
        module.store.put("default", "phone-0001", target)
        return module.delivery.Result(False, "HTTP 410", gone=True)

    monkeypatch.setattr(module.delivery, "send", replace)
    answer = client.post(f"{BASE}/default/devices/phone-0001/test").json()
    assert not answer["sent"] and not answer["removed"]
    assert "phone-0001" in module.store.devices("default")


@pytest.mark.parametrize("path", [
    f"{BASE}/default/devices/short",
    f"{BASE}/default/devices/has.dot.in.it",
    f"{BASE}/.hidden/devices/phone-0001",
    f"{BASE}/{'a' * 70}/devices/phone-0001",
])
def test_bad_names_are_refused(client, path):
    assert client.put(path, json=Device().target("https://ntfy.sh/upA")).status_code == 400


def test_a_bad_registration_says_which_rule_without_the_value(client):
    answer = client.put(f"{BASE}/default/devices/phone-0001", json=Device().target("http://ntfy.lan/upSECRET"))
    assert answer.status_code == 400 and answer.json() == {"detail": "endpoint must be https"}
    assert client.put(f"{BASE}/default/devices/phone-0001", json=["not", "an", "object"]).status_code in (400, 422)


@pytest.mark.parametrize("change", [
    lambda target: dict(target, p256dh="!" * 5000 + target["p256dh"]),
    lambda target: dict(target, auth=target["auth"] + "\n"),
    lambda target: dict(target, p256dh=["a", "list"]),
])
def test_keys_in_another_form_are_refused(client, change):
    answer = client.put(f"{BASE}/default/devices/phone-0001", json=change(Device().target("https://ntfy.sh/upA")))
    assert answer.status_code == 400 and answer.json() == {"detail": "keys are not base64url of the right length"}
    assert client.get(f"{BASE}/default/status").json()["devices"] == []


def test_status_says_when_the_registrations_are_damaged_and_registering_starts_anew(client, data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "devices.json").write_text("{not json")
    body = client.get(f"{BASE}/default/status").json()
    assert body["registrations"] == "damaged" and body["devices"] == [] and body["relay_url"]
    assert client.post(f"{BASE}/default/devices/phone-0001/test").status_code == 500
    assert client.put(f"{BASE}/default/devices/phone-0001", json=Device().target("https://ntfy.sh/upA")).status_code == 200
    body = client.get(f"{BASE}/default/status").json()
    assert body["registrations"] == "ok" and [d["id"] for d in body["devices"]] == ["phone-0001"]
    assert (data_dir / "devices.json.corrupt").read_text() == "{not json"


def test_status_says_when_the_registrations_cannot_be_opened(client, data_dir):
    lock_away(data_dir / "devices.json")
    body = client.get(f"{BASE}/default/status").json()
    assert body["registrations"] == "unreadable" and body["devices"] == []


def test_removing_a_device_leaves_a_damaged_file_where_it_is(client, data_dir, capsys):
    path = data_dir / "devices.json"
    device = Device()
    for agent in ("default", "alice"):
        assert client.put(f"{BASE}/{agent}/devices/phone-0001", json=device.target("https://ntfy.sh/upA")).status_code == 200
    intact = path.read_bytes()
    damaged = intact + b"}"
    path.write_bytes(damaged)

    answer = client.delete(f"{BASE}/default/devices/phone-0001")
    assert answer.status_code == 500 and answer.json() == {"detail": "devices.json is damaged"}
    assert path.read_bytes() == damaged and not (data_dir / "devices.json.corrupt").exists()
    assert client.get(f"{BASE}/alice/status").json()["registrations"] == "damaged"
    assert client.module.cli.doctor(True) == 1
    assert "the registrations cannot be read (devices.json is damaged)" in capsys.readouterr().out

    path.write_bytes(intact)
    assert client.delete(f"{BASE}/default/devices/phone-0001").json() == {"devices": 0}
    assert [device["id"] for device in client.get(f"{BASE}/alice/status").json()["devices"]] == ["phone-0001"]


def test_a_relay_token_that_cannot_be_opened_is_an_error_and_is_kept(client, data_dir):
    token = client.module.store.relay_token()
    if os.geteuid() == 0:
        lock_away(data_dir / "relay-token")
    else:
        (data_dir / "relay-token").chmod(0)
    answer = client.get(f"{BASE}/default/status")
    assert answer.status_code == 500 and answer.json()["detail"].startswith("relay-token cannot be opened (")
    assert token not in answer.text
    if os.geteuid() != 0:
        (data_dir / "relay-token").chmod(0o600)
        assert client.get(f"{BASE}/default/status").json()["relay_url"].endswith(token)


def test_status_tells_how_a_device_has_been_doing(client):
    store = client.module.store
    client.put(f"{BASE}/default/devices/phone-0001", json=Device().target("https://ntfy.sh/upA"))
    for _ in range(store.QUIET_AFTER_FAILURES):
        store.note("default", "phone-0001", "https://ntfy.sh/upA", False)
    device = client.get(f"{BASE}/default/status").json()["devices"][0]
    assert device["failures"] == store.QUIET_AFTER_FAILURES and device["failing_since"] > 0 and device["resting"] is True
    assert device["last_ok_at"] is None
    store.note("default", "phone-0001", "https://ntfy.sh/upA", True)
    device = client.get(f"{BASE}/default/status").json()["devices"][0]
    assert (device["failures"], device["failing_since"], device["resting"]) == (0, None, False) and device["last_ok_at"] > 0


def test_the_relay_address_fits_what_the_connector_was_seen_to_take(client):
    """The Hermes Mobile plugin took a `relay_url` of 292 characters; it appends `/notify`."""
    longest = client.get(f"{BASE}/{'a' * 64}/status").json()["relay_url"]
    assert len(longest.replace(":8377/", ":65535/")) <= 160
    assert "?" not in longest and not longest.endswith("/")


def test_the_relay_itself_is_not_an_endpoint(client, monkeypatch):
    monkeypatch.setenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", "1")
    monkeypatch.setenv("TALARIA_NOTIFY_PORT", "8399")
    answer = client.put(f"{BASE}/default/devices/phone-0001", json=Device().target("http://127.0.0.1:8399/p/default/notify"))
    assert answer.status_code == 400 and answer.json() == {"detail": "endpoint is this plugin's own relay"}
    assert client.put(f"{BASE}/default/devices/phone-0001", json=Device().target("http://127.0.0.1:8377/upA")).status_code == 200


def test_http_endpoints_pass_with_the_switch(client, monkeypatch):
    monkeypatch.setenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", "1")
    assert client.put(f"{BASE}/default/devices/phone-0001", json=Device().target("http://ntfy.lan/upA")).status_code == 200
    assert client.get(f"{BASE}/default/status").json()["allow_http_endpoints"] is True


def test_the_test_route_sends_to_that_device_only(client, monkeypatch):
    monkeypatch.setenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", "1")
    server, phone, tablet = PushServer(), Device(), Device()
    client.put(f"{BASE}/default/devices/phone-0001", json=phone.target(server.url("/phone")))
    client.put(f"{BASE}/default/devices/tablet-001", json=tablet.target(server.url("/tablet")))
    answer = client.post(f"{BASE}/default/devices/phone-0001/test").json()
    assert answer == {"sent": True, "reason": "HTTP 201", "host": "127.0.0.1", "removed": False}
    assert server.paths() == ["/phone"]
    assert b'"kind": "test"' in phone.open(server.received[0][2])
    assert client.post(f"{BASE}/default/devices/unknown-device/test").status_code == 404
    monkeypatch.setenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", "0")  # switched off since the device registered
    refused = client.post(f"{BASE}/default/devices/phone-0001/test").json()
    assert refused["sent"] is False and "allow_http_endpoints" in refused["reason"] and server.paths() == ["/phone"]
    monkeypatch.setenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", "1")
    # A test that goes through ends a run of failures: the device is sent to again.
    store = client.module.store
    for _ in range(store.QUIET_AFTER_FAILURES):
        store.note("default", "phone-0001", server.url("/phone"), False)
    assert client.get(f"{BASE}/default/status").json()["devices"][0]["resting"] is True
    assert client.post(f"{BASE}/default/devices/phone-0001/test").json()["sent"] is True
    assert client.get(f"{BASE}/default/status").json()["devices"][0]["resting"] is False
    server.answers["/tablet"] = [410]
    assert client.post(f"{BASE}/default/devices/tablet-001/test").json()["removed"] is True
    assert [d["id"] for d in client.get(f"{BASE}/default/status").json()["devices"]] == ["phone-0001"]
    server.close()


def test_inbox_reminders_are_opt_in_and_never_carry_content(client, monkeypatch):
    import hashlib
    url = "/api/plugins/talaria-notify/private-inbox"
    data = {"recipient": hashlib.sha256(b"phone-0001").hexdigest()[:16], "kid": "a" * 24}
    monkeypatch.delenv("TALARIA_NOTIFY_PRIVATE_INBOX", raising=False)
    monkeypatch.setattr(client.module.settings, "_settings", lambda: {})
    assert client.post(url, json=data).status_code == 404
    monkeypatch.setenv("TALARIA_NOTIFY_PRIVATE_INBOX", "1")
    assert client.post(url, json=data).status_code == 404
    for invalid in ({"text": "x"}, {"kid": 1}, {"recipient": "A"}, {"kid": "a" * 25}):
        assert client.post(url, json={**data, **invalid}).status_code == 400
    monkeypatch.setenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", "1")
    server, phone = PushServer(), Device()
    try:
        target = phone.target(server.url("/one"))
        for name in ("default", "other"):
            assert client.put(f"{BASE}/{name}/devices/phone-0001", json=target).is_success
        client.put(f"{BASE}/other/devices/tablet-001", json=Device().target(server.url("/two")))
        assert client.post(url, json=data).json() == {"sent": True}
        assert server.paths() == ["/one"]
        assert phone.open(server.received[0][2]) == b"talaria.inbox.v1." + b"a" * 24
        client.put(f"{BASE}/other/devices/phone-0001", json=Device().target(server.url("/two")))
        assert client.post(url, json=data).status_code == 409
        client.delete(f"{BASE}/other/devices/phone-0001")
        monkeypatch.delenv("TALARIA_NOTIFY_PRIVATE_INBOX")
        assert client.post(url, json=data).status_code == 404
        monkeypatch.setattr(client.module.settings, "_settings", lambda: {"private_inbox": True})
        monkeypatch.setenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", "0")
        assert client.post(url, json=data).json() == {"sent": False}
        assert server.paths() == ["/one"]
    finally:
        server.close()


@pytest.mark.parametrize("change", ["removed", "replaced", "resting"])
def test_inbox_reminder_rechecks_the_registration_after_lookup(client, monkeypatch, change):
    import hashlib
    monkeypatch.setenv("TALARIA_NOTIFY_PRIVATE_INBOX", "1")
    store = client.module.store
    target = Device().target("https://push.test/private")
    store.put("default", "phone-0001", target)
    lookup = store.inbox_targets

    def race(recipient):
        matches = lookup(recipient)
        if change == "removed":
            store.remove("default", "phone-0001")
        elif change == "replaced":
            store.put("default", "phone-0001", target)
        else:
            for _ in range(store.QUIET_AFTER_FAILURES):
                store.note("default", "phone-0001", target["endpoint"], False)
        return matches

    monkeypatch.setattr(store, "inbox_targets", race)
    monkeypatch.setattr(client.module.delivery, "send", lambda *_: pytest.fail("Stale reminder"))
    data = {"recipient": hashlib.sha256(b"phone-0001").hexdigest()[:16], "kid": "a" * 24}
    assert client.post("/api/plugins/talaria-notify/private-inbox", json=data).json() == {"sent": False}
