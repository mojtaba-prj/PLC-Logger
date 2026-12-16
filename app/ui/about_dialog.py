from __future__ import annotations

import subprocess

from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from ..i18n import t
from ..updater import Release, UpdateError, check_latest, download_installer
from ..version import (
    APP_NAME,
    APP_VERSION,
    AUTHOR_EMAIL,
    AUTHOR_NAME,
    GITHUB_URL,
    LICENSE_NAME,
)


class CheckThread(QThread):
    done = Signal(object, str)

    def run(self) -> None:
        try:
            release = check_latest(APP_VERSION)
        except UpdateError as exc:
            self.done.emit(None, str(exc))
            return
        self.done.emit(release, "")


class DownloadThread(QThread):
    done = Signal(str, str)

    def __init__(self, release: Release, parent=None) -> None:
        super().__init__(parent)
        self.release = release

    def run(self) -> None:
        try:
            path = download_installer(self.release)
        except UpdateError as exc:
            self.done.emit("", str(exc))
            return
        self.done.emit(str(path), "")


class AboutDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("about.title"))
        self.setMinimumWidth(470)
        self._release: Release | None = None
        self._check_thread: CheckThread | None = None
        self._download_thread: DownloadThread | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 14)
        layout.setSpacing(8)

        name = QLabel(APP_NAME)
        name.setStyleSheet("font-size: 20px; font-weight: 700;")
        layout.addWidget(name)

        layout.addWidget(QLabel(t("about.version", version=APP_VERSION)))
        layout.addWidget(QLabel(t("about.description")))
        layout.addWidget(QLabel(t("about.author", name=AUTHOR_NAME)))
        email = QLabel(
            f"<a href='mailto:{AUTHOR_EMAIL}'>{AUTHOR_EMAIL}</a>"
        )
        email.setOpenExternalLinks(True)
        layout.addWidget(email)
        github = QLabel(f"<a href='{GITHUB_URL}'>{GITHUB_URL}</a>")
        github.setOpenExternalLinks(True)
        layout.addWidget(github)
        layout.addWidget(QLabel(t("about.license", license=LICENSE_NAME)))

        self.status_label = QLabel(t("about.update_idle"))
        self.status_label.setObjectName("Hint")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        buttons = QHBoxLayout()
        self.check_btn = QPushButton(t("about.check"))
        self.install_btn = QPushButton(t("about.install"))
        self.install_btn.setObjectName("Primary")
        self.install_btn.setVisible(False)
        close_btn = QPushButton(t("btn.close"))
        self.check_btn.clicked.connect(self._check)
        self.install_btn.clicked.connect(self._download)
        close_btn.clicked.connect(self.reject)
        buttons.addWidget(self.check_btn)
        buttons.addWidget(self.install_btn)
        buttons.addStretch(1)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

    def _stop_threads(self) -> None:
        for attr in ("_check_thread", "_download_thread"):
            thread = getattr(self, attr)
            if thread is not None and thread.isRunning():
                thread.terminate()
                thread.wait(1500)
            setattr(self, attr, None)

    def reject(self) -> None:
        self._stop_threads()
        super().reject()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._stop_threads()
        super().closeEvent(event)

    def _check(self) -> None:
        if self._check_thread is not None and self._check_thread.isRunning():
            return
        self.check_btn.setEnabled(False)
        self.install_btn.setVisible(False)
        self.status_label.setText(t("about.checking"))
        thread = CheckThread(self)
        thread.done.connect(self._on_checked)
        thread.finished.connect(thread.deleteLater)
        self._check_thread = thread
        thread.start()

    def _error_text(self, prefix: str, error: str) -> str:
        if "CERTIFICATE_VERIFY_FAILED" in error.upper():
            self.status_label.setToolTip(error)
            return t("about.update_ssl")
        self.status_label.setToolTip("")
        return t(prefix, exc=error)

    def _on_checked(self, release: Release | None, error: str) -> None:
        self._check_thread = None
        self.check_btn.setEnabled(True)
        if error:
            self.status_label.setText(
                self._error_text("about.update_failed", error)
            )
            return
        if release is None:
            self.status_label.setText(
                t("about.up_to_date", version=APP_VERSION)
            )
            return
        self._release = release
        self.status_label.setText(
            t("about.update_available", version=release.version)
        )
        self.install_btn.setVisible(True)
        self.install_btn.setEnabled(bool(release.installer_url))

    def _download(self) -> None:
        if self._release is None:
            return
        if self._download_thread is not None and self._download_thread.isRunning():
            return
        self.check_btn.setEnabled(False)
        self.install_btn.setEnabled(False)
        self.status_label.setText(t("about.downloading"))
        thread = DownloadThread(self._release, self)
        thread.done.connect(self._on_downloaded)
        thread.finished.connect(thread.deleteLater)
        self._download_thread = thread
        thread.start()

    def _on_downloaded(self, path: str, error: str) -> None:
        self._download_thread = None
        self.check_btn.setEnabled(True)
        self.install_btn.setEnabled(True)
        if error or not path:
            self.status_label.setText(
                self._error_text("about.download_failed", error)
            )
            return
        version = self._release.version if self._release else ""
        if (
            QMessageBox.question(
                self,
                t("about.install"),
                t("about.install_confirm", version=version),
            )
            != QMessageBox.StandardButton.Yes
        ):
            self.status_label.setText(t("about.downloaded", path=path))
            return
        try:
            subprocess.Popen([path])
        except OSError as exc:
            self.status_label.setText(t("about.download_failed", exc=exc))
            return
        window = self.parent()
        quit_app = getattr(window, "_quit_app", None)
        if callable(quit_app):
            QTimer.singleShot(800, lambda: quit_app("app_external_exit"))
        else:
            QTimer.singleShot(800, QApplication.quit)
