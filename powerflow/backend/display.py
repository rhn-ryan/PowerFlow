"""Distro-portable display scene presets with ICC profile generation and Wayland/X11 backends."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
import os
from pathlib import Path
import re
import struct
from typing import Any, Protocol

from .base import BackendError, BackendStatus
from .command import has_command, run_command


class DisplayScene(str, Enum):
    """Armoury Crate-inspired display color and calibration scenes."""

    DEFAULT = "Default"
    VIVID = "Vivid"
    CINEMA = "Cinema"
    RACING = "Racing"
    EYECARE = "Eyecare"

    @classmethod
    def from_name(cls, name: str) -> "DisplayScene":
        if not isinstance(name, str) or not name.strip():
            raise BackendError("Display scene name must be a non-empty string")
        cleaned = name.strip().lower()
        for scene in cls:
            if scene.value.lower() == cleaned or scene.name.lower() == cleaned:
                return scene
        available = ", ".join(scene.value for scene in cls)
        raise BackendError(f"Unsupported display scene '{name}'. Available: {available}")


@dataclass(frozen=True)
class ScenePreset:
    """Calibration parameters for a display scene."""

    scene: DisplayScene
    description: str
    gamma: float
    rgb_gain: tuple[float, float, float]
    saturation: float
    contrast: float
    white_temp_k: int
    shadow_boost: float = 0.0
    brightness: int | None = None
    refresh_rate: int | None = None
    color_power_preference: str | None = None


SCENE_PRESETS: dict[DisplayScene, ScenePreset] = {
    DisplayScene.DEFAULT: ScenePreset(
        scene=DisplayScene.DEFAULT,
        description="Standard sRGB D65 calibration (reset to neutral)",
        gamma=2.20,
        rgb_gain=(1.0, 1.0, 1.0),
        saturation=1.00,
        contrast=1.00,
        white_temp_k=6500,
    ),
    DisplayScene.VIVID: ScenePreset(
        scene=DisplayScene.VIVID,
        description="Enhanced color saturation and crisp contrast for media and photos",
        gamma=2.15,
        rgb_gain=(1.0, 1.0, 1.03),
        saturation=1.22,
        contrast=1.06,
        white_temp_k=6500,
    ),
    DisplayScene.CINEMA: ScenePreset(
        scene=DisplayScene.CINEMA,
        description="Warm cinematic tone curve with deeper midtone contrast",
        gamma=2.35,
        rgb_gain=(1.0, 0.98, 0.93),
        saturation=1.08,
        contrast=1.10,
        white_temp_k=6100,
    ),
    DisplayScene.RACING: ScenePreset(
        scene=DisplayScene.RACING,
        description="Fast shadow-detail lift and vibrant clarity for gaming",
        gamma=1.95,
        rgb_gain=(1.0, 1.0, 1.0),
        saturation=1.12,
        contrast=1.04,
        white_temp_k=6500,
        shadow_boost=0.04,
    ),
    DisplayScene.EYECARE: ScenePreset(
        scene=DisplayScene.EYECARE,
        description="Reduced blue-light output for comfortable extended reading",
        gamma=2.25,
        rgb_gain=(1.0, 0.90, 0.72),
        saturation=0.94,
        contrast=0.98,
        white_temp_k=4600,
    ),
}

# sRGB primaries adapted to D50 PCS (Bradford chromatic adaptation)
_SRGB_D50_PRIMARIES: tuple[tuple[float, float, float], ...] = (
    (0.4360747, 0.3850649, 0.1430804),
    (0.2225045, 0.7168786, 0.0606169),
    (0.0139322, 0.0971045, 0.7141733),
)
_D50_ILLUMINANT = (0.9642, 1.0000, 0.8249)
_D65_WHITE_POINT = (0.95047, 1.00000, 1.08883)
_LUMA_WEIGHTS = (0.2126, 0.7152, 0.0722)


def _s15fixed16(value: float) -> int:
    return int(round(value * 65536.0))


def _pad4(data: bytes) -> bytes:
    rem = len(data) % 4
    return data if rem == 0 else data + b"\x00" * (4 - rem)


def _xyz_tag(x: float, y: float, z: float) -> bytes:
    return struct.pack(">4sI3i", b"XYZ ", 0, _s15fixed16(x), _s15fixed16(y), _s15fixed16(z))


def _text_tag(text: str) -> bytes:
    encoded = text.encode("ascii", errors="replace") + b"\x00"
    return struct.pack(">4sI", b"text", 0) + encoded


def _desc_tag(text: str) -> bytes:
    ascii_bytes = text.encode("ascii", errors="replace") + b"\x00"
    # ICC v2 textDescriptionType: 'desc' + reserved(4) + asciiCount(4) + ascii + unicode(8) + scriptcode(67)
    header = struct.pack(">4sII", b"desc", 0, len(ascii_bytes))
    tail = struct.pack(">IIHB", 0, 0, 0, 0) + b"\x00" * 67
    return header + ascii_bytes + tail


def _curv_tag(values: list[int]) -> bytes:
    return struct.pack(f">4sII{len(values)}H", b"curv", 0, len(values), *values)


def _vcgt_tag(r_lut: list[int], g_lut: list[int], b_lut: list[int]) -> bytes:
    # Apple VideoCardGammaType ('vcgt'), table type (gammaType = 0)
    count = len(r_lut)
    header = struct.pack(">4sIIHHH", b"vcgt", 0, 0, 3, count, 2)
    body = struct.pack(f">{count}H{count}H{count}H", *r_lut, *g_lut, *b_lut)
    return header + body


def _saturated_primaries(saturation: float) -> tuple[tuple[float, float, float], ...]:
    """Multiply D50 sRGB primary matrix by a luminance-preserving saturation matrix."""
    s = max(0.2, min(2.0, saturation))
    wr, wg, wb = _LUMA_WEIGHTS
    inv = 1.0 - s
    sat_matrix = (
        (inv * wr + s, inv * wg, inv * wb),
        (inv * wr, inv * wg + s, inv * wb),
        (inv * wr, inv * wg, inv * wb + s),
    )
    out: list[tuple[float, float, float]] = []
    for row in _SRGB_D50_PRIMARIES:
        out.append(
            tuple(
                sum(row[k] * sat_matrix[k][col] for k in range(3))
                for col in range(3)
            )  # type: ignore[arg-type]
        )
    return tuple(out)


def _evaluate_curve(x: float, gamma: float, contrast: float, shadow_boost: float, gain: float) -> float:
    x = max(0.0, min(1.0, x))
    if shadow_boost > 0.0:
        x = min(1.0, x + shadow_boost * 2.0 * x * (1.0 - x))
    y = x ** (gamma / 2.2)
    if contrast != 1.0:
        if y < 0.5:
            y = 0.5 * ((2.0 * y) ** contrast)
        else:
            y = 1.0 - 0.5 * ((2.0 * (1.0 - y)) ** contrast)
    return max(0.0, min(1.0, y * gain))


def _build_luts(preset: ScenePreset, entries: int = 256) -> tuple[list[int], list[int], list[int], list[int], list[int], list[int]]:
    """Return (vcgt_r, vcgt_g, vcgt_b, trc_r, trc_g, trc_b) 16-bit LUTs.

    The sRGB 2.2 EOTF lives in rTRC/gTRC/bTRC while scene-specific gamma,
    contrast, shadow lift, and RGB white-point gains live in vcgt so that
    Wayland compositors (KWin) and colord do not double-apply tone curves.
    """
    vcgt_channels: list[list[int]] = [[], [], []]
    trc_curve: list[int] = []
    max_gain = max(preset.rgb_gain) or 1.0
    norm_gains = tuple(g / max_gain for g in preset.rgb_gain)

    for idx in range(entries):
        x = idx / float(entries - 1)
        trc_curve.append(int(round((x ** 2.2) * 65535.0)))
        for ch in range(3):
            vcgt_y = _evaluate_curve(
                x,
                gamma=preset.gamma,
                contrast=preset.contrast,
                shadow_boost=preset.shadow_boost,
                gain=norm_gains[ch],
            )
            vcgt_channels[ch].append(int(round(vcgt_y * 65535.0)))

    return (
        vcgt_channels[0],
        vcgt_channels[1],
        vcgt_channels[2],
        list(trc_curve),
        list(trc_curve),
        list(trc_curve),
    )


def generate_icc_profile(preset: ScenePreset | DisplayScene | str) -> bytes:
    """Generate a valid ICC v2.4 RGB display profile for the given scene."""
    if isinstance(preset, str):
        preset = SCENE_PRESETS[DisplayScene.from_name(preset)]
    elif isinstance(preset, DisplayScene):
        preset = SCENE_PRESETS[preset]

    primaries = _saturated_primaries(preset.saturation)
    r_xyz = (primaries[0][0], primaries[1][0], primaries[2][0])
    g_xyz = (primaries[0][1], primaries[1][1], primaries[2][1])
    b_xyz = (primaries[0][2], primaries[1][2], primaries[2][2])

    max_gain = max(preset.rgb_gain) or 1.0
    wtpt = tuple(
        _D65_WHITE_POINT[i] * (preset.rgb_gain[i] / max_gain)
        for i in range(3)
    )

    vcgt_r, vcgt_g, vcgt_b, trc_r, trc_g, trc_b = _build_luts(preset)

    tags: list[tuple[bytes, bytes]] = [
        (b"desc", _desc_tag(f"PowerFlow {preset.scene.value} Display Scene")),
        (b"cprt", _text_tag("PowerFlow MIT")),
        (b"wtpt", _xyz_tag(*wtpt)),
        (b"rXYZ", _xyz_tag(*r_xyz)),
        (b"gXYZ", _xyz_tag(*g_xyz)),
        (b"bXYZ", _xyz_tag(*b_xyz)),
        (b"rTRC", _curv_tag(trc_r)),
        (b"gTRC", _curv_tag(trc_g)),
        (b"bTRC", _curv_tag(trc_b)),
        (b"vcgt", _vcgt_tag(vcgt_r, vcgt_g, vcgt_b)),
    ]

    tag_count = len(tags)
    tag_table_size = 4 + tag_count * 12
    offset = 128 + tag_table_size

    tag_records = bytearray()
    tag_payload = bytearray()
    for sig, raw_data in tags:
        padded = _pad4(raw_data)
        tag_records.extend(struct.pack(">4sII", sig, offset, len(raw_data)))
        tag_payload.extend(padded)
        offset += len(padded)

    total_size = offset
    now = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    header = struct.pack(
        ">I4sI4s4s4s6H4s4sI4s4sQI3i4s16s28s",
        total_size,
        b"none",
        0x02400000,
        b"mntr",
        b"RGB ",
        b"XYZ ",
        now.year,
        now.month,
        now.day,
        now.hour,
        now.minute,
        now.second,
        b"acsp",
        b"\x00\x00\x00\x00",
        0,
        b"PWRF",
        b"SCEN",
        0,
        0,
        _s15fixed16(_D50_ILLUMINANT[0]),
        _s15fixed16(_D50_ILLUMINANT[1]),
        _s15fixed16(_D50_ILLUMINANT[2]),
        b"PWRF",
        b"\x00" * 16,
        b"\x00" * 28,
    )

    body = bytes(header) + struct.pack(">I", tag_count) + bytes(tag_records) + bytes(tag_payload)
    profile_id = hashlib.md5(body).digest()
    return body[:84] + profile_id + body[100:]


def default_icc_dir() -> Path:
    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return data_home / "powerflow" / "icc"


def ensure_icc_profile(scene: DisplayScene | str, profile_dir: Path | None = None) -> Path:
    """Write the calibrated ICC profile for `scene` to disk and return its path."""
    resolved = DisplayScene.from_name(scene) if isinstance(scene, str) else scene
    target_dir = profile_dir or default_icc_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"powerflow-{resolved.value.lower()}.icc"
    data = generate_icc_profile(resolved)
    if not target.is_file() or target.read_bytes() != data:
        tmp = target.with_suffix(".icc.tmp")
        tmp.write_bytes(data)
        tmp.replace(target)
    return target


class DisplayDriver(Protocol):
    name: str

    def available(self) -> bool: ...
    def get_current_scene(self) -> str | None: ...
    def set_scene(
        self,
        preset: ScenePreset,
        icc_path: Path,
        *,
        brightness: int | None = None,
        refresh_rate: int | None = None,
        color_power_preference: str | None = None,
    ) -> None: ...


class KScreenDoctorDriver:
    """KDE Plasma Wayland display backend via kscreen-doctor."""

    name = "kscreen-doctor"

    def available(self) -> bool:
        return has_command("kscreen-doctor")

    def get_outputs(self) -> list[dict[str, Any]]:
        try:
            raw = run_command(["kscreen-doctor", "-j"])
            parsed = json.loads(raw)
            outputs = parsed.get("outputs", [])
            if isinstance(outputs, list):
                active = [o for o in outputs if o.get("connected") and o.get("enabled", True)]
                if active:
                    return active
                return [o for o in outputs if o.get("connected")]
        except (BackendError, json.JSONDecodeError, TypeError, AttributeError):
            pass

        output = run_command(["kscreen-doctor", "-o"])
        names: list[dict[str, Any]] = []
        for line in output.splitlines():
            match = re.match(r"^\s*Output:\s+\d+\s+(\S+)\s+(.*)$", line)
            if match and "connected" in match.group(2) and "disconnected" not in match.group(2):
                names.append({"name": match.group(1), "connected": True, "enabled": True})
        return names

    @staticmethod
    def _find_mode_arg(output: dict[str, Any], refresh_rate: int) -> str | None:
        modes = output.get("modes")
        if not isinstance(modes, list) or not modes:
            return None
        current_id = output.get("currentModeId")
        current_mode = next((m for m in modes if str(m.get("id")) == str(current_id)), None)
        target_size = (current_mode or {}).get("size") or output.get("size")
        candidates = modes
        if isinstance(target_size, dict) and "width" in target_size and "height" in target_size:
            same_size = [
                m for m in modes
                if isinstance(m.get("size"), dict)
                and m["size"].get("width") == target_size["width"]
                and m["size"].get("height") == target_size["height"]
            ]
            if same_size:
                candidates = same_size
        best = min(
            (m for m in candidates if isinstance(m.get("refreshRate"), (int, float))),
            key=lambda m: abs(float(m["refreshRate"]) - float(refresh_rate)),
            default=None,
        )
        if best is None or abs(float(best["refreshRate"]) - float(refresh_rate)) > 2.5:
            return None
        mode_id = best.get("id") or best.get("name")
        return str(mode_id) if mode_id is not None else None

    def build_command(
        self,
        outputs: list[dict[str, Any]] | list[str],
        preset: ScenePreset,
        icc_path: Path,
        *,
        brightness: int | None = None,
        refresh_rate: int | None = None,
        color_power_preference: str | None = None,
    ) -> list[str]:
        if not outputs:
            raise BackendError("No connected displays found via kscreen-doctor")
        args: list[str] = ["kscreen-doctor"]
        eff_brightness = preset.brightness if brightness is None else brightness
        eff_refresh = preset.refresh_rate if refresh_rate is None else refresh_rate
        eff_cpp = preset.color_power_preference if color_power_preference is None else color_power_preference

        for item in outputs:
            output_dict = {"name": item} if isinstance(item, str) else item
            name = str(output_dict["name"])
            if preset.scene == DisplayScene.DEFAULT:
                args.append(f"output.{name}.colorProfileSource.sRGB")
            else:
                args.append(f"output.{name}.iccprofile.{icc_path}")
                args.append(f"output.{name}.colorProfileSource.ICC")
            if eff_brightness is not None:
                args.append(f"output.{name}.brightness.{eff_brightness}")
            if eff_refresh is not None:
                mode_arg = self._find_mode_arg(output_dict, eff_refresh)
                if mode_arg:
                    args.append(f"output.{name}.mode.{mode_arg}")
            if eff_cpp is not None:
                args.append(f"output.{name}.colorPowerPreference.{eff_cpp}")
        return args

    def get_current_scene(self) -> str | None:
        try:
            outputs = self.get_outputs()
        except BackendError:
            return None
        for out in outputs:
            icc_path = str(out.get("iccProfilePath") or "")
            if icc_path:
                stem = Path(icc_path).stem.lower()
                for scene in DisplayScene:
                    if stem == f"powerflow-{scene.value.lower()}":
                        return scene.value
        return None

    def set_scene(
        self,
        preset: ScenePreset,
        icc_path: Path,
        *,
        brightness: int | None = None,
        refresh_rate: int | None = None,
        color_power_preference: str | None = None,
    ) -> None:
        outputs = self.get_outputs()
        cmd = self.build_command(
            outputs,
            preset,
            icc_path,
            brightness=brightness,
            refresh_rate=refresh_rate,
            color_power_preference=color_power_preference,
        )
        run_command(cmd)


class ColordDriver:
    """GNOME / colord ICC profile management backend via colormgr."""

    name = "colord"

    def available(self) -> bool:
        return has_command("colormgr")

    def get_devices(self) -> list[str]:
        output = run_command(["colormgr", "get-devices-by-kind", "display"])
        devices: list[str] = []
        for line in output.splitlines():
            match = re.match(r"^\s*Device ID:\s*(.+?)\s*$", line)
            if match:
                devices.append(match.group(1))
        return devices

    @staticmethod
    def _parse_profile_id(output: str) -> str | None:
        for line in output.splitlines():
            match = re.match(r"^\s*Profile ID:\s*(.+?)\s*$", line)
            if match:
                return match.group(1)
        return None

    def build_commands(
        self,
        device_ids: list[str],
        icc_path: Path,
        profile_id: str | None = None,
    ) -> list[list[str]]:
        if not device_ids:
            raise BackendError("No display devices found in colord")
        if profile_id is None:
            return [["colormgr", "import-profile", str(icc_path)]]
        commands: list[list[str]] = []
        for dev in device_ids:
            commands.append(["colormgr", "device-add-profile", dev, profile_id])
            commands.append(["colormgr", "device-make-profile-default", dev, profile_id])
        return commands

    def get_current_scene(self) -> str | None:
        try:
            output = run_command(["colormgr", "get-devices-by-kind", "display"])
        except BackendError:
            return None
        for line in output.splitlines():
            low = line.lower()
            if "powerflow-" in low:
                for scene in DisplayScene:
                    if f"powerflow-{scene.value.lower()}" in low:
                        return scene.value
        return None

    def set_scene(
        self,
        preset: ScenePreset,
        icc_path: Path,
        *,
        brightness: int | None = None,
        refresh_rate: int | None = None,
        color_power_preference: str | None = None,
    ) -> None:
        del brightness, refresh_rate, color_power_preference
        devices = self.get_devices()
        if not devices:
            raise BackendError("No display devices found in colord")

        profile_id: str | None = None
        try:
            imported = run_command(["colormgr", "import-profile", str(icc_path)])
            profile_id = self._parse_profile_id(imported)
        except BackendError:
            found = run_command(["colormgr", "find-profile-by-filename", str(icc_path)])
            profile_id = self._parse_profile_id(found)

        if not profile_id:
            found = run_command(["colormgr", "find-profile-by-filename", str(icc_path)])
            profile_id = self._parse_profile_id(found)
        if not profile_id:
            raise BackendError(f"Could not resolve colord profile ID for {icc_path}")

        for cmd in self.build_commands(devices, icc_path, profile_id=profile_id):
            try:
                run_command(cmd)
            except BackendError as exc:
                # device-add-profile can fail harmlessly if profile is already attached to device
                if cmd[1] == "device-add-profile" and "already" in str(exc).lower():
                    continue
                raise


class XrandrDriver:
    """X11 display fallback via xrandr gamma/brightness/rate controls."""

    name = "xrandr"

    def available(self) -> bool:
        return has_command("xrandr")

    def get_outputs(self) -> list[str]:
        output = run_command(["xrandr", "--query"])
        active: list[str] = []
        connected: list[str] = []
        for line in output.splitlines():
            match = re.match(r"^(\S+)\s+connected\b(.*)$", line)
            if not match:
                continue
            name, rest = match.group(1), match.group(2)
            connected.append(name)
            if re.search(r"\d+x\d+\+\d+\+\d+", rest):
                active.append(name)
        return active or connected

    def build_command(
        self,
        outputs: list[str],
        preset: ScenePreset,
        *,
        brightness: int | None = None,
        refresh_rate: int | None = None,
    ) -> list[str]:
        if not outputs:
            raise BackendError("No connected displays found via xrandr")
        scale = 2.2 / preset.gamma
        max_gain = max(preset.rgb_gain) or 1.0
        r, g, b = (max(0.1, min(3.0, (gain / max_gain) * scale)) for gain in preset.rgb_gain)
        gamma_arg = f"{r:.3f}:{g:.3f}:{b:.3f}"

        eff_brightness = preset.brightness if brightness is None else brightness
        eff_refresh = preset.refresh_rate if refresh_rate is None else refresh_rate

        cmd: list[str] = ["xrandr"]
        for name in outputs:
            cmd.extend(["--output", name, "--gamma", gamma_arg])
            if eff_brightness is not None:
                br_val = max(0.1, min(1.0, eff_brightness / 100.0))
                cmd.extend(["--brightness", f"{br_val:.2f}"])
            elif preset.scene == DisplayScene.DEFAULT:
                cmd.extend(["--brightness", "1.00"])
            if eff_refresh is not None:
                cmd.extend(["--rate", str(eff_refresh)])
        return cmd

    def get_current_scene(self) -> str | None:
        return None

    def set_scene(
        self,
        preset: ScenePreset,
        icc_path: Path,
        *,
        brightness: int | None = None,
        refresh_rate: int | None = None,
        color_power_preference: str | None = None,
    ) -> None:
        del icc_path, color_power_preference
        outputs = self.get_outputs()
        cmd = self.build_command(outputs, preset, brightness=brightness, refresh_rate=refresh_rate)
        run_command(cmd)


class DisplayManager:
    """High-level display scene manager with Wayland/X11/colord auto-detection."""

    def __init__(
        self,
        drivers: list[DisplayDriver] | None = None,
        profile_dir: Path | None = None,
        state_path: Path | None = None,
    ) -> None:
        self._explicit_drivers = drivers is not None
        self.drivers: list[DisplayDriver] = drivers or [
            KScreenDoctorDriver(),
            ColordDriver(),
            XrandrDriver(),
        ]
        self.profile_dir = profile_dir
        self.state_path = state_path
        self._current_scene: str | None = None

    def _ordered_drivers(self) -> list[DisplayDriver]:
        if self._explicit_drivers:
            return self.drivers
        desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
        session = os.environ.get("XDG_SESSION_TYPE", "").lower()
        is_kde = "kde" in desktop or "plasma" in desktop
        if desktop and not is_kde:
            # On non-KDE desktops (e.g. GNOME/XFCE), prefer colord/xrandr before kscreen-doctor
            preferred = [d for d in self.drivers if d.name in ("colord", "xrandr")]
            others = [d for d in self.drivers if d.name not in ("colord", "xrandr")]
            if session == "x11":
                preferred.sort(key=lambda d: 0 if d.name == "xrandr" else 1)
            return preferred + others
        if session == "x11" and not is_kde:
            return sorted(self.drivers, key=lambda d: {"xrandr": 0, "colord": 1}.get(d.name, 2))
        return self.drivers

    def _driver(self) -> DisplayDriver:
        for driver in self._ordered_drivers():
            if driver.available():
                return driver
        raise BackendError("No display scene backend is available (kscreen-doctor, colormgr, or xrandr)")

    @property
    def backend_name(self) -> str | None:
        try:
            return self._driver().name
        except BackendError:
            return None

    def status(self) -> BackendStatus:
        name = self.backend_name
        return BackendStatus(
            name or "Display scenes",
            name is not None,
            "" if name else "No display scene backend found (kscreen-doctor, colormgr, xrandr)",
        )

    def list_scenes(self) -> list[str]:
        return [scene.value for scene in DisplayScene]

    def get_scene_preset(self, scene_name: str) -> ScenePreset:
        scene = DisplayScene.from_name(scene_name)
        return SCENE_PRESETS[scene]

    def get_current_scene(self) -> str:
        if self._current_scene is not None:
            return self._current_scene
        try:
            detected = self._driver().get_current_scene()
            if detected is not None:
                self._current_scene = detected
                return detected
        except BackendError:
            pass
        if self.state_path and self.state_path.is_file():
            try:
                saved = self.state_path.read_text(encoding="utf-8").strip()
                if saved:
                    return DisplayScene.from_name(saved).value
            except (OSError, BackendError):
                pass
        return DisplayScene.DEFAULT.value

    def set_scene(
        self,
        scene_name: str,
        *,
        brightness: int | None = None,
        refresh_rate: int | None = None,
        color_power_preference: str | None = None,
    ) -> str:
        scene = DisplayScene.from_name(scene_name)
        if brightness is not None:
            if isinstance(brightness, bool) or not isinstance(brightness, int) or not 0 <= brightness <= 100:
                raise BackendError("Display brightness must be between 0 and 100")
        if refresh_rate is not None:
            if isinstance(refresh_rate, bool) or not isinstance(refresh_rate, int) or refresh_rate <= 0:
                raise BackendError("Display refresh rate must be a positive integer")
        if color_power_preference is not None and color_power_preference not in ("efficiency", "accuracy"):
            raise BackendError("color_power_preference must be 'efficiency' or 'accuracy'")

        preset = SCENE_PRESETS[scene]
        icc_path = ensure_icc_profile(scene, self.profile_dir)
        driver = self._driver()
        driver.set_scene(
            preset,
            icc_path,
            brightness=brightness,
            refresh_rate=refresh_rate,
            color_power_preference=color_power_preference,
        )
        self._current_scene = scene.value
        if self.state_path is not None:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
            tmp.write_text(scene.value + "\n", encoding="utf-8")
            tmp.replace(self.state_path)
        return scene.value

    def reset(self) -> str:
        return self.set_scene(DisplayScene.DEFAULT.value)
