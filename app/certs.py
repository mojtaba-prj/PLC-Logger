from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from .store import CERTS_DIR


def ensure_client_cert(cert_dir: Path | str | None = None) -> tuple[str, str]:
    """ساخت گواهی خودامضا برای اتصال امن OPC UA (در صورت نبود).

    فایل‌های PEM در پوشه certs ساخته می‌شوند؛ گواهی عمومی باید در PLC وارد شود.
    """
    folder = Path(cert_dir) if cert_dir else CERTS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    cert_path = folder / "client_cert.pem"
    key_path = folder / "client_key.pem"
    if cert_path.exists() and key_path.exists():
        return str(cert_path), str(key_path)

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name(
        [
            x509.NameAttribute(NameOID.COMMON_NAME, "PLCLogger Client"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "PLCLogger"),
        ]
    )
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("PLCLogger")]), critical=False
        )
        .sign(key, hashes.SHA256())
    )
    key_path.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return str(cert_path), str(key_path)
