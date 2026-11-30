from __future__ import annotations

from pathlib import Path
from .base import BackendError, BackendStatus
from .command import has_command, run_command


IDEAPAD_CONSERVATION_CANDIDATES = (
    Path("/sys/bus/platform/drivers/ideapad_acpi/VPC2004:00/conservation_mode"),
    Path("/sys/bus/platform/drivers/ideapad_laptop/VPC2004:00/conservation_mode"),
    Path("/sys/bus/platform/devices/VPC2004:00/conservation_mode"),
)


class BatteryManager:
    """Multi-vendor battery charge threshold controls supporting ASUS, Lenovo, Dell, and generic Linux sysfs."""

    def __init__(self, root: Path | None = None, sysfs_root: Path | None = None,
                 conservation_path: Path | None = None) -> None:
        self.root = sysfs_root or root or Path("/sys/class/power_supply")
        self._custom_conservation = conservation_path

    def _battery(self) -> Path | None:
        return next((p for p in sorted(self.root.glob("BAT*")) if p.is_dir()), None)

    def _find_conservation_path(self) -> Path | None:
        if self._custom_conservation and self._custom_conservation.exists():
            return self._custom_conservation
        for candidate in IDEAPAD_CONSERVATION_CANDIDATES:
            if candidate.is_file() and candidate.exists():
                return candidate
        return None

    def _threshold_filenames(self, bat: Path) -> tuple[str, str] | None:
        if (bat / "charge_control_end_threshold").exists():
            return "charge_control_start_threshold", "charge_control_end_threshold"
        if (bat / "charge_stop_threshold").exists():
            return "charge_start_threshold", "charge_stop_threshold"
        return None

    def status(self) -> BackendStatus:
        bat = self._battery()
        if bat and self._threshold_filenames(bat) is not None:
            return BackendStatus("sysfs", True)
        if self._find_conservation_path() is not None:
            return BackendStatus("ideapad", True)
        if has_command("asusctl"):
            return BackendStatus("asusctl", True)
        return BackendStatus("unavailable", False, "Charge limit controls unavailable")

    def get_limits(self) -> dict[str, int]:
        bat = self._battery()
        if bat:
            filenames = self._threshold_filenames(bat)
            if filenames:
                start_name, end_name = filenames
                values = {}
                for key, fname in (("start", start_name), ("end", end_name)):
                    try:
                        values[key] = int((bat / fname).read_text(encoding="utf-8").strip())
                    except (OSError, ValueError):
                        pass
                if "end" in values:
                    return values

        cons = self._find_conservation_path()
        if cons:
            try:
                enabled = int(cons.read_text(encoding="utf-8").strip()) == 1
                return {"end": 60 if enabled else 100}
            except (OSError, ValueError) as exc:
                raise BackendError(f"Cannot read Lenovo conservation mode: {exc}") from exc

        if has_command("asusctl"):
            try:
                output = run_command(["asusctl", "battery", "info"])
                import re
                match = re.search(r"(\d+)", output)
                if match:
                    return {"end": int(match.group(1))}
            except Exception:
                pass

        raise BackendError("Battery charge limit is unavailable")

    def set_limit(self, limit: int) -> None:
        if not 1 <= limit <= 100:
            raise BackendError("Charge limit must be between 1 and 100")

        bat = self._battery()
        if bat:
            filenames = self._threshold_filenames(bat)
            if filenames:
                _, end_name = filenames
                path = bat / end_name
                try:
                    path.write_text(str(limit), encoding="utf-8")
                    return
                except PermissionError:
                    if has_command("asusctl"):
                        try:
                            run_command(["asusctl", "battery", "limit", str(limit)])
                            return
                        except Exception:
                            pass
                    from ..utils.privileged import write_sysfs
                    write_sysfs(end_name, str(limit))
                    return
                except OSError as exc:
                    raise BackendError(f"Cannot write charge limit: {exc}") from exc

        cons = self._find_conservation_path()
        if cons:
            val = "1" if limit <= 80 else "0"
            try:
                cons.write_text(val, encoding="utf-8")
                return
            except PermissionError:
                from ..utils.privileged import write_sysfs
                write_sysfs("conservation_mode", val)
                return
            except OSError as exc:
                raise BackendError(f"Cannot set Lenovo conservation mode: {exc}") from exc

        if has_command("asusctl"):
            run_command(["asusctl", "battery", "limit", str(limit)])
            return

        raise BackendError("Battery charge limit is unavailable")
