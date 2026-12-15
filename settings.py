"""Settings and shared constants. No relative imports: the dashboard routes load this file by path."""
from __future__ import annotations

import hashlib
import logging
import os
import re
from pathlib import Path

NAME = "talaria-notify"
VERSION = "0.2.0"
PROTOCOL = 1
DEFAULT_PORT = 8377
CONNECTOR = "hermes-mobile-app-connector"
CONNECTOR_MAJOR = 2  # plugin.yaml: requires_plugins ">=2.0,<3"

AGENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
DEVICE_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")

log = logging.getLogger(NAME)


def _build() -> str:
    """A short hash of the plugin's code as it is on disk now. Hermes installs the repository's
    HEAD, so two copies of one version can differ; the relay and the routes each say which one
    they loaded, and a difference means Hermes still runs part of the older one."""
    root, digest = Path(__file__).resolve().parent, hashlib.sha256()
    try:
        for path in sorted(root.glob("*.py")) + [root / "dashboard" / "plugin_api.py"]:
            digest.update(path.name.encode() + b"\0" + path.read_bytes() + b"\0")
    except OSError:
        return "unknown"
    return digest.hexdigest()[:12]


BUILD = _build()  # of this copy, taken when it was loaded

_unread: str | None = None  # why the settings could not be read, the last time they were asked for


def _settings() -> dict:
    """`plugins.entries.talaria-notify.settings` of the root Hermes home; {} when it cannot be
    read, which is logged once and which `problems` reports."""
    global _unread
    try:
        from hermes_cli.config import cfg_get
        from hermes_cli.config_effective import load_root_config
        found = cfg_get(load_root_config(), "plugins", "entries", NAME, "settings", default={})
    except Exception as error:
        if _unread is None:
            log.warning("the plugin's settings cannot be read (%s); the defaults are used", type(error).__name__)
        _unread = type(error).__name__
        return {}
    _unread = None
    return found if isinstance(found, dict) else {}


def _port_setting() -> object:
    return os.environ.get("TALARIA_NOTIFY_PORT") or _settings().get("port") or DEFAULT_PORT


def _port_of(raw: object) -> int | None:
    try:
        value = int(raw)  # type: ignore[call-overload]
    except (TypeError, ValueError):
        return None
    return value if 1024 <= value <= 65535 else None


def port() -> int:
    return _port_of(_port_setting()) or DEFAULT_PORT


def private_inbox() -> bool:
    env = os.environ.get("TALARIA_NOTIFY_PRIVATE_INBOX")
    if env is not None:
        return env.strip().lower() in ("1", "true", "yes", "on")
    return _settings().get("private_inbox") is True


def allow_http_endpoints() -> bool:
    env = os.environ.get("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS")
    if env is not None:
        return env.strip().lower() in ("1", "true", "yes", "on")
    return _settings().get("allow_http_endpoints") is True


def problems() -> list[str]:
    """What is wrong with the settings, for `doctor`. Nothing here raises: a setting that cannot
    be used gives way to its default, and without this nobody would be told."""
    found = []
    _settings()  # so that `_unread` is of now
    if _unread is not None:
        found.append(f"the plugin's settings cannot be read ({_unread}); the defaults are used")
    if _port_of(_port_setting()) is None:
        found.append(f"the `port` setting is not a number from 1024 to 65535; {DEFAULT_PORT} is used")
    return found


def relay_base() -> str:
    return f"http://127.0.0.1:{port()}"


def relay_url(agent: str, token: str) -> str:
    """What a device pairs the agent's profile with, through the Hermes Mobile plugin's /pair.
    `token` is `store.relay_token()`: the relay answers 404 to a path without it."""
    return f"{relay_base()}/p/{agent}/{token}"
