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
        relay.start()
    except Exception:
        log.exception("the relay did not start; notifications fall back to the apps' own checks")
    try:
        from . import cli
        cli.register(ctx)
    except Exception:
        log.exception("the `hermes talaria-notify` command was not registered")
