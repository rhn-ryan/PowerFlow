"""Native hardware background blur and translucency helper for Linux compositors."""

from __future__ import annotations

import ctypes
import os
from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtGui import QRegion
from PySide6.QtWidgets import QWidget


def enable_window_blur(widget: QWidget) -> bool:
    """Enable native hardware background blur behind a translucent Qt window.

    Supports KDE Plasma KWin (Wayland & X11) via libKF6WindowSystem / libKF5WindowSystem.
    Gracefully falls back to opaque/high-opacity compositing if native blur is unavailable.
    """
    widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        return False

    # Ensure window handle is created
    widget.winId()
    qwin = widget.windowHandle()
    if not qwin:
        return False

    # KDE Plasma / KWin hardware blur integration (Wayland & X11)
    try:
        for p in ["/usr/lib/qt6/plugins", "/usr/lib/plugins"]:
            if os.path.exists(p) and p not in QCoreApplication.libraryPaths():
                QCoreApplication.addLibraryPath(p)

        import shiboken6

        win_ptr = shiboken6.getCppPointer(qwin)[0]

        candidates = [
            "/usr/lib/libKF6WindowSystem.so",
            "/usr/lib/libKF6WindowSystem.so.6",
            "/usr/lib/x86_64-linux-gnu/libKF6WindowSystem.so.6",
            "/usr/lib64/libKF6WindowSystem.so.6",
            "/usr/lib/libKF5WindowSystem.so",
        ]

        for lib_path in candidates:
            if os.path.exists(lib_path):
                try:
                    lib = ctypes.CDLL(lib_path)
                    # Mangled symbol: KWindowEffects::enableBlurBehind(QWindow*, bool, const QRegion&)
                    sym = "_ZN14KWindowEffects16enableBlurBehindEP7QWindowbRK7QRegion"
                    if hasattr(lib, sym):
                        fn = getattr(lib, sym)
                        fn.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_void_p]
                        fn.restype = None
                        region = QRegion()
                        reg_ptr = shiboken6.getCppPointer(region)[0]
                        fn(win_ptr, True, reg_ptr)
                        return True
                except Exception:
                    continue
    except Exception:
        pass

    return False
