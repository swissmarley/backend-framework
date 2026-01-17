# generate_pfx_certs.py
# Generates:
# - cert_store/ca_cert.pem (public CA cert)
# - cert_store/clients/<label>.pfx (client PFX)
# - cert_store/allowed_certs.json (server allowlist with fingerprint + password hash)
# - cert_store/issued/<label>_credentials.txt (for giving password to client securely)

import os
import json
import secrets
import string
from pathlib import Path
from datetime import datetime, timedelta

from cryptography import x509
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization.pkcs12 import serialize_key_and_certificates
import hashlib


CERT_STORE_DIR = Path(os.getenv("CERT_STORE_DIR", "./cert_store"))
CLIENTS_DIR = CERT_STORE_DIR / "clients"
ISSUED_DIR = CERT_STORE_DIR / "issued"
ALLOWLIST_PATH = CERT_STORE_DIR / "allowed_certs.json"
CA_CERT_PATH = CERT_STORE_DIR / "ca_cert.pem"
CA_KEY_PATH = CERT_STORE_DIR / "ca_key.pem"  # keep secure; for demo only


PBKDF2_ITERATIONS = 200_000


def pbkdf2_hash(password: str, salt: bytes, iterations: int = PBKDF2_ITERATIONS) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return dk.hex()


def strong_password(length: int = 32) -> str:
    # URL-safe strong secret; easy to paste
    return secrets.token_urlsafe(length)


def ensure_dirs():
    CERT_STORE_DIR.mkdir(parents=True, exist_ok=True)
    CLIENTS_DIR.mkdir(parents=True, exist_ok=True)
    ISSUED_DIR.mkdir(parents=True, exist_ok=True)


def generate_ca():
    """
    Generate CA private key + self-signed CA cert.
    Stored in cert_store/. Keep CA key safe.
    """
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)

    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "CH"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Demo CA"),
        x509.NameAttribute(NameOID.COMMON_NAME, "Demo Root CA"),
    ])

    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.utcnow() - timedelta(days=1))
        .not_valid_after(datetime.utcnow() + timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )

    # Save CA cert (public)
    CA_CERT_PATH.write_bytes(cert.public_bytes(serialization.Encoding.PEM))

    # Save CA key (private) - demo only
    CA_KEY_PATH.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )

    return key, cert


def load_or_create_ca():
    if CA_CERT_PATH.exists() and CA_KEY_PATH.exists():
        ca_cert = x509.load_pem_x509_certificate(CA_CERT_PATH.read_bytes())
        ca_key = serialization.load_pem_private_key(CA_KEY_PATH.read_bytes(), password=None)
        return ca_key, ca_cert
    return generate_ca()


def issue_client_cert(ca_key, ca_cert, label: str):
    """
    Create client private key + certificate signed by CA.
    Export as PFX with strong password.
    """
    client_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)

    subject = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "CH"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Demo Client"),
        x509.NameAttribute(NameOID.COMMON_NAME, label),
    ])

    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(ca_cert.subject)
        .public_key(client_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.utcnow() - timedelta(days=1))
        .not_valid_after(datetime.utcnow() + timedelta(days=825))  # common client cert lifetime
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )

    password = strong_password(24)
    pfx_bytes = serialize_key_and_certificates(
        name=label.encode("utf-8"),
        key=client_key,
        cert=cert,
        cas=[ca_cert],
        encryption_algorithm=serialization.BestAvailableEncryption(password.encode("utf-8")),
    )

    pfx_path = CLIENTS_DIR / f"{label}.pfx"
    pfx_path.write_bytes(pfx_bytes)

    # fingerprint
    fp = cert.fingerprint(hashes.SHA256()).hex()

    # store password hash (server-side)
    salt = secrets.token_bytes(16)
    pwd_hash = pbkdf2_hash(password, salt)

    # write "client credentials" (give to client securely!)
    creds_path = ISSUED_DIR / f"{label}_credentials.txt"
    creds_path.write_text(
        f"label: {label}\n"
        f"pfx_file: {pfx_path.name}\n"
        f"pfx_password: {password}\n"
        f"fingerprint_sha256: {fp}\n",
        encoding="utf-8",
    )

    return {
        "label": label,
        "pfx_path": str(pfx_path),
        "fingerprint": fp,
        "salt_hex": salt.hex(),
        "hash_hex": pwd_hash,
        "iterations": PBKDF2_ITERATIONS,
        "password_plain_for_client": password,
    }


def update_allowlist(entries: list[dict]):
    allow = {"fingerprints": {}}
    if ALLOWLIST_PATH.exists():
        allow = json.loads(ALLOWLIST_PATH.read_text(encoding="utf-8"))
        if "fingerprints" not in allow or not isinstance(allow["fingerprints"], dict):
            allow = {"fingerprints": {}}

    for e in entries:
        allow["fingerprints"][e["fingerprint"]] = {
            "label": e["label"],
            "salt": e["salt_hex"],
            "hash": e["hash_hex"],
            "iterations": e["iterations"],
        }

    ALLOWLIST_PATH.write_text(json.dumps(allow, indent=2), encoding="utf-8")


if __name__ == "__main__":
    ensure_dirs()
    ca_key, ca_cert = load_or_create_ca()

    # Generate multiple client certificates
    client_labels = ["client1", "client2"]

    entries = []
    for label in client_labels:
        entries.append(issue_client_cert(ca_key, ca_cert, label))

    update_allowlist(entries)

    print("✅ Generated CA + client PFX certificates.")
    print(f"- CA cert: {CA_CERT_PATH}")
    print(f"- Allowlist: {ALLOWLIST_PATH}")
    print(f"- Client PFX folder: {CLIENTS_DIR}")
    print(f"- Issued credentials (share securely): {ISSUED_DIR}")
    print("\nClient passwords were written into cert_store/issued/*_credentials.txt (handle securely).")
