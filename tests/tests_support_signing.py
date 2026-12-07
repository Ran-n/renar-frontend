#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:16:18.414481
Revised: 2026/12/07 16:22:48.165375

Test support for update signatures: a throwaway key pair the tests trust in
place of the built-in release keys, and the signature fields the backend
sends with a release signed by it.
"""

import hashlib

import blake3

import ed25519
import update_signature
from update_signature import ReleaseKey

TEST_SECRET = hashlib.sha256(b"renar test release key").digest()
_PUBLIC = ed25519.public_key(TEST_SECRET)
TEST_KEY = ReleaseKey(_PUBLIC.hex(), blake3.blake3(_PUBLIC).digest()[:8].hex())


# Size reason: over the limits until BACKLOG B63 splits it.
def signature_fields(data: bytes, version: str, abi: str, secret: bytes = TEST_SECRET) -> dict:
    """``blake3`` and ``signature`` of a release of ``data``, as GET /app-releases/latest sends them."""
    b3 = blake3.blake3(data).hexdigest()
    comment = update_signature.trusted_comment(version, f"renar-{version}-{abi}.apk", b3)
    b2 = hashlib.blake2b(data, digest_size=64).digest()
    return {"blake3": b3, "signature": update_signature.sign(secret, TEST_KEY, b2, comment)}
