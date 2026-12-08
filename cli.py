"""`hermes talaria-notify doctor`: what a person, or their Hermes, runs after installing."""
from __future__ import annotations

import json
import os
import re
import urllib.request

from . import settings, store


def ask_relay(path: str = "/status", timeout: float = 3) -> dict | None:
    try:
        with urllib.request.urlopen(settings.relay_base() + path, timeout=timeout) as response:
            answer = json.loads(response.read())
        return answer if isinstance(answer, dict) else None
    except Exception:
        return None


def _webapp_enabled() -> bool | None:
    try:
        from hermes_cli.config import cfg_get
        from hermes_cli.config_effective import load_root_config
        return cfg_get(load_root_config(), "webapp", "enabled", default=False) is True
    except Exception:
        return None


def connector_on_disk() -> tuple[bool | None, str | None]:
    """(installed, version) of the Hermes Mobile plugin in this Hermes home, read from its folder.
    (None, None) when that cannot be told; the version is None when the manifest does not give one."""
    try:
        from hermes_constants import get_hermes_home
        folder = get_hermes_home() / "plugins" / settings.CONNECTOR
        if not folder.is_dir():
            return False, None
        found = re.search(r"""^version:\s*["']?([^"'\s#]+)""", (folder / "plugin.yaml").read_text(), re.MULTILINE)
        return True, found.group(1) if found else None
    except Exception:
        return None, None


def _major(version: str | None) -> int | None:
    found = re.match(r"\d+", version or "")
    return int(found.group()) if found else None


def doctor(has_connector: bool | None, installed: bool | None = None, version: str | None = None) -> int:
    """Print one line per check. Returns 0 when notifications can work, 1 otherwise.

    `installed` and `version` are what `connector_on_disk` found of the Hermes Mobile plugin."""
    problems = 0

    def line(ok: bool | None, text: str) -> None:
        nonlocal problems
        problems += ok is False
        print(("ok    " if ok else "note  " if ok is None else "FAIL  ") + text)

    print(f"{settings.NAME} {settings.VERSION}")
    try:
        import cryptography  # noqa: F401  (Hermes ships it)
        line(True, "encryption library available")
    except Exception:
        line(False, "the `cryptography` package is missing from this Hermes; notifications cannot be encrypted")

    if has_connector is None:
        line(None, "could not tell whether the Hermes Mobile plugin is loaded")
    elif not has_connector and installed is False:
        line(False, "Hermes Mobile plugin is not installed: "
                    f"run `hermes plugins install {settings.CONNECTOR} --enable`")
    elif not has_connector:
        line(False, f"Hermes Mobile plugin is not loaded: run `hermes plugins enable {settings.CONNECTOR}`")
    else:
        major = _major(version)
        named = f"{settings.CONNECTOR} {version}" if version else settings.CONNECTOR
        if major is not None and major < settings.CONNECTOR_MAJOR:
            line(False, f"Hermes Mobile plugin is {version}, older than this plugin needs "
                        f"({settings.CONNECTOR_MAJOR}.x): run `hermes plugins update {settings.CONNECTOR}`")
        elif major is not None and major > settings.CONNECTOR_MAJOR:
            line(None, f"Hermes Mobile plugin is {version}; this plugin was written for "
                       f"{settings.CONNECTOR_MAJOR}.x and is not tested with it: "
                       f"run `hermes plugins update {settings.NAME}`")
        else:
            line(True, f"Hermes Mobile plugin ({named}) is loaded")

    status = ask_relay()
    if status is None or status.get("name") != settings.NAME:
        line(False, f"nothing answers as the relay on {settings.relay_base()} "
                    "(is the gateway running? is another program using the port?)")
    elif status.get("pid") == os.getpid():
        # Every process that loads the plugin tries to hold the port, this command too.
        line(False, f"the relay on {settings.relay_base()} is this command's own and ends with it: "
                    "the gateway is not running, so nothing forwards notifications")
    else:
        line(True, f"relay listening on {settings.relay_base()} (pid {status.get('pid')})")
        same = status.get("version") == settings.VERSION
        line(same, "the relay runs this version" if same else
             f"the relay still runs {status.get('version')}: restart the gateway (`hermes gateway restart`)")

    try:
        registered = store.agents()
    except Exception as error:
        registered = None
        line(False, f"the registrations cannot be read ({type(error).__name__})")
    if registered is not None:
        if registered:
            for agent, count in sorted(registered.items()):
                line(True, f"agent {agent}: {count} device(s) registered")
        else:
            line(None, "no device is registered yet: turn on real-time notifications in the Talaria app")

    webapp = _webapp_enabled()
    if webapp is False:
        line(None, "the Webapp is off (webapp.enabled). Nothing to do if your phone reaches Hermes "
                   "through the dashboard; this check cannot see a dashboard")

    for agent, devices in sorted(((status or {}).get("last") or {}).items()):
        for device_id, last in sorted(devices.items()):
            line(bool(last.get("ok")) or None, f"last push for {agent}/{device_id[:8]}: {last.get('reason')} via {last.get('host')}")

    print("All checks passed." if not problems else f"{problems} problem(s) found.")
    if not problems and registered:
        print('To test the whole path: hermes send -t push "test"')
    return 1 if problems else 0


def register(ctx) -> None:
    def has_connector() -> bool | None:
        try:
            return bool(ctx.has_plugin(settings.CONNECTOR))
        except Exception:
            return None

    def handler(args) -> None:
        if getattr(args, "talaria_notify_command", None) == "doctor":
            raise SystemExit(doctor(has_connector(), *connector_on_disk()))
        print("Usage: hermes talaria-notify doctor")

    def setup(subparser) -> None:
        subs = subparser.add_subparsers(dest="talaria_notify_command")
        subs.add_parser("doctor", help="Check that real-time notifications can work")
        subparser.set_defaults(func=handler)

    ctx.register_cli_command(name=settings.NAME, help="Real-time notifications for Talaria",
                             setup_fn=setup, handler_fn=handler)
