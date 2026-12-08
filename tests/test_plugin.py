"""The plugin as Hermes loads it: `register(ctx)` of the package, and what the files say of it."""
import importlib.util
import json
import re
import socket
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from talaria_notify import settings

ROOT = Path(__file__).resolve().parent.parent


class Context:
    """What `register` uses of Hermes' plugin context."""

    def __init__(self):
        self.unload, self.commands = [], []

    def on_unload(self, callback):
        self.unload.append(callback)

    def register_cli_command(self, **command):
        self.commands.append(command["name"])


class ContextBeforeUnloadHooks:
    def __init__(self):
        self.commands = []

    def register_cli_command(self, **command):
        self.commands.append(command["name"])


class ContextThatRefuses(Context):
    def on_unload(self, callback):
        raise RuntimeError("no hooks today")


@pytest.fixture
def plugin(monkeypatch):
    """The package under the kind of name Hermes gives it, on a port of its own."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    monkeypatch.setenv("TALARIA_NOTIFY_PORT", str(port))
    name = "talaria_notify_as_loaded"
    spec = importlib.util.spec_from_file_location(name, ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    module.port = port
    yield module
    held = getattr(sys, "_talaria_notify_relay", None)
    if held is not None:
        held.stop()
        delattr(sys, "_talaria_notify_relay")
    for loaded in [key for key in sys.modules if key.startswith(name + ".")]:
        del sys.modules[loaded]


def answers(port) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as response:
            return json.loads(response.read())["name"] == "talaria-notify"
    except OSError:
        return False


def free(port) -> bool:
    """Whether nothing listens on the port: bound as a server binds it, past connections aside."""
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def wait_for(condition, seconds=5):
    deadline = time.time() + seconds
    while time.time() < deadline and not condition():
        time.sleep(0.05)
    return condition()


def test_unloading_the_plugin_stops_the_relay(plugin):
    """Turned off or removed while Hermes runs, it must not go on listening and sending."""
    ctx = Context()
    plugin.register(ctx)
    assert ctx.commands == ["talaria-notify"] and len(ctx.unload) == 1
    assert wait_for(lambda: answers(plugin.port))
    ctx.unload[0]()
    assert wait_for(lambda: not answers(plugin.port))
    assert wait_for(lambda: free(plugin.port))
    ctx.unload[0]()  # asked twice, as an unload followed by a newer copy's start does


@pytest.mark.parametrize("context", [ContextBeforeUnloadHooks, ContextThatRefuses])
def test_a_hermes_without_the_unload_hook_still_gets_the_relay_and_the_command(plugin, context):
    ctx = context()
    plugin.register(ctx)
    assert ctx.commands == ["talaria-notify"]
    assert wait_for(lambda: answers(plugin.port))


def test_the_version_is_the_same_wherever_it_is_written():
    in_manifest = re.search(r'^version:\s*"([^"]+)"', (ROOT / "plugin.yaml").read_text(), re.MULTILINE).group(1)
    for_the_dashboard = json.loads((ROOT / "dashboard" / "manifest.json").read_text())["version"]
    assert settings.VERSION == in_manifest == for_the_dashboard


def test_the_connector_version_doctor_expects_is_the_one_the_manifest_requires():
    manifest = (ROOT / "plugin.yaml").read_text()
    required = re.search(r"requires_plugins:\s*\n\s*- id: (\S+)\s*\n\s*version_range: \"([^\"]+)\"", manifest)
    assert required and required.group(1) == settings.CONNECTOR
    assert required.group(2) == f">={settings.CONNECTOR_MAJOR}.0,<{settings.CONNECTOR_MAJOR + 1}"
    assert re.search(r'^name:\s*(\S+)', manifest, re.MULTILINE).group(1) == settings.NAME
    assert json.loads((ROOT / "dashboard" / "manifest.json").read_text())["name"] == settings.NAME


def test_the_build_tells_two_copies_of_one_version_apart(tmp_path):
    """Hermes installs the repository's HEAD, so the version alone does not say what code runs."""
    assert re.fullmatch(r"[0-9a-f]{12}", settings.BUILD) and settings.BUILD == settings._build()

    def build_of(folder):
        spec = importlib.util.spec_from_file_location("settings_of_a_copy", folder / "settings.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.BUILD

    copy = tmp_path / "copy"
    (copy / "dashboard").mkdir(parents=True)
    for path in [*ROOT.glob("*.py"), ROOT / "dashboard" / "plugin_api.py"]:
        (copy / path.relative_to(ROOT)).write_bytes(path.read_bytes())
    assert build_of(copy) == settings.BUILD
    for changed in ("relay.py", "dashboard/plugin_api.py"):
        with open(copy / changed, "a") as out:
            out.write("# changed\n")
        assert build_of(copy) != settings.BUILD
        (copy / changed).write_bytes((ROOT / changed).read_bytes())
    assert build_of(copy) == settings.BUILD
