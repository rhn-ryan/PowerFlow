"""Subtle multimodal audio feedback for PowerFlow controls and actuation."""

import shutil
import subprocess
import threading
from PySide6.QtWidgets import QApplication


class SoundEngine:
    _instance = None
    _enabled = True

    @classmethod
    def instance(cls) -> "SoundEngine":
        if cls._instance is None:
            cls._instance = SoundEngine()
        return cls._instance

    def __init__(self):
        self.canberra = shutil.which("canberra-gtk-play")

    def play_click(self):
        """Play a subtle instant tactile click (Apple haptic simulation)."""
        if not self._enabled:
            return

        def _run():
            try:
                if self.canberra:
                    subprocess.run(
                        [self.canberra, "-i", "button-pressed", "-V", "-18.0"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=0.2,
                    )
                else:
                    QApplication.beep()
            except Exception:
                pass

        threading.Thread(target=_run, daemon=True).start()

    def play_actuation(self):
        """Play a crisp confirmation chime when applying power or hardware changes."""
        if not self._enabled:
            return

        def _run():
            try:
                if self.canberra:
                    subprocess.run(
                        [self.canberra, "-i", "dialog-information", "-V", "-16.0"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=0.2,
                    )
                else:
                    QApplication.beep()
            except Exception:
                pass

        threading.Thread(target=_run, daemon=True).start()


def play_tactile_click():
    SoundEngine.instance().play_click()


def play_actuation_feedback():
    SoundEngine.instance().play_actuation()
