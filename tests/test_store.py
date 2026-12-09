import base64
import json
import os
import stat
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from talaria_notify import store
from helpers import Device, lock_away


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
    {"p256dh": 7},
    {"auth": None},
    {"endpoint": "https://ntfy.example/up\u00e9"},
    {"kinds": "delivery"},
    {"kinds": ["x" * 40]},
])
def test_bad_registrations_are_refused_without_repeating_them(change):
    target = dict(Device().target("https://ntfy.example/upA"), **change)
    with pytest.raises(store.TargetError) as refused:
        store.check_target(target, allow_http=False)
    assert "ntfy.example" not in str(refused.value) and "secret" not in str(refused.value)


@pytest.mark.parametrize("spoil", [
    lambda key: "!" * 5000 + key,       # the decoder skips what is not base64: the text must not pass for it
    lambda key: key + "\n",
    lambda key: key[:40] + " " + key[40:],
    lambda key: key + "==" * 2,
    lambda key: "+" + key[1:],          # the alphabet of plain base64
    lambda key: key + "A",
])
def test_keys_are_taken_only_in_their_exact_form(spoil):
    target = Device().target("https://ntfy.example/upA")
    for name in ("p256dh", "auth"):
        with pytest.raises(store.TargetError) as refused:
            store.check_target(dict(target, **{name: spoil(target[name])}), allow_http=False)
        assert "keys are not base64url of the right length" == str(refused.value)


def test_padded_keys_are_stored_without_the_padding():
    target = Device().target("https://ntfy.example/upA")
    checked = store.check_target(dict(target, p256dh=target["p256dh"] + "=", auth=target["auth"] + "=="), allow_http=False)
    assert (checked["p256dh"], checked["auth"]) == (target["p256dh"], target["auth"])


@pytest.mark.parametrize("point", [b"\x04" + b"\x01" * 64, b"\x02" + b"\x01" * 64, b"\x04" + b"\x00" * 64])
def test_a_key_that_is_no_point_on_the_curve_is_refused_when_it_registers(point):
    """Nothing could ever be encrypted for it: better said now than at every notification."""
    target = dict(Device().target("https://ntfy.example/upA"), p256dh=base64.urlsafe_b64encode(point).rstrip(b"=").decode())
    with pytest.raises(store.TargetError) as refused:
        store.check_target(target, allow_http=False)
    assert str(refused.value) == "p256dh is not a public key"


def test_http_endpoints_need_the_switch_and_kinds_are_kept():
    target = Device().target("http://ntfy.lan/upA", kinds=["reply", "delivery", "reply"])
    with pytest.raises(store.TargetError):
        store.check_target(target, allow_http=False)
    assert store.check_target(target, allow_http=True)["kinds"] == ["delivery", "reply"]
    assert "kinds" not in store.check_target(Device().target("https://ntfy.sh/upA", kinds=[]), allow_http=False)


def test_a_damaged_file_is_not_read_as_empty_and_is_kept_aside_when_written(data_dir, caplog):
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "devices.json").write_text("{not json")
    for read in (lambda: store.devices("default"), store.agents):
        with pytest.raises(store.Damaged) as damaged:
            read()
        assert str(damaged.value) == "devices.json is damaged"  # the file's name, nothing it holds
    assert (data_dir / "devices.json").read_text() == "{not json"  # reading moves nothing
    with caplog.at_level("WARNING", logger="talaria-notify"):
        store.put("default", "phone-0001", store.check_target(Device().target("https://ntfy.sh/upA"), allow_http=False))
    assert json.loads((data_dir / "devices.json").read_text())["default"]["phone-0001"]["endpoint"] == "https://ntfy.sh/upA"
    assert (data_dir / "devices.json.corrupt").read_text() == "{not json"
    assert "devices.json.corrupt" in caplog.text and "not json" not in caplog.text


