#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:16:18.329104
Revised: 2026/11/30 22:16:18.329104

The pure-Python Ed25519 the app checks update signatures with: RFC 8032's
test vectors, agreement with an independent implementation (``cryptography``)
both ways, and strict refusals.
"""

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from hypothesis import given, settings
from hypothesis import strategies as st

import ed25519

# RFC 8032, section 7.1, tests 1 and 2: (secret, public, message, signature)
_VECTORS = [
    (
        "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
        "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
        "",
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b",
    ),
    (
        "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
        "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c",
        "72",
        "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00",
    ),
]


@pytest.mark.parametrize(("secret", "public", "message", "signature"), _VECTORS)
def test_rfc_8032_vectors(secret, public, message, signature):
    secret_b, public_b, message_b, signature_b = (bytes.fromhex(v) for v in (secret, public, message, signature))
    assert ed25519.public_key(secret_b) == public_b
    assert ed25519.sign(secret_b, message_b) == signature_b
    assert ed25519.verify(public_b, message_b, signature_b)


def _public_bytes(key: Ed25519PublicKey) -> bytes:
    return key.public_bytes(Encoding.Raw, PublicFormat.Raw)


@settings(max_examples=15, deadline=None)
@given(secret=st.binary(min_size=32, max_size=32), message=st.binary(max_size=200))
def test_agrees_with_an_independent_implementation(secret, message):
    other = Ed25519PrivateKey.from_private_bytes(secret)
    assert ed25519.public_key(secret) == _public_bytes(other.public_key())
    assert ed25519.sign(secret, message) == other.sign(message)
    other.public_key().verify(ed25519.sign(secret, message), message)  # raises when it doesn't hold
    assert ed25519.verify(_public_bytes(other.public_key()), message, other.sign(message))


def test_a_changed_message_signature_or_key_is_refused():
    secret, public, _message, signature = (bytes.fromhex(v) for v in _VECTORS[1])
    assert not ed25519.verify(public, b"\x73", signature)
    flipped = bytearray(signature)
    flipped[5] ^= 1
    assert not ed25519.verify(public, b"\x72", bytes(flipped))
    other_public = bytes.fromhex(_VECTORS[0][1])
    assert not ed25519.verify(other_public, b"\x72", signature)
    assert ed25519.public_key(secret) == public


def test_a_non_canonical_s_is_refused():
    _secret, public, message, signature = (bytes.fromhex(v) for v in _VECTORS[1])
    s = int.from_bytes(signature[32:], "little") + ed25519._L  # same point, S >= L
    assert not ed25519.verify(public, message, signature[:32] + s.to_bytes(32, "little"))


@pytest.mark.parametrize(("public", "signature"), [(b"\x00" * 31, b"\x00" * 64), (b"\x00" * 32, b"\x00" * 63)])
def test_wrong_lengths_are_refused(public, signature):
    assert not ed25519.verify(public, b"", signature)


def test_a_key_that_is_not_a_point_is_refused():
    not_a_point = (2**255 - 19 + 1).to_bytes(32, "little")  # y >= p
    assert not ed25519.verify(not_a_point, b"", bytes.fromhex(_VECTORS[0][3]))


def test_a_secret_of_the_wrong_length_is_refused():
    with pytest.raises(ValueError, match="32 bytes"):
        ed25519.public_key(b"\x01" * 31)
