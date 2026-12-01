"""Polkit mediated fallback for narrowly supported sysfs writes."""

from __future__ import annotations

import shutil
from pathlib import Path

from ..backend.base import BackendError
from ..backend.command import run_command


def write_sysfs(setting: str, value: str) -> None:
    pkexec = shutil.which("pkexec")
    candidates = [
        shutil.which("powerflow-sysfs-helper"),
        Path("/usr/libexec/powerflow-sysfs-helper"),
        shutil.which("tux-armory-sysfs-helper"),
        Path("/usr/libexec/tux-armory-sysfs-helper"),
        shutil.which("lynx-piq-sysfs-helper"),
        Path("/usr/libexec/lynx-piq-sysfs-helper"),
    ]
    helper = next((str(p) for p in candidates if p and Path(p).is_file()), "/usr/libexec/powerflow-sysfs-helper")
    if not pkexec:
        raise BackendError("Permission denied; install PolicyKit pkexec and the PowerFlow sysfs helper")
    run_command([pkexec, helper, setting, value])
