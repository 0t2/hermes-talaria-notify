"""Talaria Notify: real-time notifications for the Talaria apps.

Forwards what Hermes' own Hermes Mobile plugin sends to the UnifiedPush endpoints of the devices
registered for a profile. Nothing here may stop Hermes from starting: every failure is logged
and left behind.
"""
from __future__ import annotations

import logging

from .settings import NAME

log = logging.getLogger(NAME)


def register(ctx) -> None:
    try:
        from . import relay
        started = relay.start()
    except Exception:
        log.exception("the relay did not start; notifications fall back to the apps' own checks")
    else:
        try:
            # Turned off or removed while Hermes runs, the plugin must stop listening and sending.
            # A Hermes without this hook stops the relay when its process ends.
            on_unload = getattr(ctx, "on_unload", None)
            if callable(on_unload):
                on_unload(started.stop)
        except Exception:
            log.exception("the relay will not stop when the plugin is unloaded, only when Hermes restarts")
    try:
        from . import cli
        cli.register(ctx)
    except Exception:
        log.exception("the `hermes talaria-notify` command was not registered")
