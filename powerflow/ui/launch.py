"""Helpers for launching applications on the NVIDIA GPU with PRIME."""

from __future__ import annotations

import configparser
from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess
from collections.abc import Mapping


@dataclass
class DiscoveredApp:
    name: str
    exec_cmd: str
    icon: str = ""
    comment: str = ""
    desktop_file: str = ""


def discover_applications() -> list[DiscoveredApp]:
    """Scan standard system and user XDG desktop files for launchable applications."""
    dirs: list[Path] = [
        Path.home() / ".local/share/applications",
        Path("/usr/local/share/applications"),
        Path("/usr/share/applications"),
        Path("/var/lib/flatpak/exports/share/applications"),
        Path.home() / ".local/share/flatpak/exports/share/applications",
    ]
    xdg_data_dirs = os.environ.get("XDG_DATA_DIRS", "")
    if xdg_data_dirs:
        for p in xdg_data_dirs.split(":"):
            d = Path(p) / "applications"
            if d not in dirs and d.is_dir():
                dirs.append(d)

    seen: set[str] = set()
    apps: list[DiscoveredApp] = []

    for d in dirs:
        if not d.is_dir():
            continue
        for p in d.glob("*.desktop"):
            try:
                cp = configparser.ConfigParser(interpolation=None, strict=False)
                cp.read(p, encoding="utf-8")
                if not cp.has_section("Desktop Entry"):
                    continue
                entry = cp["Desktop Entry"]
                if entry.get("Type", "Application") != "Application":
                    continue
                if entry.get("NoDisplay", "false").lower() == "true":
                    continue
                if entry.get("Hidden", "false").lower() == "true":
                    continue
                name = entry.get("Name", "").strip()
                exec_cmd = entry.get("Exec", "").strip()
                if not name or not exec_cmd:
                    continue
                clean_cmd = re.sub(r"\s+%[a-zA-Z]", "", exec_cmd).strip()
                key = name.lower()
                if key in seen:
                    continue
                seen.add(key)
                apps.append(DiscoveredApp(
                    name=name,
                    exec_cmd=clean_cmd,
                    icon=entry.get("Icon", "").strip(),
                    comment=entry.get("Comment", "").strip(),
                    desktop_file=str(p),
                ))
            except Exception:
                continue

    apps.sort(key=lambda a: a.name.lower())
    return apps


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
