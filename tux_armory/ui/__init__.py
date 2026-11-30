"""Optional PySide6 desktop interface for TuxArmory."""

from __future__ import annotations


def main(argv: list[str] | None = None) -> int:
    """Start the desktop application, importing Qt only when requested."""
    try:
        from .app import main as run
    except ImportError as exc:
        if exc.name and (exc.name == "PySide6" or exc.name.startswith("PySide6.")):
            raise SystemExit("TuxArmory GUI requires PySide6. Install it with: python -m pip install 'tux-armory[gui]'") from exc
        raise
    return run(argv)


if __name__ == "__main__":
    raise SystemExit(main())
