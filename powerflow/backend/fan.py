from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FanReading:
    name: str
    rpm: int


class FanManager:
    def __init__(self, root: Path = Path("/sys/class/hwmon")) -> None:
        self.root = root

    def get_fans(self) -> list[FanReading]:
        fans = []
        for path in self.root.glob("hwmon*/fan*_input"):
            try:
                rpm = int(path.read_text().strip())
                label_path = path.with_name(path.name.replace("_input", "_label"))
                name = label_path.read_text().strip() if label_path.exists() else path.stem.replace("_input", "")
                fans.append(FanReading(name, rpm))
            except (OSError, ValueError):
                continue
        return fans
