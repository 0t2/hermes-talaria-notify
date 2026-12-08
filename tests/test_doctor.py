import os
import socket
import sys
import time
import types

import pytest

from talaria_notify import cli, relay as relay_module, settings, store
from helpers import Device, lock_away


@pytest.fixture
def relay_up(monkeypatch):
    monkeypatch.setattr(cli, "ask_relay", lambda *a, **k: {
        "name": settings.NAME, "version": settings.VERSION, "build": settings.BUILD, "pid": 1})
    monkeypatch.setattr(cli, "_webapp_enabled", lambda: None)


def connector_line(capsys) -> str:
    return next(line for line in capsys.readouterr().out.splitlines() if "Hermes Mobile" in line)


def test_a_loaded_connector_shows_its_version(relay_up, capsys):
    assert cli.doctor(True, True, "2.0.2") == 0
    assert connector_line(capsys) == "ok    Hermes Mobile plugin (hermes-mobile-app-connector 2.0.2) is loaded"


def test_a_loaded_connector_of_unknown_version_passes(relay_up, capsys):
    assert cli.doctor(True) == 0
    assert connector_line(capsys).startswith("ok    ")


def test_an_older_connector_fails(relay_up, capsys):
    assert cli.doctor(True, True, "1.4.0") == 1
    line = connector_line(capsys)
    assert line.startswith("FAIL  ") and "hermes plugins update hermes-mobile-app-connector" in line


def test_a_newer_connector_is_a_note(relay_up, capsys):
    assert cli.doctor(True, True, "3.0.0") == 0
    line = connector_line(capsys)
    assert line.startswith("note  ") and "hermes plugins update talaria-notify" in line


def test_a_connector_that_is_off_says_enable(relay_up, capsys):
    assert cli.doctor(False, True, "2.0.2") == 1
    assert "hermes plugins enable hermes-mobile-app-connector" in connector_line(capsys)


def test_a_missing_connector_says_install(relay_up, capsys):
    assert cli.doctor(False, False, None) == 1
    assert "hermes plugins install hermes-mobile-app-connector --enable" in connector_line(capsys)


def test_an_unloaded_connector_that_cannot_be_looked_up_says_enable(relay_up, capsys):
    assert cli.doctor(False) == 1
    assert "hermes plugins enable" in connector_line(capsys)


def relay_line(capsys) -> str:
    return next(line for line in capsys.readouterr().out.splitlines() if settings.relay_base() in line)


def test_a_relay_that_is_the_command_itself_fails(monkeypatch, capsys):
    """Without a gateway, the command that asks holds the port: it loaded the plugin too."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    monkeypatch.setenv("TALARIA_NOTIFY_PORT", str(port))
    monkeypatch.setattr(cli, "_webapp_enabled", lambda: None)
    relay_module.start()
    try:
        deadline = time.time() + 5
        while time.time() < deadline and cli.ask_relay() is None:
            time.sleep(0.05)
        assert cli.ask_relay()["pid"] == os.getpid()
        assert cli.doctor(True, True, "2.0.2") == 1
        line = relay_line(capsys)
        assert line.startswith("FAIL  ") and "this command's own" in line and "gateway is not running" in line
    finally:
        getattr(sys, relay_module._HOLDER).stop()
        delattr(sys, relay_module._HOLDER)


def test_a_relay_in_another_process_passes(relay_up, capsys):
    assert cli.doctor(True, True, "2.0.2") == 0
    assert relay_line(capsys) == f"ok    relay listening on {settings.relay_base()} (pid 1)"


def test_the_output_never_holds_the_relay_token(relay_up, capsys):
    token, key = store.relay_token(), store.status_key()
    cli.doctor(True, True, "2.0.2")
    out = capsys.readouterr().out
    assert token not in out and key not in out


def test_a_relay_of_another_copy_fails_though_the_version_is_the_same(monkeypatch, capsys):
    """Hermes installs the repository's HEAD: two copies of one version are told apart by their build."""
    monkeypatch.setattr(cli, "_webapp_enabled", lambda: None)
    monkeypatch.setattr(cli, "ask_relay", lambda *a, **k: {
        "name": settings.NAME, "version": settings.VERSION, "build": "0123456789ab", "pid": 1})
    assert cli.doctor(True, True, "2.0.2") == 1
    assert "FAIL  the relay still runs an older copy" in capsys.readouterr().out
    monkeypatch.setattr(cli, "ask_relay", lambda *a, **k: {"name": settings.NAME, "version": settings.VERSION, "pid": 1})
    assert cli.doctor(True, True, "2.0.2") == 1  # a relay from before there was a build


def test_a_relay_that_does_not_know_this_token_fails(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_webapp_enabled", lambda: None)
    monkeypatch.setattr(cli, "ask_relay", lambda *a, **k: {
        "status": "ok", "name": settings.NAME, "version": settings.VERSION, "build": settings.BUILD})
    assert cli.doctor(True, True, "2.0.2") == 1
    assert "does not know this Hermes home's token" in relay_line(capsys)


def registered_line(capsys) -> str:
    return next(line for line in capsys.readouterr().out.splitlines() if "registrations" in line)


def test_damaged_registrations_fail_and_are_not_taken_for_none(relay_up, data_dir, capsys):
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "devices.json").write_text('{"default": {"phone-0001": {"endpoint": "https://ntfy.sh/upSECRET"')
    assert cli.doctor(True, True, "2.0.2") == 1
    out = capsys.readouterr().out
    assert "FAIL  the registrations cannot be read (devices.json is damaged)" in out and "devices.json.corrupt" in out
    assert "no device is registered yet" not in out and "upSECRET" not in out and "All checks passed" not in out


