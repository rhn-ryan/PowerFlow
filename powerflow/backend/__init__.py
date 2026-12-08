"""Discoverable system drivers and hardware-independent managers."""

from .gpu import GpuManager
from .power import PowerManager
from .battery import BatteryManager
from .nvidia_telemetry import NvidiaTelemetry
from .fan import FanManager
from .presets import Preset, PresetManager
from .aura import AuraManager
from .display import DisplayManager, DisplayScene

__all__ = [
    "GpuManager",
    "PowerManager",
    "BatteryManager",
    "NvidiaTelemetry",
    "FanManager",
    "Preset",
    "PresetManager",
    "AuraManager",
    "DisplayManager",
    "DisplayScene",
]
