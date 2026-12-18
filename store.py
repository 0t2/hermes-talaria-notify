"""The devices registered for each agent (profile).

One file for every profile, in the root Hermes home, so whichever process holds the relay can
serve all of them. No relative imports: the dashboard routes load this file by path.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import socket
import time
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlsplit

MAX_DEVICES = 16  # per agent
MAX_AGENTS = 64   # that hold a registration; a Hermes has a handful of profiles
MAX_ENDPOINT_CHARS = 2048
MAX_KINDS = 32
QUIET_AFTER_FAILURES = 5           # notifications in a row that did not reach a device
PROBE_SECONDS = 15 * 60            # how often such a device is still tried
FORGET_AFTER_SECONDS = 30 * 86400  # failing for this long, a registration is removed
OK_WRITE_SECONDS = 3600            # `last_ok_at` is written at most this often
FILENAME = "devices.json"
TOKEN_FILENAME = "relay-token"
_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{32,128}$")
_P256DH_RE = re.compile(r"[A-Za-z0-9_-]{87}=?")  # 65 bytes
_AUTH_RE = re.compile(r"[A-Za-z0-9_-]{22}={0,2}")  # 16 bytes

log = logging.getLogger("talaria-notify")


class TargetError(ValueError):
    """A registration that cannot be stored. The message never repeats the value."""


class Unreadable(OSError):
    """`devices.json` or `relay-token` is there and cannot be used. Not the same as a file that
    is not there: nothing is made in its place. The message names the file, never what it holds."""


class Damaged(Unreadable):
    """The file opens and does not hold what it should."""


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _on_curve(public: bytes) -> bool:
    try:
        from cryptography.hazmat.primitives.asymmetric import ec
    except ImportError:  # `doctor` says so; nothing can be sent without it either way
        return True
    try:
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), public)
    except ValueError:
        return False
    return True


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
    if not endpoint.isascii() or any(ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7F for ch in endpoint):
        raise TargetError("endpoint has a space, a control character or one outside ASCII")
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
    # The exact form first: the decoder skips what is not base64, and what is stored is the text.
    if not isinstance(p256dh, str) or not isinstance(auth, str) \
            or not _P256DH_RE.fullmatch(p256dh) or not _AUTH_RE.fullmatch(auth):
        raise TargetError("keys are not base64url of the right length")
    public = _unb64(p256dh.rstrip("="))
    if public[0] != 4 or not _on_curve(public):
        raise TargetError("p256dh is not a public key")
    checked = {"endpoint": endpoint, "p256dh": p256dh.rstrip("="), "auth": auth.rstrip("=")}
    if target.get("activity") is True:
        checked["activity"] = True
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
    """The file's content; {} when there is no file. Raises Unreadable when it is there and
    cannot be opened, Damaged when it does not hold the registrations."""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return {}
    except OSError as error:
        raise Unreadable(f"{path.name} cannot be opened ({type(error).__name__})") from None
    try:
        data = json.loads(raw)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise Damaged(f"{path.name} is damaged")
    return data


def _read_to_register(path: Path) -> dict:
    """A registration can start a new file, keeping a damaged one as `devices.json.corrupt`.
    A file that cannot be opened still raises."""
    try:
        return _read(path)
    except Damaged:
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


def _change(change, *, registering: bool = False) -> dict:
    """Read the file under an exclusive lock, apply `change`, write it back when it returns True."""
    path = folder() / FILENAME
    with _locked():
        data = _read_to_register(path) if registering else _read(path)
        if change(data):
            _write(path, json.dumps(data))
        return data


def _token_in(path: Path) -> str | None:
    """The token the file holds; None when there is no file, or no token in it. Raises Unreadable
    when the file is there and cannot be opened: a new token unpairs every profile, which is not
    the answer to a fault that may pass."""
    try:
        text = path.read_text(encoding="ascii").strip()
    except FileNotFoundError:
        return None
    except OSError as error:
        raise Unreadable(f"{path.name} cannot be opened ({type(error).__name__})") from None
    except ValueError:
        return None
    return text if _TOKEN_RE.fullmatch(text) else None


def relay_token() -> str:
    """The secret part of the relay's address, in `relay-token` beside the registrations: made
    once, by whichever process asks first, and the same for every process and profile after that.
    Never to be logged or put in an answer other than the `relay_url` behind the sign-in.
    Raises Unreadable when the file cannot be opened."""
    path = folder() / TOKEN_FILENAME
    found = _token_in(path)
    if found is None:
        with _locked():
            found = _token_in(path)  # another process may have made it meanwhile
            if found is None:
                if path.exists():
                    log.warning("%s held no token and is made anew; every profile has to be paired again", TOKEN_FILENAME)
                found = secrets.token_urlsafe(32)
                _write(path, found)
    return found


def status_key() -> str:
    """What the plugin's own parts show the relay to be told how the pushes went. Made from the
    token, so that asking never hands the token itself to whatever program holds the port."""
    return hmac.new(relay_token().encode(), b"talaria-notify status", hashlib.sha256).hexdigest()


def devices(agent: str) -> dict:
    """device id -> registration, for one agent. Raises Unreadable."""
    found = _read(folder() / FILENAME).get(agent)
    return found if isinstance(found, dict) else {}


def inbox_targets(recipient: str) -> list[tuple[str, str, dict]]:
    """All profiles for the installation in one snapshot. Never send to an arbitrary endpoint."""
    data = _read(folder() / FILENAME)
    return [(agent, device, target)
            for agent, devices in data.items() if isinstance(devices, dict)
            for device, target in devices.items() if isinstance(target, dict)
            and hashlib.sha256(device.encode()).hexdigest()[:16] == recipient]


def agents() -> dict:
    """agent -> number of devices. Raises Unreadable."""
    return {agent: len(found) for agent, found in _read(folder() / FILENAME).items() if isinstance(found, dict) and found}


def revision() -> tuple | None:
    """Writers replace the whole file, including writers in another Hermes process."""
    path = folder() / FILENAME
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    except OSError as error:
        raise Unreadable(f"{path.name} cannot be opened ({type(error).__name__})") from None
    return path, info.st_ino, info.st_mtime_ns, info.st_ctime_ns


class _Registration(NamedTuple):
    identity: int | bytes
    endpoint_hash: bytes
    failed_at: int | None


def _endpoint_hash(target: dict) -> bytes:
    return hashlib.sha256(str(target.get("endpoint")).encode("utf-8", "surrogatepass")).digest()


@lru_cache(maxsize=1)
def registrations(revision: tuple | None) -> dict[tuple[str, str], _Registration]:
    """Read-only index for workers and status checks. Keep no endpoints or keys between requests."""
    data = _read(revision[0]) if revision else {}
    return {(agent, device_id): _Registration(registration_id(target), _endpoint_hash(target),
                                             _count(target.get("failed_at")) if failing(target) else None)
            for agent, devices in data.items() if isinstance(devices, dict)
            for device_id, target in devices.items() if isinstance(target, dict)}


def registration_id(target: dict) -> int | bytes:
    """An older dashboard writes no generation number. Compare the fields it did write,
    excluding delivery history, without keeping endpoints or keys in the relay's index.
    Two identical registrations in the same second are indistinguishable on that dashboard."""
    generation = target.get("registration")
    if type(generation) is int:
        return generation
    fields = ("registered_at", "endpoint", "p256dh", "auth", "kinds", "activity")
    identity = [target.get(field) for field in fields]
    return hashlib.sha256(json.dumps(identity).encode()).digest()


def put(agent: str, device_id: str, target: dict) -> int:
    """Store a checked registration. Returns the agent's device count; raises TargetError when full."""
    def change(data: dict) -> bool:
        if agent not in data and len(data) >= MAX_AGENTS:
            raise TargetError(f"{MAX_AGENTS} agents have devices registered already")
        mine = data.setdefault(agent, {})
        if device_id not in mine and len(mine) >= MAX_DEVICES:
            raise TargetError(f"{MAX_DEVICES} devices are registered already")
        # A device can register again at the same endpoint in the very same second.
        mine[device_id] = dict(target, registered_at=int(time.time()), registration=secrets.randbits(96))
        return True
    return len(_change(change, registering=True)[agent])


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


