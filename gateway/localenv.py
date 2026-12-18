"""Settings for local runs from a git-ignored ``.env`` file, so nobody retypes them per terminal.

``.env`` sits in the repository root (template: ``.env.example``) and holds lines ``NAME=value``.
A variable already set in the environment wins, so a terminal can still override a single value.
The file is listed in ``.gitignore``; it is the place for SF_CLIENT_SECRET on a developer machine
(NFR-04): never in the code, never in a commit. Production reads real environment variables.
"""

from __future__ import annotations

import os
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / ".env"


def load_local_env(path: Path = DEFAULT) -> list[str]:
    """Set the variables from ``path`` that are not set yet; return their names (never values)."""
    if not path.is_file():
        return []
    loaded = []
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = (part.strip() for part in line.split("=", 1))
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if name and value and name not in os.environ:
            os.environ[name] = value
            loaded.append(name)
    return loaded
