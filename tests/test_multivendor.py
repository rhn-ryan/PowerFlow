from pathlib import Path
import pytest

from tux_armory.backend.base import BackendError
from tux_armory.backend.battery import BatteryManager
from tux_armory.backend.gpu import EnvycontrolDriver, System76PowerGpuDriver, GpuManager
from tux_armory.backend.aura import AuraManager


def test_battery_lenovo_ideapad_conservation_mode(tmp_path):
    ideapad_dir = tmp_path / "ideapad"
    ideapad_dir.mkdir()
    conservation_file = ideapad_dir / "conservation_mode"
    conservation_file.write_text("1\n")

    manager = BatteryManager(sysfs_root=tmp_path / "missing", conservation_path=conservation_file)
    assert manager.status().available
    assert manager.status().name == "ideapad"
    assert manager.get_limits() == {"end": 60}

    manager.set_limit(100)
    assert conservation_file.read_text().strip() == "0"
    manager.set_limit(60)
    assert conservation_file.read_text().strip() == "1"


def test_battery_thinkpad_legacy_thresholds(tmp_path):
    bat = tmp_path / "BAT0"
    bat.mkdir()
    (bat / "charge_start_threshold").write_text("45\n")
    (bat / "charge_stop_threshold").write_text("85\n")

    manager = BatteryManager(sysfs_root=tmp_path)
    assert manager.status().available
    assert manager.get_limits() == {"start": 45, "end": 85}
    manager.set_limit(80)
    assert (bat / "charge_stop_threshold").read_text().strip() == "80"


def test_envycontrol_gpu_driver(monkeypatch):
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        if "--query" in cmd:
            return "hybrid\n"
        return "switching to integrated"

    monkeypatch.setattr("tux_armory.backend.gpu.has_command", lambda cmd: cmd == "envycontrol")
    monkeypatch.setattr("tux_armory.backend.gpu.run_command", fake_run)

    driver = EnvycontrolDriver()
    assert driver.available()
    assert driver.get_mode() == "hybrid"
    assert driver.get_modes() == ["hybrid", "integrated", "nvidia"]
    driver.set_mode("integrated")
    assert ["envycontrol", "-s", "integrated"] in calls


def test_system76_power_gpu_driver(monkeypatch):
    calls = []

    def fake_run(cmd):
        calls.append(cmd)
        if len(cmd) == 2 and cmd[1] == "graphics":
            return "integrated\n"
        return ""

    monkeypatch.setattr("tux_armory.backend.gpu.has_command", lambda cmd: cmd == "system76-power")
    monkeypatch.setattr("tux_armory.backend.gpu.run_command", fake_run)

    driver = System76PowerGpuDriver()
    assert driver.available()
    assert driver.get_mode() == "integrated"
    assert "nvidia" in driver.get_modes()
    driver.set_mode("hybrid")
    assert ["system76-power", "graphics", "hybrid"] in calls


def test_gpu_manager_selects_available_driver(monkeypatch):
    monkeypatch.setattr("tux_armory.backend.gpu.has_command", lambda cmd: cmd == "envycontrol")
    monkeypatch.setattr("tux_armory.backend.gpu.run_command", lambda cmd: "integrated\n")

    manager = GpuManager()
    assert manager.backend_name == "envycontrol"
    assert manager.get_mode() == "integrated"


def test_keyboard_lighting_sysfs_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr("tux_armory.backend.aura._dbus_check", lambda: False)
    monkeypatch.setattr("tux_armory.backend.aura.has_command", lambda _: False)
    led_dir = tmp_path / "tpacpi::kbd_backlight"
    led_dir.mkdir()
    (led_dir / "brightness").write_text("1\n")
    (led_dir / "max_brightness").write_text("2\n")

    manager = AuraManager(leds_root=tmp_path)
    assert manager.status().available
    assert manager.status().name == "sysfs_leds"
    manager.set_brightness(3)
    assert (led_dir / "brightness").read_text().strip() == "2"


def test_aura_colour_cycle_and_pulse_cli(monkeypatch):
    from tux_armory.backend import aura
    calls = []
    monkeypatch.setattr(aura, "_dbus_check", lambda: False)
    monkeypatch.setattr(aura, "has_command", lambda name: name == "asusctl")
    monkeypatch.setattr(aura, "run_command", lambda args: calls.append(args) or "")
    manager = AuraManager()
    manager.set_mode("Colour Cycle")
    assert ["asusctl", "aura", "effect", "rainbow-cycle", "--speed", "med"] in calls
    manager.set_mode("Pulse")
    assert ["asusctl", "aura", "effect", "pulse", "-c", "ffffff"] in calls
