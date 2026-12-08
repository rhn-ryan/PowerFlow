"""Unit tests for display scene calibration, ICC profile generation, and Wayland/X11/colord backends."""
from __future__ import annotations

import json
import struct
from pathlib import Path

import pytest

from powerflow.backend import DisplayManager, DisplayScene, Preset, PresetManager
from powerflow.backend.base import BackendError
from powerflow.backend.display import (
    ColordDriver,
    KScreenDoctorDriver,
    SCENE_PRESETS,
    XrandrDriver,
    ensure_icc_profile,
    generate_icc_profile,
)
from powerflow.utils.config import Settings


def _parse_icc_tags(data: bytes) -> dict[str, bytes]:
    tag_count = struct.unpack(">I", data[128:132])[0]
    tags: dict[str, bytes] = {}
    for idx in range(tag_count):
        sig, offset, size = struct.unpack(">4sII", data[132 + idx * 12 : 132 + (idx + 1) * 12])
        assert offset + size <= len(data)
        tags[sig.decode("ascii")] = data[offset : offset + size]
    return tags


def test_display_scene_enum_values_and_lookup():
    assert [s.value for s in DisplayScene] == ["Default", "Vivid", "Cinema", "Racing", "Eyecare"]
    assert DisplayScene.from_name("vivid") == DisplayScene.VIVID
    assert DisplayScene.from_name("  EYECARE ") == DisplayScene.EYECARE
    with pytest.raises(BackendError):
        DisplayScene.from_name("UnknownScene")
    with pytest.raises(BackendError):
        DisplayScene.from_name("   ")


@pytest.mark.parametrize("scene", list(DisplayScene))
def test_icc_profile_generation_for_each_scene(scene: DisplayScene):
    raw = generate_icc_profile(scene)
    size, _, version, device_class, color_space, pcs = struct.unpack(">I4sI4s4s4s", raw[:24])
    assert size == len(raw)
    assert version == 0x02400000
    assert device_class == b"mntr"
    assert color_space == b"RGB "
    assert pcs == b"XYZ "
    assert raw[36:40] == b"acsp"

    tags = _parse_icc_tags(raw)
    assert {"desc", "cprt", "wtpt", "rXYZ", "gXYZ", "bXYZ", "rTRC", "gTRC", "bTRC", "vcgt"} <= set(tags)
    assert f"PowerFlow {scene.value}".encode("ascii") in tags["desc"]


def test_icc_profiles_have_distinct_calibration_curves():
    profiles = {scene: generate_icc_profile(scene) for scene in DisplayScene}
    assert len(set(profiles.values())) == 5

    # Eyecare vcgt blue channel peak should be significantly lower than red channel peak
    eyecare_vcgt = _parse_icc_tags(profiles[DisplayScene.EYECARE])["vcgt"]
    _, _, _, channels, count, entry_size = struct.unpack(">4sIIHHH", eyecare_vcgt[:18])
    assert (channels, count, entry_size) == (3, 256, 2)
    r_lut = struct.unpack(">256H", eyecare_vcgt[18 : 18 + 512])
    b_lut = struct.unpack(">256H", eyecare_vcgt[18 + 1024 : 18 + 1536])
    assert r_lut[-1] == 65535
    assert b_lut[-1] < int(0.80 * 65535)

    # Vivid primaries boost red X relative to Default
    default_r = struct.unpack(">3i", _parse_icc_tags(profiles[DisplayScene.DEFAULT])["rXYZ"][8:20])[0]
    vivid_r = struct.unpack(">3i", _parse_icc_tags(profiles[DisplayScene.VIVID])["rXYZ"][8:20])[0]
    assert vivid_r > default_r


def test_ensure_icc_profile_writes_and_caches(tmp_path: Path):
    icc_path = ensure_icc_profile(DisplayScene.CINEMA, profile_dir=tmp_path)
    assert icc_path == tmp_path / "powerflow-cinema.icc"
    assert icc_path.is_file()
    first_bytes = icc_path.read_bytes()
    assert first_bytes == generate_icc_profile(DisplayScene.CINEMA)

    second_path = ensure_icc_profile("Cinema", profile_dir=tmp_path)
    assert second_path == icc_path
    assert second_path.read_bytes() == first_bytes


