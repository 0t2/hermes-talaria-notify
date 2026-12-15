"""The plugin as Hermes loads it: `register(ctx)` of the package, and what the files say of it."""
import importlib.util
import json
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pytest

from talaria_notify import settings
from helpers import Device, PushServer, RawServer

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


def test_unloading_the_plugin_stops_the_relay(plugin, monkeypatch):
    """Turned off or removed while Hermes runs, it must not go on listening and sending."""
    ctx = Context()
    plugin.register(ctx)
    assert ctx.commands == ["talaria-notify"] and len(ctx.unload) == 1
    assert wait_for(lambda: answers(plugin.port))
    relay = getattr(sys, "_talaria_notify_relay")
    delivery, store = (sys.modules[f"{plugin.__name__}.{name}"] for name in ("delivery", "store"))
    monkeypatch.setenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", "1")
    monkeypatch.setattr(delivery, "RETRY_DELAYS", (0.01, 10))
    server = PushServer()
    try:
        server.answers["/push"] = [503, 503]
        store.put("default", "phone-0001", Device().target(server.url("/push")))
        existing = set(threading.enumerate())
        assert relay.deliver("default", b"{}")["status"] == "retrying"

        def retry_is_waiting():
            with relay._retrier._wake:
                return any(job[2] == 2 for job in relay._retrier._heap)

        assert wait_for(retry_is_waiting)
        workers = {thread for thread in threading.enumerate()
                   if thread not in existing and thread.name.startswith(settings.NAME)}
        started = time.monotonic()
        ctx.unload[0]()
        assert time.monotonic() - started < 0.2
        assert relay.status()["waiting"] == 0
        assert wait_for(lambda: not any(thread.is_alive() for thread in workers), seconds=1)
        assert wait_for(lambda: free(plugin.port))
        assert not answers(plugin.port) and len(server.received) == 2
        ctx.unload[0]()  # asked twice, as an unload followed by a newer copy's start does
    finally:
        ctx.unload[0]()
        server.close()


def test_process_exit_does_not_wait_for_sends_or_retries(monkeypatch):
    monkeypatch.setenv("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS", "1")
    monkeypatch.setenv("no_proxy", "*")
    silent = RawServer()
    try:
        child = """
import sys
import types
from pathlib import Path

package = types.ModuleType('talaria_notify')
package.__path__ = [str(Path.cwd())]
sys.modules[package.__name__] = package
sys.path.insert(0, 'tests')
from talaria_notify import delivery, relay, store
from helpers import Device

delivery.TIMEOUT_SECONDS = 10
delivery.RETRY_DELAYS = (0,)
relay.FIRST_ATTEMPT_WAIT_SECONDS = 0.5
running = relay.Relay()
target = Device().target(f'http://127.0.0.1:{sys.argv[1]}/push')
for i in range(16):
    store.put('default', f'device-{i:04d}', target)
running._retrier.add('default', 'device-0000', store.devices('default')['device-0000'], b'{}')
running.deliver('default', b'{}')
print('main finished', flush=True)
"""
        result = subprocess.run([sys.executable, "-B", "-c", child, str(silent.port)],
                                cwd=ROOT, capture_output=True, text=True, check=True, timeout=2)
        assert result.stdout.strip() == "main finished"
        assert len(silent.connections) == 9  # eight first attempts and one retry were underway
    finally:
        silent.close()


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
