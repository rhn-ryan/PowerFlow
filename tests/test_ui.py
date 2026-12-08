import pytest
from PySide6.QtWidgets import QApplication, QScrollArea
from powerflow.backend.base import BackendError
from powerflow.ui.app import MainWindow
from powerflow.utils.config import Settings


def test_mainwindow_initialization(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    assert window.windowTitle() == "PowerFlow"
    assert len(window.power_buttons) == 3
    assert len(window.gpu_buttons) == 2
    assert len(window.display_scene_buttons) == 5
    assert isinstance(window.centralWidget(), QScrollArea)
    assert [window.aura_brightness.itemText(i) for i in range(window.aura_brightness.count())] == [
        "Off", "Low", "Medium", "High"
    ]
    assert "80%" in [window.charge_limit.itemText(i) for i in range(window.charge_limit.count())]
    window.close()


def test_display_scene_selection_calls_backend_and_shows_toast(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    _ = QApplication.instance() or QApplication([])
    calls = []

    window = MainWindow()
    assert [b.text().splitlines()[0] for b in window.display_scene_buttons] == [
        "Default", "Vivid", "Cinema", "Racing", "Eyecare"
    ]
    assert window.display_scene_buttons[0].isChecked() is True

    monkeypatch.setattr(window.display, "set_scene", lambda scene: (calls.append(scene) or scene))

    window.display_scene_buttons[1].click()
    assert calls == ["Vivid"]
    assert window.settings.display_scene == "Vivid"
    assert window.display_scene_buttons[1].isChecked() is True
    assert "Vivid" in window.toast_label.text()

    window.display_scene_buttons[0].click()
    assert calls == ["Vivid", "Default"]
    assert window.settings.display_scene == "Default"
    assert "reset to Default" in window.toast_label.text()
    window.close()


def test_display_scene_persists_across_restarts(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    _ = QApplication.instance() or QApplication([])

    first = MainWindow()
    monkeypatch.setattr(first.display, "set_scene", lambda scene: scene)
    first.display_scene_buttons[2].click()
    assert first.settings.display_scene == "Cinema"
    first.close()

    assert Settings().display_scene == "Cinema"
    second = MainWindow()
    assert second.settings.display_scene == "Cinema"
    assert second.display_scene_buttons[2].isChecked() is True
    assert second.display_scene_buttons[0].isChecked() is False
    second.close()


def test_display_scene_error_restores_previous_selection(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    _ = QApplication.instance() or QApplication([])

    window = MainWindow()
    monkeypatch.setattr(window.display, "set_scene", lambda scene: scene)
    window.display_scene_buttons[4].click()
    assert window.settings.display_scene == "Eyecare"

    def fail_scene(_scene: str) -> str:
        raise BackendError("no display backend")

    monkeypatch.setattr(window.display, "set_scene", fail_scene)
    window.display_scene_buttons[3].click()
    assert window.settings.display_scene == "Eyecare"
    assert window.display_scene_buttons[4].isChecked() is True
    assert "no display backend" in window.toast_label.text()
    window.close()
