from __future__ import annotations

from pathlib import Path

from .base import BackendError, BackendStatus, PowerProfileDriver
from .command import has_command, run_command


class PlatformProfileDriver:
    """Linux kernel ACPI platform_profile sysfs driver."""

    name = "platform_profile"

    def __init__(self, root: Path = Path("/sys/firmware/acpi")) -> None:
        self.profile_path = root / "platform_profile"
        self.choices_path = root / "platform_profile_choices"

    def available(self) -> bool:
        return self.profile_path.is_file() and self.profile_path.exists()

    def get_profile(self) -> str:
        try:
            return self.profile_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise BackendError(f"Cannot read {self.profile_path}: {exc}") from exc

    def get_profiles(self) -> list[str]:
        try:
            choices = self.choices_path.read_text(encoding="utf-8").split()
        except OSError:
            choices = []
        return choices or [self.get_profile()]

    def set_profile(self, profile: str) -> None:
        supported = self.get_profiles()
        if profile not in supported:
            raise BackendError(f"Unsupported profile '{profile}'. Available: {', '.join(supported)}")
        try:
            self.profile_path.write_text(profile, encoding="utf-8")
        except PermissionError:
            if has_command("asusctl"):
                try:
                    mapping = {"quiet": "Quiet", "balanced": "Balanced", "performance": "Performance"}
                    run_command(["asusctl", "profile", "set", mapping.get(profile.lower(), profile.capitalize())])
                    return
                except Exception:
                    pass
            from ..utils.privileged import write_sysfs
            write_sysfs("platform_profile", profile)
        except OSError as exc:
            raise BackendError(f"Cannot write {self.profile_path}: {exc}") from exc


class PowerProfilesDaemonDriver:
    """power-profiles-daemon driver through its supported powerprofilesctl CLI."""

    name = "power-profiles-daemon"

    def available(self) -> bool:
        return has_command("powerprofilesctl")

    def get_profile(self) -> str:
        return run_command(["powerprofilesctl", "get"])

    def get_profiles(self) -> list[str]:
        output = run_command(["powerprofilesctl", "list"])
        profiles: list[str] = []
        for line in output.splitlines():
            item = line.strip().split(" ", 1)[0].lstrip("*").strip()
            if item and item.lower() in {"power-saver", "balanced", "performance"}:
                if item not in profiles:
                    profiles.append(item)
        return profiles or ["power-saver", "balanced", "performance"]

    def set_profile(self, profile: str) -> None:
        supported = self.get_profiles()
        if profile not in supported:
            raise BackendError(f"Unsupported profile '{profile}'. Available: {', '.join(supported)}")
        run_command(["powerprofilesctl", "set", profile])


class PowerManager:
    def __init__(self, drivers: list[PowerProfileDriver] | None = None) -> None:
        self.drivers = drivers or [PlatformProfileDriver(), PowerProfilesDaemonDriver()]

    def _driver(self) -> PowerProfileDriver:
        for driver in self.drivers:
            if driver.available():
                return driver
        raise BackendError("No power profile backend is available")

    @property
    def backend_name(self) -> str | None:
        try:
            return self._driver().name
        except BackendError:
            return None

    def status(self) -> BackendStatus:
        name = self.backend_name
        return BackendStatus(name or "power profile", name is not None,
                             "" if name else "platform_profile and powerprofilesctl were not found")

    def get_profile(self) -> str:
        return self._driver().get_profile()

    def get_profiles(self) -> list[str]:
        return self._driver().get_profiles()

    def set_profile(self, profile: str) -> None:
        self._driver().set_profile(profile)
