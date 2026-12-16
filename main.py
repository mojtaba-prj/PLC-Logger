from __future__ import annotations

import argparse
import sys
import time

from PySide6.QtCore import QTimer, Qt
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from app.i18n import is_rtl, set_language
from app.store import Store
from app.ui.main_window import MainWindow, _QUIT_PIPE
from app.ui.theme import apply_theme, set_theme

_INSTANCE_PIPE = "PLCLoggerInstance"


def _try_send(pipe: str, command: bytes) -> bool:
    socket = QLocalSocket()
    socket.connectToServer(pipe)
    if not socket.waitForConnected(1200):
        socket.abort()
        return False
    socket.write(command)
    socket.flush()
    socket.waitForBytesWritten(1000)
    socket.disconnectFromServer()
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="PLC Logger")
    parser.add_argument("--minimized", action="store_true", help="Start in the system tray")
    parser.add_argument("--smoke", action="store_true", help="Quick UI construction test")
    parser.add_argument("--quit", action="store_true", help="Ask a running instance to exit")
    args, _ = parser.parse_known_args()

    app = QApplication(sys.argv)
    app.setApplicationName("PLC Logger")
    app.setQuitOnLastWindowClosed(False)

    if args.quit:
        if not (
            _try_send(_INSTANCE_PIPE, b"quit")
            or _try_send(_QUIT_PIPE, b"quit")
        ):
            print("PLC Logger is not running", file=sys.stderr)
        return 0

    instance_server: QLocalServer | None = None
    if not args.smoke:
        if _try_send(_INSTANCE_PIPE, b"show"):
            return 0
        server = QLocalServer()
        for _attempt in range(5):
            if server.listen(_INSTANCE_PIPE):
                instance_server = server
                break
            QLocalServer.removeServer(_INSTANCE_PIPE)
            if _try_send(_INSTANCE_PIPE, b"show"):
                return 0
            time.sleep(0.15)
        if instance_server is None:
            server.close()

    store = Store.load()
    set_language(store.settings.language)
    app.setLayoutDirection(
        Qt.LayoutDirection.RightToLeft if is_rtl() else Qt.LayoutDirection.LeftToRight
    )
    set_theme(store.settings.theme == "dark")
    apply_theme(app)

    window = MainWindow(store)
    app._main_window = window

    def _on_instance_request() -> None:
        if instance_server is None:
            return
        while instance_server.hasPendingConnections():
            conn = instance_server.nextPendingConnection()
            conn.waitForReadyRead(300)
            data = bytes(conn.readAll()).lower()
            conn.disconnectFromServer()
            w = getattr(app, "_main_window", None)
            if w is None:
                continue
            try:
                if b"quit" in data:
                    w._quit_app("app_external_exit")
                elif b"show" in data:
                    w._show_window()
            except RuntimeError:
                pass

    if instance_server is not None:
        instance_server.newConnection.connect(_on_instance_request)
        if instance_server.hasPendingConnections():
            QTimer.singleShot(0, _on_instance_request)

    if args.smoke:
        window._smoke = True
        window.show()
        QTimer.singleShot(2500, lambda: window._quit_app("app_user_exit"))
    elif args.minimized and QSystemTrayIcon.isSystemTrayAvailable():
        window.hide()
    else:
        window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
