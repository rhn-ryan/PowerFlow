import pytest

from tux_armory.backend.battery import BatteryManager
from tux_armory.backend.nvidia_telemetry import NvidiaTelemetry
from tux_armory.backend.fan import FanManager


def test_battery_reads_and_writes_sysfs_threshold(tmp_path):
    bat = tmp_path / "BAT0"
    bat.mkdir()
    (bat / "charge_control_start_threshold").write_text("40\n")
    (bat / "charge_control_end_threshold").write_text("80\n")
    manager = BatteryManager(tmp_path)
    assert manager.status().available
    assert manager.get_limits() == {"start": 40, "end": 80}
    manager.set_limit(75)
    assert (bat / "charge_control_end_threshold").read_text() == "75"


def test_battery_asusctl_fallback(monkeypatch, tmp_path):
    from tux_armory.backend import battery
    calls = []
    monkeypatch.setattr(battery, "has_command", lambda _: True)
    monkeypatch.setattr(battery, "run_command", lambda args: calls.append(args) or "80")
    manager = BatteryManager(tmp_path)
    assert manager.get_limits()["end"] == 80


def test_nvidia_csv_parse_and_offline_fallback(monkeypatch):
    from tux_armory.backend import nvidia_telemetry as module
    csv = '52, 34, 4096, 8192, 120.5, 1234, "python, 123, 4 MiB"'
    monkeypatch.setattr(module, "has_command", lambda _: True)
    monkeypatch.setattr(module, "run_command", lambda args: csv)
    result = NvidiaTelemetry().read()
    assert result.temperature_c == 52
    assert result.utilization_percent == 34
    assert result.memory_used_mib == 4096 and result.memory_total_mib == 8192
    assert result.power_w == 120.5 and len(result.processes) == 1
    monkeypatch.setattr(module, "run_command", lambda args: (_ for _ in ()).throw(module.BackendError("offline")))
    assert NvidiaTelemetry().read() is None


def test_fan_detection_and_unsupported(tmp_path):
    hwmon = tmp_path / "hwmon0"
    hwmon.mkdir()
    (hwmon / "fan1_input").write_text("2100\n")
    (hwmon / "fan1_label").write_text("CPU Fan\n")
    manager = FanManager(tmp_path)
    assert manager.get_fans()[0].rpm == 2100
    assert FanManager(tmp_path / "missing").get_fans() == []