def test_a_file_that_is_not_an_object_is_only_moved_when_a_device_registers(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / "devices.json"
    path.write_text('["a", "list"]')
    endpoint = "https://ntfy.sh/upA"
    for change in (lambda: store.remove("default", "phone-0001"),
                   lambda: store.note("default", "phone-0001", endpoint, ok=True)):
        with pytest.raises(store.Damaged):
            change()
        assert path.read_text() == '["a", "list"]'
        assert not (data_dir / "devices.json.corrupt").exists()
    store.put("default", "phone-0001", store.check_target(Device().target(endpoint), allow_http=False))
    assert (data_dir / "devices.json.corrupt").read_text() == '["a", "list"]'
    assert store.devices("default")["phone-0001"]["endpoint"] == endpoint


def test_a_file_that_cannot_be_opened_is_not_written_over(data_dir):
    (data_dir / "devices.json").mkdir(parents=True)  # stands for any file the process may not read
    with pytest.raises(OSError):
        store.put("default", "phone-0001", store.check_target(Device().target("https://ntfy.sh/upA"), allow_http=False))
    assert (data_dir / "devices.json").is_dir() and not (data_dir / "devices.json.corrupt").exists()


def test_a_file_that_cannot_be_opened_is_not_read_as_empty(data_dir):
    lock_away(data_dir / "devices.json")
    for read in (lambda: store.devices("default"), store.agents):
        with pytest.raises(store.Unreadable) as unreadable:
            read()
        assert not isinstance(unreadable.value, store.Damaged)
        assert str(unreadable.value).startswith("devices.json cannot be opened (")
    assert not (data_dir / "devices.json.corrupt").exists()


def test_no_file_reads_as_no_registration():
    assert store.devices("default") == {} and store.agents() == {}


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


def test_a_relay_token_that_cannot_be_opened_is_not_made_anew(data_dir):
    """A new token unpairs every profile: not the answer to a file that may be readable again."""
    token = store.relay_token()
    if os.geteuid() == 0:
        lock_away(data_dir / "relay-token")
    else:
        (data_dir / "relay-token").chmod(0)
    for ask in (store.relay_token, store.status_key):
        with pytest.raises(store.Unreadable) as unreadable:
            ask()
        assert str(unreadable.value).startswith("relay-token cannot be opened (") and token not in str(unreadable.value)
    assert not (data_dir / "relay-token.tmp").exists()
    if os.geteuid() != 0:
        (data_dir / "relay-token").chmod(0o600)
        assert store.relay_token() == token


def test_a_token_made_anew_is_said_in_the_log_without_either_token(data_dir, caplog):
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "relay-token").write_text("not a token")
    with caplog.at_level("WARNING", logger="talaria-notify"):
        token = store.relay_token()
    assert "paired again" in caplog.text and token not in caplog.text and "not a token" not in caplog.text
    caplog.clear()
    (data_dir / "relay-token").unlink()
    with caplog.at_level("WARNING", logger="talaria-notify"):
        store.relay_token()  # deleting the file is how a new one is asked for: nothing to warn about
    assert caplog.text == ""


def test_the_status_key_is_made_from_the_token_and_is_not_the_token():
    token, key = store.relay_token(), store.status_key()
    assert key == store.status_key() and key != token and token not in key and len(key) == 64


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


_WRITER = """
import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("store", sys.argv[1])
store = importlib.util.module_from_spec(spec)
spec.loader.exec_module(store)
n, target = sys.argv[2], json.loads(sys.argv[3])
store.put("shared", f"device-{n}-00", target)
for m in range(12):
    store.put(f"agent-{n}", f"device-{m:04d}", target)
for m in range(0, 12, 2):
    store.remove(f"agent-{n}", f"device-{m:04d}")
for m in range(1, 12, 2):
    store.note(f"agent-{n}", f"device-{m:04d}", target["endpoint"], False)
"""


def test_registrations_from_many_processes_are_all_kept():
    """The lock is on a file: it has to hold between the gateway, the dashboard and a command."""
    target = store.check_target(Device().target("https://ntfy.sh/upA"), allow_http=False)
    path = str(Path(store.__file__).resolve())
    writers = [subprocess.Popen([sys.executable, "-B", "-c", _WRITER, path, str(n), json.dumps(target)],
                                stderr=subprocess.PIPE) for n in range(6)]
    for writer in writers:
        assert writer.wait(60) == 0, writer.stderr.read().decode()
        writer.stderr.close()
    assert store.agents() == dict({"shared": 6}, **{f"agent-{n}": 6 for n in range(6)})
    for n in range(6):
        mine = store.devices(f"agent-{n}")
        assert sorted(mine) == [f"device-{m:04d}" for m in range(1, 12, 2)]
        assert all(entry["failures"] == 1 for entry in mine.values())


