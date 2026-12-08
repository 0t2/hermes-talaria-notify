"""Loads the plugin as a package named `talaria_notify`, the way Hermes loads it under its own
name, and points the registrations at a temporary folder."""
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if "talaria_notify" not in sys.modules:
    package = types.ModuleType("talaria_notify")
    package.__path__ = [str(ROOT)]
    sys.modules["talaria_notify"] = package


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("TALARIA_NOTIFY_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", raising=False)
    monkeypatch.delenv("TALARIA_NOTIFY_PORT", raising=False)
    return tmp_path / "data"


@pytest.fixture(autouse=True)
def hermes_config(monkeypatch):
    """Stands for Hermes' own configuration, where the plugin reads its settings: the dict is the
    root `config.yaml`, empty until a test fills it in."""
    config: dict = {}

    def cfg_get(node, *keys, default=None):
        for key in keys:
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node

    package = types.ModuleType("hermes_cli")
    package.__path__ = []
    reader, effective = types.ModuleType("hermes_cli.config"), types.ModuleType("hermes_cli.config_effective")
    reader.cfg_get, effective.load_root_config = cfg_get, lambda: config
    for module in (package, reader, effective):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    return config


class _PluginRootIsNotATestPackage:
    """The plugin root has an `__init__.py` (Hermes needs it), which would make pytest import the
    root as a test package under a name its relative imports cannot use."""

    @pytest.hookimpl(tryfirst=True)
    def pytest_collect_directory(self, path, parent):
        if Path(path).resolve() == ROOT:
            return pytest.Dir.from_parent(parent, path=path)
        return None


def pytest_configure(config):
    config.pluginmanager.register(_PluginRootIsNotATestPackage(), "talaria-notify-root")


def pytest_addoption(parser):
    parser.addoption("--no-skips", action="store_true",
                     help="A skipped test fails the run: for CI, where every package the tests need is installed.")


def pytest_sessionfinish(session, exitstatus):
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    if session.config.getoption("--no-skips") and reporter is not None and reporter.stats.get("skipped"):
        reporter.write_line("--no-skips: tests were skipped", red=True)
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
