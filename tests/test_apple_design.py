"""Tests for Apple Fluid Interface and Frosted Glass theme integration in PowerFlow."""

import os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from powerflow.ui.app import MainWindow
from powerflow.ui.apple_theme import APPLE_DARK_QSS, build_apple_dark_qss
from powerflow.ui.blur_effect import enable_window_blur


@pytest.fixture(scope="session")
def qapp():
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication.instance() or QApplication([])
    return app


def test_apple_glass_stylesheet():
    """Verify Apple dark glass stylesheet defines translucent materials and segmented pills."""
    assert "rgba(" in APPLE_DARK_QSS
    assert "segmentedBar" in APPLE_DARK_QSS
    assert "card" in APPLE_DARK_QSS
    assert "toast" in APPLE_DARK_QSS


def test_apple_material_opacity_adapts_to_blur():
    """Verify unblurred mode uses opaque base/cards to prevent desktop bleed-through."""
    unblurred = build_apple_dark_qss(blur_active=False)
    blurred = build_apple_dark_qss(blur_active=True)

    assert "background-color: #15171e;" in unblurred
    assert "background-color: #1f222b;" in unblurred
    assert "rgba(20, 22, 28, 0.78)" in blurred
    assert "rgba(255, 255, 255, 0.055)" in blurred


def test_mainwindow_blur_and_translucent_attribute(qapp):
    """Verify MainWindow initializes with WA_TranslucentBackground enabled."""
    window = MainWindow()
    assert window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground) is True
    window.close()


def test_apple_toast_pill_centering(qapp):
    """Verify toast notification centers horizontally like an Apple Dynamic Pill."""
    window = MainWindow()
    window.resize(600, 700)
    window.show()
    window.show_toast("Testing Apple Toast", timeout=5000)

    assert window.toast_label.isVisible()
    # Toast should be centered near (600 - toast_w) / 2
    expected_x = int((window.width() - window.toast_label.width()) / 2)
    assert abs(window.toast_label.x() - expected_x) <= 2
    window.close()


def test_single_instance_guard_activates_existing_window(qapp):
    """Verify secondary launches signal the primary instance instead of spawning a second tray icon."""
    from powerflow.ui.app import _activate_existing_instance, _start_instance_server

    server_name = "powerflow-test-single-instance"
    window = MainWindow()
    window.hide()
    server = _start_instance_server(window, server_name=server_name)
    try:
        assert _activate_existing_instance(server_name=server_name) is True
        qapp.processEvents()
        assert window.isVisible() is True
    finally:
        server.close()
        window.close()
