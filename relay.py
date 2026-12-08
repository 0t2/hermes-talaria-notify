"""The loopback relay the Hermes Mobile plugin posts to.

A profile is paired with `http://127.0.0.1:<port>/p/<agent>`; the plugin then posts every
notification to `/p/<agent>/notify`. The body is forwarded as it is, encrypted once more for each
device registered for that agent. The relay never reads it beyond trimming one that is too long.

Every process that loads the plugin tries to own the port; the ones that cannot keep trying, so
the relay comes back when its owner exits. It serves every profile: the registrations live in the
root Hermes home.
"""
from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import delivery, settings, store

RETRY_BIND_SECONDS = 5
MAX_REQUEST_BYTES = 64 * 1024
FIRST_ATTEMPT_WAIT_SECONDS = 12  # the Hermes Mobile plugin gives up on us after 15
_HOLDER = "_talaria_notify_relay"  # on `sys`: how a newer copy in the same process finds this one

log = logging.getLogger(settings.NAME)


class Relay:
    def __init__(self) -> None:
        self.started_at = int(time.time())
        self.last: dict[str, dict[str, dict]] = {}  # agent -> device id -> the latest outcome
        self.sent = 0
        self.failed = 0
        self._lock = threading.Lock()
        self._retrier = delivery.Retrier(self._note)
        self._server: ThreadingHTTPServer | None = None
        self._stopping = False

    # -- outcomes ---------------------------------------------------------------------------

    def _note(self, agent: str, device_id: str, target: dict, result: delivery.Result, final: bool) -> None:
        host = store.host_of(target)
        if result.gone:
            try:
                store.remove(agent, device_id, endpoint=target["endpoint"])
            except Exception:
                log.exception("could not remove a registration the push server no longer knows")
        with self._lock:
            if result.ok:
                self.sent += 1
            elif final:
                self.failed += 1
            self.last.setdefault(agent, {})[device_id] = {
                "at": int(time.time()), "ok": result.ok, "reason": result.reason, "host": host,
                "retrying": not final, "removed": result.gone}
        if result.ok:
            log.info("sent to %s: %s", host, result.reason)
        else:
            log.warning("%s to %s: %s%s", "retrying" if not final else "failed", host, result.reason,
                        " (registration removed)" if result.gone else "")

    def deliver(self, agent: str, body: bytes) -> dict:
        """Send `body` to every device of `agent`: one attempt each now, further ones in the background."""
        try:
            targets = store.devices(agent)
        except Exception as error:
            log.warning("could not read the registrations: %s", type(error).__name__)
            return {"status": "failed", "reason": "registrations unreadable", "devices": 0}
        if not targets:
            return {"status": "failed", "reason": "no device is registered for this agent", "devices": 0}
        kind = delivery.kind_of(body)
        targets = {device_id: target for device_id, target in targets.items() if delivery.wanted(target, kind)}
        if not targets:
            return {"status": "skipped", "reason": "no device wants this kind", "devices": 0}

        def first(item) -> str:
            device_id, target = item
            result = delivery.send(target, body)
            retrying = not result.ok and result.retry and self._retrier.add(agent, device_id, target, body)
            self._note(agent, device_id, target, result, final=not retrying)
            return "sent" if result.ok else "retrying" if retrying else "failed"

        pool = ThreadPoolExecutor(max_workers=min(8, len(targets)), thread_name_prefix=f"{settings.NAME}-send")
        try:
            outcomes = list(pool.map(first, targets.items(), timeout=FIRST_ATTEMPT_WAIT_SECONDS))
        except Exception:
            outcomes = ["failed"]
        finally:
            pool.shutdown(wait=False)
        status = "sent" if "sent" in outcomes else "retrying" if "retrying" in outcomes else "failed"
        return {"status": status, "devices": len(targets), "sent": outcomes.count("sent")}

    def status(self) -> dict:
        with self._lock:
            return {"status": "ok", "name": settings.NAME, "version": settings.VERSION,
                    "protocol": settings.PROTOCOL, "pid": os.getpid(), "started_at": self.started_at,
                    "sent": self.sent, "failed": self.failed, "waiting": self._retrier.waiting(),
                    "last": json.loads(json.dumps(self.last))}

    # -- the listener -----------------------------------------------------------------------

    def stop(self) -> None:
        """Asked by a newer copy of the plugin in this process (an update without a restart)."""
        self._stopping = True
        server = self._server
        if server is not None:
            server.shutdown()

    def serve(self) -> None:
        relay = self

        class Handler(BaseHTTPRequestHandler):
            server_version = f"{settings.NAME}/{settings.VERSION}"

            def _answer(self, code: int, payload: dict) -> None:
                data = json.dumps(payload).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:
                if self.path == "/health":
                    self._answer(200, {"status": "ok", "name": settings.NAME, "version": settings.VERSION})
                elif self.path == "/status":
                    self._answer(200, relay.status())
                else:
                    self._answer(404, {"status": "not_found"})

            def do_POST(self) -> None:
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_REQUEST_BYTES:
                    self._answer(413, {"status": "failed", "reason": "request too large"})
                    return
                body = self.rfile.read(length) if length else b""
                parts = self.path.split("?")[0].strip("/").split("/")
                if len(parts) != 3 or parts[0] != "p" or not settings.AGENT_RE.fullmatch(parts[1]):
                    self._answer(404, {"status": "not_found"})
                elif parts[2] != "notify":
                    # Live Activity snapshots and device wakes: nothing on Android reads them.
                    self._answer(200, {"status": "ignored"})
                else:
                    # Always 200: the Hermes Mobile plugin logs a body that says "failed".
                    self._answer(200, relay.deliver(parts[1], body))

            def log_message(self, *args) -> None:
                pass

        waited = 0
        while not self._stopping:
            try:
                server = ThreadingHTTPServer(("127.0.0.1", settings.port()), Handler)
            except OSError:
                # Another process (or the copy being replaced) holds the port. Look again soon at
                # first, for the hand-over; then at the pace of an owner that may exit some day.
                time.sleep(0.25 if waited < 8 else RETRY_BIND_SECONDS)
                waited += 1
                continue
            server.daemon_threads = True
            self._server = server
            log.info("relay listening on 127.0.0.1:%s (pid %s)", settings.port(), os.getpid())
            try:
                server.serve_forever()
            finally:
                self._server = None
                server.server_close()
            waited = 0


def start() -> None:
    """Start this copy's relay, after asking an older copy in the same process to stop."""
    old = getattr(sys, _HOLDER, None)
    if old is not None:
        try:
            old.stop()
        except Exception:
            log.warning("could not stop the previous copy of the relay", exc_info=True)
    relay = Relay()
    setattr(sys, _HOLDER, relay)
    threading.Thread(target=relay.serve, name=settings.NAME, daemon=True).start()
