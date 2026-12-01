"""Native KWin compositor hardware background blur and translucent window compositing."""

from __future__ import annotations

import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget


def enable_window_blur(widget: QWidget) -> bool:
    """Enable translucent background and request KWin hardware blur effect behind the window."""
    widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    # In offscreen / test environments, avoid touching X11/Wayland atoms
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        return False

    try:
        # Check if running under X11
        from PySide6.QtGui import QGuiApplication
        platform = QGuiApplication.platformName()
        if platform == "xcb":
            try:
                import ctypes
                from ctypes.util import find_library

                x11_lib = find_library("X11")
                if not x11_lib:
                    return False

                x11 = ctypes.cdll.LoadLibrary(x11_lib)
                display = x11.XOpenDisplay(None)
                if not display:
                    return False

                wid = int(widget.winId())
                atom_name = b"_KDE_NET_WM_BLUR_BEHIND_REGION"
                atom = x11.XInternAtom(display, atom_name, False)
                if atom:
                    cardinal = x11.XInternAtom(display, b"CARDINAL", False)
                    data = (ctypes.c_ulong * 1)(0)
                    x11.XChangeProperty(
                        display, wid, atom, cardinal, 32, 0, data, 1
                    )
                    x11.XFlush(display)
                x11.XCloseDisplay(display)
                return True
            except Exception:
                return False
    except Exception:
        pass

    return False
