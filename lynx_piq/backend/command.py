from __future__ import annotations

import shutil
import subprocess

from .base import BackendError


def run_command(argv: list[str], timeout: float = 5.0) -> str:
    try:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BackendError(f"Could not run {argv[0]}: {exc}") from exc
    if result.returncode:
        message = result.stderr.strip() or result.stdout.strip() or f"exit status {result.returncode}"
        raise BackendError(f"{argv[0]} failed: {message}")
    return result.stdout.strip()


def has_command(name: str) -> bool:
    return shutil.which(name) is not None
