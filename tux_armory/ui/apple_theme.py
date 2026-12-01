"""Apple Fluid Interface and Frosted Glass Dark Mode stylesheet definitions for TuxArmory."""


def build_apple_dark_qss(blur_active: bool = False) -> str:
    """Build Apple-style dark QSS, adapting material opacity to compositor blur availability.

    Per Apple HIG (Materials & Depth):
    - Never leave a translucent surface unblurred over busy desktop content.
    - Use thicker, higher-opacity materials for structural regions (window/root)
      and distinct elevated surfaces for interactive cards.
    - Maintain high-contrast vibrancy for text over dark materials.
    """
    window_bg = "rgba(20, 22, 28, 0.78)" if blur_active else "rgba(21, 23, 30, 0.98)"
    root_bg = "transparent" if blur_active else "#15171e"
    card_bg = "rgba(255, 255, 255, 0.055)" if blur_active else "#1f222b"
    card_hover_bg = "rgba(255, 255, 255, 0.09)" if blur_active else "#252934"
    segment_bg = "rgba(0, 0, 0, 0.35)" if blur_active else "#12141a"

    return f"""
QMainWindow {{
    background-color: {window_bg};
    color: #f5f5f7;
    font-family: "Noto Sans", "Cantarell", "DejaVu Sans", "Segoe UI", sans-serif;
}}

QWidget {{
    color: #f5f5f7;
    font-family: "Noto Sans", "Cantarell", "DejaVu Sans", "Segoe UI", sans-serif;
}}

QScrollArea#scrollArea {{
    background-color: {root_bg};
    border: none;
}}

QWidget#rootWidget {{
    background-color: {root_bg};
}}

/* Typography & Vibrancy */
QLabel {{
    background: transparent;
    color: #f5f5f7;
    font-size: 13px;
}}

QLabel#title {{
    font-size: 24px;
    font-weight: 750;
    color: #ffffff;
    letter-spacing: -0.02em;
    padding-bottom: 2px;
}}

QLabel#section {{
    font-size: 14px;
    font-weight: 650;
    color: #ffffff;
    letter-spacing: -0.01em;
}}

QLabel#fieldLabel {{
    font-size: 13px;
    font-weight: 500;
    color: #e5e5ea;
    min-width: 150px;
}}

QLabel#muted {{
    color: #a1a1aa;
    font-size: 11.5px;
}}

/* Elevated Material Cards */
QFrame#card {{
    background-color: {card_bg};
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 14px;
}}

QFrame#card:hover {{
    background-color: {card_hover_bg};
    border: 1px solid rgba(255, 255, 255, 0.18);
}}

/* Unified Apple Segmented Pill Container */
QFrame#segmentedBar {{
    background-color: {segment_bg};
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 10px;
    padding: 3px;
}}

/* Tactile Push Buttons & Segment Buttons */
QPushButton {{
    color: #f5f5f7;
    background-color: rgba(255, 255, 255, 0.07);
    border: 1px solid rgba(255, 255, 255, 0.13);
    border-radius: 8px;
    padding: 8px 14px;
    font-size: 12.5px;
    font-weight: 500;
}}

QPushButton:hover {{
    background-color: rgba(255, 255, 255, 0.13);
    border-color: rgba(255, 255, 255, 0.26);
    color: #ffffff;
}}

QPushButton:pressed {{
    background-color: rgba(0, 0, 0, 0.30);
    border-color: rgba(255, 255, 255, 0.10);
}}

QPushButton:checked {{
    background-color: rgba(10, 132, 255, 0.28);
    border: 1.5px solid #0a84ff;
    color: #ffffff;
    font-weight: 600;
}}

QPushButton:disabled {{
    color: #71717a;
    background-color: rgba(255, 255, 255, 0.03);
    border-color: rgba(255, 255, 255, 0.06);
}}

QPushButton#actionButton, QPushButton#secondaryButton {{
    text-align: center;
    font-weight: 600;
    padding: 6px 14px;
    min-width: 80px;
    min-height: 30px;
    background-color: rgba(255, 255, 255, 0.10);
    border: 1px solid rgba(255, 255, 255, 0.18);
}}

QPushButton#actionButton:hover, QPushButton#secondaryButton:hover {{
    background-color: rgba(255, 255, 255, 0.16);
    border-color: rgba(255, 255, 255, 0.30);
}}

QPushButton#primaryButton {{
    text-align: center;
    font-weight: 650;
    padding: 6px 18px;
    min-width: 95px;
    min-height: 30px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0a84ff, stop:1 #0071e3);
    border: 1px solid rgba(255, 255, 255, 0.25);
    color: #ffffff;
    border-radius: 8px;
}}

QPushButton#primaryButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1a8eff, stop:1 #0a7aff);
    border-color: rgba(255, 255, 255, 0.40);
}}

QPushButton#primaryButton:pressed {{
    background: #005bb5;
}}

QPushButton#launchButton {{
    text-align: center;
    font-weight: 600;
    padding: 8px 16px;
    min-height: 34px;
    background-color: rgba(10, 132, 255, 0.20);
    border: 1px solid rgba(56, 189, 248, 0.45);
    color: #e0f2fe;
    border-radius: 8px;
}}

QPushButton#launchButton:hover {{
    background-color: rgba(10, 132, 255, 0.32);
    border-color: #38bdf8;
    color: #ffffff;
}}

QPushButton#launchButton:pressed {{
    background-color: rgba(10, 132, 255, 0.45);
}}

/* Telemetry & Gauges */
QProgressBar {{
    background-color: rgba(12, 14, 18, 0.80);
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 6px;
    text-align: center;
    color: #f5f5f7;
    font-size: 11px;
    font-weight: 600;
    height: 18px;
}}

QProgressBar::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0a84ff, stop:1 #38bdf8);
    border-radius: 5px;
}}

/* Dropdowns / Comboboxes */
QComboBox {{
    background-color: rgba(255, 255, 255, 0.08);
    color: #f5f5f7;
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 8px;
    padding: 5px 12px;
    min-width: 90px;
    min-height: 26px;
    font-size: 12px;
}}

QComboBox:hover {{
    background-color: rgba(255, 255, 255, 0.13);
    border-color: rgba(10, 132, 255, 0.70);
}}

QComboBox::drop-down {{
    border: none;
    width: 20px;
}}

QComboBox QAbstractItemView {{
    background-color: #1c1f28;
    color: #f5f5f7;
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 8px;
    selection-background-color: #0a84ff;
    selection-color: #ffffff;
    padding: 6px;
}}

QLineEdit {{
    background-color: rgba(12, 14, 18, 0.75);
    color: #f5f5f7;
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12.5px;
}}

QLineEdit:focus {{
    border: 1px solid #0a84ff;
    background-color: rgba(12, 14, 18, 0.90);
}}

QListWidget {{
    background-color: #14171f;
    color: #f5f5f7;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 10px;
    padding: 6px;
}}

QListWidget::item {{
    padding: 8px 12px;
    border-radius: 8px;
    margin-bottom: 2px;
}}

QListWidget::item:hover {{
    background-color: rgba(255, 255, 255, 0.08);
}}

QListWidget::item:selected {{
    background-color: #0a84ff;
    color: #ffffff;
}}

/* Floating Dynamic Pill Toast Notification */
QLabel#toast {{
    background-color: rgba(20, 24, 33, 0.96);
    border: 1.5px solid #38bdf8;
    border-radius: 14px;
    padding: 8px 20px;
    color: #ffffff;
    font-weight: 600;
    font-size: 12.5px;
}}

/* Minimalist Scrollbar */
QScrollBar:vertical {{
    background: transparent;
    width: 6px;
    margin: 0px;
}}

QScrollBar::handle:vertical {{
    background: rgba(255, 255, 255, 0.22);
    min-height: 24px;
    border-radius: 3px;
}}

QScrollBar::handle:vertical:hover {{
    background: rgba(255, 255, 255, 0.36);
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""


APPLE_DARK_QSS = build_apple_dark_qss(blur_active=False)
