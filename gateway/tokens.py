"""Token issuing: the counterpart of auth.py.

In the finished system tokens are issued by the admin API (``POST /api/v1/agents/{id}/token``,
UC-07) after an administrator binds an agent to a user and a role. Until the admin API exists,
scripts and tests use this module directly.
"""

import time
import uuid

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .auth import ALGORITHM, AUDIENCE, ISSUER, MAX_LIFETIME_S

DEFAULT_TTL_S = 15 * 60


def generate_key_pair() -> tuple[str, str]:
    """Return a new Ed25519 key pair as (private PEM, public PEM)."""
    private_key = Ed25519PrivateKey.generate()
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("ascii")
    public_pem = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")
    return private_pem, public_pem


class TokenIssuer:
    def __init__(self, private_key_pem: str | bytes):
        self._private_key = private_key_pem

    def issue(self, agent: str, user: str, role: str, ttl_s: int = DEFAULT_TTL_S) -> str:
        if not agent.startswith("agent:") or not user.startswith("user:"):
            raise ValueError("agent must start with 'agent:' and user with 'user:'")
        if not 0 < ttl_s <= MAX_LIFETIME_S:
            raise ValueError(f"ttl must be between 1 and {MAX_LIFETIME_S} seconds")
        now = int(time.time())
        claims = {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": agent,
            "act": {"sub": user},
            "role": role,
            "iat": now,
            "exp": now + ttl_s,
            "jti": uuid.uuid4().hex,
        }
        return jwt.encode(claims, self._private_key, algorithm=ALGORITHM)
