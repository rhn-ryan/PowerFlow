from types import SimpleNamespace

from PySide6.QtWidgets import QApplication, QProgressBar

from tux_armory.ui.app import MainWindow
from tux_armory.ui.launch import prime_offload_environment


def window():
    app = QApplication.instance() or QApplication([])
    return app, MainWindow()


def test_telemetry_gauges_show_temperature_vram_ratio_and_power():
    _, ui = window()
    reading = SimpleNamespace(temperature_c=72, memory_used_mib=6144,
                              memory_total_mib=8192, power_w=145.0)

    ui.update_telemetry_gauges(reading)

    assert ui.temperature_gauge.value() == 72
    assert ui.temperature_gauge.maximum() == 110
    assert ui.vram_gauge.value() == 75
    assert ui.power_gauge.value() == 145
    assert ui.temperature_gauge.format() == "72 °C"


def test_color_swatch_updates_when_rgb_color_is_selected(monkeypatch):
    _, ui = window()
    monkeypatch.setattr("tux_armory.ui.app.QColorDialog.getColor",
                        lambda *args, **kwargs: __import__("PySide6.QtGui", fromlist=["QColor"]).QColor(12, 34, 56))

    ui.choose_aura_color()

    assert ui.aura_color == (12, 34, 56)
    assert "12, 34, 56" in ui.color_swatch.styleSheet()


def test_setting_feedback_uses_auto_clearing_toast():
    app, ui = window()
    ui.show()
    ui.show_toast("Updated", timeout=5000)
    app.processEvents()

    assert ui.toast_label.isVisible()
    assert ui.toast_label.text() == "Updated"
    assert ui.toast_timer.isActive()
    ui.toast_timer.timeout.emit()
    assert not ui.toast_label.isVisible()


def test_prime_offload_environment_sets_render_offload():
    env = prime_offload_environment({"PATH": "/usr/bin"})

    assert env["__NV_PRIME_RENDER_OFFLOAD"] == "1"
    assert env["__GLX_VENDOR_LIBRARY_NAME"] == "nvidia"
    assert env["PATH"] == "/usr/bin"
