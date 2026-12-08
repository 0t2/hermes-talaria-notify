"""Web Push message encryption (RFC 8291, `aes128gcm` of RFC 8188, a single record)."""
from __future__ import annotations

import os
import struct

RECORD_SIZE = 4096
MAX_BODY_BYTES = 4096  # what UnifiedPush and Web Push servers accept for one message
OVERHEAD = 16 + 4 + 1 + 65 + 1 + 16  # salt, record size, key length, key, padding delimiter, tag
MAX_PLAINTEXT_BYTES = MAX_BODY_BYTES - OVERHEAD


def encrypt(plaintext: bytes, ua_public: bytes, auth_secret: bytes) -> bytes:
    """Encrypt for the device whose registration gave `ua_public` (p256dh) and `auth_secret`."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    def hkdf(salt: bytes, ikm: bytes, info: bytes, length: int) -> bytes:
        return HKDF(algorithm=hashes.SHA256(), length=length, salt=salt, info=info).derive(ikm)

    private = ec.generate_private_key(ec.SECP256R1())
    as_public = private.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    shared = private.exchange(
        ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public))
    salt = os.urandom(16)
    ikm = hkdf(auth_secret, shared, b"WebPush: info\x00" + ua_public + as_public, 32)
    key = hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    sealed = AESGCM(key).encrypt(nonce, plaintext + b"\x02", None)
    return salt + struct.pack("!IB", RECORD_SIZE, len(as_public)) + as_public + sealed
