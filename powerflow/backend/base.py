from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class BackendError(RuntimeError):
    """A backend operation failed or is unsupported."""


@dataclass(frozen=True)
class BackendStatus:
    name: str
    available: bool
    detail: str = ""


class PowerProfileDriver(Protocol):
    name: str

    def available(self) -> bool: ...
    def get_profile(self) -> str: ...
    def get_profiles(self) -> list[str]: ...
    def set_profile(self, profile: str) -> None: ...


class GpuDriver(Protocol):
    name: str

    def available(self) -> bool: ...
    def get_mode(self) -> str: ...
    def get_modes(self) -> list[str]: ...
    def set_mode(self, mode: str) -> None: ...
