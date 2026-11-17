"""Signing key pair tool.

    python -m app.keys generate --out <dir>

Writes <dir>/private.pem (stays on the licence server) and <dir>/public.pem (compiled into the EA).
Existing files are never overwritten: a new key pair would lock out every EA already shipped.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.signing import KEY_BITS, PUBLIC_EXPONENT

PRIVATE_NAME = "private.pem"
PUBLIC_NAME = "public.pem"


def generate_key_pair(out_dir: Path) -> tuple[Path, Path]:
    """Write a new RSA-2048 key pair into out_dir. Raises FileExistsError rather than overwrite."""
    private_path = out_dir / PRIVATE_NAME
    public_path = out_dir / PUBLIC_NAME
    existing = [str(path) for path in (private_path, public_path) if path.exists()]
    if existing:
        raise FileExistsError(f"Refusing to overwrite: {', '.join(existing)}")

    private_key = rsa.generate_private_key(public_exponent=PUBLIC_EXPONENT, key_size=KEY_BITS)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    _write_new(private_path, private_pem, mode=0o600)
    _write_new(public_path, public_pem, mode=0o644)
    return private_path, public_path


def _write_new(path: Path, data: bytes, mode: int) -> None:
    # O_EXCL: fails if the file appeared since the check above.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.keys", description="Licence signing key tool")
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate", help="write a new RSA-2048 key pair")
    generate.add_argument("--out", type=Path, required=True, help="directory for private.pem and public.pem")
    args = parser.parse_args(argv)

    try:
        private_path, public_path = generate_key_pair(args.out)
    except OSError as exc:  # FileExistsError included
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {private_path} (keep secret, back it up) and {public_path} (goes into the EA).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
