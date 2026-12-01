"""Tests for Apple Fluid Interface and Frosted Glass theme integration in TuxArmory."""

import os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from tux_armory.ui.app import MainWindow
from tux_armory.ui.apple_theme import APPLE_DARK_QSS, build_apple_dark_qss
from tux_armory.ui.blur_effect import enable_window_blur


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
