"""Sends one notification to one device, and retries the sends that may still succeed."""
from __future__ import annotations

import heapq
import http.client
import json
import logging
import queue
import selectors
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import Future
from dataclasses import dataclass
from urllib.parse import urlsplit

from . import settings, store, webpush
from .settings import NAME, VERSION

TTL_SECONDS = 86400
TIMEOUT_SECONDS = 10      # for one attempt, from its start to the push server's answer
RETRY_DELAYS = (1, 2, 4)  # seconds from one failed attempt to the start of the next
RETRY_WORKERS = 4         # retries in flight at once
MAX_WAITING = 256         # retries waiting for their time or for a worker
USER_AGENT = f"{NAME}/{VERSION}"  # the relay refuses what arrives under this name: see relay.py
# System lookups can outlive an attempt. Keep the same cap across reloads and dashboard imports.
_LOOKUPS = sys.__dict__.setdefault("_talaria_notify_lookups", threading.BoundedSemaphore(16))

log = logging.getLogger(NAME)


@dataclass(frozen=True)
class Result:
    ok: bool
    reason: str
    retry: bool = False   # worth another attempt within seconds
    gone: bool = False    # the push server no longer knows the endpoint: 404, 410
    counts: bool = True   # a failure that says something about the registration (see store.note)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class _LookupBusy(OSError):
    pass


class _Attempt:
    """One deadline for name resolution, TCP connections, TLS, and the HTTP exchange."""

    def __init__(self) -> None:
        self.deadline = time.monotonic() + TIMEOUT_SECONDS
        self._lock = threading.Lock()
        self._resolved = threading.Event()
        self._aborted = False
        self._socket = None

    def remaining(self) -> float:
        left = self.deadline - time.monotonic()
        if self._aborted or left <= 0:
            raise TimeoutError
        return left

    def abort(self) -> None:
        with self._lock:
            self._aborted = True
            self._resolved.set()
            if self._socket is not None:
                try:
                    self._socket.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def _addresses(self, host, port) -> list:
        # getaddrinfo has no timeout. Bound the number still in libc so slow DNS cannot create
        # a thread for every new push. The lookup itself holds no reference to the attempt.
        self.remaining()
        if not _LOOKUPS.acquire(blocking=False):
            raise _LookupBusy
        resolved, result = self._resolved, []

        def lookup():
            try:
                result.append(socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM))
            except Exception as error:
                result.append(error)
            finally:
                _LOOKUPS.release()
                resolved.set()

        try:
            threading.Thread(target=lookup, daemon=True).start()
        except BaseException:
            _LOOKUPS.release()
            raise
        resolved.wait(self.remaining())
        self.remaining()
        answer = result[0]
        if isinstance(answer, Exception):
            raise answer
        return answer

    def connect(self, address, _timeout, source_address):
        addresses = self._addresses(*address)
        error = OSError("no address to connect to")
        for index, (family, kind, proto, _, peer) in enumerate(addresses):
            left = self.remaining()
            # A silent address gets at most its share of the remaining time. The last address
            # can use all the time left, and a refused connection gives up its share at once.
            until = time.monotonic() + left / (len(addresses) - index)
            sock = socket.socket(family, kind, proto)
            try:
                with self._lock:
                    self.remaining()
                    self._socket = sock
                if source_address:
                    sock.bind(source_address)
                sock.setblocking(False)
                try:
                    sock.connect(peer)
                except BlockingIOError:
                    with selectors.DefaultSelector() as ready:
                        ready.register(sock, selectors.EVENT_WRITE)
                        while True:
                            left = min(self.remaining(), until - time.monotonic())
                            if left <= 0:
                                raise TimeoutError
                            # shutdown may not wake an unconnected socket, so check for aborts here.
                            if ready.select(min(left, 0.05)):
                                code = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                                if code:
                                    raise OSError(code, "connect failed")
                                break
                sock.settimeout(self.remaining())
                return sock
            except OSError as failure:
                sock.close()
                error = failure
        raise error

    def wrap(self, context, sock, *, server_hostname):
        with self._lock:
            sock.settimeout(self.remaining())
            sock = self._socket = context.wrap_socket(
                sock, server_hostname=server_hostname, do_handshake_on_connect=False)
        try:
            sock.do_handshake()
            sock.settimeout(self.remaining())
            return sock
        except BaseException:
            sock.close()
            raise


class _WatchedContext:
    def __init__(self, context, attempt: _Attempt) -> None:
        self._context, self._attempt = context, attempt

    def wrap_socket(self, sock, *, server_hostname):
        return self._attempt.wrap(self._context, sock, server_hostname=server_hostname)


