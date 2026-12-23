#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:16:18.208809
Revised: 2026/12/23 18:37:21.431170

Release signatures in minisign's format, as the in-app updater standard asks:
anyone can check a download with ``minisign -Vm <file> -P <key>``.

A ``.minisig`` holds four lines:

    untrusted comment: signature from renar-sign
    base64("ED" + key id + Ed25519 signature over the file's BLAKE2b-512 hash)
    trusted comment: renar-release-v2 version:<version> file:<name> blake3:<hash>
    base64(Ed25519 signature over the first signature + the trusted comment)

The app checks the second signature and the trusted comment (built from the
offered version, file name and BLAKE3 hash) before downloading, and the first
signature against the BLAKE2b-512 hash of the bytes it received after. Only
the prehashed mode (``ED``) is read; legacy ``Ed`` signatures are unreadable.
Standard library and ``ed25519`` only, so it runs on Android.
"""

import base64
import binascii
import hashlib
from dataclasses import dataclass

import ed25519

APP = "renar"
COMMENT_TAG = f"{APP}-release-v2"
UNTRUSTED_COMMENT = f"untrusted comment: signature from {APP}-sign"
_TRUSTED_PREFIX = "trusted comment: "
_UNTRUSTED_PREFIX = "untrusted comment: "
_PREHASHED = b"ED"
_KEY_ALGORITHM = b"Ed"
KEY_ID_BYTES = 8


@dataclass(frozen=True)
class ReleaseKey:
    """A trusted public key and its minisign key id (the first 8 bytes of the
    BLAKE3 hash of the key; tests/test_update_signature.py checks each one)."""

    public_hex: str
    key_id_hex: str

    @property
    def public(self) -> bytes:
        return bytes.fromhex(self.public_hex)

    @property
    def key_id(self) -> bytes:
        return bytes.fromhex(self.key_id_hex)

    def minisign_form(self) -> str:
        """The key as minisign prints it: base64 of "Ed" + key id + key."""
        return base64.b64encode(_KEY_ALGORITHM + self.key_id + self.public).decode("ascii")


# The signing key first; the second is the backup, kept only in the owner's
# KeePass, used only to sign a key rotation. README "Check that a download is genuine" lists
# both in minisign's form (tests/test_update_signature.py keeps them equal).
RELEASE_KEYS: tuple[ReleaseKey, ...] = (
    ReleaseKey(
        public_hex="25cc8125516864b17c6b42e1d9263d58ac6af40cf1d60b4a058c9f6a19d90210",
        key_id_hex="886bbd6c1e7f04b6",
    ),
    ReleaseKey(
        public_hex="4a79bad40629ec6a9e4a1cf5294ddc09af911095fc18db0c071b1423615f2906",
        key_id_hex="ce68f14070d8ea1f",
    ),
)


class SignatureError(Exception):
    """Why a release signature was refused, in words fit for the log."""


@dataclass(frozen=True)
class Minisig:
    key_id: bytes
    file_signature: bytes
    trusted_comment: str
    comment_signature: bytes


def trusted_comment(version: str, file_name: str, blake3_hex: str) -> str:
    """The release statement a signature must carry for this version and file."""
    return f"{COMMENT_TAG} version:{version} file:{file_name} blake3:{blake3_hex.lower()}"


def _b64(text: str, what: str) -> bytes:
    """The bytes of a base64 line. The line must be the one canonical encoding of them: a line whose unused bits
    differ still decodes to the same bytes, so it is refused, and a signature file is accepted only as written."""
    line = text.strip()
    try:
        raw = base64.b64decode(line, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise SignatureError(f"unreadable signature: {what} is not base64") from exc
    if base64.b64encode(raw).decode("ascii") != line:
        raise SignatureError(f"unreadable signature: {what} is not in canonical base64")
    return raw


def parse(text: str) -> Minisig:
    """The parts of a ``.minisig``; SignatureError("unreadable …") otherwise."""
    lines = text.replace("\r\n", "\n").strip("\n").split("\n")
    if len(lines) != 4:
        raise SignatureError(f"unreadable signature: {len(lines)} lines instead of 4")
    untrusted, first, trusted, second = lines
    if not untrusted.startswith(_UNTRUSTED_PREFIX):
        raise SignatureError("unreadable signature: no untrusted comment line")
    if not trusted.startswith(_TRUSTED_PREFIX):
        raise SignatureError("unreadable signature: no trusted comment line")
    blob = _b64(first, "the signature line")
    if len(blob) != 2 + KEY_ID_BYTES + ed25519.SIGNATURE_BYTES:
        raise SignatureError("unreadable signature: the signature line has the wrong length")
    if blob[:2] != _PREHASHED:
        raise SignatureError("unreadable signature: not a prehashed (ED) minisign signature")
    comment_signature = _b64(second, "the trusted comment's signature")
    if len(comment_signature) != ed25519.SIGNATURE_BYTES:
        raise SignatureError("unreadable signature: the trusted comment's signature has the wrong length")
    return Minisig(
        key_id=blob[2 : 2 + KEY_ID_BYTES],
        file_signature=blob[2 + KEY_ID_BYTES :],
        trusted_comment=trusted[len(_TRUSTED_PREFIX) :],
        comment_signature=comment_signature,
    )


# Size reason: over the limits until BACKLOG B67 splits it.
def check_statement(
    text: str, version: str, file_name: str, blake3_hex: str, keys: tuple[ReleaseKey, ...] | None = None
) -> tuple[Minisig, ReleaseKey]:
    """Before the download: the signature is by a trusted key (``keys``, the
    built-in ones by default) and states this version, file and hash. Returns
    it with the key that signed it."""
    sig = parse(text)
    trusted = RELEASE_KEYS if keys is None else keys
    key = next((k for k in trusted if k.key_id == sig.key_id), None)
    if key is None:
        raise SignatureError("not signed with a release key: unknown key id")
    if not ed25519.verify(key.public, sig.file_signature + sig.trusted_comment.encode("utf-8"), sig.comment_signature):
        raise SignatureError("not signed with a release key: the trusted comment's signature doesn't hold")
    expected = trusted_comment(version, file_name, blake3_hex)
    if sig.trusted_comment != expected:
        raise SignatureError(f"the signature is for another release: {sig.trusted_comment!r}")
    return sig, key


def check_file(sig: Minisig, key: ReleaseKey, blake2b_512: bytes) -> None:
    """After the download: the first signature holds for the bytes received."""
    if not ed25519.verify(key.public, blake2b_512, sig.file_signature):
        raise SignatureError("the downloaded file is not the signed one")


def new_blake2b() -> hashlib.blake2b:
    """The hash minisign's prehashed mode signs: BLAKE2b-512."""
    return hashlib.blake2b(digest_size=64)


# Size reason: over the limits until BACKLOG B67 splits it.
def sign(secret: bytes, key: ReleaseKey, blake2b_512: bytes, comment: str) -> str:
    """A ``.minisig`` text for a file whose BLAKE2b-512 hash is ``blake2b_512``."""
    if "\n" in comment or "\r" in comment:
        raise ValueError("a trusted comment is one line")
    file_signature = ed25519.sign(secret, blake2b_512)
    comment_signature = ed25519.sign(secret, file_signature + comment.encode("utf-8"))
    first = base64.b64encode(_PREHASHED + key.key_id + file_signature).decode("ascii")
    second = base64.b64encode(comment_signature).decode("ascii")
    return f"{UNTRUSTED_COMMENT}\n{first}\n{_TRUSTED_PREFIX}{comment}\n{second}\n"
