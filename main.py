from __future__ import annotations

import argparse
import sys

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from app.i18n import is_rtl, set_language
from app.store import Store
from app.ui.main_window import MainWindow
from app.ui.theme import apply_theme, set_theme


def main() -> int:
    parser = argparse.ArgumentParser(description="PLC Logger")
    parser.add_argument("--minimized", action="store_true", help="Start in the system tray")
    parser.add_argument("--smoke", action="store_true", help="Quick UI construction test")
    args, _ = parser.parse_known_args()

    app = QApplication(sys.argv)
    app.setApplicationName("PLC Logger")
    app.setQuitOnLastWindowClosed(False)

    store = Store.load()
    set_language(store.settings.language)
    app.setLayoutDirection(
        Qt.LayoutDirection.RightToLeft if is_rtl() else Qt.LayoutDirection.LeftToRight
    )
    set_theme(store.settings.theme == "dark")
    apply_theme(app)

    window = MainWindow(store)
    app._main_window = window
    if args.smoke:
        window._smoke = True
        window.show()
        QTimer.singleShot(2500, window._quit_app)
    elif args.minimized and QSystemTrayIcon.isSystemTrayAvailable():
        window.hide()
    else:
        window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
