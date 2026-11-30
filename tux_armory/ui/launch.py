"""Helpers for launching applications on the NVIDIA GPU with PRIME."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Mapping


def prime_offload_environment(base: Mapping[str, str] | None = None) -> dict[str, str]:
    """Return an environment configured for NVIDIA PRIME render offload."""
    env = dict(os.environ if base is None else base)
    env["__NV_PRIME_RENDER_OFFLOAD"] = "1"
    env["__GLX_VENDOR_LIBRARY_NAME"] = "nvidia"
    env["__VK_LAYER_NV_optimus"] = "NVIDIA_only"
    return env


def launch_on_dgpu(command: list[str]) -> subprocess.Popen:
    """Start a command with NVIDIA PRIME offload environment variables."""
    if not command:
        raise ValueError("A command is required")
    return subprocess.Popen(command, env=prime_offload_environment())
