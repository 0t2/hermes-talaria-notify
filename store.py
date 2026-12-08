"""The devices registered for each agent (profile).

One file for every profile, in the root Hermes home, so whichever process holds the relay can
serve all of them. No relative imports: the dashboard routes load this file by path.
"""
from __future__ import annotations

import base64
import json
import os
import time
from pathlib import Path
from urllib.parse import urlsplit

MAX_DEVICES = 16  # per agent
MAX_ENDPOINT_CHARS = 2048
MAX_KINDS = 32
FILENAME = "devices.json"


class TargetError(ValueError):
    """A registration that cannot be stored. The message never repeats the value."""


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def check_target(target: object, *, allow_http: bool) -> dict:
    """The stored form of a device's registration: endpoint, p256dh and auth (unpadded base64url),
    and optionally `kinds`, the only notification kinds the device wants (all of them when absent)."""
    if not isinstance(target, dict):
        raise TargetError("expected an object with endpoint, p256dh and auth")
    endpoint, p256dh, auth = target.get("endpoint"), target.get("p256dh"), target.get("auth")
    if not isinstance(endpoint, str) or not endpoint or len(endpoint) > MAX_ENDPOINT_CHARS:
        raise TargetError("endpoint missing or too long")
    if any(ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7F for ch in endpoint):
        raise TargetError("endpoint has a space or control character")
    try:
        parts = urlsplit(endpoint)
        host = parts.hostname
        parts.port  # raises on a port that is not a number
    except ValueError:
        raise TargetError("endpoint is not a URL") from None
    if parts.scheme != "https" and not (allow_http and parts.scheme == "http"):
        raise TargetError("endpoint must be https")
    if not host or parts.username or parts.password:
        raise TargetError("endpoint host missing or carries credentials")
    try:
        public, secret = _unb64(str(p256dh or "")), _unb64(str(auth or ""))
    except Exception:
        raise TargetError("keys are not base64url") from None
    if len(public) != 65 or public[0] != 4 or len(secret) != 16:
        raise TargetError("keys have the wrong length")
    checked = {"endpoint": endpoint, "p256dh": str(p256dh).rstrip("="), "auth": str(auth).rstrip("=")}
    kinds = target.get("kinds")
    if kinds is not None:
        if (not isinstance(kinds, list) or len(kinds) > MAX_KINDS
                or not all(isinstance(kind, str) and 0 < len(kind) <= 32 and kind.isascii() for kind in kinds)):
            raise TargetError("kinds must be a short list of names")
        if kinds:
            checked["kinds"] = sorted(set(kinds))
    return checked


def keys_of(target: dict) -> tuple[bytes, bytes]:
    return _unb64(target["p256dh"]), _unb64(target["auth"])


def host_of(target: dict) -> str:
    try:
        return urlsplit(target["endpoint"]).hostname or "?"
    except ValueError:
        return "?"


def folder() -> Path:
    """`<root Hermes home>/plugin-data/talaria-notify/`, whatever profile the caller runs in."""
    override = os.environ.get("TALARIA_NOTIFY_DATA_DIR")  # tests
    if override:
        path = Path(override)
    else:
        from hermes_constants import get_default_hermes_root
        path = Path(get_default_hermes_root()) / "plugin-data" / "talaria-notify"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _change(change) -> dict:
    """Read the file under an exclusive lock, apply `change`, write it back when it returns True."""
    path = folder() / FILENAME
    with open(str(path) + ".lock", "w") as lock:
        try:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        except ImportError:  # Windows: one writer at a time is the common case there
            pass
        data = _read(path)
        if change(data):
            tmp = path.with_name(FILENAME + ".tmp")
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as out:
                json.dump(data, out)
            os.replace(tmp, path)
        return data


def devices(agent: str) -> dict:
    """device id -> registration, for one agent."""
    found = _read(folder() / FILENAME).get(agent)
    return found if isinstance(found, dict) else {}


def agents() -> dict:
    """agent -> number of devices."""
    return {agent: len(found) for agent, found in _read(folder() / FILENAME).items() if isinstance(found, dict) and found}


def put(agent: str, device_id: str, target: dict) -> int:
    """Store a checked registration. Returns the agent's device count; raises TargetError when full."""
    def change(data: dict) -> bool:
        mine = data.setdefault(agent, {})
        if device_id not in mine and len(mine) >= MAX_DEVICES:
            raise TargetError(f"{MAX_DEVICES} devices are registered already")
        mine[device_id] = dict(target, registered_at=int(time.time()))
        return True
    return len(_change(change)[agent])


def remove(agent: str, device_id: str, *, endpoint: str | None = None) -> int:
    """Remove a registration; with `endpoint`, only while it still holds that endpoint (a device
    that registered again in the meantime keeps its new one). Returns the agent's device count."""
    def change(data: dict) -> bool:
        mine = data.get(agent)
        if not isinstance(mine, dict) or device_id not in mine:
            return False
        if endpoint is not None and mine[device_id].get("endpoint") != endpoint:
            return False
        del mine[device_id]
        if not mine:
            del data[agent]
        return True
    return len(_change(change).get(agent, {}))
