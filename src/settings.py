"""Shared local configuration for generation and standalone delivery."""

import os
import re
from pathlib import Path


def load_dotenv(path: str = ".env") -> None:
    """Read simple KEY=value lines without overriding process or Actions settings."""
    file = Path(path)
    if not file.is_file():
        return
    for line in file.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.strip().partition("=")
        name, value = name.strip(), value.strip()
        if not sep or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        os.environ.setdefault(name, value)
