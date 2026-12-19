"""Signed license tokens.

A token is `base64url(payload).base64url(signature)`. The payload is canonical JSON
signed with an Ed25519 private key that never leaves the issuing service. Anyone
holding the public key can verify a token offline; nobody without the private key
can change a single byte of it without the signature failing.
"""
import base64
import json
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


class InvalidLicense(Exception):
    """The token is malformed or its signature does not match its payload."""


def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def sign(private_key: Ed25519PrivateKey, payload: dict) -> str:
    body = canonical(payload)
    return f"{_b64e(body)}.{_b64e(private_key.sign(body))}"


def verify(public_key: Ed25519PublicKey, token: str) -> dict:
    try:
        body_b64, sig_b64 = token.split(".")
        body = _b64d(body_b64)
        public_key.verify(_b64d(sig_b64), body)
        return json.loads(body)
    except (ValueError, InvalidSignature) as exc:  # ValueError covers bad base64/JSON
        raise InvalidLicense("invalid or tampered license") from exc


def load_or_create_private_key(path: Path) -> Ed25519PrivateKey:
    if path.exists():
        return serialization.load_pem_private_key(path.read_bytes(), password=None)
    key = Ed25519PrivateKey.generate()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    return key


def public_key_pem(private_key: Ed25519PrivateKey) -> str:
    return (
        private_key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
