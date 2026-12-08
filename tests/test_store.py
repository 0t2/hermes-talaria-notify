import json
import os
import stat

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


def test_a_damaged_file_reads_as_empty(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "devices.json").write_text("{not json")
    assert store.devices("default") == {}
    store.put("default", "phone-0001", store.check_target(Device().target("https://ntfy.sh/upA"), allow_http=False))
    assert json.loads((data_dir / "devices.json").read_text())["default"]["phone-0001"]["endpoint"] == "https://ntfy.sh/upA"
