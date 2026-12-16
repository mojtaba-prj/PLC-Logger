from __future__ import annotations

import ctypes
import ctypes.wintypes
import sys
from collections import defaultdict
from pathlib import Path

from PySide6.QtCore import QAbstractNativeEventFilter, QTimer, QUrl, Qt
from PySide6.QtNetwork import QLocalServer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QDesktopServices,
    QFont,
    QIcon,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..autostart import set_autostart
from ..calendars import format_date
from ..engine_lock import EngineLease, describe_owner
from ..excel_writer import safe_filename
from ..history_db import HistoryDB
from ..i18n import is_rtl, set_language, t
from ..lifecycle import (
    HEARTBEAT_INTERVAL_S,
    begin_session,
    closure_text,
    end_session,
    normalize_reason,
    outage_text,
    reason_level,
    touch_session,
)
from ..models import CONN_SIM, PlcConfig, conn_label, describe_schedule, now_tehran
from ..power import prevent_sleep
from ..store import DB_PATH, default_data_root
from ..worker import PlcWorker
from .about_dialog import AboutDialog, CheckThread
from .dialogs import PlcDialog, SettingsDialog
from .guide import GuideDialog
from .history_tab import HistoryTab
from .theme import accent_color, apply_theme, set_theme, status_colors

_DEFAULT_PLC_WIDTHS = (230, 120, 200, 180, 140, 180, 70, 70)
_QUIT_PIPE = "PLCLoggerQuit"
_WM_QUERYENDSESSION = 0x0011
_WM_ENDSESSION = 0x0016


class _SessionEndFilter(QAbstractNativeEventFilter):
    def __init__(self, callback) -> None:
        super().__init__()
        self._callback = callback
        self._triggered = False

    def nativeEventFilter(self, event_type, message):  # noqa: N802
        try:
            raw_type = event_type
            if not isinstance(raw_type, (bytes, bytearray)):
                raw_type = bytes(raw_type)
            if raw_type not in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                return False, 0
            try:
                address = int(message)
            except (TypeError, ValueError):
                address = message.__int__()
            msg = ctypes.wintypes.MSG.from_address(address)
            if msg.message == _WM_QUERYENDSESSION:
                if not self._triggered:
                    self._triggered = True
                    self._callback()
                return True, 1
            if msg.message == _WM_ENDSESSION and msg.wParam:
                if not self._triggered:
                    self._triggered = True
                    self._callback()
                return True, 0
        except Exception:  # noqa: BLE001
            return False, 0
        return False, 0


def make_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#0067C0"))
    painter.drawRoundedRect(2, 2, 60, 60, 16, 16)
    painter.setPen(QColor("#FFFFFF"))
    painter.setFont(QFont("Segoe UI", 15, QFont.Weight.Bold))
    painter.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, "PLC")
    painter.end()
    return QIcon(pm)


