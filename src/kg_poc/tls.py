"""Development TLS: a local certificate authority and one server certificate for Neo4j Bolt and the API.

``python -m kg_poc.tls [folder]`` (``./run.sh tls-certs``) writes ``ca.crt``, ``server.crt`` and ``server.key`` to
``.state/tls`` (ignored by git) for the names localhost and 127.0.0.1. Clients trust ``ca.crt`` and so check the
server's certificate, which ``bolt+ssc`` would skip. The CA key is never written: a new CA is made each time, so the
certificates cannot be extended later. This is for a laptop; real deployments use certificates from their own CA.
"""

from __future__ import annotations

import datetime as dt
import ipaddress
import os
import sys
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

DEFAULT_FOLDER = Path(".state/tls")
VALID_DAYS = 90
NAMES = ("localhost",)
ADDRESSES = ("127.0.0.1",)


def _name(common: str) -> x509.Name:
    return x509.Name(
        [
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "kgpoc development"),
            x509.NameAttribute(NameOID.COMMON_NAME, common),
        ]
    )


def make_dev_certs(folder: Path, now: dt.datetime | None = None) -> tuple[Path, Path, Path]:
    """Write a fresh CA certificate and a server certificate and key signed by it; return their paths."""
    start = (now or dt.datetime.now(dt.UTC)) - dt.timedelta(minutes=5)
    end = start + dt.timedelta(days=VALID_DAYS)
    ca_key = ec.generate_private_key(ec.SECP256R1())
    ca_name = _name("kgpoc development CA")
    ca = (
        x509.CertificateBuilder()
        .subject_name(ca_name)
        .issuer_name(ca_name)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(start)
        .not_valid_after(end)
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), critical=True)
        .sign(ca_key, hashes.SHA256())
    )
    key = ec.generate_private_key(ec.SECP256R1())
    alt = [x509.DNSName(n) for n in NAMES] + [x509.IPAddress(ipaddress.ip_address(a)) for a in ADDRESSES]
    server = (
        x509.CertificateBuilder()
        .subject_name(_name("localhost"))
        .issuer_name(ca_name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(start)
        .not_valid_after(end)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.SubjectAlternativeName(alt), critical=False)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(ca_key, hashes.SHA256())
    )
    folder.mkdir(parents=True, exist_ok=True)
    ca_path, cert_path, key_path = folder / "ca.crt", folder / "server.crt", folder / "server.key"
    ca_path.write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    cert_path.write_bytes(server.public_bytes(serialization.Encoding.PEM))
    key_bytes = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    key_path.write_bytes(key_bytes)
    # readable by the Neo4j container's own account through the bind mount; the folder is ignored by git
    os.chmod(key_path, 0o644)
    return ca_path, cert_path, key_path


def main(argv: list[str]) -> int:
    """Write the development certificates and say where they are."""
    folder = Path(argv[0]) if argv else DEFAULT_FOLDER
    ca, cert, key = make_dev_certs(folder)
    sys.stdout.write(f"wrote {ca}, {cert} and {key} (valid {VALID_DAYS} days, for {', '.join(NAMES + ADDRESSES)})\n")
    return 0


if __name__ == "__main__":  # pragma: no cover - the command line entry
    raise SystemExit(main(sys.argv[1:]))
