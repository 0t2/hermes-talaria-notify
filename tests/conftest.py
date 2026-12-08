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
