import sys
import types

import pytest

from talaria_notify import cli, settings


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
