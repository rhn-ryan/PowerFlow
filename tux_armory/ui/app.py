"""PySide6 desktop controls for power profiles and graphics modes."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox,
    QFileDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QProgressBar, QPushButton, QScrollArea,
    QSpinBox, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from ..backend import AuraManager, BatteryManager, FanManager, GpuManager, NvidiaTelemetry, PowerManager, PresetManager
from ..backend.base import BackendError
from ..utils.config import Settings
from .launch import DiscoveredApp, discover_applications, launch_on_dgpu


PROFILE_OPTIONS = (
    ("Quiet", ("power-saver", "quiet", "low-power"), "Lower power use\nQuiet operation"),
    ("Balanced", ("balanced", "normal"), "Balanced usage\nEveryday tasks"),
    ("Performance", ("performance", "high-performance"), "High performance\nMaximum speed"),
)
GPU_OPTIONS = (
    ("Hybrid", ("hybrid",), "Intel + GTX 1650\nOn-demand rendering"),
    ("Integrated", ("integrated",), "Intel UHD only\nBattery saver mode"),
)


def _get_app_icon() -> QIcon:
    for name in ("tux-armory", "lynx-piq"):
        icon = QIcon.fromTheme(name)
        if not icon.isNull():
            return icon
    for candidate in (
        Path.home() / ".local/share/icons/Fluent-purple-light/scalable/apps/tux-armory.svg",
        Path.home() / ".local/share/icons/Fluent-purple/scalable/apps/tux-armory.svg",
        Path.home() / ".local/share/icons/hicolor/scalable/apps/tux-armory.svg",
        Path.home() / ".local/share/icons/hicolor/64x64/apps/tux-armory.png",
        Path.home() / ".local/share/icons/Fluent-purple-light/scalable/apps/lynx-piq.svg",
        Path.home() / ".local/share/icons/hicolor/scalable/apps/lynx-piq.svg",
        Path("/usr/share/icons/hicolor/scalable/apps/tux-armory.svg"),
    ):
        if candidate.exists():
            return QIcon(str(candidate))
    return QIcon.fromTheme("tux-armory")


def _temperatures() -> str:
    readings: list[str] = []
    for path in Path("/sys/class/thermal").glob("thermal_zone*/temp"):
        try:
            value = int(path.read_text().strip())
            if value > 0:
                label_path = path.parent / "type"
                label = label_path.read_text().strip() if label_path.exists() else "Thermal"
                label = label.replace("INT3400 Thermal", "Intel").replace("_pkg_temp", " pkg")
                readings.append(f"{label}: {value / 1000:.0f}°C")
        except (OSError, ValueError):
            continue
        if len(readings) == 3:
            break
    return "  ·  ".join(readings) or "Unavailable"


def _governors() -> str:
    found: list[str] = []
    for path in Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_governor"):
        try:
            governor = path.read_text().strip()
            if governor not in found:
                found.append(governor)
        except OSError:
            continue
    return ", ".join(found) if found else "Unavailable"


class DgpuLaunchDialog(QDialog):
    """Searchable application picker and custom command launcher on dedicated GPU."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Launch on Dedicated GPU (NVIDIA PRIME)")
        self.resize(580, 500)
        self.setMinimumSize(480, 380)
        self._apps: list[DiscoveredApp] = []
        self._selected_command: str = ""

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(18, 18, 18, 18)

        desc = QLabel("Select an installed application, search your system, or enter any custom executable command:")
        desc.setWordWrap(True)
        desc.setObjectName("fieldLabel")
        layout.addWidget(desc)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search applications (e.g. Steam, Blender, Games)...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._filter_apps)
        layout.addWidget(self.search_input)

        self.app_list = QListWidget()
        self.app_list.setIconSize(self.app_list.iconSize() * 2)
        self.app_list.itemSelectionChanged.connect(self._on_item_selected)
        self.app_list.itemDoubleClicked.connect(self._on_item_double_clicked)
        layout.addWidget(self.app_list, stretch=1)

        cmd_label = QLabel("Command or Executable Path:")
        cmd_label.setObjectName("fieldLabel")
        layout.addWidget(cmd_label)

        cmd_row = QHBoxLayout()
        cmd_row.setSpacing(8)
        self.command_input = QLineEdit()
        self.command_input.setPlaceholderText("Enter command or binary path (e.g. ./game.x86_64 or lutris)...")
        self.command_input.returnPressed.connect(self._on_launch_clicked)
        cmd_row.addWidget(self.command_input, stretch=1)

        self.browse_button = QPushButton("Browse…")
        self.browse_button.setObjectName("actionButton")
        self.browse_button.clicked.connect(self._on_browse)
        cmd_row.addWidget(self.browse_button)
        layout.addLayout(cmd_row)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setObjectName("actionButton")
        self.cancel_button.clicked.connect(self.reject)
        btn_row.addWidget(self.cancel_button)

        self.launch_btn = QPushButton("Launch on dGPU")
        self.launch_btn.setObjectName("primaryButton")
        self.launch_btn.clicked.connect(self._on_launch_clicked)
        btn_row.addWidget(self.launch_btn)

        layout.addLayout(btn_row)

        self._load_applications()

    def _load_applications(self) -> None:
        try:
            self._apps = discover_applications()
        except Exception:
            self._apps = []
        self._filter_apps(self.search_input.text())

    def _filter_apps(self, query: str) -> None:
        self.app_list.clear()
        q = query.strip().lower()
        for app in self._apps:
            if not q or (q in app.name.lower() or q in app.exec_cmd.lower() or q in app.comment.lower()):
                item = QListWidgetItem()
                item.setText(app.name)
                icon = QIcon.fromTheme(app.icon) if app.icon else QIcon()
                if not icon.isNull():
                    item.setIcon(icon)
                tooltip = app.comment if app.comment else app.exec_cmd
                item.setToolTip(f"{app.name}\nCommand: {app.exec_cmd}\n{tooltip}".strip())
                item.setData(Qt.UserRole, app.exec_cmd)
                self.app_list.addItem(item)

    def _on_item_selected(self) -> None:
        selected = self.app_list.selectedItems()
        if selected:
            cmd = selected[0].data(Qt.UserRole)
            if cmd:
                self.command_input.setText(cmd)

    def _on_item_double_clicked(self, item: QListWidgetItem) -> None:
        cmd = item.data(Qt.UserRole)
        if cmd:
            self.command_input.setText(cmd)
            self._on_launch_clicked()

    def _on_browse(self) -> None:
        filepath, _ = QFileDialog.getOpenFileName(
            self,
            "Select Executable or Game",
            str(Path.home()),
            "All Files (*)",
        )
        if filepath:
            self.command_input.setText(filepath)

    def _on_launch_clicked(self) -> None:
        cmd = self.command_input.text().strip()
        if not cmd:
            return
        self._selected_command = cmd
        self.accept()

    def selected_command(self) -> str:
        return self._selected_command


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.settings = Settings()
        self.power, self.gpu, self.battery = PowerManager(), GpuManager(), BatteryManager()
        self.aura, self.presets = AuraManager(), PresetManager(power=self.power, gpu=self.gpu, battery=self.battery, aura=AuraManager())
        self.setWindowTitle("TuxArmory")
        icon = _get_app_icon()
        if not icon.isNull():
            self.setWindowIcon(icon)
        self.setMinimumSize(560, 520)
        self.resize(680, 840)
        self.setStyleSheet("""
            QMainWindow { background-color: #11151b; }
            QScrollArea#scrollArea { background-color: #11151b; border: none; }
            QWidget#rootWidget { background-color: #11151b; }
            QLabel { background: transparent; color: #e8edf4; font-size: 13px; }
            QLabel#title { font-size: 22px; font-weight: 700; color: #ffffff; padding-bottom: 2px; }
            QLabel#section { font-size: 15px; font-weight: 600; color: #ffffff; }
            QLabel#fieldLabel { font-size: 14px; font-weight: 500; color: #e2e8f0; min-width: 150px; }
            QLabel#muted { color: #94a3b8; font-size: 12px; }
            QFrame#card { background-color: #1b222c; border: 1px solid #2d3748; border-radius: 10px; }
            QPushButton {
                color: #e8edf4;
                background-color: #242f3d;
                border: 1px solid #37475a;
                border-radius: 8px;
                padding: 8px 12px;
                text-align: left;
                font-size: 13px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #2e3e52;
                border-color: #4a5e78;
            }
            QPushButton:checked {
                background-color: #1a365d;
                border: 2px solid #38bdf8;
                color: #ffffff;
                font-weight: 600;
            }
            QPushButton:disabled {
                color: #64748b;
                background-color: #1a222c;
                border-color: #273342;
            }
            QPushButton#actionButton {
                text-align: center;
                font-weight: 600;
                padding: 6px 14px;
                min-width: 80px;
                min-height: 32px;
            }
            QPushButton#primaryButton {
                text-align: center;
                font-weight: 650;
                padding: 6px 18px;
                min-width: 95px;
                min-height: 32px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1d4ed8, stop:1 #2563eb);
                border: 1px solid #3b82f6;
                color: #ffffff;
                border-radius: 8px;
            }
            QPushButton#primaryButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563eb, stop:1 #3b82f6);
                border-color: #60a5fa;
            }
            QPushButton#primaryButton:pressed {
                background-color: #1e40af;
            }
            QPushButton#launchButton {
                text-align: center;
                font-weight: 600;
                padding: 7px 16px;
                min-height: 34px;
            }
            QProgressBar {
                background-color: #242f3d;
                border: 1px solid #37475a;
                border-radius: 6px;
                text-align: center;
                color: #ffffff;
                font-size: 12px;
                font-weight: bold;
                height: 18px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3182ce, stop:1 #38bdf8);
                border-radius: 5px;
            }
            QComboBox {
                background-color: #242f3d;
                color: #e8edf4;
                border: 1px solid #37475a;
                border-radius: 6px;
                padding: 5px 10px;
                min-width: 90px;
                min-height: 24px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background-color: #1b222c;
                color: #e8edf4;
                selection-background-color: #1a365d;
            }
            QLineEdit {
                background-color: #1b2430;
                color: #f1f5f9;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 13px;
            }
            QLineEdit:focus {
                border: 1px solid #3b82f6;
                background-color: #202b3a;
            }
            QListWidget {
                background-color: #161e27;
                color: #e2e8f0;
                border: 1px solid #293545;
                border-radius: 8px;
                padding: 4px;
            }
            QListWidget::item {
                padding: 8px 10px;
                border-radius: 6px;
                margin-bottom: 2px;
            }
            QListWidget::item:hover {
                background-color: #222e3d;
            }
            QListWidget::item:selected {
                background-color: #1d4ed8;
                color: #ffffff;
            }
            QScrollBar:vertical {
                background: #11151b;
                width: 8px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #2d3748;
                min-height: 24px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical:hover {
                background: #4a5568;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

        root = QWidget()
        root.setObjectName("rootWidget")
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        heading = QLabel("TuxArmory")
        heading.setObjectName("title")
        layout.addWidget(heading)

        # Power profile
        power_card, power_row, self.power_buttons = self._control_card("Power profile")
        for name, _, detail in PROFILE_OPTIONS:
            self._add_button(power_row, self.power_buttons, f"{name}\n{detail}", lambda checked=False, n=name: self.set_profile(n))
        layout.addWidget(power_card)

        # Graphics mode
        gpu_card, gpu_row, self.gpu_buttons = self._control_card("Graphics mode")
        for name, _, detail in GPU_OPTIONS:
            self._add_button(gpu_row, self.gpu_buttons, f"{name}\n{detail}", lambda checked=False, n=name: self.set_gpu(n))
        self.gpu_note = QLabel("GPU mode changes may require logging out and back in.")
        self.gpu_note.setObjectName("muted")
        gpu_card.layout().addWidget(self.gpu_note)
        self.launch_button = QPushButton("Launch application on dGPU…")
        self.launch_button.setObjectName("launchButton")
        self.launch_button.setMinimumHeight(34)
        self.launch_button.clicked.connect(self.launch_dgpu_prompt)
        gpu_card.layout().addWidget(self.launch_button)
        layout.addWidget(gpu_card)

        # Battery charge limit
        battery_card = QFrame()
        battery_card.setObjectName("card")
        battery_layout = QHBoxLayout(battery_card)
        battery_layout.setContentsMargins(16, 12, 16, 12)
        battery_layout.setSpacing(12)
        battery_label = QLabel("Battery charge limit")
        battery_label.setObjectName("fieldLabel")
        battery_layout.addWidget(battery_label)
        self.charge_limit = QComboBox()
        self.charge_limit.addItem("60%", 60)
        self.charge_limit.addItem("80%", 80)
        self.charge_limit.addItem("100%", 100)
        self.charge_limit.addItem("Custom...", "custom")
        self.charge_limit.setFixedWidth(115)
        self.charge_limit.activated.connect(self._on_charge_limit_activated)
        battery_layout.addWidget(self.charge_limit)

        self.custom_limit_btn = QPushButton("Custom %")
        self.custom_limit_btn.setObjectName("secondaryButton")
        self.custom_limit_btn.setToolTip("Set custom battery charge threshold (20% – 100%)")
        self.custom_limit_btn.clicked.connect(self.prompt_custom_charge_limit)
        battery_layout.addWidget(self.custom_limit_btn)

        battery_layout.addStretch(1)
        layout.addWidget(battery_card)

        # Preset
        preset_card = QFrame()
        preset_card.setObjectName("card")
        preset_layout = QHBoxLayout(preset_card)
        preset_layout.setContentsMargins(16, 12, 16, 12)
        preset_layout.setSpacing(12)
        preset_label = QLabel("Preset profile")
        preset_label.setObjectName("fieldLabel")
        preset_layout.addWidget(preset_label)
        self.preset_choice = QComboBox()
        self.preset_choice.addItems(self.presets.list())
        self.preset_choice.setMinimumWidth(140)
        preset_layout.addWidget(self.preset_choice)
        apply_preset = QPushButton("Apply")
        apply_preset.setObjectName("primaryButton")
        apply_preset.clicked.connect(lambda: self.apply_preset(self.preset_choice.currentText()))
        preset_layout.addWidget(apply_preset)
        preset_layout.addStretch(1)
        layout.addWidget(preset_card)

        # Keyboard lighting (2 clean rows inside card to avoid horizontal clipping)
        aura_card = QFrame()
        aura_card.setObjectName("card")
        aura_layout = QVBoxLayout(aura_card)
        aura_layout.setContentsMargins(16, 12, 16, 12)
        aura_layout.setSpacing(10)

        aura_row1 = QHBoxLayout()
        aura_row1.setSpacing(12)
        aura_label = QLabel("Effect & Brightness")
        aura_label.setObjectName("fieldLabel")
        aura_row1.addWidget(aura_label)
        self.aura_mode = QComboBox()
        self.aura_mode.addItems(["Static", "Breathe", "Colour Cycle", "Pulse"])
        aura_row1.addWidget(self.aura_mode)
        self.aura_brightness = QComboBox()
        self.aura_brightness.addItem("Off", 0)
        self.aura_brightness.addItem("Low", 1)
        self.aura_brightness.addItem("Medium", 2)
        self.aura_brightness.addItem("High", 3)
        self.aura_brightness.setCurrentIndex(3)
        aura_row1.addWidget(self.aura_brightness)
        aura_row1.addStretch(1)
        aura_layout.addLayout(aura_row1)

        aura_row2 = QHBoxLayout()
        aura_row2.setSpacing(12)
        color_label = QLabel("Color")
        color_label.setObjectName("fieldLabel")
        aura_row2.addWidget(color_label)
        self.aura_color = (255, 255, 255)
        self.color_swatch = QPushButton()
        self.color_swatch.setObjectName("colorSwatch")
        self.color_swatch.setFixedSize(28, 28)
        self._update_color_swatch()
        aura_row2.addWidget(self.color_swatch)
        self.color_button = QPushButton("Choose color…")
        self.color_button.setObjectName("actionButton")
        self.color_button.clicked.connect(self.choose_aura_color)
        aura_row2.addWidget(self.color_button)
        aura_row2.addStretch(1)

        self.aura_apply = QPushButton("Apply Lighting")
        self.aura_apply.setObjectName("primaryButton")
        self.aura_apply.clicked.connect(self.set_aura)
        aura_row2.addWidget(self.aura_apply)
        aura_layout.addLayout(aura_row2)
        self.aura_mode.currentTextChanged.connect(self._on_aura_mode_changed)
        layout.addWidget(aura_card)

        # Status card
        status_card = QFrame()
        status_card.setObjectName("card")
        status_layout = QVBoxLayout(status_card)
        status_layout.setContentsMargins(16, 14, 16, 14)
        status_layout.setSpacing(10)
        status_header = QLabel("Current status")
        status_header.setObjectName("section")
        status_layout.addWidget(status_header)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.status_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.status_label.setMinimumHeight(84)
        status_layout.addWidget(self.status_label)

        self.temperature_gauge = self._add_gauge(status_layout, "Temperature", 110, "°C")
        self.vram_gauge = self._add_gauge(status_layout, "VRAM usage", 100, "%")
        self.power_gauge = self._add_gauge(status_layout, "Power draw", 300, "W")
        layout.addWidget(status_card)

        # Toast notification
        self.toast_label = QLabel(self)
        self.toast_label.setObjectName("toast")
        self.toast_label.setStyleSheet("QLabel#toast { background: #264d70; border: 1px solid #63b3ed; border-radius: 8px; padding: 10px 16px; color: #ffffff; font-weight: 500; }")
        self.toast_label.hide()
        self.toast_timer = QTimer(self)
        self.toast_timer.setSingleShot(True)
        self.toast_timer.timeout.connect(self.toast_label.hide)

        layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setObjectName("scrollArea")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(root)
        self.setCentralWidget(scroll)

        # Tray icon
        self.tray = QSystemTrayIcon(self)
        self.tray.setToolTip("TuxArmory")
        if not icon.isNull():
            self.tray.setIcon(icon)
        menu = self.tray.contextMenu() or __import__("PySide6.QtWidgets", fromlist=["QMenu"]).QMenu()
        show_action = QAction("Open TuxArmory", self)
        show_action.triggered.connect(self.showNormal)
        menu.addAction(show_action)
        preferences_action = QAction("Settings", self)
        preferences_action.triggered.connect(self.edit_settings)
        menu.addAction(preferences_action)
        menu.addSeparator()
        for title, _, _ in PROFILE_OPTIONS:
            action = QAction(f"Power: {title}", self)
            action.triggered.connect(lambda checked=False, name=title: self.set_profile(name))
            menu.addAction(action)
        menu.addSeparator()
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(QApplication.quit)
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(self.settings.poll_interval * 1000)
        self.refresh()

    def _control_card(self, title: str) -> tuple[QFrame, QHBoxLayout, list]:
        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 12, 16, 12)
        box.setSpacing(10)
        label = QLabel(title)
        label.setObjectName("section")
        box.addWidget(label)
        row = QHBoxLayout()
        row.setSpacing(10)
        box.addLayout(row)
        return card, row, []

    @staticmethod
    def _add_button(row, buttons: list, text: str, callback) -> None:
        button = QPushButton(text)
        button.setCheckable(True)
        button.setMinimumHeight(62)
        button.clicked.connect(callback)
        row.addWidget(button)
        buttons.append(button)

    @staticmethod
    def _find_option(raw: str, options) -> int:
        return next((i for i, (_, aliases, *_) in enumerate(options)
                     if raw.lower() in aliases or raw.lower() == options[i][0].lower()), -1)

    def refresh(self) -> None:
        try:
            power_status = self.power.status()
            gpu_status = self.gpu.status()
            profile = self.power.get_profile() if power_status.available else "Unavailable"
            mode = self.gpu.get_mode() if gpu_status.available else "Unavailable"
            self._select(self.power_buttons, self._find_option(profile, PROFILE_OPTIONS))
            self._select(self.gpu_buttons, self._find_option(mode, GPU_OPTIONS))
            profile_info = f"{profile} ({power_status.name})" if power_status.available else f"Unavailable ({power_status.detail})"
            gpu_info = f"{mode} ({gpu_status.name})" if gpu_status.available else f"Unavailable ({gpu_status.detail})"
            reading = NvidiaTelemetry().read()
            self.status_label.setText(
                f"<b>Profile:</b> {profile_info} &nbsp;&nbsp;|&nbsp;&nbsp; <b>GPU:</b> {gpu_info}<br>"
                f"<b>CPU governors:</b> {_governors()} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Thermals:</b> {_temperatures()}<br>"
                f"{self._telemetry_status(reading)}"
            )
            self.update_telemetry_gauges(reading)
            self.tray.setToolTip(f"TuxArmory · {profile} · GPU {mode}")
            self._availability(power_status.available, gpu_status.available)
        except BackendError as exc:
            self.status_label.setText(f"Status refresh failed: {exc}")

    @staticmethod
    def _add_gauge(layout, title: str, maximum: int, unit: str) -> QProgressBar:
        row = QHBoxLayout()
        label = QLabel(title)
        label.setMinimumWidth(110)
        gauge = QProgressBar()
        gauge.setRange(0, maximum)
        gauge.setFormat(f"%v {unit}")
        row.addWidget(label)
        row.addWidget(gauge, 1)
        layout.addLayout(row)
        return gauge

    def update_telemetry_gauges(self, reading) -> None:
        gauges = (self.temperature_gauge, self.vram_gauge, self.power_gauge)
        if reading is None:
            for gauge in gauges:
                gauge.setValue(0)
                gauge.setFormat("Unavailable")
            return
        self.temperature_gauge.setFormat(f"{reading.temperature_c} °C")
        self.temperature_gauge.setValue(max(0, min(self.temperature_gauge.maximum(), reading.temperature_c)))
        ratio = (100 * reading.memory_used_mib / reading.memory_total_mib
                 if reading.memory_total_mib > 0 else 0)
        self.vram_gauge.setFormat(f"{ratio:.0f}% ({reading.memory_used_mib}/{reading.memory_total_mib} MiB)")
        self.vram_gauge.setValue(max(0, min(100, round(ratio))))
        power = max(0, round(reading.power_w))
        self.power_gauge.setRange(0, max(300, power))
        self.power_gauge.setFormat(f"{reading.power_w:g} W")
        self.power_gauge.setValue(power)

    def show_toast(self, message: str, timeout: int = 3500) -> None:
        self.toast_label.setText(message)
        self.toast_label.adjustSize()
        self.toast_label.move(max(12, self.width() - self.toast_label.width() - 24), 18)
        self.toast_label.show()
        self.toast_label.raise_()
        self.toast_timer.start(timeout)

    @staticmethod
    def _select(buttons: list, selected: int) -> None:
        for i, button in enumerate(buttons):
            button.setChecked(i == selected)

    def _availability(self, power: bool, gpu: bool) -> None:
        for button in self.power_buttons:
            button.setEnabled(power)
        for button in self.gpu_buttons:
            button.setEnabled(gpu)

    def _sync_charge_limit_ui(self, target_val: int | None = None) -> None:
        if target_val is None:
            try:
                limits = self.battery.get_limits()
                target_val = limits.get("end")
            except Exception:
                target_val = None
        if target_val is None:
            return

        self.charge_limit.blockSignals(True)
        for i in reversed(range(self.charge_limit.count())):
            text = self.charge_limit.itemText(i)
            data = self.charge_limit.itemData(i)
            if "(Custom)" in text and data != target_val:
                self.charge_limit.removeItem(i)

        found_idx = -1
        for i in range(self.charge_limit.count()):
            data = self.charge_limit.itemData(i)
            text = self.charge_limit.itemText(i)
            if data == target_val or text == f"{target_val}%" or text == f"{target_val}% (Custom)":
                found_idx = i
                break

        if found_idx != -1:
            self.charge_limit.setCurrentIndex(found_idx)
        else:
            custom_idx = self.charge_limit.findData("custom")
            label = f"{target_val}% (Custom)"
            if custom_idx != -1:
                self.charge_limit.insertItem(custom_idx, label, target_val)
                self.charge_limit.setCurrentIndex(custom_idx)
            else:
                self.charge_limit.addItem(label, target_val)
                self.charge_limit.setCurrentIndex(self.charge_limit.count() - 1)
        self.charge_limit.blockSignals(False)

    def _on_charge_limit_activated(self, index: int) -> None:
        data = self.charge_limit.itemData(index)
        if data == "custom" or self.charge_limit.itemText(index) == "Custom...":
            self.prompt_custom_charge_limit()
            return
        val = data if data is not None else self.charge_limit.itemText(index)
        self.set_charge_limit(val)

    def prompt_custom_charge_limit(self) -> None:
        current = 80
        try:
            val_end = self.battery.get_limits().get("end")
            if isinstance(val_end, int) and 20 <= val_end <= 100:
                current = val_end
        except Exception:
            current = 80

        val, ok = QInputDialog.getInt(
            self,
            "Custom Battery Charge Limit",
            "Set custom charge limit percentage (20% – 100%):",
            current,
            20,
            100,
            1,
        )
        if ok:
            self.set_charge_limit(val)
        else:
            self._sync_charge_limit_ui()

    def _telemetry_status(self, reading=None) -> str:
        try:
            limits = self.battery.get_limits()
            end_val = limits.get("end")
            self._sync_charge_limit_ui(end_val)
            battery_text = f"<b>Battery threshold:</b> {end_val}%"
        except BackendError:
            battery_text = "<b>Battery threshold:</b> unavailable"
        if reading is None:
            reading = NvidiaTelemetry().read()
        nvidia_text = (f"<b>NVIDIA:</b> {reading.temperature_c}°C · {reading.utilization_percent}% · "
                       f"VRAM {reading.memory_used_mib}/{reading.memory_total_mib} MiB · {reading.power_w:g} W"
                       if reading else "<b>NVIDIA:</b> unavailable")
        fans = FanManager().get_fans()
        fan_text = "<b>Fans:</b> " + (", ".join(f"{f.name} {f.rpm} RPM" for f in fans) if fans else "unavailable")
        return f"{battery_text} &nbsp;&nbsp;|&nbsp;&nbsp; {nvidia_text} &nbsp;&nbsp;|&nbsp;&nbsp; {fan_text}"

    def set_charge_limit(self, value: int | str) -> None:
        try:
            if value == "Custom..." or value == "custom":
                self.prompt_custom_charge_limit()
                return
            val_clean = BatteryManager.validate_limit(value)
            self.battery.set_limit(val_clean)
            self._sync_charge_limit_ui(val_clean)
            self.show_toast(f"Battery charge limit set to {val_clean}%")
        except BackendError as exc:
            self.show_toast(f"Battery limit: {exc}")
            self._sync_charge_limit_ui()
        except (ValueError, TypeError) as exc:
            self.show_toast(f"Battery limit error: {exc}")
            self._sync_charge_limit_ui()

    def apply_preset(self, name: str) -> None:
        try:
            self.presets.apply(name)
            self.refresh()
            self.show_toast(f"Preset applied: {name}")
        except BackendError as exc:
            self.show_toast(f"Preset: {exc}")

    def set_aura(self) -> None:
        try:
            self.aura.set_mode(self.aura_mode.currentText())
            self.aura.set_brightness(int(self.aura_brightness.currentData() if self.aura_brightness.currentData() is not None else 3))
            self.aura.set_color(*self.aura_color)
            self.show_toast("Keyboard lighting updated")
        except BackendError as exc:
            self.show_toast(f"Keyboard lighting: {exc}")

    def _on_aura_mode_changed(self, mode: str) -> None:
        is_cycle = "cycle" in mode.lower()
        self.color_swatch.setEnabled(not is_cycle)
        self.color_button.setEnabled(not is_cycle)
        if is_cycle:
            self.color_button.setToolTip("Colour Cycle mode cycles across colors automatically")
        else:
            self.color_button.setToolTip("")

    def _update_color_swatch(self) -> None:
        red, green, blue = self.aura_color
        self.color_swatch.setStyleSheet(
            f"QPushButton#colorSwatch {{ background-color: rgb({red}, {green}, {blue}); border: 1px solid #a0adbd; border-radius: 5px; }}"
        )

    def choose_aura_color(self) -> None:
        color = QColorDialog.getColor(__import__("PySide6.QtGui", fromlist=["QColor"]).QColor(*self.aura_color), self, "Choose keyboard color")
        if color.isValid():
            self.aura_color = (color.red(), color.green(), color.blue())
            self._update_color_swatch()
            self.show_toast("Keyboard color selected")

    def edit_settings(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("TuxArmory settings")
        layout = QVBoxLayout(dialog)
        minimize = QCheckBox("Minimize to tray when closing")
        minimize.setChecked(self.settings.minimize_to_tray)
        start = QCheckBox("Start minimized")
        start.setChecked(self.settings.start_minimized)
        interval = QSpinBox()
        interval.setRange(1, 3600)
        interval.setSuffix(" seconds")
        interval.setValue(self.settings.poll_interval)
        layout.addWidget(minimize)
        layout.addWidget(start)
        layout.addWidget(QLabel("Status polling interval"))
        layout.addWidget(interval)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.Accepted:
            self.settings.update(minimize_to_tray=minimize.isChecked(),
                                 start_minimized=start.isChecked(),
                                 poll_interval=interval.value())
            self.timer.setInterval(self.settings.poll_interval * 1000)
            self.show_toast("Settings saved")

    def set_profile(self, label: str) -> None:
        options = PROFILE_OPTIONS[ next(i for i, item in enumerate(PROFILE_OPTIONS) if item[0] == label) ]
        try:
            supported = self.power.get_profiles()
            target = next((candidate for candidate in supported if candidate.lower() in options[1]), None)
            if target is None:
                raise BackendError(f"{label} is not supported by this power backend ({', '.join(supported)})")
            self.power.set_profile(target)
            self.refresh()
            self.show_toast(f"Power profile set to {label}")
        except BackendError as exc:
            self.show_toast(f"Power profile: {exc}")

    def set_gpu(self, label: str) -> None:
        aliases = dict(GPU_OPTIONS)[label]
        try:
            modes = self.gpu.get_modes()
            target = next((candidate for candidate in modes if candidate.lower() in aliases), None)
            if target is None:
                raise BackendError(f"{label} mode is not supported ({', '.join(modes)})")
            self.gpu.set_mode(target)
            self.gpu_note.setText("Mode change requested. Log out and back in to apply it.")
            self.show_toast("GPU mode requested. Log out and back in to apply it.")
            self.refresh()
        except BackendError as exc:
            self.show_toast(f"GPU mode: {exc}")

    def launch_dgpu_prompt(self) -> None:
        dialog = DgpuLaunchDialog(self)
        if dialog.exec() == QDialog.Accepted:
            command = dialog.selected_command()
            if command:
                self.launch_dgpu(command)

    def launch_dgpu(self, command: str) -> None:
        import shlex
        try:
            launch_on_dgpu(shlex.split(command))
            self.show_toast(f"Launched on dGPU: {command}")
        except (OSError, ValueError) as exc:
            self.show_toast(f"Could not launch application: {exc}")

    def closeEvent(self, event) -> None:
        if self.settings.minimize_to_tray and self.tray.isVisible():
            self.hide()
            event.ignore()
        else:
            event.accept()


def main(argv: list[str] | None = None) -> int:
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("tux-armory")
    app.setApplicationDisplayName("TuxArmory")
    app.setDesktopFileName("tux-armory")
    app.setQuitOnLastWindowClosed(False)
    icon = _get_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)
    window = MainWindow()
    if window.settings.start_minimized and window.tray.isVisible():
        window.hide()
    else:
        window.show()
    return app.exec()