class MainWindow(QMainWindow):
    def __init__(self, store, resume: bool = False) -> None:
        super().__init__()
        self.store = store
        self.db = HistoryDB(DB_PATH)
        self._session_started_at, previous_session = begin_session("app", resume=resume)
        self._session_filter: _SessionEndFilter | None = None
        self.workers: dict[str, PlcWorker] = {}
        self.states: dict[str, str] = {}
        self.details: dict[str, str] = {}
        valid_ids = {p.id for p in store.plcs}
        self.error_counts: dict[str, int] = defaultdict(
            int,
            {
                pid: count
                for pid, count in store.stats.error_counts.items()
                if pid in valid_ids
            },
        )
        self.last_sample: dict[str, str] = {}
        self._rows: dict[str, int] = {}
        self._samples_today = store.stats.samples_today
        self._samples_date = store.stats.samples_date
        self._really_quit = False
        self._tray_hint_shown = False
        self._smoke = False
        self._update_thread = None
        self._update_seen: set[str] = set()
        self.tray: QSystemTrayIcon | None = None
        self._width_timer = QTimer(self)
        self._width_timer.setSingleShot(True)
        self._width_timer.setInterval(500)
        self._width_timer.timeout.connect(self._save_column_widths)
        self._stats_timer = QTimer(self)
        self._stats_timer.setSingleShot(True)
        self._stats_timer.setInterval(5000)
        self._stats_timer.timeout.connect(self._save_stats)
        self._config_timer = QTimer(self)
        self._config_timer.setSingleShot(True)
        self._config_timer.setInterval(3000)
        self._config_timer.timeout.connect(self._save_store_debounced)
        self._day_timer = QTimer(self)
        self._day_timer.setInterval(30000)
        self._day_timer.timeout.connect(self._check_day_rollover)
        self._day_timer.start()
        self._heartbeat_timer = QTimer(self)
        self._heartbeat_timer.setInterval(int(HEARTBEAT_INTERVAL_S * 1000))
        self._heartbeat_timer.timeout.connect(self._heartbeat)
        self._heartbeat_timer.start()
        if sys.platform.startswith("win"):
            app = QApplication.instance()
            if app is not None:
                self._session_filter = _SessionEndFilter(self._on_session_end)
                app.installNativeEventFilter(self._session_filter)
        self._quit_server = QLocalServer(self)
        self._quit_server.newConnection.connect(self._on_quit_request)
        self._quit_pipe_ok = False
        for _attempt in range(2):
            if self._quit_server.listen(_QUIT_PIPE):
                self._quit_pipe_ok = True
                break
            QLocalServer.removeServer(_QUIT_PIPE)
        if not self._quit_pipe_ok:
            self._quit_server.close()
        self._engine_lease = EngineLease("app")

        self.setWindowTitle(t("app.title"))
        self.resize(1240, 800)
        self.setWindowIcon(make_icon())
        self._build_ui()
        self._check_day_rollover()
        self._build_tray()
        self._refresh_table()
        self._update_stats()
        if store.settings.prevent_sleep:
            prevent_sleep(True)
        self.db.add("", "PLC Logger", "info", "app", t("log.app_started"))
        self._log_line("SYS", t("log.app_started"), "info")
        if not self._quit_pipe_ok:
            self._log_line("SYS", t("app.quit_pipe_failed"), "warning")
        if previous_session is not None:
            message = outage_text(previous_session)
            level = reason_level(previous_session.reason)
            self.db.add("", "PLC Logger", level, "app", message)
            self._log_line("SYS", message, level)
        load_error = getattr(store, "load_error", "")
        if load_error:
            self.db.add("", "PLC Logger", "error", "app", load_error)
            self._log_line("SYS", load_error, "error")
        QTimer.singleShot(400, self._autostart_workers)
        if store.settings.check_updates:
            QTimer.singleShot(3500, self._check_updates)

    # ---------------------------------------------------------------------- UI
    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 16, 18, 12)
        root.setSpacing(12)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("PLC Logger")
        title.setObjectName("PageTitle")
        subtitle = QLabel(t("app.subtitle"))
        subtitle.setObjectName("PageSub")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch(1)
        self.btn_help = QPushButton(t("app.help"))
        self.btn_settings = QPushButton(t("app.settings"))
        self.btn_about = QPushButton(t("app.about"))
        self.btn_add = QPushButton(t("app.add_plc"))
        self.btn_add.setObjectName("Primary")
        self.btn_help.clicked.connect(self._open_guide)
        self.btn_settings.clicked.connect(self._open_settings)
        self.btn_about.clicked.connect(self._open_about)
        self.btn_add.clicked.connect(self._add_plc)
        header.addWidget(self.btn_help)
        header.addWidget(self.btn_settings)
        header.addWidget(self.btn_about)
        header.addWidget(self.btn_add)
        root.addLayout(header)

        stats = QHBoxLayout()
        stats.setSpacing(10)
        card1, self.stat_total = self._stat_card(t("stats.total"))
        card2, self.stat_connected = self._stat_card(t("stats.connected"))
        card3, self.stat_errors = self._stat_card(t("stats.errors"))
        card4, self.stat_samples = self._stat_card(t("stats.samples"))
        for card in (card1, card2, card3, card4):
            stats.addWidget(card)
        root.addLayout(stats)

        table_card = QFrame()
        table_card.setObjectName("Card")
        card_layout = QVBoxLayout(table_card)
        card_layout.setContentsMargins(12, 10, 12, 12)
        card_layout.setSpacing(8)

        actions = QHBoxLayout()
        actions.setSpacing(6)
        lbl = QLabel(t("table.plcs"))
        lbl.setStyleSheet("font-weight: 600; font-size: 13px;")
        actions.addWidget(lbl)
        actions.addSpacing(6)
        self.btn_start_all = QPushButton(t("app.start_all"))
        self.btn_stop_all = QPushButton(t("app.stop_all"))
        self.btn_edit = QPushButton(t("btn.edit"))
        self.btn_tags = QPushButton(t("btn.tags"))
        self.btn_clear_errors = QPushButton(t("btn.clear_errors"))
        self.btn_start = QPushButton(t("btn.start"))
        self.btn_stop = QPushButton(t("btn.stop"))
        self.btn_read_now = QPushButton(t("btn.read_now"))
        self.btn_open_folder = QPushButton(t("btn.open_folder"))
        self.btn_delete = QPushButton(t("btn.delete"))
        self.btn_delete.setObjectName("Danger")
        self.btn_start_all.clicked.connect(self._start_all)
        self.btn_stop_all.clicked.connect(self._stop_all)
        self.btn_edit.clicked.connect(self._edit_selected)
        self.btn_tags.clicked.connect(self._tags_selected)
        self.btn_clear_errors.clicked.connect(self._clear_errors_selected)
        self.btn_start.clicked.connect(self._start_selected)
        self.btn_stop.clicked.connect(self._stop_selected)
        self.btn_read_now.clicked.connect(self._read_now_selected)
        self.btn_open_folder.clicked.connect(self._open_folder_selected)
        self.btn_delete.clicked.connect(self._delete_selected)
        actions.addWidget(self.btn_start_all)
        actions.addWidget(self.btn_stop_all)
        actions.addSpacing(10)
        actions.addWidget(self.btn_edit)
        actions.addWidget(self.btn_tags)
        actions.addWidget(self.btn_clear_errors)
        actions.addWidget(self.btn_start)
        actions.addWidget(self.btn_stop)
        actions.addWidget(self.btn_read_now)
        actions.addWidget(self.btn_open_folder)
        actions.addStretch(1)
        actions.addWidget(self.btn_delete)
        card_layout.addLayout(actions)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            [
                t("table.name"),
                t("table.conn"),
                t("table.address"),
                t("table.interval"),
                t("table.status"),
                t("table.last"),
                t("table.errors"),
                t("table.tags"),
            ]
        )
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        header_view = self.table.horizontalHeader()
        for col in range(8):
            header_view.setSectionResizeMode(col, header_view.ResizeMode.Interactive)
        header_view.setStretchLastSection(False)
        widths = _DEFAULT_PLC_WIDTHS
        saved = self.store.settings.column_widths.get("plc")
        if isinstance(saved, list) and len(saved) == 8:
            widths = tuple(saved)
        for col, width in enumerate(widths):
            self.table.setColumnWidth(col, int(width))
        header_view.sectionResized.connect(self._on_section_resized)
        self.table.doubleClicked.connect(self._edit_selected)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._plc_context_menu)
        card_layout.addWidget(self.table)
        root.addWidget(table_card, 3)

        self.tabs = QTabWidget()
        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("LogView")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(4000)
        self.history_tab = HistoryTab(self.db, self.store.plcs, self.store)
        self.tabs.addTab(self.log_view, t("tab.log"))
        self.tabs.addTab(self.history_tab, t("tab.history"))
        self.tabs.currentChanged.connect(self._on_tab_changed)
        root.addWidget(self.tabs, 2)

        self.setCentralWidget(central)
        self.statusBar().showMessage(t("app.ready"))

    def _on_section_resized(self, *_args) -> None:
        self._width_timer.start()

    def _save_column_widths(self) -> None:
        header = self.table.horizontalHeader()
        widths = [header.sectionSize(c) for c in range(8)]
        self.store.settings.column_widths["plc"] = widths
        try:
            self.store.save()
        except OSError:
            pass

    def _stat_card(self, title: str) -> tuple[QFrame, QLabel]:
        frame = QFrame()
        frame.setObjectName("Card")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)
        lbl = QLabel(title)
        lbl.setObjectName("CardTitle")
        value = QLabel("0")
        value.setObjectName("CardValue")
        lay.addWidget(lbl)
        lay.addWidget(value)
        return frame, value

    def _build_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(make_icon(), self)
        self.tray.setToolTip("PLC Logger")
        menu = QMenu()
        show_action = menu.addAction(t("app.show_window"))
        show_action.triggered.connect(self._show_window)
        menu.addSeparator()
        start_action = menu.addAction(t("app.start_all"))
        start_action.triggered.connect(self._start_all)
        stop_action = menu.addAction(t("app.stop_all"))
        stop_action.triggered.connect(self._stop_all)
        menu.addSeparator()
        quit_action = menu.addAction(t("app.quit"))
        quit_action.triggered.connect(lambda: self._quit_app("app_user_exit"))
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    # ------------------------------------------------------------------ table
    def _state_text(self, state: str) -> tuple[str, str]:
        colors = status_colors()
        key = {
            "connected": "state.connected",
            "connecting": "state.connecting",
            "error": "state.error",
            "stopped": "state.stopped",
        }.get(state, "state.stopped")
        return t(key), colors.get(state, colors["stopped"])

    def _refresh_table(self) -> None:
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.store.plcs))
        self._rows = {}
        for row, plc in enumerate(self.store.plcs):
            self._rows[plc.id] = row
            name_item = QTableWidgetItem(plc.name)
            name_item.setData(Qt.ItemDataRole.UserRole, plc.id)
            self.table.setItem(row, 0, name_item)
            conn_item = QTableWidgetItem(conn_label(plc.conn_type))
            if plc.conn_type == CONN_SIM:
                conn_item.setForeground(QBrush(QColor(accent_color())))
            self.table.setItem(row, 1, conn_item)
            addr_item = QTableWidgetItem(plc.endpoint)
            addr_item.setToolTip(plc.endpoint)
            self.table.setItem(row, 2, addr_item)
            sched_item = QTableWidgetItem(describe_schedule(plc.schedule))
            sched_item.setToolTip(describe_schedule(plc.schedule))
            self.table.setItem(row, 3, sched_item)
            self.table.setItem(row, 4, QTableWidgetItem(""))
            sample_item = QTableWidgetItem(self.last_sample.get(plc.id, "—"))
            sample_item.setToolTip(self.last_sample.get(plc.id, ""))
            self.table.setItem(row, 5, sample_item)
            self.table.setItem(row, 6, QTableWidgetItem(str(self.error_counts[plc.id])))
            self.table.setItem(row, 7, QTableWidgetItem(str(len(plc.tags))))
            self._update_row(plc.id)
        self.table.blockSignals(False)
        self._update_buttons()

    def _update_row(self, plc_id: str) -> None:
        row = self._rows.get(plc_id)
        if row is None:
            return
        state = self.states.get(plc_id, "stopped")
        text, color = self._state_text(state)
        item = self.table.item(row, 4)
        if item is None:
            item = QTableWidgetItem("")
            self.table.setItem(row, 4, item)
        item.setText(text)
        item.setForeground(QBrush(QColor(color)))
        item.setToolTip(self.details.get(plc_id, ""))
        err_item = self.table.item(row, 6)
        if err_item:
            err_item.setText(str(self.error_counts.get(plc_id, 0)))
        sample_item = self.table.item(row, 5)
        if sample_item:
            text_sample = self.last_sample.get(plc_id, "—")
            sample_item.setText(text_sample)
            sample_item.setToolTip(text_sample)

    def _selected_plc(self) -> PlcConfig | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        if item is None:
            return None
        return self.store.plc_by_id(item.data(Qt.ItemDataRole.UserRole))

    def _update_buttons(self) -> None:
        plc = self._selected_plc()
        has = plc is not None
        for button in (self.btn_edit, self.btn_tags, self.btn_delete, self.btn_open_folder):
            button.setEnabled(has)
        running = bool(plc and plc.id in self.workers)
        self.btn_clear_errors.setEnabled(
            has and self.error_counts.get(plc.id, 0) > 0
        )
        self.btn_start.setEnabled(has and not running)
        self.btn_stop.setEnabled(has and running)
        self.btn_read_now.setEnabled(has and running)

    def _update_stats(self) -> None:
        connected = sum(1 for pid in self.states if self.states.get(pid) == "connected")
        errors = sum(1 for pid in self.states if self.states.get(pid) == "error")
        self.stat_total.setText(str(len(self.store.plcs)))
        self.stat_connected.setText(str(connected))
        self.stat_errors.setText(str(errors))
        self.stat_samples.setText(str(self._samples_today))

    def _check_day_rollover(self) -> None:
        today = format_date(now_tehran(), self.store.settings.calendar)
        if today == self._samples_date:
            return
        self._samples_date = today
        self._samples_today = 0
        self._schedule_stats_save()
        self._update_stats()

    def _schedule_stats_save(self) -> None:
        if not self._stats_timer.isActive():
            self._stats_timer.start()

    def _save_stats(self) -> None:
        if self._stats_timer.isActive():
            self._stats_timer.stop()
        self.store.stats.samples_date = self._samples_date
        self.store.stats.samples_today = self._samples_today
        self.store.stats.error_counts = {
            pid: count for pid, count in self.error_counts.items() if count > 0
        }
        try:
            self.store.save_stats()
        except OSError:
            pass

    def _schedule_config_save(self) -> None:
        if not self._config_timer.isActive():
            self._config_timer.start()

    def _save_store_debounced(self) -> None:
        if self._config_timer.isActive():
            self._config_timer.stop()
        try:
            self.store.save()
        except OSError:
            pass

    # ----------------------------------------------------------------- workers
    def _data_root(self) -> str:
        return self.store.settings.data_root or default_data_root()

    def _autostart_workers(self) -> None:
        if self._smoke:
            return
        for plc in self.store.plcs:
            if plc.enabled:
                self._start_worker(plc)

    def _ensure_engine_lease(self) -> bool:
        if self._engine_lease.acquire():
            return True
        message = t("engine.busy", owner=describe_owner(EngineLease.current_owner()))
        self._log_line("SYS", message, "warning")
        self.statusBar().showMessage(message, 6000)
        return False

    def _release_engine_lease_if_idle(self) -> None:
        if not self.workers:
            self._engine_lease.release()

    def _start_worker(self, plc: PlcConfig) -> None:
        if plc.id in self.workers:
            return
        if not self._ensure_engine_lease():
            self._update_stats()
            self._update_buttons()
            return
        worker = PlcWorker(
            plc,
            self._data_root(),
            float(self.store.settings.flush_interval_s),
            calendar=self.store.settings.calendar,
        )
        worker.statusChanged.connect(self._on_status)
        worker.sampleReady.connect(self._on_sample)
        worker.eventLogged.connect(self._on_event)
        worker.triggerActivated.connect(self._on_trigger_activated)
        worker.finished.connect(lambda pid=plc.id: self._on_worker_finished(pid))
        self.workers[plc.id] = worker
        self.states[plc.id] = "connecting"
        worker.start()
        self._log_line(plc.name, t("log.start", name=plc.name), "info")
        self._update_row(plc.id)
        self._update_stats()
        self._update_buttons()

    def _stop_worker(self, plc_id: str, wait: bool = False) -> None:
        worker = self.workers.get(plc_id)
        if worker is None:
            return
        worker.stop()
        if wait:
            worker.wait(8000)
            if not worker.isRunning():
                self.workers.pop(plc_id, None)
                worker.deleteLater()
        self.states[plc_id] = "stopped"
        self._update_row(plc_id)
        self._update_stats()
        self._update_buttons()
        self._release_engine_lease_if_idle()

    def _on_worker_finished(self, plc_id: str) -> None:
        worker = self.workers.get(plc_id)
        if worker is not None and not worker.isRunning():
            self.workers.pop(plc_id, None)
            worker.deleteLater()
        if plc_id not in self.workers and self.states.get(plc_id) != "error":
            self.states[plc_id] = "stopped"
        self._update_row(plc_id)
        self._update_stats()
        self._update_buttons()
        self._release_engine_lease_if_idle()

    def _is_stale_signal(self, plc_id: str) -> bool:
        current = self.workers.get(plc_id)
        return current is not None and self.sender() is not current

    # ----------------------------------------------------------------- signals
    def _on_status(self, plc_id: str, state: str, detail: str) -> None:
        if self._is_stale_signal(plc_id):
            return
        self.states[plc_id] = state
        if detail:
            self.details[plc_id] = detail
        self._update_row(plc_id)
        self._update_stats()
        self._update_buttons()

    def _on_sample(self, plc_id: str, jdate: str, jtime: str, summary: str) -> None:
        if self._is_stale_signal(plc_id):
            return
        if self.store.plc_by_id(plc_id) is None:
            return
        text = f"{jtime} · {summary}"
        self.last_sample[plc_id] = text[:60]
        if jdate != self._samples_date:
            self._samples_date = jdate
            self._samples_today = 0
        self._samples_today += 1
        self._update_row(plc_id)
        self.stat_samples.setText(str(self._samples_today))
        self._schedule_stats_save()

    def _on_trigger_activated(self, plc_id: str, name: str, last_on: str) -> None:
        if self._is_stale_signal(plc_id):
            return
        plc = self.store.plc_by_id(plc_id)
        if plc is None:
            return
        for tg in plc.triggers:
            if tg.name == name:
                if tg.last_on != last_on:
                    tg.last_on = last_on
                    self._schedule_config_save()
                return

    def _on_event(self, plc_id: str, level: str, category: str, message: str) -> None:
        if self._is_stale_signal(plc_id):
            return
        plc = self.store.plc_by_id(plc_id)
        name = plc.name if plc else plc_id
        self.db.add(plc_id, name, level, category, message)
        self._log_line(name, message, level)
        if level == "error" and plc is not None:
            self.error_counts[plc_id] += 1
            self._update_row(plc_id)
            self._update_buttons()
            self._schedule_stats_save()
        if level == "warning" and category == "connection":
            if self.store.settings.notifications and (
                plc is None or plc.notify_disconnect
            ):
                self._notify(
                    t("notify.disconnect_title"),
                    t("notify.disconnect_body", name=name, message=message),
                    warning=True,
                )

    # ----------------------------------------------------------------- actions
    def _log_line(self, source: str, message: str, level: str = "info") -> None:
        now = now_tehran()
        ts = now.strftime("%H:%M:%S")
        day = format_date(now, self.store.settings.calendar)
        tag = {"info": "INFO", "success": "OK", "warning": "WARN", "error": "ERR"}.get(
            level, "INFO"
        )
        self.log_view.appendPlainText(f"[{day} {ts}] [{tag}] [{source}] {message}")

    def _notify(self, title: str, message: str, warning: bool = False) -> None:
        if self.tray is None:
            return
        icon = (
            QSystemTrayIcon.MessageIcon.Warning
            if warning
            else QSystemTrayIcon.MessageIcon.Information
        )
        self.tray.showMessage(title, message, icon, 8000)

    def _plc_context_menu(self, pos) -> None:
        index = self.table.indexAt(pos)
        if not index.isValid():
            return
        self.table.selectRow(index.row())
        plc = self._selected_plc()
        if plc is None:
            return
        running = plc.id in self.workers
        menu = QMenu(self.table)
        menu.addAction(t("btn.start"), self._start_selected).setEnabled(not running)
        menu.addAction(t("btn.stop"), self._stop_selected).setEnabled(running)
        menu.addAction(t("btn.read_now"), self._read_now_selected).setEnabled(running)
        menu.addSeparator()
        menu.addAction(t("btn.edit"), self._edit_selected)
        menu.addAction(t("btn.tags"), self._tags_selected)
        clear_action = menu.addAction(
            t("btn.clear_errors"), self._clear_errors_selected
        )
        clear_action.setEnabled(self.error_counts.get(plc.id, 0) > 0)
        menu.addAction(t("btn.open_folder"), self._open_folder_selected)
        menu.addSeparator()
        menu.addAction(t("btn.delete"), self._delete_selected)
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def _add_plc(self) -> None:
        dlg = PlcDialog(
            self,
            existing_names={p.name for p in self.store.plcs},
            calendar=self.store.settings.calendar,
        )
        if dlg.exec() != PlcDialog.DialogCode.Accepted or dlg.plc is None:
            return
        self.store.plcs.append(dlg.plc)
        self.store.save()
        self.db.add(dlg.plc.id, dlg.plc.name, "info", "config", t("log.new_plc"))
        self._refresh_table()
        self._update_stats()
        self.history_tab.set_plcs(self.store.plcs)
        self._start_worker(dlg.plc)
        self.statusBar().showMessage(
            t("status.plc_added", name=dlg.plc.name), 5000
        )

    def _edit_selected(self, *_args) -> None:
        self._open_edit_dialog(0)

    def _tags_selected(self, *_args) -> None:
        self._open_edit_dialog(1)

    def _clear_errors_selected(self, *_args) -> None:
        plc = self._selected_plc()
        if plc is None:
            return
        count = self.error_counts.get(plc.id, 0)
        if count <= 0:
            return
        answer = QMessageBox.question(
            self,
            t("clear_errors.title"),
            t("clear_errors.body", name=plc.name, count=count),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.error_counts[plc.id] = 0
        self._update_row(plc.id)
        self._save_stats()
        message = t("log.clear_errors", count=count)
        self.db.add(plc.id, plc.name, "info", "config", message)
        self._log_line(plc.name, message, "info")
        self._update_buttons()
        self.statusBar().showMessage(
            t("status.errors_cleared", name=plc.name), 5000
        )

    def _open_edit_dialog(self, initial_tab: int) -> None:
        plc = self._selected_plc()
        if plc is None:
            return
        dlg = PlcDialog(
            self,
            plc=plc,
            existing_names={p.name for p in self.store.plcs if p.id != plc.id},
            initial_tab=initial_tab,
            calendar=self.store.settings.calendar,
        )
        if dlg.exec() != PlcDialog.DialogCode.Accepted or dlg.plc is None:
            return
        was_running = plc.id in self.workers
        if was_running:
            self._stop_worker(plc.id, wait=True)
        new_plc = dlg.plc
        old_triggers = {tg.name: tg for tg in plc.triggers}
        for tg in new_plc.triggers:
            old = old_triggers.get(tg.name)
            if old is not None and old.last_on > tg.last_on:
                tg.last_on = old.last_on
        for i, p in enumerate(self.store.plcs):
            if p.id == plc.id:
                self.store.plcs[i] = new_plc
                break
        self.store.save()
        self.db.add(new_plc.id, new_plc.name, "info", "config", t("log.edit_plc"))
        self._refresh_table()
        self._update_stats()
        self.history_tab.set_plcs(self.store.plcs)
        if was_running:
            self._start_worker(new_plc)
        self.statusBar().showMessage(
            t("status.plc_updated", name=new_plc.name), 5000
        )

    def _start_selected(self) -> None:
        plc = self._selected_plc()
        if plc is not None:
            self._start_worker(plc)

    def _stop_selected(self) -> None:
        plc = self._selected_plc()
        if plc is not None:
            self._stop_worker(plc.id)
            self._log_line(plc.name, t("log.stopping"), "info")

    def _read_now_selected(self) -> None:
        plc = self._selected_plc()
        if plc is None:
            return
        worker = self.workers.get(plc.id)
        if worker is None:
            return
        worker.request_sample()
        self._log_line(plc.name, t("log.manual_requested"), "info")

    def _open_folder_selected(self) -> None:
        plc = self._selected_plc()
        if plc is None:
            return
        base = Path(plc.storage.folder) if plc.storage.folder else Path(self._data_root())
        target = base / safe_filename(plc.name)
        try:
            target.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))
        except OSError as exc:
            QMessageBox.warning(self, t("err.title"), t("err.folder_open", exc=exc))

    def _start_all(self) -> None:
        for plc in self.store.plcs:
            self._start_worker(plc)

    def _stop_all(self) -> None:
        for plc_id in list(self.workers.keys()):
            self._stop_worker(plc_id)

    def _delete_selected(self) -> None:
        plc = self._selected_plc()
        if plc is None:
            return
        answer = QMessageBox.question(
            self,
            t("delete.title"),
            t("delete.body", name=plc.name),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._stop_worker(plc.id, wait=True)
        self.store.plcs = [p for p in self.store.plcs if p.id != plc.id]
        self.store.save()
        self.db.add(plc.id, plc.name, "info", "config", t("log.del_plc"))
        self.error_counts.pop(plc.id, None)
        self.last_sample.pop(plc.id, None)
        self.states.pop(plc.id, None)
        self._save_stats()
        self._refresh_table()
        self._update_stats()
        self.history_tab.set_plcs(self.store.plcs)
        self.statusBar().showMessage(
            t("status.plc_deleted", name=plc.name), 5000
        )

    def _open_guide(self) -> None:
        GuideDialog(self).exec()

    def _open_about(self) -> None:
        AboutDialog(self).exec()

    def _check_updates(self) -> None:
        if self._update_thread is not None and self._update_thread.isRunning():
            return
        thread = CheckThread(self)
        thread.done.connect(self._on_update_checked)
        thread.finished.connect(thread.deleteLater)
        self._update_thread = thread
        thread.start()

    def _on_update_checked(self, release, _error: str) -> None:
        self._update_thread = None
        if release is None or release.version in self._update_seen:
            return
        self._update_seen.add(release.version)
        message = t("update.available", version=release.version)
        self.db.add("", "PLC Logger", "info", "update", message)
        self._log_line("SYS", message, "warning")
        if self.store.settings.notifications:
            self._notify(t("update.title"), message)

    def _open_settings(self) -> None:
        old_settings = self.store.settings
        dlg = SettingsDialog(self, old_settings, self.store)
        if dlg.exec() != SettingsDialog.DialogCode.Accepted or dlg.settings is None:
            return
        if dlg.restored:
            restored = self.store.settings
            set_autostart(restored.autostart, restored.autostart_minimized)
            prevent_sleep(restored.prevent_sleep)
            self._relaunch_window()
            return
        new_settings = dlg.settings
        self.store.settings = new_settings
        self.store.save()
        if not set_autostart(
            new_settings.autostart, new_settings.autostart_minimized
        ):
            QMessageBox.warning(self, t("err.title"), t("err.autostart"))
        prevent_sleep(new_settings.prevent_sleep)
        self.db.add("", "PLC Logger", "info", "config", t("log.settings_saved"))
        if new_settings.theme != old_settings.theme:
            set_theme(new_settings.theme == "dark")
            apply_theme(QApplication.instance())
            self._refresh_table()
            self.history_tab.refresh()
        if new_settings.language != old_settings.language:
            self._relaunch_window()
            return
        calendar_changed = new_settings.calendar != old_settings.calendar
        if calendar_changed:
            self._samples_date = format_date(now_tehran(), new_settings.calendar)
        if (
            new_settings.data_root != old_settings.data_root
            or calendar_changed
        ):
            running = list(self.workers.keys())
            for pid in running:
                self._stop_worker(pid, wait=True)
            for pid in running:
                plc = self.store.plc_by_id(pid)
                if plc is not None:
                    self._start_worker(plc)
        if calendar_changed:
            self.history_tab.reset_filters()
            self.history_tab.refresh()
        self.statusBar().showMessage(t("status.settings_saved"), 5000)

    def _stop_workers_blocking(self, timeout_ms: int = 8000) -> list[str]:
        for worker in list(self.workers.values()):
            worker.stop()
        stuck: list[str] = []
        for pid, worker in list(self.workers.items()):
            if worker.wait(timeout_ms) and not worker.isRunning():
                self.workers.pop(pid, None)
            else:
                plc = self.store.plc_by_id(pid)
                stuck.append(plc.name if plc is not None else pid)
        return stuck

    def _relaunch_window(self) -> None:
        app = QApplication.instance()
        self._heartbeat_timer.stop()
        self._remove_session_filter()
        stuck = self._stop_workers_blocking(8000)
        if stuck:
            stuck_msg = t("log.workers_stuck", names=", ".join(stuck))
            try:
                self.db.add("", "PLC Logger", "error", "app", stuck_msg)
                self._log_line("SYS", stuck_msg, "error")
            except Exception:  # noqa: BLE001
                pass
        self._engine_lease.release()
        self._save_stats()
        self._save_store_debounced()
        try:
            self.db.close()
        except Exception:  # noqa: BLE001
            pass
        if self.tray is not None:
            self.tray.hide()
        self._really_quit = True
        self.close()
        set_language(self.store.settings.language)
        app.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if is_rtl() else Qt.LayoutDirection.LeftToRight
        )
        set_theme(self.store.settings.theme == "dark")
        apply_theme(app)
        self._quit_server.close()
        new_window = MainWindow(self.store, resume=True)
        app._main_window = new_window
        new_window.show()
        new_window.statusBar().showMessage(t("status.language_reloaded"), 6000)
        self.deleteLater()

    def _on_tab_changed(self, index: int) -> None:
        if self.tabs.widget(index) is self.history_tab:
            self.history_tab.set_plcs(self.store.plcs)
            self.history_tab.refresh()

    # --------------------------------------------------------------------- tray
    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._show_window()

    def _show_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    # ------------------------------------------------------------------- close
    def _on_quit_request(self) -> None:
        while self._quit_server.hasPendingConnections():
            conn = self._quit_server.nextPendingConnection()
            conn.waitForReadyRead(300)
            data = bytes(conn.readAll()).lower()
            conn.disconnectFromServer()
            if b"quit" in data:
                self._quit_app("app_external_exit")
            elif b"show" in data:
                self._show_window()

    def _heartbeat(self) -> None:
        if not self._really_quit:
            touch_session("app", self._session_started_at)

    def _remove_session_filter(self) -> None:
        if self._session_filter is None:
            return
        app = QApplication.instance()
        if app is not None:
            app.removeNativeEventFilter(self._session_filter)
        self._session_filter = None

    def _on_session_end(self) -> None:
        if self._really_quit:
            return
        for worker in list(self.workers.values()):
            worker.stop()
        QTimer.singleShot(0, lambda: self._quit_app("system_shutdown", wait_ms=4000))

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._really_quit:
            event.accept()
            return
        if self.tray is not None:
            event.ignore()
            self.hide()
            if not self._tray_hint_shown:
                self._notify("PLC Logger", t("notify.tray_hint"))
                self._tray_hint_shown = True
        else:
            self._quit_app()

    def _quit_app(self, reason: str = "app_user_exit", wait_ms: int = 8000) -> None:
        if self._really_quit:
            return
        self._really_quit = True
        reason_code = normalize_reason(reason, "app_user_exit")
        self._heartbeat_timer.stop()
        self._remove_session_filter()
        self._quit_server.close()
        if self._update_thread is not None and self._update_thread.isRunning():
            self._update_thread.terminate()
            self._update_thread.wait(1500)
        self._update_thread = None
        stuck = self._stop_workers_blocking(wait_ms)
        if stuck:
            stuck_msg = t("log.workers_stuck", names=", ".join(stuck))
            try:
                self.db.add("", "PLC Logger", "error", "app", stuck_msg)
                self._log_line("SYS", stuck_msg, "error")
            except Exception:  # noqa: BLE001
                pass
        self._engine_lease.release()
        try:
            end_session("app", reason_code, self._session_started_at)
        except Exception:  # noqa: BLE001
            pass
        message = closure_text("app", reason_code)
        level = reason_level(reason_code)
        try:
            self.db.add("", "PLC Logger", level, "app", message)
        except Exception:  # noqa: BLE001
            pass
        try:
            self._log_line("SYS", message, level)
        except Exception:  # noqa: BLE001
            pass
        self._save_column_widths()
        self._save_stats()
        self._config_timer.stop()
        prevent_sleep(False)
        try:
            self.db.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            self.store.save()
        except Exception:  # noqa: BLE001
            pass
        if self.tray is not None:
            self.tray.hide()
        QApplication.quit()
