"""Authentication: who is calling, on whose behalf (pipeline step 2, FR-05, FR-06).

Every request carries ``Authorization: Bearer <JWT>``. The token is signed with Ed25519
(``EdDSA``): the private key stays with the token issuer (the admin API), the gateway only holds
the public key, so a leaked gateway config cannot be used to mint tokens.

Five checks, in order (study deck, slide "Belirteç doğrulama"):

1. format     — three Base64URL parts
2. algorithm  — only the configured one; ``alg: none`` and HS256 key-confusion are refused
3. signature  — verified with the public key
4. lifetime   — ``exp`` in the future, ``iat`` present, lifetime at most one hour
5. revocation — ``jti`` not on the revocation list (suspended agents)

plus the claims the gateway relies on: ``iss``, ``aud``, ``sub`` (agent), ``act.sub`` (user)
and ``role``.

Errors carry only a short reason; the agent never learns which internal check failed beyond it.
"""

import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import jwt

ISSUER = "mcp-agent-gateway"
AUDIENCE = "mcp-agent-gateway"
ALGORITHM = "EdDSA"
MAX_LIFETIME_S = 3600
CLOCK_LEEWAY_S = 30


class AuthError(Exception):
    """Authentication failed; ``reason`` is safe to show to the caller and to log."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Identity:
    agent: str  # JWT sub, e.g. "agent:sales-assistant"
    user: str  # JWT act.sub, e.g. "user:ayse.demir"
    role: str
    token_id: str  # JWT jti
    expires_at: int  # Unix time


def bearer_token(authorization: str | None) -> str:
    """Extract the token from an ``Authorization`` header value."""
    if not authorization:
        raise AuthError("missing_token")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise AuthError("invalid_scheme")
    return token.strip()


class TokenVerifier:
    def __init__(
        self,
        public_key_pem: str | bytes,
        *,
        is_revoked: Callable[[str], bool] = lambda jti: False,
        max_lifetime_s: int = MAX_LIFETIME_S,
    ):
        self._public_key = public_key_pem
        self._is_revoked = is_revoked
        self._max_lifetime_s = max_lifetime_s

    def is_revoked(self, token_id: str) -> bool:
        """Checked again before a held (critical) call runs: the token may have been revoked
        while the call waited for approval."""
        return self._is_revoked(token_id)

    def verify(self, token: str) -> Identity:
        # 1. format
        if token.count(".") != 2:
            raise AuthError("malformed_token")
        try:
            header = jwt.get_unverified_header(token)
        except jwt.InvalidTokenError:
            raise AuthError("malformed_token") from None

        # 2. algorithm — decided by our configuration, never by the token
        if header.get("alg") != ALGORITHM:
            raise AuthError("unsupported_algorithm")

        # 3 + 4. signature, expiry, issuer, audience, required claims
        try:
            claims = jwt.decode(
                token,
                self._public_key,
                algorithms=[ALGORITHM],
                audience=AUDIENCE,
                issuer=ISSUER,
                leeway=CLOCK_LEEWAY_S,
                options={"require": ["exp", "iat", "iss", "aud", "sub", "jti"]},
            )
        except jwt.ExpiredSignatureError:
            raise AuthError("token_expired") from None
        except jwt.InvalidSignatureError:
            raise AuthError("invalid_signature") from None
        except jwt.InvalidTokenError:
            raise AuthError("invalid_claims") from None

        if claims["exp"] - claims["iat"] > self._max_lifetime_s:
            raise AuthError("lifetime_too_long")

        agent = claims["sub"]
        user = (claims.get("act") or {}).get("sub")
        role = claims.get("role")
        if not (isinstance(agent, str) and agent.startswith("agent:")):
            raise AuthError("invalid_claims")
        if not (isinstance(user, str) and user.startswith("user:")):
            raise AuthError("invalid_claims")
        if not (isinstance(role, str) and role):
            raise AuthError("invalid_claims")

        # 5. revocation
        if self._is_revoked(claims["jti"]):
            raise AuthError("token_revoked")

        return Identity(agent=agent, user=user, role=role, token_id=claims["jti"],
                        expires_at=int(claims["exp"]))


def load_public_key_from_env() -> str:
    """Read the verification key from the environment (NFR-04: no keys in the repository).

    ``GATEWAY_JWT_PUBLIC_KEY`` holds the PEM text itself; ``GATEWAY_JWT_PUBLIC_KEY_FILE`` points
    to a PEM file (default ``keys/public.pem``, which is git-ignored). Without a key the gateway
    refuses to start (fail closed).
    """
    pem = os.environ.get("GATEWAY_JWT_PUBLIC_KEY")
    if pem:
        return pem
    path = os.environ.get("GATEWAY_JWT_PUBLIC_KEY_FILE", "keys/public.pem")
    if Path(path).is_file():
        return Path(path).read_text(encoding="ascii")
    raise RuntimeError(
        "No JWT public key configured. Run `python scripts/gen_keys.py` and set "
        "GATEWAY_JWT_PUBLIC_KEY_FILE=keys/public.pem"
    )
