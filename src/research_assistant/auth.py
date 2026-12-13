"""Who is calling: verify a Clerk session token and turn it into a Principal (ADR-0006).

Clerk signs session tokens with RS256. We verify them locally with the PEM public key from
the Clerk dashboard, so a request never waits on a network call to Clerk:

- signature (RS256 only, so `alg: none` and HS256 key-confusion tokens fail)
- `exp`, `nbf` and `iat` (5 seconds of clock leeway), and `sub` must be present
- `azp` must be one of our UI origins (`RA_CLERK_AUTHORIZED_PARTIES`)
- `iss` must match `RA_CLERK_ISSUER` when it is set

The token says who you are and which role you hold (a custom claim, `role` by default).
What that role may do comes only from `policy/rbac.yaml`. Any other claim in the token,
such as an access level or a permission list, is ignored.

Failures return 401 (not signed in) or 403 (signed in, but no usable role) with a short
reason. The token itself is never logged or echoed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import jwt

from research_assistant.policy import AccessDeniedError, Policy, Principal

MAX_TOKEN_BYTES = 8_192
LEEWAY_S = 5


class AuthError(Exception):
    """Authentication failed. `status` is 401 (who are you?) or 403 (not allowed)."""

    def __init__(self, status: int, reason: str) -> None:
        super().__init__(reason)
        self.status = status
        self.reason = reason


@dataclass(frozen=True)
class ClerkConfig:
    public_key: str  # PEM, from Clerk dashboard > API keys > JWT public key
    authorized_parties: tuple[str, ...]  # e.g. ("http://localhost:3000",)
    issuer: str | None = None  # your Clerk Frontend API URL
    role_claim: str = "role"


def bearer_token(authorization: str | None) -> str:
    """The token from an `Authorization: Bearer <token>` header, or AuthError(401)."""
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise AuthError(401, "Sign in first: send Authorization: Bearer <session token>.")
    return token.strip()


def verify_session_token(token: str, cfg: ClerkConfig) -> dict[str, Any]:
    """Verified claims, or AuthError(401). Pure function: easy to test with local keys."""
    if len(token.encode()) > MAX_TOKEN_BYTES:
        raise AuthError(401, "Session token is too large.")
    try:
        claims: dict[str, Any] = jwt.decode(
            token,
            cfg.public_key,
            algorithms=["RS256"],
            leeway=LEEWAY_S,
            issuer=cfg.issuer,
            options={
                "require": ["exp", "iat", "nbf", "sub"],
                "verify_aud": False,  # Clerk session tokens carry azp, not aud
                "verify_iss": cfg.issuer is not None,
            },
        )
    except jwt.ExpiredSignatureError:
        raise AuthError(401, "Session token has expired; sign in again.") from None
    except jwt.ImmatureSignatureError:
        raise AuthError(401, "Session token is not valid yet.") from None
    except jwt.InvalidIssuerError:
        raise AuthError(401, "Session token was issued by another Clerk instance.") from None
    except jwt.InvalidTokenError:
        raise AuthError(401, "Session token is invalid.") from None
    azp = claims.get("azp")
    if azp not in cfg.authorized_parties:
        raise AuthError(401, "Session token was issued for another app (azp).")
    if not isinstance(claims.get("sub"), str) or not claims["sub"]:
        raise AuthError(401, "Session token has no user id.")
    return claims


def principal_from_claims(claims: dict[str, Any], policy: Policy, role_claim: str) -> Principal:
    """Map verified claims to a Principal. A missing or unknown role is 403, never a default."""
    role = claims.get(role_claim)
    if not isinstance(role, str) or not role:
        raise AuthError(403, "Your account has no role yet; ask an admin to assign one.")
    org_obj = claims.get("o")  # Clerk v2 tokens put the active organization here
    org = claims.get("org_id") or (org_obj.get("id") if isinstance(org_obj, dict) else None)
    try:
        return policy.principal(claims["sub"], role, org_id=org, via="clerk")
    except AccessDeniedError:
        raise AuthError(403, f"Role {role!r} is not in the access policy.") from None
