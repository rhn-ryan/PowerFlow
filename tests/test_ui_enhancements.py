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


def test_discover_applications_finds_and_cleans_entries(tmp_path, monkeypatch):
    from tux_armory.ui.launch import discover_applications

    app_dir = tmp_path / "applications"
    app_dir.mkdir()
    (app_dir / "steam.desktop").write_text("""[Desktop Entry]
Type=Application
Name=Steam
Exec=/usr/bin/steam %U
Icon=steam
Comment=Game launcher
""", encoding="utf-8")
    (app_dir / "hidden.desktop").write_text("""[Desktop Entry]
Type=Application
Name=Secret
Exec=/usr/bin/secret
NoDisplay=true
""", encoding="utf-8")

    monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path))
    apps = discover_applications()
    match = next((a for a in apps if a.name == "Steam"), None)
    assert match is not None
    assert match.exec_cmd == "/usr/bin/steam"
    assert match.icon == "steam"
    assert not any(a.name == "Secret" for a in apps)


def test_dgpu_launch_dialog_search_and_selection(tmp_path, monkeypatch):
    from tux_armory.ui.app import DgpuLaunchDialog
    from tux_armory.ui.launch import DiscoveredApp

    _ = QApplication.instance() or QApplication([])
    fake_apps = [
        DiscoveredApp(name="Super Tux Kart", exec_cmd="supertuxkart", icon="supertuxkart", comment="Kart racing"),
        DiscoveredApp(name="Blender 3D", exec_cmd="blender", icon="blender", comment="3D modeling"),
    ]
    monkeypatch.setattr("tux_armory.ui.app.discover_applications", lambda: fake_apps)

    dialog = DgpuLaunchDialog()
    assert dialog.app_list.count() == 2

    dialog.search_input.setText("kart")
    assert dialog.app_list.count() == 1
    assert dialog.app_list.item(0).text() == "Super Tux Kart"

    dialog.app_list.setCurrentRow(0)
    assert dialog.command_input.text() == "supertuxkart"

    dialog.command_input.setText("./custom_game --flag")
    assert dialog.selected_command() == ""
    dialog._on_launch_clicked()
    assert dialog.selected_command() == "./custom_game --flag"