def test_registrations_that_cannot_be_opened_fail(relay_up, data_dir, capsys):
    lock_away(data_dir / "devices.json")
    assert cli.doctor(True, True, "2.0.2") == 1
    line = registered_line(capsys)
    assert line.startswith("FAIL  the registrations cannot be read (devices.json cannot be opened (")
    assert "devices.json.corrupt" not in line


def test_a_relay_token_that_cannot_be_opened_fails_and_is_kept(relay_up, data_dir, capsys):
    token = store.relay_token()
    if os.geteuid() == 0:
        lock_away(data_dir / "relay-token")
    else:
        (data_dir / "relay-token").chmod(0)
    assert cli.doctor(True, True, "2.0.2") == 1
    out = capsys.readouterr().out
    assert "FAIL  the relay token cannot be read (relay-token cannot be opened (" in out and token not in out
    if os.geteuid() != 0:
        (data_dir / "relay-token").chmod(0o600)
        assert store.relay_token() == token


def test_settings_that_cannot_be_read_fail(relay_up, monkeypatch, capsys, caplog):
    def broken():
        raise RuntimeError("config.yaml: mapping values are not allowed here")
    monkeypatch.setattr(sys.modules["hermes_cli.config_effective"], "load_root_config", broken)
    with caplog.at_level("WARNING", logger="talaria-notify"):
        assert settings.port() == settings.DEFAULT_PORT and settings.allow_http_endpoints() is False
        assert cli.doctor(True, True, "2.0.2") == 1
    assert "FAIL  the plugin's settings cannot be read (RuntimeError); the defaults are used" in capsys.readouterr().out
    assert caplog.text.count("settings cannot be read") == 1  # said once, not at every notification


def test_settings_come_from_the_root_configuration(relay_up, hermes_config, capsys):
    hermes_config["plugins"] = {"entries": {"talaria-notify": {"settings": {"port": 9001, "allow_http_endpoints": True}}}}
    assert settings.port() == 9001 and settings.allow_http_endpoints() is True and settings.problems() == []
    for unusable in (80, "eighty", 70000):
        hermes_config["plugins"]["entries"]["talaria-notify"]["settings"]["port"] = unusable
        assert settings.port() == settings.DEFAULT_PORT
        assert cli.doctor(True, True, "2.0.2") == 1
        assert "FAIL  the `port` setting is not a number from 1024 to 65535; 8377 is used" in capsys.readouterr().out


def test_a_device_that_keeps_failing_is_a_note(relay_up, capsys):
    store.put("default", "phone-0001", store.check_target(Device().target("https://ntfy.sh/upSECRET"), allow_http=False))
    for _ in range(store.QUIET_AFTER_FAILURES):
        store.note("default", "phone-0001", "https://ntfy.sh/upSECRET", False)
    assert cli.doctor(True, True, "2.0.2") == 0
    out = capsys.readouterr().out
    assert f"note  default/phone-00: the last {store.QUIET_AFTER_FAILURES} notifications did not arrive" in out
    assert "upSECRET" not in out


def test_the_relay_is_asked_straight_whatever_proxy_the_environment_names(monkeypatch):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        nobody = probe.getsockname()[1]
    monkeypatch.setenv("TALARIA_NOTIFY_PORT", str(port))
    for name in ("http_proxy", "HTTP_PROXY", "all_proxy"):
        monkeypatch.setenv(name, f"http://127.0.0.1:{nobody}")
    monkeypatch.delenv("no_proxy", raising=False)
    monkeypatch.delenv("NO_PROXY", raising=False)
    relay_module.start()
    try:
        deadline = time.time() + 5
        while time.time() < deadline and cli.ask_relay("/health") is None:
            time.sleep(0.05)
        assert cli.ask_relay("/health")["name"] == settings.NAME
        assert cli.ask_relay()["pid"] == os.getpid()  # with the key, the whole status
    finally:
        getattr(sys, relay_module._HOLDER).stop()
        delattr(sys, relay_module._HOLDER)


def test_no_relay_fails(monkeypatch, capsys):
    monkeypatch.setattr(cli, "ask_relay", lambda *a, **k: None)
    monkeypatch.setattr(cli, "_webapp_enabled", lambda: None)
    assert cli.doctor(True, True, "2.0.2") == 1
    assert "nothing answers as the relay" in relay_line(capsys)


def hermes_home(monkeypatch, path):
    module = types.ModuleType("hermes_constants")
    module.get_hermes_home = lambda: path
    monkeypatch.setitem(sys.modules, "hermes_constants", module)


def test_the_connector_is_read_from_the_hermes_home(monkeypatch, tmp_path):
    hermes_home(monkeypatch, tmp_path)
    assert cli.connector_on_disk() == (False, None)
    folder = tmp_path / "plugins" / settings.CONNECTOR
    folder.mkdir(parents=True)
    assert cli.connector_on_disk() == (None, None)  # a folder without a manifest: cannot tell
    (folder / "plugin.yaml").write_text('name: hermes-mobile-app-connector\nlabel: x\nversion: "2.0.2"\n')
    assert cli.connector_on_disk() == (True, "2.0.2")
    (folder / "plugin.yaml").write_text("name: x\nversion: 3.1.0  # pinned\n")
    assert cli.connector_on_disk() == (True, "3.1.0")
    (folder / "plugin.yaml").write_text("name: x\n")
    assert cli.connector_on_disk() == (True, None)


def test_without_hermes_nothing_is_claimed(monkeypatch):
    monkeypatch.setitem(sys.modules, "hermes_constants", None)
    assert cli.connector_on_disk() == (None, None)
