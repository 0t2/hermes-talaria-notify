"""`hermes talaria-notify doctor`: what a person, or their Hermes, runs after installing."""
from __future__ import annotations

import json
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


def doctor(has_connector: bool | None) -> int:
    """Print one line per check. Returns 0 when notifications can work, 1 otherwise."""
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
    else:
        line(has_connector, "Hermes Mobile plugin (hermes-mobile-app-connector) is loaded" if has_connector else
             "Hermes Mobile plugin is not loaded: run `hermes plugins enable hermes-mobile-app-connector`")

    status = ask_relay()
    if status is None or status.get("name") != settings.NAME:
        line(False, f"nothing answers as the relay on {settings.relay_base()} "
                    "(is the gateway running? is another program using the port?)")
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
        line(None, "webapp.enabled is off: the app reaches Hermes through the Webapp or the dashboard, "
                   "so one of them has to be running and reachable from the phone")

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
            raise SystemExit(doctor(has_connector()))
        print("Usage: hermes talaria-notify doctor")

    def setup(subparser) -> None:
        subs = subparser.add_subparsers(dest="talaria_notify_command")
        subs.add_parser("doctor", help="Check that real-time notifications can work")
        subparser.set_defaults(func=handler)

    ctx.register_cli_command(name=settings.NAME, help="Real-time notifications for Talaria",
                             setup_fn=setup, handler_fn=handler)
