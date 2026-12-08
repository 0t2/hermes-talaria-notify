"""Sends one notification to one device, and retries the sends that may still succeed."""
from __future__ import annotations

import heapq
import json
import logging
import socket
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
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

log = logging.getLogger(NAME)


@dataclass(frozen=True)
class Result:
    ok: bool
    reason: str
    retry: bool = False   # worth another attempt within seconds: no connection, timeout, 408, 5xx
    gone: bool = False    # the push server no longer knows the endpoint: 404, 410
    counts: bool = True   # a failure that says something about the registration (see store.note)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class _Watched:
    """Mixed into urllib's two HTTP handlers: notes the socket of the connection it opens, so that
    `send` can shut it when the attempt's time is up. urllib's own timeout starts again with every
    read, and so never ends an answer that comes a byte at a time."""

    def __init__(self, opened: list, deadline: float) -> None:
        super().__init__()
        self._opened, self._deadline = opened, deadline

    def do_open(self, http_class, req, **args):
        opened, deadline = self._opened, self._deadline

        class Connection(http_class):
            def connect(self) -> None:
                super().connect()
                opened.append(self.sock)
                if time.monotonic() >= deadline:  # the shutting below came before there was a socket
                    raise TimeoutError

        return super().do_open(Connection, req, **args)


class _Http(_Watched, urllib.request.HTTPHandler):
    pass


class _Https(_Watched, urllib.request.HTTPSHandler):
    pass


def fit(body: bytes) -> bytes:
    """`body` as it is when it fits one push message; otherwise a note that says only that
    something of this kind was left out. Nothing else of the message is read."""
    if len(body) <= webpush.MAX_PLAINTEXT_BYTES:
        return body
    kind = kind_of(body)
    small = {"kind": kind, "trimmed": True} if kind is not None and len(kind) <= 64 else {"trimmed": True}
    return json.dumps(small, separators=(",", ":")).encode()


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


def send(target: dict, body: bytes) -> Result:
    """One attempt, over within TIMEOUT_SECONDS (looking the host up aside, which has the
    system's own limit). Never raises, never returns or logs the endpoint."""
    try:
        scheme = urlsplit(target["endpoint"]).scheme
    except Exception:
        scheme = ""
    # Checked when the device registered, and here again: the switch may have been turned off since.
    if scheme != "https" and not (scheme == "http" and settings.allow_http_endpoints()):
        return Result(False, "the endpoint is http and allow_http_endpoints is off" if scheme == "http"
                      else "the endpoint is not https")
    try:
        sealed = webpush.encrypt(fit(body), *store.keys_of(target))
    except Exception as error:
        return Result(False, f"could not encrypt ({type(error).__name__})")
    request = urllib.request.Request(target["endpoint"], data=sealed, method="POST", headers={
        "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream",
        "TTL": str(TTL_SECONDS), "Urgency": "high", "User-Agent": USER_AGENT})
    deadline, opened = time.monotonic() + TIMEOUT_SECONDS, []

    def shut() -> None:
        for sock in opened:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    watch = threading.Timer(TIMEOUT_SECONDS, shut)
    watch.daemon = True
    watch.start()
    try:
        opener = urllib.request.build_opener(_NoRedirect(), _Http(opened, deadline), _Https(opened, deadline))
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            return Result(True, f"HTTP {response.status}")
    except urllib.error.HTTPError as error:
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
        return Result(False, "TimeoutError" if time.monotonic() >= deadline else type(error).__name__, retry=True)
    finally:
        watch.cancel()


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
        self._pool = ThreadPoolExecutor(max_workers=RETRY_WORKERS, thread_name_prefix=f"{NAME}-retry")

    def add(self, agent: str, device_id: str, target: dict, body: bytes, attempt: int = 1) -> bool:
        """Queue attempt number `attempt + 1`. False when there is none left or the queue is full."""
        if attempt > len(RETRY_DELAYS):
            return False
        with self._wake:
            if self._waiting >= MAX_WAITING:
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

    def _run(self) -> None:
        while True:
            with self._wake:
                while not self._heap or self._heap[0][0] > time.monotonic():
                    self._wake.wait(self._heap[0][0] - time.monotonic() if self._heap else 60)
                job = heapq.heappop(self._heap)[2:]
            try:
                self._pool.submit(self._attempt, *job)
            except RuntimeError:  # the process is ending
                return

    def _attempt(self, attempt: int, agent: str, device_id: str, target: dict, body: bytes) -> None:
        try:
            result = send(target, body)
        except Exception:  # `send` does not raise; should it ever, the count below must still hold
            result = Result(False, "could not send")
        with self._wake:
            self._waiting -= 1
        try:
            final = result.ok or not result.retry or not self.add(agent, device_id, target, body, attempt + 1)
            self._on_result(agent, device_id, target, result, final)
        except Exception:
            log.exception("retry failed")
