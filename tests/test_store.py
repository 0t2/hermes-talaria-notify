import json
import os
import stat
import threading

import pytest

from talaria_notify import store
from helpers import Device


def test_a_registration_is_kept_per_agent_and_device(data_dir):
    phone, tablet = Device(), Device()
    assert store.put("default", "phone-0001", store.check_target(phone.target("https://ntfy.sh/upA"), allow_http=False)) == 1
    assert store.put("default", "tablet-001", store.check_target(tablet.target("https://ntfy.sh/upB"), allow_http=False)) == 2
    assert store.put("alice", "phone-0001", store.check_target(phone.target("https://ntfy.sh/upC"), allow_http=False)) == 1
    assert sorted(store.devices("default")) == ["phone-0001", "tablet-001"]
    assert store.devices("default")["phone-0001"]["endpoint"] == "https://ntfy.sh/upA"
    assert store.agents() == {"default": 2, "alice": 1}
    assert store.devices("nobody") == {}


def test_the_file_is_private(data_dir):
    store.put("default", "phone-0001", store.check_target(Device().target("https://ntfy.sh/upA"), allow_http=False))
    assert stat.S_IMODE(os.stat(data_dir / "devices.json").st_mode) == 0o600


def test_registering_again_replaces_and_removing_the_last_drops_the_agent():
    device = Device()
    store.put("default", "phone-0001", store.check_target(device.target("https://ntfy.sh/upA"), allow_http=False))
    store.put("default", "phone-0001", store.check_target(device.target("https://ntfy.sh/upB"), allow_http=False))
    assert store.devices("default")["phone-0001"]["endpoint"] == "https://ntfy.sh/upB"
    assert store.remove("default", "phone-0001") == 0
    assert store.agents() == {}
    assert store.remove("default", "phone-0001") == 0  # removing twice is not an error


def test_a_stale_endpoint_is_not_removed_after_the_device_registered_anew():
    device = Device()
    store.put("default", "phone-0001", store.check_target(device.target("https://ntfy.sh/new"), allow_http=False))
    assert store.remove("default", "phone-0001", endpoint="https://ntfy.sh/old") == 1
    assert store.remove("default", "phone-0001", endpoint="https://ntfy.sh/new") == 0


def test_an_agent_holds_a_limited_number_of_devices():
    device = Device()
    target = store.check_target(device.target("https://ntfy.sh/upA"), allow_http=False)
    for n in range(store.MAX_DEVICES):
        store.put("default", f"device-{n:04d}", target)
    with pytest.raises(store.TargetError):
        store.put("default", "one-too-many", target)
    store.put("default", "device-0000", target)  # replacing one of them still works


@pytest.mark.parametrize("change", [
    {"endpoint": "http://ntfy.example/upA"},
    {"endpoint": "ftp://ntfy.example/upA"},
    {"endpoint": "https://user:secret@ntfy.example/upA"},
    {"endpoint": "https:///upA"},
    {"endpoint": "https://ntfy.example/up A"},
    {"endpoint": "https://ntfy.example:port/upA"},
    {"endpoint": "https://ntfy.example/" + "a" * 2100},
    {"endpoint": 7},
    {"p256dh": "AAAA"},
    {"auth": "AAAA"},
    {"p256dh": "!!!"},
    {"kinds": "delivery"},
    {"kinds": ["x" * 40]},
])
def test_bad_registrations_are_refused_without_repeating_them(change):
    target = dict(Device().target("https://ntfy.example/upA"), **change)
    with pytest.raises(store.TargetError) as refused:
        store.check_target(target, allow_http=False)
    assert "ntfy.example" not in str(refused.value) and "secret" not in str(refused.value)


def test_http_endpoints_need_the_switch_and_kinds_are_kept():
    target = Device().target("http://ntfy.lan/upA", kinds=["reply", "delivery", "reply"])
    with pytest.raises(store.TargetError):
        store.check_target(target, allow_http=False)
    assert store.check_target(target, allow_http=True)["kinds"] == ["delivery", "reply"]
    assert "kinds" not in store.check_target(Device().target("https://ntfy.sh/upA", kinds=[]), allow_http=False)


def test_a_damaged_file_reads_as_empty_and_is_kept_aside_when_written(data_dir, caplog):
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "devices.json").write_text("{not json")
    assert store.devices("default") == {} and store.agents() == {}
    assert (data_dir / "devices.json").read_text() == "{not json"  # reading moves nothing
    with caplog.at_level("WARNING", logger="talaria-notify"):
        store.put("default", "phone-0001", store.check_target(Device().target("https://ntfy.sh/upA"), allow_http=False))
    assert json.loads((data_dir / "devices.json").read_text())["default"]["phone-0001"]["endpoint"] == "https://ntfy.sh/upA"
    assert (data_dir / "devices.json.corrupt").read_text() == "{not json"
    assert "devices.json.corrupt" in caplog.text and "not json" not in caplog.text


def test_a_file_that_is_not_an_object_is_kept_aside_too(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "devices.json").write_text('["a", "list"]')
    assert store.remove("default", "phone-0001") == 0
    assert (data_dir / "devices.json.corrupt").read_text() == '["a", "list"]'
    assert not (data_dir / "devices.json").exists()


def test_a_file_that_cannot_be_opened_is_not_written_over(data_dir):
    (data_dir / "devices.json").mkdir(parents=True)  # stands for any file the process may not read
    with pytest.raises(OSError):
        store.put("default", "phone-0001", store.check_target(Device().target("https://ntfy.sh/upA"), allow_http=False))
    assert (data_dir / "devices.json").is_dir() and not (data_dir / "devices.json.corrupt").exists()


