#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:16:18.376090
Revised: 2026/12/07 16:22:48.027554

Release signatures in minisign's format (update_signature.py): accepted only
for their own statement, file and key; every malformed or foreign signature
is named; the built-in keys are valid and published in the README. A contract
test checks what the signer writes with an independent Ed25519
(``cryptography``) the way minisign does.
"""

import base64
import hashlib
import re
from pathlib import Path

import blake3
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from hypothesis import given, settings
from hypothesis import strategies as st

import ed25519
import update_signature as us
from update_signature import RELEASE_KEYS, ReleaseKey, SignatureError

_README = Path(__file__).resolve().parents[1] / "README.md"


def _key(seed: int) -> tuple[bytes, ReleaseKey]:
    secret = hashlib.sha256(f"test key {seed}".encode()).digest()
    public = ed25519.public_key(secret)
    return secret, ReleaseKey(public.hex(), blake3.blake3(public).digest()[:8].hex())


SECRET, KEY = _key(1)
OTHER_SECRET, OTHER_KEY = _key(2)
DATA = b"an apk's bytes" * 100
B3 = blake3.blake3(DATA).hexdigest()
B2 = hashlib.blake2b(DATA, digest_size=64).digest()
NAME = "renar-1.2.3-arm64-v8a.apk"


# Size reason: over the limits until BACKLOG B63 splits it.
def _signed(data: bytes = DATA, version: str = "1.2.3", name: str = NAME, secret=SECRET, key=KEY) -> str:
    comment = us.trusted_comment(version, name, blake3.blake3(data).hexdigest())
    return us.sign(secret, key, hashlib.blake2b(data, digest_size=64).digest(), comment)


# Size reason: over the limits until BACKLOG B63 splits it.
def _check(text: str, version="1.2.3", name=NAME, b3=B3, keys=(KEY,)):
    return us.check_statement(text, version, name, b3, keys)


class TestAccepted:
    def test_its_own_statement_and_file(self):
        sig, key = _check(_signed())
        assert key == KEY
        us.check_file(sig, key, B2)

    def test_hash_case_does_not_matter(self):
        _check(_signed(), b3=B3.upper())

    def test_crlf_and_a_different_untrusted_comment_change_nothing(self):
        lines = _signed().split("\n")
        lines[0] = "untrusted comment: anything at all"
        _check("\r\n".join(lines))

    def test_either_trusted_key_is_enough(self):
        _check(_signed(secret=OTHER_SECRET, key=OTHER_KEY), keys=(KEY, OTHER_KEY))


class TestRefused:
    @pytest.mark.parametrize(
        ("version", "name", "b3"),
        [("1.2.4", NAME, B3), ("1.2.3", "renar-1.2.3-x86_64.apk", B3), ("1.2.3", NAME, "00" * 32)],
        ids=["other version", "other asset", "other hash"],
    )
    def test_another_release(self, version, name, b3):
        with pytest.raises(SignatureError, match="another release"):
            _check(_signed(), version=version, name=name, b3=b3)

    def test_other_bytes_after_the_download(self):
        sig, key = _check(_signed())
        with pytest.raises(SignatureError, match="not the signed one"):
            us.check_file(sig, key, hashlib.blake2b(b"other", digest_size=64).digest())

    def test_a_strangers_key(self):
        with pytest.raises(SignatureError, match="unknown key id"):
            _check(_signed(secret=OTHER_SECRET, key=OTHER_KEY))

    def test_a_changed_key_id(self):
        lines = _signed().split("\n")
        blob = bytearray(base64.b64decode(lines[1]))
        blob[2:10] = OTHER_KEY.key_id
        lines[1] = base64.b64encode(bytes(blob)).decode()
        with pytest.raises(SignatureError, match="unknown key id"):
            _check("\n".join(lines))

    def test_a_tampered_trusted_comment(self):
        text = _signed().replace("version:1.2.3", "version:1.2.4")
        with pytest.raises(SignatureError, match="doesn't hold"):
            _check(text, version="1.2.4")

    def test_parts_of_two_genuine_signatures_cannot_be_mixed(self):
        a = _signed().split("\n")
        b = _signed(data=b"another file").split("\n")
        mixed = "\n".join([a[0], b[1], a[2], a[3]])
        with pytest.raises(SignatureError, match="doesn't hold"):
            _check(mixed)

    @pytest.mark.parametrize(
        ("mutate", "reason"),
        [
            (lambda ls: ls[:3], "3 lines"),
            (lambda ls: ["no comment", *ls[1:]], "untrusted comment"),
            (lambda ls: [ls[0], ls[1], "comment: x", ls[3]], "trusted comment line"),
            (lambda ls: [ls[0], "!!!", *ls[2:]], "not base64"),
            (lambda ls: [ls[0], base64.b64encode(b"ED" + b"x" * 10).decode(), *ls[2:]], "wrong length"),
            (lambda ls: [ls[0], "RW" + ls[1][2:], *ls[2:]], "ED"),
            (lambda ls: [*ls[:3], base64.b64encode(b"x" * 10).decode()], "wrong length"),
            (lambda ls: [*ls[:3], "%%%"], "not base64"),
        ],
        ids=["missing line", "no untrusted", "no trusted", "bad base64", "short", "legacy", "short 2nd", "bad 2nd"],
    )
    def test_malformed_signatures_are_named(self, mutate, reason):
        lines = _signed().strip("\n").split("\n")
        with pytest.raises(SignatureError, match=reason):
            _check("\n".join(mutate(lines)))

    def test_legacy_mode_is_unreadable(self):
        lines = _signed().strip("\n").split("\n")
        blob = base64.b64decode(lines[1])
        lines[1] = base64.b64encode(b"Ed" + blob[2:]).decode()
        with pytest.raises(SignatureError, match="unreadable"):
            _check("\n".join(lines))

    def test_empty_text(self):
        with pytest.raises(SignatureError, match="unreadable"):
            _check("")

    def test_a_comment_with_a_line_break_is_not_signed(self):
        with pytest.raises(ValueError, match="one line"):
            us.sign(SECRET, KEY, B2, "a\nb")

    @settings(max_examples=40, deadline=None)
    @given(position=st.integers(min_value=0), bit=st.integers(min_value=0, max_value=7))
    def test_changing_any_byte_fails(self, position, bit):
        raw = bytearray(_signed().encode())
        start = raw.index(b"\n") + 1  # the untrusted comment may change freely
        index = start + position % (len(raw) - start - 1)
        raw[index] ^= 1 << bit
        try:
            sig, key = _check(raw.decode("utf-8", errors="replace"))
            us.check_file(sig, key, B2)
        except SignatureError:
            return
        pytest.fail(f"a signature changed at byte {index} was still accepted")


class TestContract:
    """What the signer writes, checked the way minisign checks it, with an
    independent Ed25519 implementation."""

    def test_minisign_style_verification(self):
        lines = _signed().strip("\n").split("\n")
        blob = base64.b64decode(lines[1])
        assert blob[:2] == b"ED"
        assert blob[2:10] == KEY.key_id
        public = Ed25519PublicKey.from_public_bytes(KEY.public)
        public.verify(blob[10:], B2)  # raises when it doesn't hold
        comment = lines[2].removeprefix("trusted comment: ").encode()
        public.verify(base64.b64decode(lines[3]), blob[10:] + comment)
        assert lines[2] == f"trusted comment: renar-release-v2 version:1.2.3 file:{NAME} blake3:{B3}"

    def test_minisign_public_key_form(self):
        form = base64.b64decode(KEY.minisign_form())
        assert form == b"Ed" + KEY.key_id + KEY.public
        assert KEY.minisign_form().startswith("RW")
        assert len(KEY.minisign_form()) == 56


class TestBuiltInKeys:
    def test_there_are_two_distinct_valid_keys(self):
        assert len(RELEASE_KEYS) == 2
        assert len({k.public_hex for k in RELEASE_KEYS}) == 2
        for key in RELEASE_KEYS:
            assert len(key.public) == 32
            assert ed25519._decompress(key.public) is not None

    def test_each_key_id_is_the_blake3_of_its_key(self):
        for key in RELEASE_KEYS:
            assert key.key_id == blake3.blake3(key.public).digest()[:8]

    def test_the_readme_publishes_the_built_in_keys(self):
        published = re.findall(r"\bRW[A-Za-z0-9+/]{54}\b", _README.read_text(encoding="utf-8"))
        assert published == [key.minisign_form() for key in RELEASE_KEYS]
