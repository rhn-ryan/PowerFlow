"""Persistent per-user application preferences."""

from __future__ import annotations

import json
import os
from pathlib import Path

from ..backend.base import BackendError
from ..backend.display import DisplayScene


class Settings:
    DEFAULTS = {
        "minimize_to_tray": True,
        "start_minimized": False,
        "poll_interval": 5,
        "display_scene": DisplayScene.DEFAULT.value,
    }

    def __init__(self, path: Path | None = None) -> None:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
        default_path = base / "powerflow" / "settings.json"
        legacy_tux_path = base / "tux-armory" / "settings.json"
        legacy_lynx_path = base / "lynx-piq" / "settings.json"
        if path:
            self.path = path
        elif default_path.is_file():
            self.path = default_path
        elif legacy_tux_path.is_file():
            self.path = legacy_tux_path
        elif legacy_lynx_path.is_file():
            self.path = legacy_lynx_path
        else:
            self.path = default_path
        values = dict(self.DEFAULTS)
        try:
            stored = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(stored, dict):
                values.update({key: stored[key] for key in values if key in stored})
        except (OSError, json.JSONDecodeError):
            pass
        self._validate(values)
        self._values = values

    @staticmethod
    def _validate(values: dict[str, object]) -> None:
        if not isinstance(values["minimize_to_tray"], bool) or not isinstance(values["start_minimized"], bool):
            raise BackendError("Tray settings must be true or false")
        interval = values["poll_interval"]
        if isinstance(interval, bool) or not isinstance(interval, int) or not 1 <= interval <= 3600:
            raise BackendError("Poll interval must be between 1 and 3600 seconds")
        scene = values["display_scene"]
        if not isinstance(scene, str):
            raise BackendError("Display scene must be a string")
        values["display_scene"] = DisplayScene.from_name(scene).value

    @property
    def minimize_to_tray(self) -> bool:
        return self._values["minimize_to_tray"]  # type: ignore[return-value]

    @property
    def start_minimized(self) -> bool:
        return self._values["start_minimized"]  # type: ignore[return-value]

    @property
    def poll_interval(self) -> int:
        return self._values["poll_interval"]  # type: ignore[return-value]

    @property
    def display_scene(self) -> str:
        return self._values["display_scene"]  # type: ignore[return-value]

    def update(self, **changes: object) -> None:
        unknown = changes.keys() - self.DEFAULTS.keys()
        if unknown:
            raise BackendError(f"Unknown setting: {', '.join(sorted(unknown))}")
        values = {**self._values, **changes}
        self._validate(values)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(json.dumps(values, indent=2) + "\n", encoding="utf-8")
        temporary.replace(self.path)
        self._values = values
