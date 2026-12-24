#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/12/24 09:41:10.615724
Revised: 2026/12/24 23:00:17.567205

The server both apps are timed against: renar-backend's own throwaway test server over https, with timings.

It answers as `api.renar.app` with a certificate made on this PC, so the published Renar app runs unmodified on a
throwaway emulator that trusts it (`phone_setup.py`) and never reaches the real server. Own database schema, dropped at
the end; no external request is made (`catalog.py`).

    uv run --project <renar-backend> --with cryptography python serve.py --port 8443 --certs <dir> [--log <file>]

`--plain` serves http, for a debug build on the PC or a phone over `adb reverse`. `--check` turns the sign-up check on,
with the keys Cloudflare publishes for tests (https://developers.cloudflare.com/turnstile/troubleshooting/testing/).
"""

import argparse
import datetime
import ipaddress
import json
import os
import sys
import time
from pathlib import Path

HOST = "api.renar.app"
# Cloudflare's own test keys: a check anyone passes. Not secrets.
CHECK_KEYS = {
    "PROD_TURNSTILE_SITE_KEY": "1x00000000000000000000AA",
    "PROD_TURNSTILE_SECRET_KEY": "1x0000000000000000000000000000000AA",
}


def _new_cert(subject: str, issuer, issuer_key, *, authority: bool):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, subject)])
    now = datetime.datetime.now(datetime.UTC)
    builder = (
        x509
        .CertificateBuilder()
        .subject_name(name)
        .issuer_name(issuer or name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=authority, path_length=None), critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key((issuer_key or key).public_key()), critical=False
        )
    )
    if authority:
        usage = x509.KeyUsage(False, False, False, False, False, True, True, False, False)
        builder = builder.add_extension(usage, critical=True)
    else:
        names = [x509.DNSName(HOST), x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
        builder = builder.add_extension(x509.SubjectAlternativeName(names), critical=False)
        builder = builder.add_extension(x509.ExtendedKeyUsage([x509.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
    return builder.sign(issuer_key or key, hashes.SHA256()), key, name


def make_certs(folder: Path) -> None:
    """ca.pem (what the throwaway emulator trusts) and server.pem/server.key; an existing set is kept."""
    if (folder / "server.key").exists():
        return
    from cryptography.hazmat.primitives import serialization as ser

    folder.mkdir(parents=True, exist_ok=True)
    ca, ca_key, ca_name = _new_cert("Renar bench throwaway CA", None, None, authority=True)
    cert, key, _ = _new_cert(HOST, ca_name, ca_key, authority=False)
    (folder / "ca.pem").write_bytes(ca.public_bytes(ser.Encoding.PEM))
    (folder / "server.pem").write_bytes(cert.public_bytes(ser.Encoding.PEM))
    (folder / "server.key").write_bytes(
        key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption())
    )


def timed(app, log: Path):
    """The app with one JSON line per request in `log`: when, what, and how long the server took."""
    out = log.open("a", encoding="utf-8", buffering=1)

    async def wrapped(scope, receive, send):
        if scope["type"] != "http":
            await app(scope, receive, send)
            return
        start, status = time.perf_counter(), 0

        async def noting(message):
            nonlocal status
            status = message.get("status", status)
            await send(message)

        try:
            await app(scope, receive, noting)
        finally:
            took = round((time.perf_counter() - start) * 1000, 1)
            query = scope["query_string"].decode()
            out.write(
                json.dumps({
                    "at": time.time(),
                    "method": scope["method"],
                    "path": scope["path"],
                    "query": query,
                    "status": status,
                    "ms": took,
                })
                + "\n"
            )

    return wrapped


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--certs", type=Path, required=True)
    parser.add_argument("--log", type=Path, default=Path("requests.jsonl"))
    parser.add_argument("--plain", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    make_certs(args.certs)
    os.environ["ITEST_FAKE_TMDB"] = "1"

    import uvicorn
    from renar_backend import _test_server

    if args.check:
        _test_server._SWITCHED_OFF = tuple(name for name in _test_server._SWITCHED_OFF if name not in CHECK_KEYS)
        os.environ.update(CHECK_KEYS)

    really_run = uvicorn.run
    tls = (
        {}
        if args.plain
        else {"ssl_certfile": str(args.certs / "server.pem"), "ssl_keyfile": str(args.certs / "server.key")}
    )
    uvicorn.run = lambda app, **kwargs: really_run(timed(app, args.log), **kwargs, **tls)

    install = _test_server._install_fake_upstreams

    def with_bench_catalog() -> None:
        import catalog

        catalog.install()
        install()

    _test_server._install_fake_upstreams = with_bench_catalog
    sys.argv = [sys.argv[0], "--port", str(args.port)]
    _test_server.main()


if __name__ == "__main__":
    main()
