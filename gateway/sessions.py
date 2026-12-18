"""Personal administrator accounts and dashboard sessions (FR-26).

Until now the admin API knew one shared token (D-007), so the audit log could only say that
"admin" approved a call. Each administrator now has an account of their own:

* accounts live in a TOML file outside the repository (``keys/admins.toml`` by default, or the
  path in ``GATEWAY_ADMINS_FILE``), written by ``scripts/add_admin.py``. Only a scrypt hash of
  each password is stored, never the password;
* ``POST /api/v1/auth/login`` checks the password and returns a random session token. The
  gateway keeps only its SHA-256, so a memory dump does not reveal live sessions;
* a session ends after ``GATEWAY_SESSION_HOURS`` (8 by default), after 30 minutes without use,
  or at log-out;
* failed log-ins are limited per user name, and a wrong user name costs the same time as a
  wrong password, so an attacker can tell neither which accounts exist nor guess quickly.

The interim token keeps working for scripts (``scripts/approvals.py``); its decisions are
recorded as ``admin:<GATEWAY_ADMIN_NAME>`` as before.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

#: scrypt work factors: about 50 ms and 16 MB per check on a laptop (OWASP ASVS 2.4)
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 1
MIN_PASSWORD_LENGTH = 12
SESSION_HOURS = float(os.environ.get("GATEWAY_SESSION_HOURS", 8))
IDLE_MINUTES = 30.0
MAX_FAILURES = 5  # per user name, within FAILURE_WINDOW_S
FAILURE_WINDOW_S = 300.0


def hash_password(password: str, salt: bytes | None = None) -> str:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"password must be at least {MIN_PASSWORD_LENGTH} characters")
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        got = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p),
                             dklen=len(bytes.fromhex(digest)))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(got, bytes.fromhex(digest))


#: compared against when the user name is unknown, so both failures take the same time
_DUMMY = hash_password("x" * MIN_PASSWORD_LENGTH, b"\0" * 16)


@dataclass(frozen=True)
class Account:
    username: str
    display_name: str
    password_hash: str


@dataclass
class Session:
    username: str
    display_name: str
    created: float
    last_seen: float


class LoginThrottled(Exception):
    def __init__(self, retry_after: float):
        super().__init__("too many failed log-ins")
        self.retry_after = retry_after


def load_accounts(path: str | Path) -> dict[str, Account]:
    path = Path(path)
    if not path.is_file():
        return {}
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    accounts = {}
    for username, body in raw.get("admins", {}).items():
        accounts[username] = Account(username, body.get("name", username), body["password"])
    return accounts


def accounts_from_env() -> dict[str, Account]:
    return load_accounts(os.environ.get("GATEWAY_ADMINS_FILE", "keys/admins.toml"))


class SessionStore:
    def __init__(self, accounts: dict[str, Account], clock: Callable[[], float] = time.time,
                 session_hours: float = SESSION_HOURS, idle_minutes: float = IDLE_MINUTES):
        self.accounts = accounts
        self._clock = clock
        self._ttl = session_hours * 3600
        self._idle = idle_minutes * 60
        self._sessions: dict[bytes, Session] = {}
        self._failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    @property
    def enabled(self) -> bool:
        return bool(self.accounts)

    def login(self, username: str, password: str) -> tuple[str, Session] | None:
        now = self._clock()
        with self._lock:
            recent = [t for t in self._failures.get(username, []) if now - t < FAILURE_WINDOW_S]
            self._failures[username] = recent
            if len(recent) >= MAX_FAILURES:
                raise LoginThrottled(FAILURE_WINDOW_S - (now - recent[0]))
        account = self.accounts.get(username)
        ok = check_password(password, account.password_hash if account else _DUMMY) and account is not None
        with self._lock:
            if not ok:
                self._failures.setdefault(username, []).append(now)
                return None
            self._failures.pop(username, None)
            token = secrets.token_urlsafe(32)
            session = Session(account.username, account.display_name, now, now)
            self._sessions[hashlib.sha256(token.encode()).digest()] = session
            return token, session

    def check(self, token: str) -> Session | None:
        key = hashlib.sha256(token.encode()).digest()
        now = self._clock()
        with self._lock:
            session = self._sessions.get(key)
            if session is None:
                return None
            if now - session.created > self._ttl or now - session.last_seen > self._idle:
                del self._sessions[key]
                return None
            session.last_seen = now
            return session

    def logout(self, token: str) -> bool:
        with self._lock:
            return self._sessions.pop(hashlib.sha256(token.encode()).digest(), None) is not None
