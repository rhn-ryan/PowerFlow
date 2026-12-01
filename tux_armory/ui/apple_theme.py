"""Apple Fluid Interface and Frosted Glass Dark Mode stylesheet definitions for TuxArmory."""

APPLE_DARK_QSS = """
QMainWindow {
    background-color: rgba(18, 20, 26, 0.85);
    color: #f5f5f7;
    font-family: "Noto Sans", "Cantarell", "DejaVu Sans", "Segoe UI", sans-serif;
}

QWidget {
    color: #f5f5f7;
    font-family: "Noto Sans", "Cantarell", "DejaVu Sans", "Segoe UI", sans-serif;
}

QScrollArea#scrollArea {
    background-color: transparent;
    border: none;
}

QWidget#rootWidget {
    background-color: transparent;
}

/* Typography & Titles */
QLabel {
    background: transparent;
    color: #f5f5f7;
    font-size: 13px;
}

QLabel#title {
    font-size: 24px;
    font-weight: 750;
    color: #ffffff;
    letter-spacing: -0.02em;
    padding-bottom: 2px;
}

QLabel#section {
    font-size: 14px;
    font-weight: 650;
    color: #ffffff;
    letter-spacing: -0.01em;
}

QLabel#fieldLabel {
    font-size: 13px;
    font-weight: 500;
    color: #d1d1d6;
    min-width: 150px;
}

QLabel#muted {
    color: #86868b;
    font-size: 11.5px;
}

/* Frosted Glass Elevated Cards */
QFrame#card {
    background-color: rgba(255, 255, 255, 0.045);
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 14px;
}

QFrame#card:hover {
    background-color: rgba(255, 255, 255, 0.065);
    border: 1px solid rgba(255, 255, 255, 0.16);
}

/* Unified Apple Segmented Pill Container */
QFrame#segmentedBar {
    background-color: rgba(0, 0, 0, 0.35);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 10px;
    padding: 3px;
}

/* Tactile Push Buttons & Segment Buttons */
QPushButton {
    color: #f5f5f7;
    background-color: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 8px;
    padding: 8px 14px;
    font-size: 12.5px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: rgba(255, 255, 255, 0.11);
    border-color: rgba(255, 255, 255, 0.24);
    color: #ffffff;
}

QPushButton:pressed {
    background-color: rgba(0, 0, 0, 0.28);
    border-color: rgba(255, 255, 255, 0.08);
}

QPushButton:checked {
    background-color: rgba(10, 132, 255, 0.22);
    border: 1.5px solid #0a84ff;
    color: #ffffff;
    font-weight: 600;
}

QPushButton:disabled {
    color: #64748b;
    background-color: rgba(255, 255, 255, 0.02);
    border-color: rgba(255, 255, 255, 0.05);
}

QPushButton#actionButton, QPushButton#secondaryButton {
    text-align: center;
    font-weight: 600;
    padding: 6px 14px;
    min-width: 80px;
    min-height: 30px;
    background-color: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.15);
}

QPushButton#actionButton:hover, QPushButton#secondaryButton:hover {
    background-color: rgba(255, 255, 255, 0.14);
    border-color: rgba(255, 255, 255, 0.28);
}

QPushButton#primaryButton {
    text-align: center;
    font-weight: 650;
    padding: 6px 18px;
    min-width: 95px;
    min-height: 30px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0a84ff, stop:1 #0071e3);
    border: 1px solid rgba(255, 255, 255, 0.25);
    color: #ffffff;
    border-radius: 8px;
}

QPushButton#primaryButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1a8eff, stop:1 #0a7aff);
    border-color: rgba(255, 255, 255, 0.40);
}

QPushButton#primaryButton:pressed {
    background: #005bb5;
}

QPushButton#launchButton {
    text-align: center;
    font-weight: 600;
    padding: 8px 16px;
    min-height: 34px;
    background-color: rgba(10, 132, 255, 0.12);
    border: 1px solid rgba(10, 132, 255, 0.35);
    color: #38bdf8;
    border-radius: 8px;
}

QPushButton#launchButton:hover {
    background-color: rgba(10, 132, 255, 0.22);
    border-color: #0a84ff;
    color: #ffffff;
}

QPushButton#launchButton:pressed {
    background-color: rgba(10, 132, 255, 0.35);
}

/* Telemetry & Gauges */
QProgressBar {
    background-color: rgba(0, 0, 0, 0.35);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 6px;
    text-align: center;
    color: #f5f5f7;
    font-size: 11px;
    font-weight: 600;
    height: 18px;
}

QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0a84ff, stop:1 #38bdf8);
    border-radius: 5px;
}

/* Dropdowns / Comboboxes */
QComboBox {
    background-color: rgba(255, 255, 255, 0.06);
    color: #f5f5f7;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 8px;
    padding: 5px 12px;
    min-width: 90px;
    min-height: 26px;
    font-size: 12px;
}

QComboBox:hover {
    background-color: rgba(255, 255, 255, 0.10);
    border-color: rgba(10, 132, 255, 0.70);
}

QComboBox::drop-down {
    border: none;
    width: 20px;
}

QComboBox QAbstractItemView {
    background-color: rgba(26, 28, 36, 0.96);
    color: #f5f5f7;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 8px;
    selection-background-color: #0a84ff;
    selection-color: #ffffff;
    padding: 6px;
}

QLineEdit {
    background-color: rgba(0, 0, 0, 0.30);
    color: #f5f5f7;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12.5px;
}

QLineEdit:focus {
    border: 1px solid #0a84ff;
    background-color: rgba(0, 0, 0, 0.45);
}

QListWidget {
    background-color: rgba(0, 0, 0, 0.25);
    color: #f5f5f7;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 10px;
    padding: 6px;
}

QListWidget::item {
    padding: 8px 12px;
    border-radius: 8px;
    margin-bottom: 2px;
}

QListWidget::item:hover {
    background-color: rgba(255, 255, 255, 0.08);
}

QListWidget::item:selected {
    background-color: #0a84ff;
    color: #ffffff;
}

/* Floating Dynamic Pill Toast Notification */
QLabel#toast {
    background-color: rgba(18, 22, 30, 0.92);
    border: 1px solid rgba(56, 189, 248, 0.65);
    border-radius: 14px;
    padding: 8px 20px;
    color: #f5f5f7;
    font-weight: 600;
    font-size: 12.5px;
}

/* Minimalist Scrollbar */
QScrollBar:vertical {
    background: transparent;
    width: 6px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 0.18);
    min-height: 24px;
    border-radius: 3px;
}

QScrollBar::handle:vertical:hover {
    background: rgba(255, 255, 255, 0.32);
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""