def _count(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def failing(target: dict) -> bool:
    """Whether the last QUIET_AFTER_FAILURES notifications in a row did not reach this device.
    Such a device is tried once every PROBE_SECONDS, without retries, until a push goes through."""
    return _count(target.get("failures")) >= QUIET_AFTER_FAILURES


def _quiet(failed_at: int) -> bool:
    return 0 <= time.time() - failed_at < PROBE_SECONDS


def resting(target: dict) -> bool:
    """Whether this device is left out for now: failing, and tried less than PROBE_SECONDS ago."""
    return failing(target) and _quiet(_count(target.get("failed_at")))


def can_send(agent: str, device_id: str, target: dict) -> bool:
    """Recheck a queued attempt on its worker. A test push may have cleared the failures,
    or another notification may have started a new quiet period while this job waited."""
    current = registrations(revision()).get((agent, device_id))
    return (current is not None and current.identity == registration_id(target)
            and current.endpoint_hash == _endpoint_hash(target)
            and (current.failed_at is None or not _quiet(current.failed_at)))


def note(agent: str, device_id: str, endpoint: str, ok: bool, *, target: dict | None = None,
         gone: bool = False) -> bool:
    """Keep how the pushes to a registration end: `last_ok_at`, and while they fail `failures`
    (notifications in a row), `failing_since` and `failed_at`. A success is written when it ends
    a run of failures, otherwise at most once in OK_WRITE_SECONDS. Return True only for a removal
    (gone or failing for FORGET_AFTER_SECONDS). A replacement registration is left alone."""
    removed = False

    def change(data: dict) -> bool:
        nonlocal removed
        mine = data.get(agent)
        entry = mine.get(device_id) if isinstance(mine, dict) else None
        if not isinstance(entry, dict) or entry.get("endpoint") != endpoint:
            return False
        if target is not None and registration_id(entry) != registration_id(target):
            return False
        now = int(time.time())
        if ok:
            if "failures" not in entry and now - _count(entry.get("last_ok_at")) < OK_WRITE_SECONDS:
                return False
            for key in ("failures", "failing_since", "failed_at"):
                entry.pop(key, None)
            entry["last_ok_at"] = now
            return True
        entry["failures"] = _count(entry.get("failures")) + 1
        entry["failing_since"] = _count(entry.get("failing_since")) or now
        entry["failed_at"] = now
        if gone or now - entry["failing_since"] >= FORGET_AFTER_SECONDS:
            del mine[device_id]
            if not mine:
                del data[agent]
            removed = True
        return True

    _change(change)
    return removed