def register(device_id="phone-0001", endpoint="https://ntfy.sh/upA"):
    store.put("default", device_id, store.check_target(Device().target(endpoint), allow_http=False))
    return store.devices("default")[device_id]


def test_failures_in_a_row_are_counted_and_a_success_ends_them():
    assert not store.failing(register()) and not store.resting(register())
    for expected in range(1, store.QUIET_AFTER_FAILURES + 1):
        assert store.note("default", "phone-0001", "https://ntfy.sh/upA", False) is False
        assert store.devices("default")["phone-0001"]["failures"] == expected
    entry = store.devices("default")["phone-0001"]
    assert store.failing(entry) and store.resting(entry) and entry["failing_since"] <= entry["failed_at"]
    assert store.note("default", "phone-0001", "https://ntfy.sh/upA", True) is False
    entry = store.devices("default")["phone-0001"]
    assert not store.failing(entry) and entry["last_ok_at"] > 0
    assert not {"failures", "failing_since", "failed_at"} & set(entry)


def test_a_device_that_is_failing_is_due_again_after_a_while(monkeypatch):
    register()
    for _ in range(store.QUIET_AFTER_FAILURES):
        store.note("default", "phone-0001", "https://ntfy.sh/upA", False)
    assert store.resting(store.devices("default")["phone-0001"])
    monkeypatch.setattr(store, "PROBE_SECONDS", 0)
    entry = store.devices("default")["phone-0001"]
    assert store.failing(entry) and not store.resting(entry)


def test_a_success_is_not_written_for_every_notification(data_dir):
    register()
    store.note("default", "phone-0001", "https://ntfy.sh/upA", True)
    written = os.stat(data_dir / "devices.json").st_mtime_ns
    first = store.devices("default")["phone-0001"]["last_ok_at"]
    for _ in range(3):
        store.note("default", "phone-0001", "https://ntfy.sh/upA", True)
    assert os.stat(data_dir / "devices.json").st_mtime_ns == written
    assert store.devices("default")["phone-0001"]["last_ok_at"] == first


def test_what_is_kept_is_of_the_endpoint_it_was_sent_to():
    register()
    store.note("default", "phone-0001", "https://ntfy.sh/upA", False)
    register(endpoint="https://ntfy.sh/upB")  # registering again starts anew
    assert "failures" not in store.devices("default")["phone-0001"]
    store.note("default", "phone-0001", "https://ntfy.sh/upA", False)  # an attempt that ended late, to the old one
    assert "failures" not in store.devices("default")["phone-0001"]
    assert store.note("default", "unknown-device", "https://ntfy.sh/upA", False) is False
    assert store.note("nobody", "phone-0001", "https://ntfy.sh/upA", True) is False


def test_a_registration_failing_for_too_long_is_removed(monkeypatch):
    register()
    register("tablet-001")
    assert store.note("default", "phone-0001", "https://ntfy.sh/upA", False) is False
    monkeypatch.setattr(store, "FORGET_AFTER_SECONDS", 0)
    assert store.note("default", "phone-0001", "https://ntfy.sh/upA", False) is True
    assert sorted(store.devices("default")) == ["tablet-001"]
    assert store.note("default", "tablet-001", "https://ntfy.sh/upA", False) is True
    assert store.agents() == {}


def test_counts_that_are_not_numbers_do_not_break_the_reading():
    register()

    def spoil(data):
        data["default"]["phone-0001"].update(failures="many", failed_at=None, failing_since=True)
        return True
    store._change(spoil)
    entry = store.devices("default")["phone-0001"]
    assert not store.failing(entry) and not store.resting(entry)
    store.note("default", "phone-0001", "https://ntfy.sh/upA", False)
    assert store.devices("default")["phone-0001"]["failures"] == 1
