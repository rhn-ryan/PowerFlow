import pytest
from PySide6.QtWidgets import QApplication, QScrollArea
from tux_armory.ui.app import MainWindow


def test_mainwindow_initialization():
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    assert window.windowTitle() == "TuxArmory"
    assert len(window.power_buttons) == 3
    assert len(window.gpu_buttons) == 2
    assert isinstance(window.centralWidget(), QScrollArea)
    assert [window.aura_brightness.itemText(i) for i in range(window.aura_brightness.count())] == [
        "Off", "Low", "Medium", "High"
    ]
    assert "80%" in [window.charge_limit.itemText(i) for i in range(window.charge_limit.count())]
