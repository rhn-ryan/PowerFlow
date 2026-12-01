"""Keyboard lighting controls supporting ASUS Aura D-Bus/asusctl, OpenRGB, and generic Linux sysfs LED class."""
from __future__ import annotations

from pathlib import Path
from .base import BackendError, BackendStatus
from .command import has_command, run_command

MODES = ("Static", "Breathe", "Colour Cycle", "Pulse")
MODE_MAP = {
    "static": 0,
    "breathe": 1,
    "colour cycle": 2,
    "pulse": 3,
}
SERVICE, OBJECT, INTERFACE = "xyz.ljones.Asusd", "/xyz/ljones/aura/tuf", "xyz.ljones.Aura"


def _dbus_set_property(prop: str, value) -> None:
    try:
        import dbus  # type: ignore
        bus = dbus.SystemBus()
        obj = bus.get_object(SERVICE, OBJECT)
        props = dbus.Interface(obj, "org.freedesktop.DBus.Properties")
        props.Set(INTERFACE, prop, value)
    except Exception as exc:
        raise BackendError(f"Aura D-Bus error ({prop}): {exc}") from exc


def _dbus_check() -> bool:
    try:
        import dbus  # type: ignore
        bus = dbus.SystemBus()
        obj = bus.get_object(SERVICE, OBJECT)
        props = dbus.Interface(obj, "org.freedesktop.DBus.Properties")
        return props.Get(INTERFACE, "Brightness") is not None
    except Exception:
        return False


class AuraManager:
    def __init__(self, backend: str | None = None, leds_root: Path | None = None) -> None:
        self.backend = backend
        self.leds_root = leds_root or Path("/sys/class/leds")
        self._current_mode = "Static"
        self._current_brightness = 3
        self._current_color = (255, 255, 255)

    def _find_kbd_led(self) -> Path | None:
        if not self.leds_root.exists():
            return None
        for p in sorted(self.leds_root.glob("*kbd*")):
            if p.is_dir() and (p / "brightness").exists():
                return p
        for p in sorted(self.leds_root.glob("*::kbd_backlight")):
            if p.is_dir() and (p / "brightness").exists():
                return p
        return None

    def _backend(self) -> str:
        if self.backend:
            return self.backend
        if _dbus_check():
            self.backend = "dbus"
        elif has_command("asusctl"):
            self.backend = "cli"
        elif has_command("openrgb"):
            self.backend = "openrgb"
        elif self._find_kbd_led() is not None:
            self.backend = "sysfs_leds"
        else:
            self.backend = "none"
        return self.backend

    def status(self) -> BackendStatus:
        b = self._backend()
        names = {
            "dbus": "Aura D-Bus",
            "cli": "asusctl aura",
            "openrgb": "OpenRGB",
            "sysfs_leds": "sysfs_leds",
        }
        return BackendStatus(names.get(b, "Keyboard lighting"),
                             b != "none",
                             "Keyboard lighting controls unavailable" if b == "none" else "")

    def set_mode(self, mode: str) -> None:
        canonical = next((item for item in MODES if item.lower() == mode.lower()), None)
        if canonical is None:
            raise BackendError(f"Unsupported Aura mode '{mode}'. Available: {', '.join(MODES)}")
        if not self.status().available:
            raise BackendError("Keyboard lighting controls are unavailable on this system")
        self._current_mode = canonical
        self._apply()

    def set_brightness(self, brightness: int) -> None:
        if isinstance(brightness, bool) or not 0 <= brightness <= 3:
            raise BackendError("Brightness must be between 0 and 3")
        if not self.status().available:
            raise BackendError("Keyboard lighting controls are unavailable on this system")
        self._current_brightness = brightness
        self._apply_brightness()

    def set_color(self, red: int, green: int, blue: int) -> None:
        if any(isinstance(x, bool) or not isinstance(x, int) or not 0 <= x <= 255 for x in (red, green, blue)):
            raise BackendError("RGB color values must each be between 0 and 255")
        if not self.status().available:
            raise BackendError("Keyboard lighting controls are unavailable on this system")
        self._current_color = (red, green, blue)
        self._apply()

    def _apply_brightness(self) -> None:
        b = self._backend()
        if b == "sysfs_leds":
            led = self._find_kbd_led()
            if led:
                max_path = led / "max_brightness"
                try:
                    max_val = int(max_path.read_text(encoding="utf-8").strip()) if max_path.exists() else 3
                except (OSError, ValueError):
                    max_val = 3
                target_val = round(self._current_brightness * max_val / 3)
                try:
                    (led / "brightness").write_text(str(target_val), encoding="utf-8")
                except PermissionError:
                    from ..utils.privileged import write_sysfs
                    write_sysfs("kbd_brightness", str(target_val))
                except OSError as exc:
                    raise BackendError(f"Cannot set keyboard brightness: {exc}") from exc
                return
        if b == "openrgb":
            percent = round(self._current_brightness * 100 / 3)
            run_command(["openrgb", "-b", str(percent)])
            return
        if b == "dbus":
            try:
                try:
                    import dbus  # type: ignore
                    val = dbus.UInt32(self._current_brightness)
                except ImportError:
                    val = self._current_brightness
                _dbus_set_property("Brightness", val)
                return
            except (BackendError, Exception):
                if has_command("asusctl"):
                    self.backend = "cli"
                    b = "cli"
                else:
                    raise
        if b == "cli":
            levels = {0: "off", 1: "low", 2: "med", 3: "high"}
            run_command(["asusctl", "leds", "set", levels.get(self._current_brightness, "med")])

    def _apply(self) -> None:
        b = self._backend()
        mode_idx = MODE_MAP.get(self._current_mode.lower(), 0)
        r, g, bl = self._current_color

        if b == "openrgb":
            hex_color = "%02x%02x%02x" % (r, g, bl)
            run_command(["openrgb", "-m", self._current_mode.lower(), "-c", hex_color])
            return

        if b == "dbus":
            try:
                try:
                    import dbus  # type: ignore
                    mode_data = dbus.Struct((
                        dbus.UInt32(mode_idx),
                        dbus.UInt32(0),
                        dbus.Struct((dbus.Byte(r), dbus.Byte(g), dbus.Byte(bl))),
                        dbus.Struct((dbus.Byte(0), dbus.Byte(0), dbus.Byte(0))),
                        dbus.String("Med"),
                        dbus.String("Right"),
                    ))
                    mode_val = dbus.UInt32(mode_idx)
                except ImportError:
                    mode_data = (mode_idx, 0, (r, g, bl), (0, 0, 0), "Med", "Right")
                    mode_val = mode_idx
                _dbus_set_property("LedModeData", mode_data)
                _dbus_set_property("LedMode", mode_val)
                return
            except (BackendError, Exception):
                if has_command("asusctl"):
                    self.backend = "cli"
                    b = "cli"
                else:
                    raise

        if b == "cli":
            hex_color = "%02x%02x%02x" % (r, g, bl)
            mode_name = self._current_mode.lower()
            if mode_name == "static":
                run_command(["asusctl", "aura", "effect", "static", "-c", hex_color])
            elif mode_name == "breathe":
                run_command(["asusctl", "aura", "effect", "breathe", "--colour", hex_color, "--colour2", "000000", "--speed", "med"])
            elif mode_name in ("colour cycle", "rainbow-cycle", "rainbow cycle"):
                run_command(["asusctl", "aura", "effect", "rainbow-cycle", "--speed", "med"])
            elif mode_name == "pulse":
                run_command(["asusctl", "aura", "effect", "pulse", "-c", hex_color])