class _Watched:
    """Give urllib our connector and track the socket through the TLS handshake and HTTP reads."""

    def __init__(self, attempt: _Attempt) -> None:
        super().__init__()
        self._attempt = attempt

    def do_open(self, http_class, req, **args):
        attempt = self._attempt

        class Connection(http_class):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                # If HTTPConnection stops calling _create_connection, DNS and TCP escape the
                # deadline and the socket is unavailable to the watchdog. A change to
                # HTTPSConnection's _context.wrap_socket call can break HTTPS or leave the TLS
                # socket untracked. The standard library uses _tunnel_host to pick the TLS peer.
                self._create_connection = attempt.connect
                if isinstance(self, http.client.HTTPSConnection):
                    self._context = _WatchedContext(self._context, attempt)

        return super().do_open(Connection, req, **args)


class _Http(_Watched, urllib.request.HTTPHandler):
    pass


class _Https(_Watched, urllib.request.HTTPSHandler):
    pass


def prepare(body: bytes) -> tuple[str | None, bytes]:
    """Read the original kind for filtering, even when it is too long to go in a trimmed push.
    First attempts and retries share the same plaintext, encrypted afresh for each send."""
    kind = kind_of(body)
    if len(body) <= webpush.MAX_PLAINTEXT_BYTES:
        return kind, body
    small = {"kind": kind, "trimmed": True} if kind is not None and len(kind) <= 64 else {"trimmed": True}
    return kind, json.dumps(small, separators=(",", ":")).encode()


def fit(body: bytes) -> bytes:
    """A direct send can also start with a full notification. Prepared bodies already fit."""
    return body if len(body) <= webpush.MAX_PLAINTEXT_BYTES else prepare(body)[1]


def kind_of(body: bytes) -> str | None:
    """The notification's kind, which the Hermes Mobile plugin leaves readable: reply, delivery,
    approval and so on. None when the body is not what we expect; such a body is sent to everyone."""
    try:
        kind = json.loads(body).get("kind")
    except Exception:
        return None
    return kind if isinstance(kind, str) else None


def wanted(target: dict, kind: str | None) -> bool:
    """Whether this device asked for this kind. A device that named no kinds gets all of them."""
    kinds = target.get("kinds")
    return kind is None or not kinds or kind in kinds


def send(target: dict, body: bytes, *, attempt: _Attempt | None = None) -> Result:
    """One attempt within TIMEOUT_SECONDS. Never returns or logs the endpoint."""
    attempt = attempt or _Attempt()
    try:
        scheme = urlsplit(target["endpoint"]).scheme
    except Exception:
        scheme = ""
    # Checked when the device registered, and here again: the switch may have been turned off since.
    if scheme != "https" and not (scheme == "http" and settings.allow_http_endpoints()):
        return Result(False, "the endpoint is http and allow_http_endpoints is off" if scheme == "http"
                      else "the endpoint is not https", counts=False)
    try:
        sealed = webpush.encrypt(fit(body), *store.keys_of(target))
    except Exception as error:
        return Result(False, f"could not encrypt ({type(error).__name__})", counts=False)
    request = urllib.request.Request(target["endpoint"], data=sealed, method="POST", headers={
        "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream",
        "TTL": str(TTL_SECONDS), "Urgency": "high", "User-Agent": USER_AGENT})
    watch = threading.Timer(attempt.deadline - time.monotonic(), attempt.abort)
    watch.daemon = True
    watch.start()
    try:
        opener = urllib.request.build_opener(_NoRedirect(), _Http(attempt), _Https(attempt))
        with opener.open(request, timeout=attempt.remaining()) as response:
            attempt.remaining()
            return Result(True, f"HTTP {response.status}")
    except urllib.error.HTTPError as error:
        error.close()
        if time.monotonic() >= attempt.deadline:
            return Result(False, "TimeoutError", retry=True)
        code = error.code
        if code == 429:
            # The push server's quota (on ntfy.sh, a daily number of messages). Asking again within
            # seconds only spends more of it; the app's own check brings the report later.
            return Result(False, "HTTP 429: the push server's message limit is reached", counts=False)
        if code == 507:
            # ntfy's answer for a UnifiedPush topic that has no subscriber now: the ntfy app is gone
            # from the device or has not connected yet. It is a 5xx so that nobody forgets the
            # endpoint for it (ntfy answers 410 once the topic was left for long); asking again
            # within seconds changes nothing.
            return Result(False, "HTTP 507: the push server has no subscriber for this device")
        return Result(False, f"HTTP {code}", retry=code == 408 or code >= 500, gone=code in (404, 410))
    except Exception as error:  # DNS, TLS, refused, timeout: the class name says enough
        if isinstance(error, urllib.error.URLError) and isinstance(error.reason, _LookupBusy):
            return Result(False, "too many name lookups are in progress", retry=True, counts=False)
        return Result(False, "TimeoutError" if time.monotonic() >= attempt.deadline else type(error).__name__, retry=True)
    finally:
        watch.cancel()


