"""The loopback relay the Hermes Mobile plugin posts to.

A profile is paired with `http://127.0.0.1:<port>/p/<agent>/<token>`; the plugin then posts every
notification to `/p/<agent>/<token>/notify`. The body is forwarded as it is, encrypted once more
for each device registered for that agent. The relay never reads it beyond its kind.

Loopback is shared with every program on the machine and with the pages of its browsers. The
token (`store.relay_token`) is what a caller has to know: a path without it is answered 404, as
if nothing were there, and `/status` tells how the pushes went only to the plugin's own parts,
which show a key made from the token. The relay also takes no request a browser made (one with
an `Origin`, or a `Host` that is not this address), none that came through a proxy, and none
that a relay sent: an endpoint that leads back here would otherwise have each notification send
itself again without end.

Every process that loads the plugin tries to own the port; the ones that cannot keep trying, so
the relay comes back when its owner exits. It serves every profile: the registrations live in the
root Hermes home.
"""
from __future__ import annotations

import hmac
import json
import logging
import os
import selectors
import socket
import sys
import threading
import time
from collections import OrderedDict
from concurrent.futures import wait
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import delivery, settings, store

RETRY_BIND_SECONDS = 5
HANDOVER_TRIES = 8               # looks at the port a quarter of a second apart, for a hand-over
MAX_REQUEST_BYTES = 64 * 1024
FIRST_ATTEMPT_WAIT_SECONDS = 12  # the Hermes Mobile plugin gives up on us after 15
REQUEST_TIMEOUT_SECONDS = 10     # for a caller to send its whole request, and for any one read or write
MAX_REQUESTS = 16                # handled at once; one more is answered 503
SEND_WORKERS = 8                 # first attempts in flight, over all agents
MAX_SENDS = 128                  # first attempts in flight or waiting for a worker
MAX_REMOVED = 32                 # recent automatic removals for doctor, across all agents
MAX_OUTCOMES = store.MAX_AGENTS * store.MAX_DEVICES + 32  # room for churn between status checks
_BUSY_BODY = b'{"status":"failed","reason":"busy"}'
_BUSY = (b"HTTP/1.0 503 Service Unavailable\r\nContent-Type: application/json\r\n"
         b"Content-Length: %d\r\n\r\n%s" % (len(_BUSY_BODY), _BUSY_BODY))
_HOLDER = "_talaria_notify_relay"  # on `sys`: how a newer copy in the same process finds this one

log = logging.getLogger(settings.NAME)


def _a_stranger_holds_the_port() -> bool:
    """Says so in the log, and returns True, when a program that is not this plugin's relay
    listens on the port. Another Hermes process that got there first answers as the relay."""
    from . import cli
    try:
        socket.create_connection(("127.0.0.1", settings.port()), timeout=1).close()
    except OSError:
        return False  # nobody there any more: the next look takes the port
    answer = cli.ask_relay("/health", timeout=2)
    if answer is not None and answer.get("name") == settings.NAME:
        return False
    log.warning("port %s is held by a program that does not answer as this plugin's relay: no notification "
                "is forwarded until it lets go of the port, or `port` is set to another one", settings.port())
    return True


