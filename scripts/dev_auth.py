"""Local stand-in for Clerk: a key pair and session tokens for any role. Never for production.

Lets you try sign-in and roles before you create a Clerk app (docs/auth-rbac.md):

    uv run python scripts/dev_auth.py keys            # make a key pair, print two .env lines
    uv run python scripts/dev_auth.py token learner   # print a 1-hour token for that role

The tokens carry the same claims a Clerk session token does (sub, azp, iat, nbf, exp, and the
custom `role` claim), signed with RS256, so the API checks them exactly as it checks Clerk's.
The private key stays in .data/dev-auth/, which git ignores.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

ROOT = Path(__file__).resolve().parents[1]
KEYS = ROOT / ".data" / "dev-auth"
UI = "http://localhost:3000"


def make_keys() -> None:
    KEYS.mkdir(parents=True, exist_ok=True)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    (KEYS / "private.pem").write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    (KEYS / "public.pem").write_bytes(public)
    escaped = public.decode().strip().replace("\n", "\\n")
    print(f"Wrote {KEYS / 'private.pem'} and public.pem. Add these two lines to .env:\n")
    print(f'RA_CLERK_JWT_KEY="{escaped}"')
    print(f"RA_CLERK_AUTHORIZED_PARTIES={json.dumps([UI])}")


def make_token(role: str, user: str | None, azp: str, minutes: int) -> None:
    private = KEYS / "private.pem"
    if not private.is_file():
        sys.exit("No key yet: run `uv run python scripts/dev_auth.py keys` first.")
    now = int(time.time())
    claims = {
        "sub": user or f"user_dev_{role}",
        "azp": azp,
        "iat": now,
        "nbf": now,
        "exp": now + minutes * 60,
        "role": role,
    }
    print(jwt.encode(claims, private.read_text(encoding="utf-8"), algorithm="RS256"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("keys", help="make a local key pair and print the .env lines")
    tok = sub.add_parser("token", help="print a session token for a role")
    tok.add_argument("role", help="viewer, learner, analyst, approver or admin")
    tok.add_argument("--user", help="user id (default: user_dev_<role>)")
    tok.add_argument("--azp", default=UI, help=f"authorized party (default: {UI})")
    tok.add_argument("--minutes", type=int, default=60)
    args = parser.parse_args()
    if args.command == "keys":
        make_keys()
    else:
        make_token(args.role, args.user, args.azp, args.minutes)


if __name__ == "__main__":
    main()
