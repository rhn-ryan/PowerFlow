from __future__ import annotations

import os
from pathlib import Path

from .base import BackendError, BackendStatus, GpuDriver
from .command import has_command, run_command


class SupergfxctlDriver:
    """GPU mode driver using the supergfxctl command-line interface."""

    name = "supergfxctl"

    def available(self) -> bool:
        return has_command("supergfxctl")

    def get_mode(self) -> str:
        return run_command(["supergfxctl", "--get"]).strip()

    def get_modes(self) -> list[str]:
        output = run_command(["supergfxctl", "--supported"])
        modes = [part.strip() for part in output.replace(",", " ").split() if part.strip()]
        return modes or [self.get_mode()]

    def set_mode(self, mode: str) -> None:
        modes = self.get_modes()
        canonical = next((item for item in modes if item.lower() == mode.lower()), None)
        if canonical is None:
            raise BackendError(f"Unsupported GPU mode '{mode}'. Available: {', '.join(modes)}")
        run_command(["supergfxctl", "--mode", canonical])


class EnvycontrolDriver:
    """GPU switching driver using envycontrol (cross-distro NVIDIA Optimus)."""

    name = "envycontrol"

    def available(self) -> bool:
        return has_command("envycontrol")

    def get_mode(self) -> str:
        output = run_command(["envycontrol", "--query"]).strip().lower()
        for candidate in ("hybrid", "integrated", "nvidia"):
            if candidate in output:
                return candidate
        return output

    def get_modes(self) -> list[str]:
        return ["hybrid", "integrated", "nvidia"]

    def set_mode(self, mode: str) -> None:
        modes = self.get_modes()
        canonical = next((m for m in modes if m.lower() == mode.lower()), None)
        if canonical is None:
            raise BackendError(f"Unsupported GPU mode '{mode}'. Available: {', '.join(modes)}")
        run_command(["envycontrol", "-s", canonical])


class System76PowerGpuDriver:
    """GPU switching driver using system76-power (Pop!_OS / System76)."""

    name = "system76-power"

    def available(self) -> bool:
        return has_command("system76-power")

    def get_mode(self) -> str:
        return run_command(["system76-power", "graphics"]).strip().lower()

    def get_modes(self) -> list[str]:
        return ["integrated", "hybrid", "nvidia", "compute"]

    def set_mode(self, mode: str) -> None:
        modes = self.get_modes()
        canonical = next((m for m in modes if m.lower() == mode.lower()), None)
        if canonical is None:
            raise BackendError(f"Unsupported GPU mode '{mode}'. Available: {', '.join(modes)}")
        run_command(["system76-power", "graphics", canonical])


class GpuManager:
    def __init__(self, drivers: list[GpuDriver] | None = None,
                 prime_run_path: Path = Path("/usr/bin/prime-run")) -> None:
        self.drivers = drivers or [SupergfxctlDriver(), EnvycontrolDriver(), System76PowerGpuDriver()]
        self.prime_run_path = prime_run_path

    def _driver(self) -> GpuDriver:
        for driver in self.drivers:
            if driver.available():
                return driver
        raise BackendError("No GPU switching backend is available")

    @property
    def backend_name(self) -> str | None:
        try:
            return self._driver().name
        except BackendError:
            return None

    def status(self) -> BackendStatus:
        name = self.backend_name
        return BackendStatus(name or "GPU mode", name is not None,
                             "" if name else "No GPU switching backend was found (supergfxctl, envycontrol, system76-power)")

    def get_mode(self) -> str:
        return self._driver().get_mode()

    def get_modes(self) -> list[str]:
        return self._driver().get_modes()

    def set_mode(self, mode: str) -> None:
        self._driver().set_mode(mode)

    def hybrid_offload_available(self) -> bool:
        """Detect PRIME offload hints or a prime-run helper without requiring supergfxctl."""
        if self.prime_run_path.is_file():
            return True
        if os.environ.get("__NV_PRIME_RENDER_OFFLOAD") == "1":
            return True
        return Path("/proc/driver/nvidia/gpus").is_dir() and any(
            Path("/dev/dri").glob("renderD*")
        )
