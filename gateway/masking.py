"""Mask personal and secret values before they are written to the audit log (FR-22, KVKK/GDPR).

The audit log must show *what* an agent did (tool, ids, amounts, decision) without becoming a
second copy of the personal data it touched. Masking happens once, in ``AuditLog.append``, so
no code path can bypass it. It works on keys and on values:

* keys that name a secret (password, token, secret, api key, authorization ...) -> ``***``
* e-mail addresses keep their first letter and domain: ``s***@atlas-boya.example``
* phone numbers, Turkish identity numbers, IBANs and card numbers keep only their last digits

Business identifiers (S-1042, C-104, Salesforce ids), amounts and dates are not personal data
and stay readable, because an administrator investigating an incident needs them. The approval
queue is not masked: the administrator must see the exact arguments to decide.
"""

from __future__ import annotations

import re

SECRET_KEYS = re.compile(r"pass(word)?|secret|token|api[_-]?key|authorization|credential|private[_-]?key",
                         re.IGNORECASE)

_EMAIL = re.compile(r"\b([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
_IBAN = re.compile(r"\bTR\d{2}(?:\s?\d{4}){5}\s?\d{2}\b", re.IGNORECASE)
_CARD = re.compile(r"\b(?:\d[ -]?){12,18}(\d{4})\b")
_TCKN = re.compile(r"\b[1-9]\d{9}[02468]\b")  # 11 digits, last digit even
_PHONE = re.compile(r"(?<![\w-])(?:\+?90[\s-]?)?\(?0?5\d{2}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?(\d{2})\b")


def mask_text(text: str) -> str:
    text = _EMAIL.sub(lambda m: f"{m.group(1)}***@{m.group(2)}", text)
    text = _IBAN.sub(lambda m: "TR** **** **** **** **** **" + re.sub(r"\s", "", m.group())[-2:], text)
    text = _CARD.sub(lambda m: "**** **** **** " + m.group(1), text)
    text = _TCKN.sub(lambda m: "*********" + m.group()[-2:], text)
    return _PHONE.sub(lambda m: "*** *** ** " + m.group(1), text)


def mask(value, key: str | None = None):
    """Return a masked copy of a JSON-like value; the original is never changed."""
    if key is not None and SECRET_KEYS.search(key):
        return "***"
    if isinstance(value, str):
        return mask_text(value)
    if isinstance(value, dict):
        return {k: mask(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [mask(v) for v in value]
    return value
