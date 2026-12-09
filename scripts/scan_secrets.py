#!/usr/bin/env python3
"""Fail if secrets are about to be published.

Scans the files tracked by git (or the working tree when run outside a repo)
for credential patterns and for tracked secret files.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "dist", ".pio", "__pycache__", ".venv",
             "data", "backups", ".pytest_cache", ".mypy_cache"}
SKIP_SUFFIXES = {".bin", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf",
                ".zip", ".gz", ".db", ".sqlite", ".woff", ".woff2"}
FORBIDDEN_TRACKED = {".env", "secrets.h"}
PATTERNS = [
    (re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b"), "possible Telegram bot token"),
    (re.compile(r"AAG[A-Za-z0-9_-]{20,}"), "possible Telegram token fragment"),
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"), "private key"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "possible AWS access key"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"), "possible GitHub token"),
]


def tracked_files() -> list[Path] | None:
    try:
        out = subprocess.run(["git", "ls-files"], capture_output=True, text=True,
                             check=True).stdout.splitlines()
        if out:
            return [Path(p) for p in out]
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass
    return None


def walk_files() -> list[Path]:
    files = []
    for path in Path(".").rglob("*"):
        if path.is_file() and not (set(path.parts) & SKIP_DIRS):
            files.append(path)
    return files


def main() -> int:
    tracked = tracked_files()
    files = tracked if tracked is not None else walk_files()
    findings: list[str] = []

    for path in files:
        if path.name in FORBIDDEN_TRACKED:
            findings.append(f"{path}: secret file must not be tracked")
            continue
        if path.suffix.lower() in SKIP_SUFFIXES:
            continue
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for pattern, label in PATTERNS:
                if pattern.search(line):
                    findings.append(f"{path}:{lineno}: {label}")

    if findings:
        print("Secret scan failed:", file=sys.stderr)
        for finding in findings:
            print(f"  {finding}", file=sys.stderr)
        return 1
    print(f"Secret scan passed ({len(files)} files).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
