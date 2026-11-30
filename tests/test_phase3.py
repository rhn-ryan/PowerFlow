import json
from pathlib import Path

import pytest

from tux_armory.backend.base import BackendError
from tux_armory.backend.presets import Preset, PresetManager
from tux_armory.backend.aura import AuraManager


class Fake:
    def __init__(self):
        self.calls = []

    def set_profile(self, value): self.calls.append(("profile", value))
    def set_mode(self, value): self.calls.append(("gpu", value))
    def set_limit(self, value): self.calls.append(("charge", value))
    def set_fan_settings(self, value): self.calls.append(("fan", value))
    def set_led_settings(self, value): self.calls.append(("led", value))


def test_preset_save_load_list_apply(tmp_path):
    power, gpu, battery = Fake(), Fake(), Fake()
    fan, aura = Fake(), Fake()
    manager = PresetManager(tmp_path / "presets.json", power=power, gpu=gpu,
                            battery=battery, fan=fan, aura=aura)
    preset = Preset("Desk", "Performance", "Hybrid", 75,
                    fan_settings={"curve": "quiet"}, led_settings={"mode": "Static"})
    manager.save(preset)
    assert manager.list() == ["Gaming", "Silent", "Battery", "Desk"]
    assert manager.load("Desk") == preset
    manager.apply("Desk")
    assert power.calls == [("profile", "Performance")]
    assert gpu.calls == [("gpu", "Hybrid")]
    assert battery.calls == [("charge", 75)]
    assert fan.calls == [("fan", {"curve": "quiet"})]
    assert aura.calls == [("led", {"mode": "Static"})]


@pytest.mark.parametrize("name,profile,gpu,limit", [
    ("Gaming", "Performance", "Hybrid", 100),
    ("Silent", "Quiet", "Integrated", 80),
    ("Battery", "Quiet", "Integrated", 60),
])
def test_builtin_presets(name, profile, gpu, limit, tmp_path):
    manager = PresetManager(tmp_path / "presets.json")
    preset = manager.load(name)
    assert (preset.power_profile, preset.gpu_mode, preset.charge_limit) == (profile, gpu, limit)


def test_preset_json_validation_and_corrupt_fallback(tmp_path):
    path = tmp_path / "presets.json"
    path.write_text(json.dumps({"custom": {"power_profile": "Balanced", "gpu_mode": "Hybrid", "charge_limit": 80}}))
    manager = PresetManager(path)
    assert manager.load("custom").charge_limit == 80
    path.write_text("{bad json")
    assert "Gaming" in manager.list()
    with pytest.raises(BackendError):
        manager.save(Preset("bad", "Performance", "Hybrid", 101))


def test_aura_dbus_modes_brightness_and_color(monkeypatch):
    from tux_armory.backend import aura
    calls = []
    monkeypatch.setattr(aura, "_dbus_set_property", lambda prop, val: calls.append((prop, val)))
    manager = AuraManager(backend="dbus")
    manager.set_mode("Static")
    manager.set_brightness(3)
    manager.set_color(12, 34, 56)
    props = [c[0] for c in calls]
    assert "LedMode" in props
    assert "Brightness" in props
    assert "LedModeData" in props


def test_aura_cli_fallback_and_unavailable(monkeypatch):
    from tux_armory.backend import aura
    calls = []
    monkeypatch.setattr(aura, "_dbus_check", lambda: False)
    monkeypatch.setattr(aura, "has_command", lambda name: name == "asusctl")
    monkeypatch.setattr(aura, "run_command", lambda args: calls.append(args) or "")
    manager = AuraManager()
    manager.set_mode("Breathe")
    assert calls and calls[0][:3] == ["asusctl", "aura", "effect"]
    monkeypatch.setattr(aura, "has_command", lambda _: False)
    unavailable = AuraManager(leds_root=Path("/nonexistent"))
    assert not unavailable.status().available
    with pytest.raises(BackendError):
        unavailable.set_mode("Static")


def test_aura_validates_controls():
    manager = AuraManager(backend="dbus")
    with pytest.raises(BackendError): manager.set_brightness(4)
    with pytest.raises(BackendError): manager.set_color(256, 0, 0)
    with pytest.raises(BackendError): manager.set_mode("Rainbow")