def test_backend_detection_kde_gnome_x11_and_missing(monkeypatch):
    from powerflow.backend import display

    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monkeypatch.setattr(display, "has_command", lambda cmd: cmd in {"kscreen-doctor", "xrandr"})
    mgr_kde = DisplayManager()
    assert mgr_kde.backend_name == "kscreen-doctor"
    assert mgr_kde.status().available is True

    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "GNOME")
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monkeypatch.setattr(display, "has_command", lambda cmd: cmd in {"kscreen-doctor", "colormgr", "xrandr"})
    mgr_gnome = DisplayManager()
    assert mgr_gnome.backend_name == "colord"

    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "XFCE")
    monkeypatch.setenv("XDG_SESSION_TYPE", "x11")
    monkeypatch.setattr(display, "has_command", lambda cmd: cmd in {"colormgr", "xrandr"})
    mgr_x11 = DisplayManager()
    assert mgr_x11.backend_name == "xrandr"

    monkeypatch.setattr(display, "has_command", lambda _: False)
    mgr_none = DisplayManager()
    assert mgr_none.backend_name is None
    assert mgr_none.status().available is False
    with pytest.raises(BackendError):
        mgr_none.set_scene("Vivid")


def test_kscreen_doctor_command_building_and_output_parsing(monkeypatch, tmp_path: Path):
    from powerflow.backend import display

    sample_json = json.dumps({
        "outputs": [
            {
                "name": "eDP-1",
                "connected": True,
                "enabled": True,
                "currentModeId": "1",
                "iccProfilePath": str(tmp_path / "powerflow-racing.icc"),
                "size": {"width": 1920, "height": 1080},
                "modes": [
                    {"id": "1", "refreshRate": 60.0, "size": {"width": 1920, "height": 1080}},
                    {"id": "2", "refreshRate": 144.0, "size": {"width": 1920, "height": 1080}},
                ],
            },
            {"name": "HDMI-1", "connected": False, "enabled": False},
        ]
    })
    monkeypatch.setattr(display, "has_command", lambda cmd: cmd == "kscreen-doctor")
    monkeypatch.setattr(display, "run_command", lambda argv: sample_json)

    driver = KScreenDoctorDriver()
    outputs = driver.get_outputs()
    assert [o["name"] for o in outputs] == ["eDP-1"]
    assert driver.get_current_scene() == "Racing"

    icc = tmp_path / "powerflow-vivid.icc"
    vivid_cmd = driver.build_command(
        outputs,
        SCENE_PRESETS[DisplayScene.VIVID],
        icc,
        brightness=85,
        refresh_rate=144,
        color_power_preference="efficiency",
    )
    assert vivid_cmd == [
        "kscreen-doctor",
        f"output.eDP-1.iccprofile.{icc}",
        "output.eDP-1.colorProfileSource.ICC",
        "output.eDP-1.brightness.85",
        "output.eDP-1.mode.2",
        "output.eDP-1.colorPowerPreference.efficiency",
    ]

    default_cmd = driver.build_command(outputs, SCENE_PRESETS[DisplayScene.DEFAULT], icc)
    assert default_cmd == ["kscreen-doctor", "output.eDP-1.colorProfileSource.sRGB"]


def test_kscreen_doctor_text_output_fallback(monkeypatch):
    from powerflow.backend import display

    monkeypatch.setattr(display, "has_command", lambda cmd: cmd == "kscreen-doctor")

    def fake_run(argv):
        if "-j" in argv:
            raise BackendError("json unsupported")
        return "Output: 1 eDP-1 enabled connected Panel\nOutput: 2 DP-1 disabled disconnected\n"

    monkeypatch.setattr(display, "run_command", fake_run)
    outputs = KScreenDoctorDriver().get_outputs()
    assert [o["name"] for o in outputs] == ["eDP-1"]


def test_colord_command_building_and_already_imported_fallback(monkeypatch, tmp_path: Path):
    from powerflow.backend import display

    calls: list[list[str]] = []

    def fake_run(argv):
        calls.append(argv)
        if argv[:2] == ["colormgr", "get-devices-by-kind"]:
            return "Device ID: xrandr-eDP-1\nProfile: powerflow-cinema.icc\n"
        if argv[:2] == ["colormgr", "import-profile"]:
            raise BackendError("profile already exists")
        if argv[:2] == ["colormgr", "find-profile-by-filename"]:
            return "Profile ID: icc-cinema-001\n"
        return ""

    monkeypatch.setattr(display, "has_command", lambda cmd: cmd == "colormgr")
    monkeypatch.setattr(display, "run_command", fake_run)

    driver = ColordDriver()
    assert driver.get_current_scene() == "Cinema"
    icc = tmp_path / "powerflow-cinema.icc"
    driver.set_scene(SCENE_PRESETS[DisplayScene.CINEMA], icc)

    assert ["colormgr", "import-profile", str(icc)] in calls
    assert ["colormgr", "find-profile-by-filename", str(icc)] in calls
    assert ["colormgr", "device-add-profile", "xrandr-eDP-1", "icc-cinema-001"] in calls
    assert ["colormgr", "device-make-profile-default", "xrandr-eDP-1", "icc-cinema-001"] in calls


