"""Settings and shared constants. No relative imports: the dashboard routes load this file by path."""
from __future__ import annotations

import os
import re

NAME = "talaria-notify"
VERSION = "0.1.0"
PROTOCOL = 1
DEFAULT_PORT = 8377
CONNECTOR = "hermes-mobile-app-connector"
CONNECTOR_MAJOR = 2  # plugin.yaml: requires_plugins ">=2.0,<3"

AGENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
DEVICE_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def _settings() -> dict:
    """`plugins.entries.talaria-notify.settings` of the root Hermes home; {} when it cannot be read."""
    try:
        from hermes_cli.config import cfg_get
        from hermes_cli.config_effective import load_root_config
        found = cfg_get(load_root_config(), "plugins", "entries", NAME, "settings", default={})
        return found if isinstance(found, dict) else {}
    except Exception:
        return {}


def port() -> int:
    raw = os.environ.get("TALARIA_NOTIFY_PORT") or _settings().get("port") or DEFAULT_PORT
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_PORT
    return value if 1024 <= value <= 65535 else DEFAULT_PORT


def allow_http_endpoints() -> bool:
    env = os.environ.get("TALARIA_NOTIFY_ALLOW_HTTP_ENDPOINTS")
    if env is not None:
        return env.strip().lower() in ("1", "true", "yes", "on")
    return _settings().get("allow_http_endpoints") is True


def relay_base() -> str:
    return f"http://127.0.0.1:{port()}"


def relay_url(agent: str, token: str) -> str:
    """What a device pairs the agent's profile with, through the Hermes Mobile plugin's /pair.
    `token` is `store.relay_token()`: the relay answers 404 to a path without it."""
    return f"{relay_base()}/p/{agent}/{token}"