def test_the_file_is_on_disk_before_it_replaces_the_old_one(monkeypatch):
    order = []
    fsync, replace = os.fsync, os.replace
    monkeypatch.setattr(os, "fsync", lambda fd: (order.append("fsync"), fsync(fd))[1])
    monkeypatch.setattr(os, "replace", lambda *args: (order.append("replace"), replace(*args))[1])
    store.put("default", "phone-0001", store.check_target(Device().target("https://ntfy.sh/upA"), allow_http=False))
    assert order == ["fsync", "replace"]


def test_a_limited_number_of_agents_hold_registrations():
    target = store.check_target(Device().target("https://ntfy.sh/upA"), allow_http=False)
    for n in range(store.MAX_AGENTS):
        store.put(f"agent-{n}", "phone-0001", target)
    with pytest.raises(store.TargetError):
        store.put("one-too-many", "phone-0001", target)
    assert store.put("agent-0", "tablet-001", target) == 2  # an agent that is there takes more devices
    store.remove("agent-1", "phone-0001")
    assert store.put("one-too-many", "phone-0001", target) == 1  # and one that left makes room


@pytest.mark.parametrize("host", [
    "127.0.0.1", "localhost", "LOCALHOST", "localhost.", "relay.localhost", "127.8.9.1", "127.1",
    "2130706433", "0x7f.0.0.1", "0.0.0.0", "[::1]", "[::]", "[::ffff:127.0.0.1]",
])
def test_an_endpoint_on_the_relay_itself_is_refused(host):
    for scheme in ("http", "https"):
        with pytest.raises(store.TargetError) as refused:
            store.check_target(Device().target(f"{scheme}://{host}:8377/p/default/notify"), allow_http=True, relay_port=8377)
        assert str(refused.value) == "endpoint is this plugin's own relay"


def test_the_relay_port_is_the_one_refused_and_only_on_this_machine():
    def check(endpoint, relay_port):
        return store.check_target(Device().target(endpoint), allow_http=True, relay_port=relay_port)
    check("http://127.0.0.1:2586/upA", 8377)    # a push server beside Hermes
    check("http://ntfy.lan:8377/upA", 8377)     # the same port on another machine
    check("http://192.168.1.20:8377/upA", 8377)
    check("https://ntfy.sh/upA", 8377)
    check("https://localhost/upA", 8377)
    for endpoint, relay_port in (("http://localhost/upA", 80), ("https://127.0.0.1/upA", 443)):
        with pytest.raises(store.TargetError):
            check(endpoint, relay_port)  # the port the scheme stands for


def test_registrations_from_many_threads_are_all_kept():
    target = store.check_target(Device().target("https://ntfy.sh/upA"), allow_http=False)
    failures = []

    def work(n: int) -> None:
        try:
            store.put("shared", f"device-{n:04d}", target)
            for m in range(12):
                store.put(f"agent-{n}", f"device-{m:04d}", target)
            for m in range(0, 12, 2):
                store.remove(f"agent-{n}", f"device-{m:04d}")
            store.remove(f"gone-{n}", "phone-0001")
            store.put(f"gone-{n}", "phone-0001", target)
            store.remove(f"gone-{n}", "phone-0001")
        except Exception as error:
            failures.append(error)

    threads = [threading.Thread(target=work, args=(n,)) for n in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert failures == [] and not any(thread.is_alive() for thread in threads)
    assert store.agents() == dict({"shared": 8}, **{f"agent-{n}": 6 for n in range(8)})
    for n in range(8):
        assert sorted(store.devices(f"agent-{n}")) == [f"device-{m:04d}" for m in range(1, 12, 2)]


def test_the_relay_token_is_made_once_and_kept_private(data_dir):
    assert not (data_dir / "relay-token").exists()
    token = store.relay_token()
    assert len(token) >= 43 and all(ch.isalnum() or ch in "-_" for ch in token)  # 32 random bytes, safe in a path
    assert (data_dir / "relay-token").read_text() == token
    assert stat.S_IMODE(os.stat(data_dir / "relay-token").st_mode) == 0o600
    written = os.stat(data_dir / "relay-token").st_mtime_ns
    assert store.relay_token() == token and store.relay_token() == token
    assert os.stat(data_dir / "relay-token").st_mtime_ns == written  # read, not written again


def test_each_hermes_home_has_a_relay_token_of_its_own(tmp_path, monkeypatch):
    first = store.relay_token()
    monkeypatch.setenv("TALARIA_NOTIFY_DATA_DIR", str(tmp_path / "elsewhere"))
    assert store.relay_token() != first


@pytest.mark.parametrize("damaged", ["", "short", "has a space in the middle of what is otherwise long enough", "x" * 200, "caf\u00e9" * 10])
def test_a_damaged_relay_token_is_made_anew(data_dir, damaged):
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "relay-token").write_text(damaged, encoding="utf-8")
    token = store.relay_token()
    assert token != damaged and len(token) >= 43 and store.relay_token() == token


def test_many_threads_asking_first_get_the_same_relay_token(monkeypatch):
    made = []
    token_urlsafe = store.secrets.token_urlsafe
    monkeypatch.setattr(store.secrets, "token_urlsafe", lambda n: (made.append(n), token_urlsafe(n))[1])
    start, seen = threading.Barrier(16), []

    def ask() -> None:
        start.wait(10)
        seen.append(store.relay_token())

    threads = [threading.Thread(target=ask) for _ in range(16)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert len(seen) == 16 and len(set(seen)) == 1 and made == [32]


def test_registering_does_not_change_the_relay_token():
    token = store.relay_token()
    store.put("default", "phone-0001", store.check_target(Device().target("https://ntfy.sh/upA"), allow_http=False))
    store.remove("default", "phone-0001")
    assert store.relay_token() == token