def test_xrandr_output_parsing_and_command_building(monkeypatch):
    from powerflow.backend import display

    xrandr_query = (
        "Screen 0: minimum 16 x 16, current 1920 x 1080\n"
        "eDP-1 connected primary 1920x1080+0+0 (normal left) 344mm x 194mm\n"
        "HDMI-1 disconnected (normal left)\n"
        "DP-1 connected (normal left)\n"
    )
    monkeypatch.setattr(display, "has_command", lambda cmd: cmd == "xrandr")
    monkeypatch.setattr(display, "run_command", lambda argv: xrandr_query)

    driver = XrandrDriver()
    outputs = driver.get_outputs()
    assert outputs == ["eDP-1"]

    eyecare_cmd = driver.build_command(outputs, SCENE_PRESETS[DisplayScene.EYECARE], brightness=80, refresh_rate=60)
    assert eyecare_cmd == [
        "xrandr", "--output", "eDP-1", "--gamma", "0.978:0.880:0.704", "--brightness", "0.80", "--rate", "60",
    ]

    default_cmd = driver.build_command(outputs, SCENE_PRESETS[DisplayScene.DEFAULT])
    assert default_cmd == [
        "xrandr", "--output", "eDP-1", "--gamma", "1.000:1.000:1.000", "--brightness", "1.00",
    ]


def test_display_manager_set_scene_delegation_state_and_validation(tmp_path: Path):
    recorded: list[tuple] = []

    class FakeDriver:
        name = "fake-display"

        def available(self) -> bool:
            return True

        def get_current_scene(self) -> str | None:
            return None

        def set_scene(self, preset, icc_path, *, brightness=None, refresh_rate=None, color_power_preference=None):
            recorded.append((preset.scene, icc_path, brightness, refresh_rate, color_power_preference))

    state_file = tmp_path / "scene.state"
    mgr = DisplayManager(drivers=[FakeDriver()], profile_dir=tmp_path / "icc", state_path=state_file)
    assert mgr.list_scenes() == ["Default", "Vivid", "Cinema", "Racing", "Eyecare"]
    assert mgr.get_current_scene() == "Default"

    applied = mgr.set_scene("racing", brightness=90, refresh_rate=144, color_power_preference="accuracy")
    assert applied == "Racing"
    assert mgr.get_current_scene() == "Racing"
    assert len(recorded) == 1
    assert recorded[0][0] == DisplayScene.RACING
    assert recorded[0][1].is_file()
    assert recorded[0][2:] == (90, 144, "accuracy")

    # State persists to new DisplayManager instance
    mgr2 = DisplayManager(drivers=[FakeDriver()], profile_dir=tmp_path / "icc", state_path=state_file)
    assert mgr2.get_current_scene() == "Racing"

    assert mgr2.reset() == "Default"
    assert mgr2.get_current_scene() == "Default"

    with pytest.raises(BackendError):
        mgr.set_scene("Vivid", brightness=101)
    with pytest.raises(BackendError):
        mgr.set_scene("Vivid", refresh_rate=0)
    with pytest.raises(BackendError):
        mgr.set_scene("Vivid", color_power_preference="turbo")


def test_preset_and_settings_integration_for_display_scene(tmp_path: Path):
    applied_scenes: list[str] = []

    class FakeDisplay:
        def set_scene(self, scene: str) -> None:
            applied_scenes.append(scene)

    presets = PresetManager(tmp_path / "presets.json", display=FakeDisplay())
    preset = Preset("Movie", "Quiet", "Integrated", 80, display_scene="Cinema")
    presets.save(preset)
    reloaded_presets = PresetManager(tmp_path / "presets.json", display=FakeDisplay())
    reloaded_presets.apply("Movie")
    assert applied_scenes == ["Cinema"]

    settings = Settings(tmp_path / "settings.json")
    assert settings.display_scene == "Default"
    settings.update(display_scene="eyecare")
    assert Settings(tmp_path / "settings.json").display_scene == "Eyecare"
    with pytest.raises(BackendError):
        settings.update(display_scene="NotARealScene")
