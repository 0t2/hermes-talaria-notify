"""Routes the Talaria apps call, under /api/plugins/talaria-notify/ and behind the dashboard sign-in.

The profile is called `agent` here on purpose. Hermes reads a parameter named `profile`, in the
path or the query, as "hand this request to that profile's own plugins", and answers "Plugin not
found" for a profile that has not installed this one. With another name, the copy installed in
the default profile registers devices for every profile.
"""
from __future__ import annotations

import importlib
import json
import re
import sys
import time
import types
from pathlib import Path

from fastapi import APIRouter, Body, HTTPException

# Hermes imports this file alone, by path. The rest of the plugin is loaded beside it as a package
# of its own name, so that the modules' relative imports work here too.
_PACKAGE = "talaria_notify_routes"
if _PACKAGE not in sys.modules:
    _package = types.ModuleType(_PACKAGE)
    _package.__path__ = [str(Path(__file__).resolve().parent.parent)]
    sys.modules[_PACKAGE] = _package
settings = importlib.import_module(f"{_PACKAGE}.settings")
store = importlib.import_module(f"{_PACKAGE}.store")
delivery = importlib.import_module(f"{_PACKAGE}.delivery")
cli = importlib.import_module(f"{_PACKAGE}.cli")

router = APIRouter()


def _relay_url(agent: str) -> str:
    try:
        return settings.relay_url(agent, store.relay_token())
    except store.Unreadable as error:  # names the file and what is wrong with it, nothing it holds
        raise HTTPException(500, str(error)) from None


def _registered(agent: str) -> tuple[dict, str]:
    """The agent's registrations, and "ok", "damaged" or "unreadable" for the file they are in."""
    try:
        return store.devices(agent), "ok"
    except store.Damaged:
        return {}, "damaged"
    except store.Unreadable:
        return {}, "unreadable"


def _device(device_id: str, target: dict, last: dict) -> dict:
    return {"id": device_id, "host": store.host_of(target), "registered_at": target.get("registered_at"),
            "kinds": target.get("kinds"), "last": last.get(device_id),
            # How the pushes have gone for longer than the relay has run: see docs/protocol.md.
            "last_ok_at": target.get("last_ok_at"), "failures": target.get("failures", 0),
            "failing_since": target.get("failing_since"), "resting": store.resting(target)}


def _names(agent: str, device_id: str | None = None) -> None:
    if not settings.AGENT_RE.fullmatch(agent):
        raise HTTPException(400, "agent: not a profile name")
    if device_id is not None and not settings.DEVICE_RE.fullmatch(device_id):
        raise HTTPException(400, "device_id: 8 to 64 characters of A-Z a-z 0-9 _ -")


@router.get("/agents/{agent}/status")
def status(agent: str):
    """What the app needs to pair, and how the last pushes went. Never an endpoint or a key."""
    _names(agent)
    try:
        before = store.revision()
    except store.Unreadable:
        before = None
    relay = cli.ask_relay()
    relay_ok = bool(relay) and relay.get("name") == settings.NAME
    last = ((relay or {}).get("last") or {}).get(agent, {}) if relay_ok else {}
    registered, registrations = _registered(agent)
    if last:
        # Do not attach the previous device's result if the file changed during the request.
        try:
            if before != store.revision():
                last = {}
        except store.Unreadable:
            last = {}
    return {
        "protocol": settings.PROTOCOL,
        "activity": True,
        "version": settings.VERSION,
        "build": settings.BUILD,
        "relay": {"listening": relay_ok, "version": relay.get("version") if relay_ok else None,
                  "build": relay.get("build") if relay_ok else None,
                  # The routes are replaced only when the dashboard or gateway restarts; the relay at once.
                  # The version does not tell two copies apart (Hermes installs the repository's HEAD).
                  "restart_needed": relay_ok and (relay.get("version"), relay.get("build")) != (settings.VERSION, settings.BUILD)},
        "relay_url": _relay_url(agent),
        "allow_http_endpoints": settings.allow_http_endpoints(),
        "registrations": registrations,
        "devices": [_device(device_id, target, last) for device_id, target in sorted(registered.items())
                    if isinstance(target, dict)],
    }


@router.put("/agents/{agent}/devices/{device_id}")
def put_device(agent: str, device_id: str, target: dict = Body(...)):
    """Register a device, or replace its registration: {"endpoint", "p256dh", "auth"}, and
    optionally "kinds": the only notification kinds to send it (to stay inside a push server's
    daily limit, for instance)."""
    _names(agent, device_id)
    try:
        count = store.put(agent, device_id, store.check_target(
            target, allow_http=settings.allow_http_endpoints(), relay_port=settings.port()))
    except store.TargetError as error:
        raise HTTPException(400, str(error)) from None
    return {"devices": count, "relay_url": _relay_url(agent)}


@router.delete("/agents/{agent}/devices/{device_id}")
def delete_device(agent: str, device_id: str):
    """Remove a device. `devices` is what remains: at 0 the app also unpairs the profile."""
    _names(agent, device_id)
    try:
        return {"devices": store.remove(agent, device_id)}
    except store.Unreadable as error:
        raise HTTPException(500, str(error)) from None


@router.post("/private-inbox")
def private_inbox(signal: dict = Body(...)):
    """An opt-in wake-up for one Android installation. No message or Files access."""
    if not settings.private_inbox():
        raise HTTPException(404, "private inbox reminders disabled")
    if (signal.keys() != {"recipient", "kid"}
            or any(not isinstance(value, str) for value in signal.values())
            or not re.fullmatch("[0-9a-f]{16}", signal["recipient"])
            or not re.fullmatch("[0-9a-f]{24}", signal["kid"])):
        raise HTTPException(400, "invalid inbox reminder")
    try:
        matches = store.inbox_targets(signal["recipient"])
        if not matches:
            raise HTTPException(404, "unknown recipient")
        # Profiles on a phone normally share the same subscription. Fail closed on conflicts.
        if len({(device, t["endpoint"], t["p256dh"], t["auth"]) for _, device, t in matches}) != 1:
            raise HTTPException(409, "conflicting registrations")
        for agent, device, target in matches:
            if delivery.wanted(target, "private-inbox") and store.can_send(agent, device, target):
                result = delivery.send(target, b"talaria.inbox.v1." + signal["kid"].encode("ascii"))
                return {"sent": result.ok}
        return {"sent": False}
    except (store.Unreadable, KeyError, TypeError):
        raise HTTPException(500, "registrations unavailable") from None


@router.post("/agents/{agent}/devices/{device_id}/test")
def test_device(agent: str, device_id: str):
    """Send one test message straight to this device, without the Hermes Mobile plugin.

    `sent` says the push server took it. The message has no sealed part, so an app that believes
    only what Hermes sealed shows nothing for it."""
    _names(agent, device_id)
    registered, registrations = _registered(agent)
    if registrations != "ok":
        raise HTTPException(500, f"the registrations are {registrations}")
    target = registered.get(device_id)
    if not isinstance(target, dict):
        raise HTTPException(404, "this device is not registered")
    body = json.dumps({"kind": "test", "title": "Talaria", "body": "Test notification",
                       "talaria": {"test": True, "sent_at": int(time.time())}}).encode()
    result = delivery.send(target, body)
    removed = False
    if result.gone or result.ok:
        removed = store.note(agent, device_id, target["endpoint"], result.ok, target=target, gone=result.gone)
    return {"sent": result.ok, "reason": result.reason, "host": store.host_of(target), "removed": removed}
