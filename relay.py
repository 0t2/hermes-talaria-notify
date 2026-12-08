"""The loopback relay the Hermes Mobile plugin posts to.

A profile is paired with `http://127.0.0.1:<port>/p/<agent>/<token>`; the plugin then posts every
notification to `/p/<agent>/<token>/notify`. The body is forwarded as it is, encrypted once more
for each device registered for that agent. The relay never reads it beyond its kind.

Loopback is shared with every program on the machine and with the pages of its browsers. The
token (`store.relay_token`) is what a caller has to know: a path without it is answered 404, as
if nothing were there. The relay also takes no request a browser made (one with an `Origin`, or
a `Host` that is not this address) and none that a relay sent: an endpoint that leads back here
would otherwise have each notification send itself again without end.

Every process that loads the plugin tries to own the port; the ones that cannot keep trying, so
the relay comes back when its owner exits. It serves every profile: the registrations live in the
root Hermes home.
"""
from __future__ import annotations

import hmac
import json
import logging
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import delivery, settings, store

RETRY_BIND_SECONDS = 5
MAX_REQUEST_BYTES = 64 * 1024
FIRST_ATTEMPT_WAIT_SECONDS = 12  # the Hermes Mobile plugin gives up on us after 15
REQUEST_TIMEOUT_SECONDS = 10     # for a caller to send its request, and to take the answer
MAX_REQUESTS = 16                # handled at once; one more is answered 503
SEND_WORKERS = 8                 # first attempts in flight, over all agents
MAX_SENDS = 128                  # first attempts in flight or waiting for a worker
_BUSY_BODY = b'{"status":"failed","reason":"busy"}'
_BUSY = (b"HTTP/1.0 503 Service Unavailable\r\nContent-Type: application/json\r\n"
         b"Content-Length: %d\r\n\r\n%s" % (len(_BUSY_BODY), _BUSY_BODY))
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
        # One pool for every notification; its threads start with the first send.
        self._pool = ThreadPoolExecutor(max_workers=SEND_WORKERS, thread_name_prefix=f"{settings.NAME}-send")
        self._room = threading.BoundedSemaphore(MAX_SENDS)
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

        def first(device_id: str, target: dict) -> str:
            try:
                result = delivery.send(target, body)
                retrying = not result.ok and result.retry and self._retrier.add(agent, device_id, target, body)
                self._note(agent, device_id, target, result, final=not retrying)
                return "sent" if result.ok else "retrying" if retrying else "failed"
            finally:
                self._room.release()

        attempts, outcomes = [], []
        for device_id, target in targets.items():
            if not self._room.acquire(blocking=False):
                self._note(agent, device_id, target, delivery.Result(False, "too many sends are waiting"), final=True)
                outcomes.append("failed")
                continue
            try:
                attempts.append(self._pool.submit(first, device_id, target))
            except RuntimeError:  # this copy was told to stop
                self._room.release()
                outcomes.append("failed")
        # An attempt that is still running when the wait ends goes on and is noted when it ends;
        # the answer counts it as failed, and keeps what the others achieved.
        done, late = wait(attempts, timeout=FIRST_ATTEMPT_WAIT_SECONDS)
        outcomes += ["failed" if attempt.exception() else attempt.result() for attempt in done]
        outcomes += ["failed"] * len(late)
        status = "sent" if "sent" in outcomes else "retrying" if "retrying" in outcomes else "failed"
        return {"status": status, "devices": len(targets), "sent": outcomes.count("sent")}

    def knows(self, token: str) -> bool:
        """Whether `token` is the one in the paired address. Compared in constant time."""
        try:
            return hmac.compare_digest(token.encode(), store.relay_token().encode())
        except Exception as error:
            log.warning("could not read the relay token: %s", type(error).__name__)
            return False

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
        self._pool.shutdown(wait=False)  # what was handed to it is still sent
        server = self._server
        if server is not None:
            server.shutdown()

    def serve(self) -> None:
        relay = self

        slots = threading.BoundedSemaphore(MAX_REQUESTS)

        class Server(ThreadingHTTPServer):
            daemon_threads = True

            def process_request(self, request, client_address) -> None:
                if not slots.acquire(blocking=False):
                    try:
                        request.sendall(_BUSY)
                    except OSError:
                        pass
                    self.shutdown_request(request)
                    return
                try:
                    super().process_request(request, client_address)
                except BaseException:
                    slots.release()
                    raise

            def process_request_thread(self, request, client_address) -> None:
                try:
                    super().process_request_thread(request, client_address)
                finally:
                    slots.release()

        class Handler(BaseHTTPRequestHandler):
            server_version = f"{settings.NAME}/{settings.VERSION}"
            timeout = REQUEST_TIMEOUT_SECONDS

            def _refused(self) -> bool:
                """Answers 403 to a request a browser made. A page anywhere can post to loopback,
                and reach it under a name of its own (DNS rebinding); neither comes without an
                `Origin` and with this address as `Host`. A caller that names no host is no browser."""
                host = self.headers.get("Host")
                here = self.server.server_address[1]
                if self.headers.get("Origin") is None and (
                        host is None or host.strip().lower() in (f"127.0.0.1:{here}", f"localhost:{here}")):
                    return False
                self._answer(403, {"status": "failed", "reason": "not a local caller"})
                return True

            def _answer(self, code: int, payload: dict) -> None:
                data = json.dumps(payload).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:
                if self._refused():
                    return
                if self.path == "/health":
                    self._answer(200, {"status": "ok", "name": settings.NAME, "version": settings.VERSION})
                elif self.path == "/status":
                    self._answer(200, relay.status())
                else:
                    self._answer(404, {"status": "not_found"})

            def do_POST(self) -> None:
                if self._refused():
                    return
                if (self.headers.get("User-Agent") or "").startswith(f"{settings.NAME}/"):
                    # A device's endpoint leads back here, straight or through a proxy. Not 404 or
                    # 5xx: the sender neither retries a 403 nor takes it for a forgotten endpoint.
                    self._answer(403, {"status": "failed", "reason": "sent by a relay"})
                    return
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_REQUEST_BYTES:
                    self._answer(413, {"status": "failed", "reason": "request too large"})
                    return
                body = self.rfile.read(length) if length else b""
                parts = self.path.split("?")[0].strip("/").split("/")
                if (len(parts) != 4 or parts[0] != "p" or not settings.AGENT_RE.fullmatch(parts[1])
                        or not relay.knows(parts[2])):
                    self._answer(404, {"status": "not_found"})
                elif parts[3] != "notify":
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
                server = Server(("127.0.0.1", settings.port()), Handler)
            except OSError:
                # Another process (or the copy being replaced) holds the port. Look again soon at
                # first, for the hand-over; then at the pace of an owner that may exit some day.
                time.sleep(0.25 if waited < 8 else RETRY_BIND_SECONDS)
                waited += 1
                continue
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
