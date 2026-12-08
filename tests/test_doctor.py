import os
import socket
import sys
import time
import types

import pytest

from talaria_notify import cli, relay as relay_module, settings


@pytest.fixture
def relay_up(monkeypatch):
    monkeypatch.setattr(cli, "ask_relay", lambda *a, **k: {"name": settings.NAME, "version": settings.VERSION, "pid": 1})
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
    from talaria_notify import store
    token = store.relay_token()
    cli.doctor(True, True, "2.0.2")
    assert token not in capsys.readouterr().out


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
