"""Sends one notification to one device, and retries the sends that may still succeed."""
from __future__ import annotations

import heapq
import json
import logging
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import store, webpush
from .settings import NAME, VERSION

TTL_SECONDS = 86400
TIMEOUT_SECONDS = 10
RETRY_DELAYS = (1, 2, 4)  # seconds before the second, third and fourth attempt
MAX_WAITING = 256

log = logging.getLogger(NAME)


@dataclass(frozen=True)
class Result:
    ok: bool
    reason: str
    retry: bool = False  # worth another attempt within seconds: no connection, timeout, 408, 5xx
    gone: bool = False   # the push server no longer knows the endpoint: 404, 410


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fit(body: bytes) -> bytes:
    """`body` as it is when it fits one push message; otherwise what the app needs to fetch the
    rest itself: the kind and the session, without the sealed preview."""
    if len(body) <= webpush.MAX_PLAINTEXT_BYTES:
        return body
    try:
        message = json.loads(body)
        hermes = message.get("hermes") if isinstance(message.get("hermes"), dict) else {}
        small = {"kind": message.get("kind"), "trimmed": True,
                 "hermes": {key: hermes[key] for key in ("session_id", "source") if key in hermes}}
        if "event_id" in message:
            small["event_id"] = message["event_id"]
    except Exception:
        small = {"trimmed": True}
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
    """One attempt. Never raises, never returns or logs the endpoint."""
    try:
        sealed = webpush.encrypt(fit(body), *store.keys_of(target))
    except Exception as error:
        return Result(False, f"could not encrypt ({type(error).__name__})")
    request = urllib.request.Request(target["endpoint"], data=sealed, method="POST", headers={
        "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream",
        "TTL": str(TTL_SECONDS), "Urgency": "high", "User-Agent": f"{NAME}/{VERSION}"})
    try:
        with urllib.request.build_opener(_NoRedirect()).open(request, timeout=TIMEOUT_SECONDS) as response:
            return Result(True, f"HTTP {response.status}")
    except urllib.error.HTTPError as error:
        code = error.code
        if code == 429:
            # The push server's quota (on ntfy.sh, a daily number of messages). Asking again within
            # seconds only spends more of it; the app's own check brings the report later.
            return Result(False, "HTTP 429: the push server's message limit is reached")
        return Result(False, f"HTTP {code}", retry=code == 408 or code >= 500, gone=code in (404, 410))
    except Exception as error:  # DNS, TLS, refused, timeout: the class name says enough
        return Result(False, type(error).__name__, retry=True)


class Retrier:
    """Later attempts for sends that failed in a way that may pass. One daemon thread, started on
    first use; what is still waiting when the process ends is dropped (the app's own check, a few
    minutes later, still finds the report)."""

    def __init__(self, on_result):
        self._on_result = on_result  # (agent, device_id, target, Result, final: bool)
        self._heap: list = []
        self._wake = threading.Condition()
        self._thread: threading.Thread | None = None
        self._count = 0

    def add(self, agent: str, device_id: str, target: dict, body: bytes, attempt: int = 1) -> bool:
        """Queue attempt number `attempt + 1`. False when there is none left or the queue is full."""
        if attempt > len(RETRY_DELAYS):
            return False
        with self._wake:
            if len(self._heap) >= MAX_WAITING:
                return False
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
            return len(self._heap)

    def _run(self) -> None:
        while True:
            with self._wake:
                while not self._heap or self._heap[0][0] > time.monotonic():
                    self._wake.wait(self._heap[0][0] - time.monotonic() if self._heap else 60)
                _, _, attempt, agent, device_id, target, body = heapq.heappop(self._heap)
            try:
                result = send(target, body)
                final = result.ok or not result.retry or not self.add(agent, device_id, target, body, attempt + 1)
                self._on_result(agent, device_id, target, result, final)
            except Exception:
                log.exception("retry failed")
