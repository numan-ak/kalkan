"""Authentication (FR-05, FR-06) and the spoofing threats of the STRIDE table.

Each attack test corresponds to a penetration test planned for R4: forged signature,
``alg: none``, HS256 key confusion, expired and over-long tokens, revoked tokens.
"""

import base64
import hashlib
import hmac
import json
import time

import jwt
import pytest

from gateway import jsonrpc
from gateway.auth import AuthError, TokenVerifier, bearer_token
from gateway.tokens import TokenIssuer, generate_key_pair

from .conftest import AGENT, ROLE, USER


def _b64(data: dict) -> str:
    raw = json.dumps(data, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _claims(**overrides):
    now = int(time.time())
    claims = {"iss": "mcp-agent-gateway", "aud": "mcp-agent-gateway", "sub": AGENT,
              "act": {"sub": USER}, "role": ROLE, "iat": now, "exp": now + 600, "jti": "j-1"}
    claims.update(overrides)
    return {k: v for k, v in claims.items() if v is not None}


def _reason(verifier, token):
    with pytest.raises(AuthError) as info:
        verifier.verify(token)
    return info.value.reason


# --- the happy path -------------------------------------------------------------------

def test_valid_token_gives_agent_user_and_role(verifier, issuer):
    identity = verifier.verify(issuer.issue(AGENT, USER, ROLE))
    assert (identity.agent, identity.user, identity.role) == (AGENT, USER, ROLE)
    assert identity.expires_at > time.time()


# --- the Authorization header ----------------------------------------------------------

@pytest.mark.parametrize("header, reason", [
    (None, "missing_token"),
    ("", "missing_token"),
    ("Basic dXNlcjpwYXNz", "invalid_scheme"),
    ("Bearer ", "invalid_scheme"),
])
def test_bad_authorization_header(header, reason):
    with pytest.raises(AuthError) as info:
        bearer_token(header)
    assert info.value.reason == reason


# --- check 1: format --------------------------------------------------------------------

def test_malformed_token(verifier):
    assert _reason(verifier, "not-a-jwt") == "malformed_token"
    assert _reason(verifier, "a.b.c") == "malformed_token"


# --- check 2: algorithm -----------------------------------------------------------------

def test_alg_none_is_refused(verifier):
    """A token that says 'no signature needed' must never be accepted."""
    token = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64(_claims())}."
    assert _reason(verifier, token) == "unsupported_algorithm"


def test_hs256_key_confusion_is_refused(verifier, keys):
    """Signing with HS256 using the *public* key as the secret — a classic attack."""
    secret = keys[1].encode()
    header = _b64({"alg": "HS256", "typ": "JWT"})
    body = _b64(_claims())
    sig = hmac.new(secret, f"{header}.{body}".encode(), hashlib.sha256).digest()
    token = f"{header}.{body}.{base64.urlsafe_b64encode(sig).rstrip(b'=').decode()}"
    assert _reason(verifier, token) == "unsupported_algorithm"


# --- check 3: signature -------------------------------------------------------------------

def test_token_signed_with_another_key_is_refused(verifier):
    attacker_private, _ = generate_key_pair()
    forged = TokenIssuer(attacker_private).issue(AGENT, USER, "admin")
    assert _reason(verifier, forged) == "invalid_signature"


def test_tampered_payload_is_refused(verifier, issuer):
    """Change the role inside a valid token: the signature no longer matches."""
    header, _, signature = issuer.issue(AGENT, USER, ROLE).split(".")
    tampered = f"{header}.{_b64(_claims(role='admin'))}.{signature}"
    assert _reason(verifier, tampered) == "invalid_signature"


# --- check 4: lifetime ---------------------------------------------------------------------

def test_expired_token_is_refused(verifier, keys):
    now = int(time.time())
    token = jwt.encode(_claims(iat=now - 900, exp=now - 300), keys[0], algorithm="EdDSA")
    assert _reason(verifier, token) == "token_expired"


def test_token_living_longer_than_one_hour_is_refused(verifier, keys):
    now = int(time.time())
    token = jwt.encode(_claims(iat=now, exp=now + 24 * 3600), keys[0], algorithm="EdDSA")
    assert _reason(verifier, token) == "lifetime_too_long"


def test_issuer_refuses_long_ttl(issuer):
    with pytest.raises(ValueError):
        issuer.issue(AGENT, USER, ROLE, ttl_s=7200)


# --- required claims -----------------------------------------------------------------------

@pytest.mark.parametrize("overrides", [
    {"aud": "some-other-service"},
    {"iss": "someone-else"},
    {"jti": None},
    {"act": None},
    {"act": {"sub": "ayse.demir"}},  # missing the "user:" prefix
    {"sub": "user:ayse.demir"},  # a user token is not an agent token
    {"role": None},
])
def test_missing_or_wrong_claims_are_refused(verifier, keys, overrides):
    token = jwt.encode(_claims(**overrides), keys[0], algorithm="EdDSA")
    assert _reason(verifier, token) == "invalid_claims"


# --- check 5: revocation -------------------------------------------------------------------

def test_revoked_token_is_refused(keys, issuer):
    token = issuer.issue(AGENT, USER, ROLE)
    jti = jwt.decode(token, options={"verify_signature": False})["jti"]
    verifier = TokenVerifier(keys[1], is_revoked={jti}.__contains__)
    assert _reason(verifier, token) == "token_revoked"


# --- through the MCP endpoint ---------------------------------------------------------------

def test_request_without_token_gets_401(anonymous_client, audit):
    r = anonymous_client.post("/mcp", json={"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                                            "params": {"name": "erp.get_order",
                                                       "arguments": {"order_id": "S-1042"}}})
    assert r.status_code == 401
    assert r.headers["www-authenticate"].startswith("Bearer")
    err = r.json()["error"]
    assert err["code"] == jsonrpc.UNAUTHENTICATED
    assert err["data"]["reason"] == "missing_token"

    row = audit.recent()[0]
    assert (row["agent"], row["decision"], row["outcome"]) == ("unauthenticated", "deny",
                                                                "missing_token")
    assert row["tool"] == "erp.get_order"


def test_notifications_also_need_a_token(anonymous_client):
    r = anonymous_client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert r.status_code == 401


def test_forged_token_cannot_call_tools(app):
    from fastapi.testclient import TestClient

    attacker_private, _ = generate_key_pair()
    forged = TokenIssuer(attacker_private).issue(AGENT, USER, ROLE)
    client = TestClient(app, headers={"Authorization": f"Bearer {forged}"})
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 401
    assert r.json()["error"]["data"]["reason"] == "invalid_signature"
    assert "erp.get_order" not in r.text


def test_health_needs_no_token(anonymous_client):
    assert anonymous_client.get("/health").status_code == 200
