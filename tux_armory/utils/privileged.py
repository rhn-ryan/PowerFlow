"""Polkit mediated fallback for narrowly supported sysfs writes."""

from __future__ import annotations

import shutil

from ..backend.base import BackendError
from ..backend.command import run_command


def write_sysfs(setting: str, value: str) -> None:
    pkexec = shutil.which("pkexec")
    helper = (
        shutil.which("tux-armory-sysfs-helper")
        or shutil.which("lynx-piq-sysfs-helper")
        or "/usr/libexec/tux-armory-sysfs-helper"
    )
    if not pkexec:
        raise BackendError("Permission denied; install PolicyKit pkexec and the TuxArmory sysfs helper")
    run_command([pkexec, helper, setting, value])
