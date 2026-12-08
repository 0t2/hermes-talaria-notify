"""The routes as the app calls them. Hermes puts its sign-in in front; that part is Hermes' own."""
import importlib.util
import sys
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from helpers import Device, PushServer  # noqa: E402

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
    assert body["relay"] == {"listening": False, "version": None, "restart_needed": False}
    assert [(d["id"], d["host"], d["kinds"]) for d in body["devices"]] == [("phone-0001", "ntfy.sh", None), ("tablet-001", "ntfy.sh", ["delivery"])]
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
    assert body["relay"] == {"listening": True, "version": "0.0.9", "restart_needed": True}
    assert body["devices"][0]["last"] == {"ok": True, "reason": "HTTP 201"}
    monkeypatch.setattr(module.cli, "ask_relay", lambda *a, **k: {"name": "something-else"})
    assert client.get(f"{BASE}/default/status").json()["relay"]["listening"] is False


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
    server.answers["/tablet"] = [410]
    assert client.post(f"{BASE}/default/devices/tablet-001/test").json()["removed"] is True
    assert [d["id"] for d in client.get(f"{BASE}/default/status").json()["devices"]] == ["phone-0001"]
    server.close()
