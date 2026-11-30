import pytest
from tux_armory.backend.battery import BatteryManager
from tux_armory.backend.base import BackendError
from tux_armory.backend.presets import Preset


def test_battery_validation_valid_values():
    assert BatteryManager.validate_limit(20) == 20
    assert BatteryManager.validate_limit(100) == 100
    assert BatteryManager.validate_limit(80) == 80
    assert BatteryManager.validate_limit(75) == 75
    assert BatteryManager.validate_limit("80") == 80
    assert BatteryManager.validate_limit(" 85% ") == 85
    assert BatteryManager.validate_limit(90.0) == 90


@pytest.mark.parametrize("invalid_limit", [
    -1, -50, "-10", "-80%", "0", 0, 1, 10, 19, "19%", 101, 150, "150%",
    "abc", "", "   ", True, False, None, float("nan"), float("inf"), 80.5,
])
def test_battery_validation_edgecases(invalid_limit):
    with pytest.raises(BackendError):
        BatteryManager.validate_limit(invalid_limit)


def test_preset_validation_with_charge_limit():
    preset = Preset("TestPreset", "Balanced", "Hybrid", 75)
    preset.validate()
    assert preset.charge_limit == 75

    with pytest.raises(BackendError):
        bad_preset = Preset("Bad", "Balanced", "Hybrid", -5)
        bad_preset.validate()

    with pytest.raises(BackendError):
        bad_preset2 = Preset("Bad2", "Balanced", "Hybrid", 105)
        bad_preset2.validate()


def test_ui_custom_battery_sync(monkeypatch):
    from PySide6.QtWidgets import QApplication
    from tux_armory.ui.app import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    monkeypatch.setattr(window.battery, "set_limit", lambda val: None)
    monkeypatch.setattr(window.battery, "get_limits", lambda: {"end": 80})

    # Verify custom limit updates and formats UI
    window._sync_charge_limit_ui(75)
    assert window.charge_limit.currentText() == "75% (Custom)"
    assert window.charge_limit.currentData() == 75

    # Setting a standard limit resets selection
    window.set_charge_limit(80)
    assert window.charge_limit.currentText() == "80%"
    assert window.charge_limit.currentData() == 80


def test_cli_set_charge_limit_validation(capsys):
    from tux_armory.cli import main

    with pytest.raises(SystemExit):
        main(["set-charge-limit", "-10"])
    err = capsys.readouterr().err
    assert "Charge limit cannot be negative" in err

    with pytest.raises(SystemExit):
        main(["set-charge-limit", "150"])
    err = capsys.readouterr().err
    assert "cannot exceed 100%" in err

    with pytest.raises(SystemExit):
        main(["set-charge-limit", "10"])
    err = capsys.readouterr().err
    assert "below 20%" in err