class Sender:
    """Tracks active attempts so the relay can interrupt them on unload."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stopped = False
        self._active: set[_Attempt] = set()

    def send(self, target: dict, body: bytes) -> Result | None:
        attempt = _Attempt()
        with self._lock:
            if self._stopped:
                return None
            self._active.add(attempt)
        try:
            result = send(target, body, attempt=attempt)
        finally:
            with self._lock:
                self._active.remove(attempt)
        return None if self._stopped else result

    def stop(self) -> None:
        with self._lock:
            self._stopped = True
            active = tuple(self._active)
        for attempt in active:
            attempt.abort()


class Workers:
    """A fixed number of daemon workers. The caller bounds how many jobs it submits."""

    def __init__(self, count: int, name: str) -> None:
        self._count, self._name = count, name
        self._jobs = queue.SimpleQueue()
        self._threads: list[threading.Thread] = []
        self._lock = threading.Lock()
        self._stopped = False

    def submit(self, call, *args) -> Future:
        future = Future()
        with self._lock:
            if self._stopped:
                raise RuntimeError("workers have stopped")
            if len(self._threads) < self._count:
                thread = threading.Thread(target=self._run, name=self._name, daemon=True)
                thread.start()
                self._threads.append(thread)
            self._jobs.put((future, call, args))
        return future

    def stop(self) -> None:
        with self._lock:
            if self._stopped:
                return
            self._stopped = True
            while True:
                try:
                    future, _, _ = self._jobs.get_nowait()
                except queue.Empty:
                    break
                future.cancel()
                future.set_running_or_notify_cancel()  # wake callers in futures.wait()
            for _ in self._threads:
                self._jobs.put(None)

    def _run(self) -> None:
        while (job := self._jobs.get()) is not None:
            future, call, args = job
            if self._stopped:
                future.cancel()
            if future.set_running_or_notify_cancel():
                try:
                    future.set_result(call(*args))
                except BaseException as error:
                    future.set_exception(error)
            del job, future, call, args  # release the notification while waiting for another job


class Retrier:
    """Later attempts for sends that failed in a way that may pass. One daemon thread keeps the
    times and hands each attempt that is due to a few workers of its own, so a push server that
    does not answer holds one of them for TIMEOUT_SECONDS and neither the other retries nor the
    first attempts. What is still waiting when the process ends is dropped (the app's own check,
    a few minutes later, still finds the report)."""

    def __init__(self, on_result):
        self._on_result = on_result  # (agent, device_id, target, Result, final: bool)
        self._heap: list = []
        self._wake = threading.Condition()
        self._thread: threading.Thread | None = None
        self._count = 0
        self._waiting = 0  # for their time, for a worker, or being sent
        self._stopped = False
        self._sender = Sender()
        self._pool = Workers(RETRY_WORKERS, f"{NAME}-retry")

    def add(self, agent: str, device_id: str, target: dict, body: bytes, attempt: int = 1) -> bool:
        """Queue attempt number `attempt + 1`. False when there is none left or the queue is full."""
        if attempt > len(RETRY_DELAYS):
            return False
        with self._wake:
            if self._stopped or self._waiting >= MAX_WAITING:
                return False
            self._waiting += 1
            self._count += 1
            heapq.heappush(self._heap, (time.monotonic() + RETRY_DELAYS[attempt - 1], self._count,
                                        attempt, agent, device_id, target, body))
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._run, name=f"{NAME}-retry", daemon=True)
                self._thread.start()
            self._wake.notify()
        return True

    def waiting(self) -> int:
        with self._wake:
            return self._waiting

    def stop(self) -> None:
        with self._wake:
            self._stopped = True
            self._heap.clear()
            self._waiting = 0
            self._wake.notify()
        self._sender.stop()
        self._pool.stop()

    def _run(self) -> None:
        while True:
            with self._wake:
                if not self._heap:
                    self._thread = None  # add starts it again if another retry is queued
                    return
                left = self._heap[0][0] - time.monotonic()
                if left > 0:
                    self._wake.wait(left)
                    continue
                job = heapq.heappop(self._heap)[2:]
            try:
                self._pool.submit(self._attempt, *job)
            except RuntimeError:  # the retrier has been stopped
                return

    def _attempt(self, attempt: int, agent: str, device_id: str, target: dict, body: bytes) -> None:
        # A waiting job can outlive the registration. Read it on the worker, outside the queue
        # lock, and never redirect a notification to the device that took its place.
        try:
            current = store.devices(agent).get(device_id)
            same = (isinstance(current, dict) and current.get("endpoint") == target.get("endpoint")
                    and store.registration_id(current) == store.registration_id(target))
        except Exception as error:
            log.warning("could not check a registration before retrying (%s)", type(error).__name__)
            result = Result(False, "could not check the registration", counts=False)
        else:
            if same:
                try:
                    result = self._sender.send(target, body)
                except Exception:  # A failed send must still free the slot.
                    result = Result(False, "could not send")
            else:
                log.info("cancelled a retry for a removed or replaced registration")
                result = None
        with self._wake:
            if self._stopped:
                return
            self._waiting -= 1
        if result is None:
            return
        try:
            final = result.ok or not result.retry or not self.add(agent, device_id, target, body, attempt + 1)
            self._on_result(agent, device_id, target, result, final)
        except Exception:
            log.exception("retry failed")