class Relay:
    def __init__(self) -> None:
        self.started_at = int(time.time())
        # Replace whole records, never edit them. A snapshot may still reference an old record.
        self._last: dict[tuple[str, str, int | bytes], dict] = {}
        self._removed: OrderedDict[tuple[str, str], dict] = OrderedDict()
        self.sent = 0
        self.failed = 0
        self._lock = threading.Lock()
        self._probing: set[tuple[str, str]] = set()  # failing devices with a probe queued or running
        self._retrier = delivery.Retrier(self._note)
        self._sender = delivery.Sender()
        # One pool for every notification; its threads start with the first send.
        self._pool = delivery.Workers(SEND_WORKERS, f"{settings.NAME}-send")
        self._room = threading.BoundedSemaphore(MAX_SENDS)
        self._server: ThreadingHTTPServer | None = None
        self._stopping = threading.Event()
        self._wakeup: socket.socket | None = None
        self._gate = threading.Lock()  # `stop` and the listener agree on the wake socket under it

    # -- outcomes ---------------------------------------------------------------------------

    def _prune(self, outcomes: dict, removed: dict) -> bool:
        """Drop results for old registrations, including deletions in another process.
        Read after copying the maps, then drop only records that have not since changed."""
        if not outcomes and not removed:
            return True
        try:
            current = store.registrations(store.revision())
        except Exception as error:
            log.warning("could not check the registrations (%s)", type(error).__name__)
            return False
        stale = [key for key in outcomes if key[:2] not in current or current[key[:2]].identity != key[2]]
        replaced = [key for key in removed if key in current]
        if stale or replaced:
            with self._lock:
                for key in stale:
                    if self._last.get(key) is outcomes.pop(key):
                        del self._last[key]
                for key in replaced:
                    if self._removed.get(key) is removed.pop(key):
                        del self._removed[key]
        return True

    def _note(self, agent: str, device_id: str, target: dict, result: delivery.Result, final: bool) -> None:
        host, removed = store.host_of(target), False
        try:
            if result.gone or result.ok or (final and result.counts):
                removed = store.note(agent, device_id, target["endpoint"], result.ok, target=target, gone=result.gone)
        except Exception as error:
            log.warning("could not keep how a push ended (%s)", type(error).__name__)
        key = (agent, device_id, store.registration_id(target))
        outcome = {"at": int(time.time()), "ok": result.ok, "reason": result.reason, "host": host,
                   "retrying": not final, "removed": removed}
        full = None
        with self._lock:
            if result.ok:
                self.sent += 1
            elif final:
                self.failed += 1
            if removed:
                self._last.pop(key, None)
                self._removed[key[:2]] = outcome
                self._removed.move_to_end(key[:2])
                if len(self._removed) > MAX_REMOVED:
                    self._removed.popitem(last=False)
            elif key in self._last or len(self._last) < MAX_OUTCOMES:
                self._last[key] = outcome
            else:
                # A relay can go its entire lifetime without a status request.
                full = self._last.copy()
        if full and self._prune(full, {}):
            with self._lock:
                # Keep any newer result recorded while reading the file.
                if len(self._last) < MAX_OUTCOMES:
                    self._last.setdefault(key, outcome)
        if result.ok:
            log.info("sent to %s: %s", host, result.reason)
        else:
            log.warning("%s to %s: %s%s", "retrying" if not final else "failed", host, result.reason,
                        " (registration removed)" if removed else "")

    def deliver(self, agent: str, body: bytes, *, activity: bool = False) -> dict:
        """Send `body` to every device of `agent`: one attempt each now, further ones in the background."""
        try:
            targets = store.devices(agent)
        except Exception as error:
            # An Unreadable names the file and what is wrong with it, nothing of what it holds.
            log.warning("could not read the registrations: %s",
                        error if isinstance(error, store.Unreadable) else type(error).__name__)
            return {"status": "failed", "reason": "registrations unreadable", "devices": 0}
        if activity:
            targets = {key: target for key, target in targets.items() if target.get("activity") is True}
            body = delivery.ACTIVITY_PREFIX + str(int(time.time())).encode("ascii") + b"." + body
            # A partial snapshot could incorrectly clear other active sessions.
            if not targets or len(body) > delivery.webpush.MAX_PLAINTEXT_BYTES:
                return {"status": "ignored"}
        elif body.startswith(delivery.ACTIVITY_PREFIX):
            return {"status": "ignored"}
        elif not targets:
            return {"status": "failed", "reason": "no device is registered for this agent", "devices": 0}
        else:
            kind, body = delivery.prepare(body)
            targets = {device_id: target for device_id, target in targets.items() if delivery.wanted(target, kind)}
        if not targets:
            return {"status": "skipped", "reason": "no device wants this kind", "devices": 0}

        def release(probe: tuple[str, str] | None) -> None:
            if probe is not None:
                with self._lock:
                    self._probing.remove(probe)
            self._room.release()

        def first(device_id: str, target: dict, probe: tuple[str, str] | None) -> str:
            try:
                try:
                    if not store.can_send(agent, device_id, target):
                        return "failed"
                except Exception as error:
                    log.warning("could not check the registration (%s)", type(error).__name__)
                    return "failed"
                result = self._sender.send(target, body)
                # Snapshots supersede one another. Never retry or count them as notification failures.
                if activity:
                    return "sent" if result and result.ok else "failed"
                if result is None:
                    return "failed"
                retrying = (not result.ok and result.retry and probe is None
                            and self._retrier.add(agent, device_id, target, body))
                self._note(agent, device_id, target, result, final=not retrying)
                return "sent" if result.ok else "retrying" if retrying else "failed"
            finally:
                release(probe)

        def cancelled(attempt, probe) -> None:
            if attempt.cancelled():
                release(probe)

        attempts, outcomes = [], []
        for device_id, target in targets.items():
            if store.resting(target) or (activity and store.failing(target)):
                continue
            if not self._room.acquire(blocking=False):
                if not activity:
                    self._note(agent, device_id, target,
                               delivery.Result(False, "too many sends are waiting", counts=False), final=True)
                outcomes.append("failed")
                continue
            probe = (agent, device_id) if store.failing(target) else None
            if probe is not None:
                # Claim the probe before queueing it. Another notification can arrive before
                # this one records its outcome and starts the next quiet period.
                with self._lock:
                    if probe in self._probing:
                        self._room.release()
                        continue
                    self._probing.add(probe)
            try:
                attempt = self._pool.submit(first, device_id, target, probe)
                attempt.add_done_callback(lambda future, key=probe: cancelled(future, key))
                attempts.append(attempt)
            except RuntimeError:  # this copy was told to stop
                release(probe)
                outcomes.append("failed")
        if not attempts and not outcomes:
            return {"status": "failed", "reason": "every device failed too often and is tried again later",
                    "devices": len(targets), "sent": 0}
        # An attempt that is still running when the wait ends goes on and is noted when it ends;
        # the answer counts it as failed, and keeps what the others achieved.
        done, late = wait(attempts, timeout=FIRST_ATTEMPT_WAIT_SECONDS)
        outcomes += ["failed" if attempt.cancelled() or attempt.exception() else attempt.result() for attempt in done]
        outcomes += ["failed"] * len(late)
        status = "sent" if "sent" in outcomes else "retrying" if "retrying" in outcomes else "failed"
        return {"status": status, "devices": len(targets), "sent": outcomes.count("sent")}

    def knows(self, token: str) -> bool:
        """Whether `token` is the one in the paired address. Compared in constant time."""
        return self._same(token, store.relay_token)

    def trusts(self, key: str) -> bool:
        """Whether `key` is what the plugin's own parts show to be told how the pushes went."""
        return self._same(key, store.status_key)

    def _same(self, given: str, secret) -> bool:
        try:
            return hmac.compare_digest(given.encode(), secret().encode())
        except Exception as error:
            log.warning("could not read the relay token: %s", type(error).__name__)
            return False

    def identity(self) -> dict:
        """What anyone on the machine may know: that the relay is here, and which copy it is."""
        return {"status": "ok", "name": settings.NAME, "version": settings.VERSION, "build": settings.BUILD}

    def status(self) -> dict:
        with self._lock:
            sent, failed = self.sent, self.failed
            outcomes, removed = self._last.copy(), self._removed.copy()
        last = {}
        if self._prune(outcomes, removed):
            # All fields are scalars. Give the caller its own dictionaries at every level.
            for (agent, device_id, _), record in outcomes.items():
                last.setdefault(agent, {})[device_id] = record.copy()
            for (agent, device_id), record in removed.items():
                last.setdefault(agent, {})[device_id] = record.copy()
        return dict(self.identity(), protocol=settings.PROTOCOL, pid=os.getpid(), started_at=self.started_at,
                    sent=sent, failed=failed, waiting=self._retrier.waiting(), last=last)

    # -- the listener -----------------------------------------------------------------------

    def stop(self) -> None:
        """Asked by Hermes when it unloads the plugin, and by a newer copy of the plugin in this
        process (an update without a restart). Safe to ask twice."""
        with self._gate:
            if not self._stopping.is_set():
                self._stopping.set()
                if self._wakeup is not None:
                    self._wakeup.send(b"\0")
        self._sender.stop()
        self._retrier.stop()
        self._pool.stop()

    def serve(self) -> None:
        relay = self

        slots = threading.BoundedSemaphore(MAX_REQUESTS)

        class Server(ThreadingHTTPServer):
            daemon_threads = True
            allow_reuse_port = False  # one owner of the port, whatever the standard library's default
            if os.name == "nt":
                # SO_REUSEADDR lets a second program bind a port in use there; POSIX needs it to
                # bind again at once after a restart.
                allow_reuse_address = False

                def server_bind(self) -> None:
                    self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                    super().server_bind()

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

            def setup(self) -> None:
                super().setup()
                # `timeout` starts again with every read. This ends the reading of a request that
                # comes a byte at a time, so that it cannot hold one of the MAX_REQUESTS for good.
                self._late = False
                self._watch = threading.Timer(REQUEST_TIMEOUT_SECONDS, self._too_late)
                self._watch.daemon = True
                self._watch.start()

            def _too_late(self) -> None:
                self._late = True
                try:
                    self.connection.shutdown(socket.SHUT_RD)
                except OSError:
                    pass

            def _arrived(self) -> bool:
                """Whether the whole request came in time. Asked once it has been read."""
                self._watch.cancel()
                return not self._late

            def send_error(self, *args, **kwargs) -> None:
                if not self._late:  # what was cut off is not answered, like any caller that went silent
                    super().send_error(*args, **kwargs)

            def finish(self) -> None:
                self._watch.cancel()
                super().finish()

            def _refused(self) -> bool:
                """Answers 403 to a request a browser made, or a proxy passed on. A page anywhere
                can post to loopback, and reach it under a name of its own (DNS rebinding); neither
                comes without an `Origin` and with this address as `Host`. A caller that names no
                host is no browser. A proxy in front would make every caller a local one, and may
                put this address in `Host` itself; it says so in the headers it adds."""
                host = self.headers.get("Host")
                here = self.server.server_address[1]
                proxied = any(name.lower() in ("forwarded", "via") or name.lower().startswith("x-forwarded-")
                              for name in self.headers.keys())
                if self.headers.get("Origin") is None and not proxied and (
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
                if not self._arrived() or self._refused():
                    return
                if self.path == "/health":
                    self._answer(200, relay.identity())
                elif self.path == "/status":
                    # How the pushes went (agents, devices, hosts, times) is for the plugin's own
                    # parts. Anyone else is told what `/health` tells.
                    scheme, _, key = (self.headers.get("Authorization") or "").partition(" ")
                    trusted = scheme.lower() == "bearer" and relay.trusts(key.strip())
                    self._answer(200, relay.status() if trusted else relay.identity())
                else:
                    self._answer(404, {"status": "not_found"})

            def do_POST(self) -> None:
                if self._late or self._refused():
                    return
                if (self.headers.get("User-Agent") or "").startswith(f"{settings.NAME}/"):
                    # A device's endpoint leads back here, straight or through a proxy. Not 404 or
                    # 5xx: the sender neither retries a 403 nor takes it for a forgotten endpoint.
                    self._answer(403, {"status": "failed", "reason": "sent by a relay"})
                    return
                if self.headers.get("Content-Length") is None:
                    # A body sent in chunks would be read as empty, and an empty message forwarded.
                    self._answer(411, {"status": "failed", "reason": "length required"})
                    return
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0 or length > MAX_REQUEST_BYTES:
                    self._answer(413, {"status": "failed", "reason": "request too large"})
                    return
                body = self.rfile.read(length) if length else b""
                if not self._arrived() or len(body) != length:
                    return  # the caller stopped half-way: nothing is forwarded, nothing is said
                parts = self.path.split("?")[0].strip("/").split("/")
                if (len(parts) != 4 or parts[0] != "p" or not settings.AGENT_RE.fullmatch(parts[1])
                        or not relay.knows(parts[2])):
                    self._answer(404, {"status": "not_found"})
                elif parts[3] == "activity":
                    self._answer(200, relay.deliver(parts[1], body, activity=True))
                elif parts[3] != "notify":
                    self._answer(200, {"status": "ignored"})
                else:
                    # Always 200: the Hermes Mobile plugin logs a body that says "failed".
                    self._answer(200, relay.deliver(parts[1], body))

            def log_message(self, *args) -> None:
                pass

        waited, warned = 0, False
        while not self._stopping.is_set():
            try:
                server = Server(("127.0.0.1", settings.port()), Handler)
            except OSError:
                # Another process (or the copy being replaced) holds the port. Look again soon at
                # first, for the hand-over; then at the pace of an owner that may exit some day.
                if self._stopping.wait(0.25 if waited < HANDOVER_TRIES else RETRY_BIND_SECONDS):
                    break
                waited += 1
                # Past the hand-over, and then about once a minute until it has been said once.
                if not warned and waited >= HANDOVER_TRIES and (waited - HANDOVER_TRIES) % 12 == 0:
                    warned = _a_stranger_holds_the_port()
                continue
            try:
                reader, writer = socket.socketpair()
                with reader, writer, selectors.DefaultSelector() as ready:
                    ready.register(reader, selectors.EVENT_READ)
                    ready.register(server, selectors.EVENT_READ)
                    server.timeout = 0  # readiness is handled by the selector, including on stop
                    with self._gate:
                        if self._stopping.is_set():
                            break
                        self._server, self._wakeup = server, writer
                    try:
                        log.info("relay listening on 127.0.0.1:%s (pid %s)", server.server_address[1], os.getpid())
                        while not self._stopping.is_set():
                            ready.select()
                            if not self._stopping.is_set():
                                server.handle_request()
                    finally:
                        with self._gate:
                            self._server = self._wakeup = None
            finally:
                server.server_close()
            waited, warned = 0, False


def start() -> Relay:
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
    return relay
