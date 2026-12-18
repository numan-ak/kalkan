"""Secret scan of the repository on every push (NFR-04).

Keys, tokens and passwords come only from the environment or the git-ignored ``keys/`` folder.
This test reads every tracked file and fails if one of them carries something that looks like a
real credential, or if a file that should never be committed is tracked. The patterns are built
from parts below, so this file does not match itself.
"""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

PATTERNS = {
    "private key": "-----BEGIN [A-Z ]*" + "PRIVATE KEY-----",
    "GitHub token": r"\b(gh[pousr])_[A-Za-z0-9]{36}\b|" + "github" + r"_pat_[A-Za-z0-9_]{40,}",
    "AWS access key": r"\b" + "AKIA" + r"[0-9A-Z]{16}\b",
    "API key (sk-)": r"\b" + "sk-" + r"(ant-)?[A-Za-z0-9_-]{20,}",
    "Slack token": r"\b" + "xox" + r"[abprs]-[A-Za-z0-9-]{10,}",
    "Google API key": r"\b" + "AIza" + r"[0-9A-Za-z_-]{35}\b",
    "JSON Web Token": r"\b" + "eyJ" + r"[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{20,}",
    "secret in an assignment": r"(?i)\b(password|passwd|client_secret|secret|api_key|token)\b[\"']?\s*[:=]\s*"
    r"[\"'][A-Za-z0-9+/_=.-]{16,}[\"']",
}
NEVER_TRACKED = (r"(^|/)\.env$", r"(^|/)keys/", r"\.pem$", r"(^|/)admins\.toml$", r"\.db$")


def tracked_files() -> list[str]:
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    return out.stdout.split()


def findings(text: str) -> list[str]:
    return [name for name, pattern in PATTERNS.items() if re.search(pattern, text)]


def test_no_tracked_file_carries_a_credential():
    hits = []
    for name in tracked_files():
        try:
            text = (ROOT / name).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue  # binary files (images, model weights)
        hits += [f"{name}: {kind}" for kind in findings(text)]
    assert not hits, "possible secrets in the repository:\n" + "\n".join(hits)


def test_files_that_hold_secrets_are_never_tracked():
    bad = [n for n in tracked_files() if any(re.search(p, n) for p in NEVER_TRACKED)]
    assert not bad, f"must stay git-ignored: {bad}"


@pytest.mark.parametrize(
    "sample",
    [
        "-----BEGIN OPENSSH " + "PRIVATE KEY-----",
        "ghp" + "_" + "a" * 36,
        "AKIA" + "ABCDEFGHIJKLMNOP",
        "sk-" + "ant-" + "x" * 30,
        "eyJ" + "hbGciOiJFZERTQSJ9" + ".eyJ" + "zdWIiOiJhZ2VudCJ9" + "." + "s" * 30,
        'client_secret = "' + "Q" * 24 + '"',
    ],
)
def test_the_scan_recognises_real_looking_secrets(sample):
    assert findings(sample)


@pytest.mark.parametrize(
    "sample",
    [
        "SF_CLIENT_SECRET=",  # the .env.example template
        'password = getpass.getpass("again: ")',
        'token = "demo"',
        "https://yourorg-dev-ed.develop.my.salesforce.com",
    ],
)
def test_the_scan_leaves_templates_and_code_alone(sample):
    assert not findings(sample)
