from pathlib import Path

from tux_armory.utils.config import Settings


ROOT = Path(__file__).parents[1]


def test_polkit_policy_and_pkexec_helper_assets():
    policy = (ROOT / "data/org.tuxarmory.policy").read_text()
    helper = (ROOT / "data/tux-armory-sysfs-helper").read_text()
    integration = (ROOT / "tux_armory/utils/privileged.py").read_text()
    assert 'id="org.tuxarmory.write-sysfs"' in policy
    assert "org.freedesktop.policykit.exec.path" in policy
    assert "tux-armory-sysfs-helper" in policy
    assert "pkexec" in integration and "write_sysfs" in integration
    assert "platform_profile" in helper
    assert "charge_control_end_threshold" in helper


def test_desktop_entry_and_autostart_installer_assets():
    entry = (ROOT / "data/tux-armory.desktop").read_text()
    installer = (ROOT / "data/install-desktop-entry")
    assert "[Desktop Entry]" in entry
    assert "Exec=" in entry and "tux-armory-gui" in entry
    assert "Type=Application" in entry
    assert installer.exists() and installer.stat().st_mode & 0o111
    body = installer.read_text()
    assert "applications" in body and "autostart" in body


def test_settings_persist_and_validate(tmp_path):
    settings = Settings(tmp_path / "settings.json")
    assert settings.minimize_to_tray is True
    assert settings.start_minimized is False
    assert settings.poll_interval == 5
    settings.update(minimize_to_tray=False, start_minimized=True, poll_interval=12)
    loaded = Settings(tmp_path / "settings.json")
    assert (loaded.minimize_to_tray, loaded.start_minimized, loaded.poll_interval) == (False, True, 12)


def test_settings_reject_invalid_poll_interval(tmp_path):
    import pytest
    from tux_armory.backend.base import BackendError

    settings = Settings(tmp_path / "settings.json")
    with pytest.raises(BackendError):
        settings.update(poll_interval=0)
