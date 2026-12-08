"""Validated, persistent combinations of system settings."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .base import BackendError


@dataclass(frozen=True)
class Preset:
    name: str
    power_profile: str
    gpu_mode: str
    charge_limit: int
    fan_settings: dict[str, Any] | None = None
    led_settings: dict[str, Any] | None = None
    display_scene: str | None = None

    def validate(self) -> None:
        if not self.name.strip() or not self.power_profile.strip() or not self.gpu_mode.strip():
            raise BackendError("Preset name, power profile, and GPU mode are required")
        from .battery import BatteryManager
        BatteryManager.validate_limit(self.charge_limit)
        for field, value in (("fan_settings", self.fan_settings), ("led_settings", self.led_settings)):
            if value is not None and not isinstance(value, dict):
                raise BackendError(f"Preset {field} must be a JSON object")
        if self.display_scene is not None:
            from .display import DisplayScene
            DisplayScene.from_name(self.display_scene)


BUILTIN_PRESETS = {
    "Gaming": Preset("Gaming", "Performance", "Hybrid", 100),
    "Silent": Preset("Silent", "Quiet", "Integrated", 80),
    "Battery": Preset("Battery", "Quiet", "Integrated", 60),
}


class PresetManager:
    def __init__(self, path: Path | str | None = None, *, power=None, gpu=None,
                 battery=None, fan=None, aura=None, display=None) -> None:
        default_path = Path.home() / ".config/powerflow/presets.json"
        legacy_tux_path = Path.home() / ".config/tux-armory/presets.json"
        legacy_lynx_path = Path.home() / ".config/lynx-piq/presets.json"
        if path:
            self.path = Path(path)
        elif default_path.is_file():
            self.path = default_path
        elif legacy_tux_path.is_file():
            self.path = legacy_tux_path
        elif legacy_lynx_path.is_file():
            self.path = legacy_lynx_path
        else:
            self.path = default_path
        self.power, self.gpu, self.battery, self.fan, self.aura, self.display = (
            power, gpu, battery, fan, aura, display
        )
        self._custom: dict[str, Preset] = {}
        self._read()

    def _read(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("root must be an object")
            parsed = {}
            for name, item in raw.items():
                if not isinstance(item, dict):
                    raise ValueError("preset must be an object")
                preset = Preset(**{**item, "name": name})
                preset.validate()
                parsed[name] = preset
            self._custom = parsed
        except (OSError, ValueError, TypeError, KeyError, BackendError):
            self._custom = {}

    def _write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(self.path.suffix + ".tmp")
        temp.write_text(json.dumps({k: asdict(v) for k, v in self._custom.items()}, indent=2) + "\n", encoding="utf-8")
        temp.replace(self.path)

    def list(self) -> list[str]:
        return list(BUILTIN_PRESETS) + [name for name in self._custom if name not in BUILTIN_PRESETS]

    def load(self, name: str) -> Preset:
        if name in BUILTIN_PRESETS:
            return BUILTIN_PRESETS[name]
        try:
            return self._custom[name]
        except KeyError as exc:
            raise BackendError(f"Unknown preset '{name}'") from exc

    def save(self, preset: Preset) -> None:
        preset.validate()
        if preset.name in BUILTIN_PRESETS:
            raise BackendError("Built-in presets cannot be overwritten")
        self._custom[preset.name] = preset
        self._write()

    def apply(self, name: str) -> Preset:
        preset = self.load(name)
        for manager, method, value in ((self.power, "set_profile", preset.power_profile),
                                       (self.gpu, "set_mode", preset.gpu_mode),
                                       (self.battery, "set_limit", preset.charge_limit)):
            if manager is not None:
                getattr(manager, method)(value)
        if preset.fan_settings is not None and self.fan is not None:
            self.fan.set_fan_settings(preset.fan_settings)
        if preset.led_settings is not None and self.aura is not None:
            self.aura.set_led_settings(preset.led_settings)
        if preset.display_scene is not None and self.display is not None:
            self.display.set_scene(preset.display_scene)
        return preset
