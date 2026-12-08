"""The devices registered for each agent (profile).

One file for every profile, in the root Hermes home, so whichever process holds the relay can
serve all of them. No relative imports: the dashboard routes load this file by path.
"""
from __future__ import annotations

import base64
import ipaddress
import json
import logging
import os
import re
import secrets
import socket
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

MAX_DEVICES = 16  # per agent
MAX_AGENTS = 64   # that hold a registration; a Hermes has a handful of profiles
MAX_ENDPOINT_CHARS = 2048
MAX_KINDS = 32
FILENAME = "devices.json"
TOKEN_FILENAME = "relay-token"
_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{32,128}$")

log = logging.getLogger("talaria-notify")


class TargetError(ValueError):
    """A registration that cannot be stored. The message never repeats the value."""


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _is_this_machine(host: str) -> bool:
    """Whether `host` is an address of loopback, written in any way a connection would take.
    A name that only resolves to one is not seen here; the relay refuses what a relay sent."""
    host = host.rstrip(".").lower()
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        try:
            address = ipaddress.ip_address(socket.inet_aton(host))  # 127.1, 2130706433, 0x7f.0.0.1
        except (OSError, ValueError):
            return False
    address = getattr(address, "ipv4_mapped", None) or address
    return address.is_loopback or address.is_unspecified


def check_target(target: object, *, allow_http: bool, relay_port: int | None = None) -> dict:
    """The stored form of a device's registration: endpoint, p256dh and auth (unpadded base64url),
    and optionally `kinds`, the only notification kinds the device wants (all of them when absent).

    `relay_port` is the relay's own port: an endpoint there would send each notification back in."""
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
        port = parts.port  # raises on a port that is not a number
    except ValueError:
        raise TargetError("endpoint is not a URL") from None
    if parts.scheme != "https" and not (allow_http and parts.scheme == "http"):
        raise TargetError("endpoint must be https")
    if not host or parts.username or parts.password:
        raise TargetError("endpoint host missing or carries credentials")
    if relay_port is not None and (port or (443 if parts.scheme == "https" else 80)) == relay_port and _is_this_machine(host):
        raise TargetError("endpoint is this plugin's own relay")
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
    """The file's content; {} when it is missing, unreadable or damaged."""
    try:
        data = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _read_to_change(path: Path) -> dict:
    """As `_read`, for a writer: a file that is there and cannot be read is not written over.
    A damaged one is kept beside it as `devices.json.corrupt`; one that cannot be opened raises."""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        data = None
    if isinstance(data, dict):
        return data
    os.replace(path, path.with_name(FILENAME + ".corrupt"))
    log.warning("%s was damaged and is kept as %s.corrupt; the devices in it have to register again", FILENAME, FILENAME)
    return {}


@contextmanager
def _locked():
    """One writer at a time, over every process that has the plugin loaded."""
    with open(str(folder() / FILENAME) + ".lock", "w") as lock:
        try:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        except ImportError:  # Windows: one writer at a time is the common case there
            pass
        yield


def _write(path: Path, text: str) -> None:
    """Private to the user, and on disk before it takes the old file's place."""
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        out.write(text)
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp, path)


def _change(change) -> dict:
    """Read the file under an exclusive lock, apply `change`, write it back when it returns True."""
    path = folder() / FILENAME
    with _locked():
        data = _read_to_change(path)
        if change(data):
            _write(path, json.dumps(data))
        return data


def _token_in(path: Path) -> str | None:
    try:
        text = path.read_text(encoding="ascii").strip()
    except (OSError, ValueError):
        return None
    return text if _TOKEN_RE.fullmatch(text) else None


def relay_token() -> str:
    """The secret part of the relay's address, in `relay-token` beside the registrations: made
    once, by whichever process asks first, and the same for every process and profile after that.
    Never to be logged or put in an answer other than the `relay_url` behind the sign-in."""
    path = folder() / TOKEN_FILENAME
    found = _token_in(path)
    if found is None:
        with _locked():
            found = _token_in(path)  # another process may have made it meanwhile
            if found is None:
                found = secrets.token_urlsafe(32)
                _write(path, found)
    return found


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
        if agent not in data and len(data) >= MAX_AGENTS:
            raise TargetError(f"{MAX_AGENTS} agents have devices registered already")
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
