"""A device's keys, the receiving side of RFC 8291, and a push server that answers as told."""
import base64
import os
import socket
import struct
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


class Device:
    def __init__(self):
        self.private = ec.generate_private_key(ec.SECP256R1())
        self.public = self.private.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        self.auth = os.urandom(16)

    def target(self, endpoint: str, **more) -> dict:
        return dict({"endpoint": endpoint, "p256dh": b64(self.public), "auth": b64(self.auth)}, **more)

    def open(self, message: bytes) -> bytes:
        """Written apart from the plugin's sender, from the RFC."""
        salt, (record_size, key_length) = message[:16], struct.unpack("!IB", message[16:21])
        as_public, sealed = message[21:21 + key_length], message[21 + key_length:]
        assert record_size == 4096

        def hkdf(salt_, ikm, info, length):
            return HKDF(algorithm=hashes.SHA256(), length=length, salt=salt_, info=info).derive(ikm)

        shared = self.private.exchange(
            ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_public))
        ikm = hkdf(self.auth, shared, b"WebPush: info\x00" + self.public + as_public, 32)
        key = hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
        nonce = hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
        plain = AESGCM(key).decrypt(nonce, sealed, None)
        assert plain.endswith(b"\x02")
        return plain[:-1]


class PushServer:
    """Answers each path with the next status queued for it (201 when none is queued), after
    the seconds set for that path in `delays`. Serve HTTPS when given a TLS context."""

    def __init__(self, context=None):
        self.received: list[tuple[str, dict, bytes]] = []
        self.answers: dict[str, list[int]] = {}
        self.delays: dict[str, float] = {}
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                outer.received.append((self.path, {k.lower(): v for k, v in self.headers.items()}, body))
                time.sleep(outer.delays.get(self.path, 0))
                queued = outer.answers.get(self.path) or []
                code = queued.pop(0) if queued else 201
                self.send_response(code)
                if code in (301, 302, 307):
                    self.send_header("Location", outer.url("/elsewhere"))
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.scheme = "https" if context is not None else "http"
        if context is not None:
            self.server.socket = context.wrap_socket(self.server.socket, server_side=True)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def url(self, path: str) -> str:
        return f"{self.scheme}://127.0.0.1:{self.port}{path}"

    def paths(self) -> list[str]:
        return [path for path, _, _ in self.received]

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def lock_away(path) -> None:
    """Leave `path` there and impossible to open: a file without permissions, or for root, who
    may read any file, a directory in its place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.geteuid() == 0:
        path.unlink(missing_ok=True)
        path.mkdir()
    else:
        path.touch()
        path.chmod(0)


class RawServer:
    """Hands every connection to `serve(connection)` on a thread of its own: for a server that
    does not behave, such as one that never answers."""

    def __init__(self, serve=lambda connection: time.sleep(30)):
        self.listener = socket.socket()
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(16)
        self.port = self.listener.getsockname()[1]
        self.connections: list[socket.socket] = []

        def accept():
            while True:
                try:
                    connection, _ = self.listener.accept()
                except OSError:
                    return
                self.connections.append(connection)
                threading.Thread(target=serve, args=(connection,), daemon=True).start()

        threading.Thread(target=accept, daemon=True).start()

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def close(self):
        for held in [self.listener, *self.connections]:
            try:
                held.close()
            except OSError:
                pass
