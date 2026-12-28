#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/11/30 22:16:18.240307
Revised: 2026/12/28 05:34:30.817848

``uv run renar-sign``: makes and checks the release signatures the in-app
updater trusts (minisign's format, see update_signature.py).

    renar-sign keygen <secret-file>      new secret key (hex), prints its public key; never overwrites
    renar-sign public <secret-file>      the public key, in hex and in minisign's form
    renar-sign sign <secret-file> <apk>  writes <apk>.minisig, signed as this checkout's version
    renar-sign verify <apk>              checks <apk>.minisig against the built-in keys
    renar-sign keys                      the built-in keys in minisign's form, signing key first

``<secret-file>`` may be ``-``: the key is then read from standard input (a
decrypted key piped in, ``gpg --batch -q -d …key.gpg | uv run renar-sign sign - …``),
so it never rests in a plain file. An asset whose name doesn't start with
``renar-<version>-`` is refused: sign from the release's checkout.
"""

import argparse
import getpass
import logging
import os
import secrets
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

_APP_DIR = Path(__file__).resolve().parent
if str(_APP_DIR) not in sys.path:
    sys.path.append(str(_APP_DIR))  # the app's modules import each other flat, as on the device

import ed25519  # noqa: E402 until BACKLOG B67 splits it
import update_signature  # noqa: E402 until BACKLOG B67 splits it
from update_signature import ReleaseKey, SignatureError  # noqa: E402 until BACKLOG B67 splits it

_log = logging.getLogger(__name__)
_CHUNK = 1 << 16

# Names the signing key's GPG-encrypted file, as it does for rust/packaging. Never a plain key file.
KEY_ENV = "RENAR_RELEASE_KEY"


def signing_key_file() -> Path | None:
    """The encrypted signing key the environment names. There is no default place."""
    named = os.environ.get(KEY_ENV)
    return Path(named) if named else None


def signing_key_problem(path: Path | None = None) -> str | None:
    """Why --publish can't sign, known before the build: no key file or no gpg."""
    path = path or signing_key_file()
    if path is None:
        return f"no release signing key: set {KEY_ENV} to its .gpg file (see docs/development.md, 'Release signing')"
    if not path.is_file():
        return f"the release signing key {path} is missing (see docs/development.md, 'Release signing')"
    if shutil.which("gpg") is None:
        return "gpg is not on PATH; it decrypts the release signing key"
    return None


def decrypt_signing_key(path: Path | None = None) -> bytes:
    """The signing key, decrypted in memory only; refuses to prompt."""
    path = path or signing_key_file()
    if path is None:
        raise SystemExit(signing_key_problem())
    try:
        result = subprocess.run(
            ["gpg", "--batch", "-q", "--pinentry-mode", "error", "-d", str(path)],
            capture_output=True,
            check=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"decrypting {path} failed; does gpg open it without asking? ({exc})") from exc
    return parse_secret(result.stdout.decode("ascii", errors="replace"))


def parse_secret(text: str) -> bytes:
    """A secret key from its one line of hex."""
    try:
        secret = bytes.fromhex(text.strip())
    except ValueError as exc:
        raise SystemExit("the secret key is not hex") from exc
    if len(secret) != ed25519.KEY_BYTES:
        raise SystemExit(f"the secret key must be {ed25519.KEY_BYTES} bytes, got {len(secret)}")
    return secret


def key_id(public: bytes) -> bytes:
    """minisign key id: the first 8 bytes of the BLAKE3 hash of the public key."""
    import blake3  # dev-only dependency, never bundled in the app

    return blake3.blake3(public).digest()[: update_signature.KEY_ID_BYTES]


def published_apk_name(version: str, abi: str) -> str:
    """The name the app downloads an APK under, which its signature states."""
    import app_update  # pulls in httpx; only --publish needs it

    return app_update.apk_filename(version, abi)


def release_key(public: bytes) -> ReleaseKey:
    return ReleaseKey(public_hex=public.hex(), key_id_hex=key_id(public).hex())


def file_hashes(path: Path) -> tuple[str, bytes]:
    """BLAKE3 (hex) and BLAKE2b-512 (bytes) of a file, in one pass."""
    import blake3  # dev-only dependency, never bundled in the app

    b3, b2 = blake3.blake3(), update_signature.new_blake2b()
    with path.open("rb") as f:
        while chunk := f.read(_CHUNK):
            b3.update(chunk)
            b2.update(chunk)
    return b3.hexdigest(), b2.digest()


def read_secret(source: str) -> bytes:
    """A secret key (32 bytes, one line of hex) from a file, or from standard input for ``-``."""
    if source == "-":
        text = getpass.getpass("secret key: ") if sys.stdin.isatty() else sys.stdin.read()
    else:
        text = Path(source).read_text(encoding="ascii")
    return parse_secret(text)


# The checkout's own pyproject.toml, wherever the command is run from.
_PYPROJECT = _APP_DIR.parent.parent / "pyproject.toml"


def checkout_version(pyproject: Path = _PYPROJECT) -> str:
    with pyproject.open("rb") as f:
        return tomllib.load(f)["project"]["version"]


# Size reason: over the limits until BACKLOG B67 splits it.
def signature_text(secret: bytes, asset: Path, version: str, name: str | None = None) -> str:
    """The ``.minisig`` text for ``asset``, stating ``version`` and its file name
    (``name`` when it is published under another one)."""
    name = name or asset.name
    if not name.startswith(f"{update_signature.APP}-{version}-"):
        raise SystemExit(f"{name}: an asset of {version} is named {update_signature.APP}-{version}-…")
    key = release_key(ed25519.public_key(secret))
    if key not in update_signature.RELEASE_KEYS:
        raise SystemExit("this secret key is not one of the app's built-in release keys")
    blake3_hex, blake2b = file_hashes(asset)
    return update_signature.sign(secret, key, blake2b, update_signature.trusted_comment(version, name, blake3_hex))


def verify_asset(asset: Path, version: str) -> None:
    """Both checks the app makes, against the built-in keys; SignatureError when one fails."""
    text = Path(f"{asset}.minisig").read_text(encoding="utf-8")
    blake3_hex, blake2b = file_hashes(asset)
    sig, key = update_signature.check_statement(text, version, asset.name, blake3_hex)
    update_signature.check_file(sig, key, blake2b)


def _keygen(path: Path) -> None:
    if path.exists():
        raise SystemExit(f"{path} exists; refusing to overwrite a key")
    path.parent.mkdir(parents=True, exist_ok=True)
    secret = secrets.token_bytes(ed25519.KEY_BYTES)
    with path.open("x", encoding="ascii") as f:
        f.write(secret.hex() + "\n")
    _print_public(secret)


def _print_public(secret: bytes) -> None:
    key = release_key(ed25519.public_key(secret))
    sys.stdout.write(f"public key (hex): {key.public_hex}\n")
    sys.stdout.write(f"key id (hex):     {key.key_id_hex}\n")
    sys.stdout.write(f"minisign form:    {key.minisign_form()}\n")


def _verify(assets: list[Path], version: str) -> int:
    failed = 0
    for asset in assets:
        try:
            verify_asset(asset, version)
            sys.stdout.write(f"{asset.name}: signed by a release key\n")
        except (SignatureError, OSError) as exc:
            sys.stdout.write(f"{asset.name}: {exc}\n")
            failed += 1
    return 1 if failed else 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="renar-sign", description="Release signatures for the in-app updater.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("keygen").add_argument("secret_file", type=Path)
    commands.add_parser("public").add_argument("secret_file")
    sign = commands.add_parser("sign")
    sign.add_argument("secret_file")
    sign.add_argument("assets", nargs="+", type=Path)
    commands.add_parser("verify").add_argument("assets", nargs="+", type=Path)
    commands.add_parser("keys")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "keygen":
        _keygen(args.secret_file)
    elif args.command == "public":
        _print_public(read_secret(args.secret_file))
    elif args.command == "sign":
        secret, version = read_secret(args.secret_file), checkout_version()
        for asset in args.assets:
            Path(f"{asset}.minisig").write_text(signature_text(secret, asset, version), encoding="utf-8")
            sys.stdout.write(f"signed {asset.name}\n")
    elif args.command == "verify":
        return _verify(args.assets, checkout_version())
    else:
        for key in update_signature.RELEASE_KEYS:
            sys.stdout.write(f"{key.minisign_form()}\n")
    return 0


def cli() -> None:
    raise SystemExit(main())
