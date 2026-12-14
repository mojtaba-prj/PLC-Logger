from __future__ import annotations

from datetime import datetime, time, timedelta

from PySide6.QtCore import QTimer
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..calendars import format_date, format_datetime, parse_date
from ..i18n import t
from ..models import TEHRAN, PlcConfig, category_label, level_label, now_tehran
from ..reports import export_history
from .theme import level_colors

_DEFAULT_WIDTHS = (150, 170, 90, 110, 520)


def _parse_filter(text: str, calendar: str, end_of_day: bool = False) -> str | None:
    text = text.strip()
    if not text:
        return None
    try:
        day = parse_date(text, calendar)
    except ValueError:
        raise ValueError(t("hist.bad_date"))
    if end_of_day:
        dt = datetime.combine(day, time(23, 59, 59))
    else:
        dt = datetime.combine(day, time(0, 0, 0))
    return dt.replace(tzinfo=TEHRAN).isoformat(timespec="seconds")


def _fmt_ts(ts: str, calendar: str) -> str:
    try:
        dt = datetime.fromisoformat(ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=TEHRAN)
        return format_datetime(dt, calendar)
    except (TypeError, ValueError):
        return str(ts)


class HistoryTab(QWidget):
    def __init__(
        self, db, plcs: list[PlcConfig], store=None, parent=None
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.store = store
        self._rows: list[tuple] = []
        self._summary: list[tuple] = []
        self._auto_from = ""
        self._auto_to = ""
        self._width_timer = QTimer(self)
        self._width_timer.setSingleShot(True)
        self._width_timer.setInterval(500)
        self._width_timer.timeout.connect(self._save_widths)
        self._date_timer = QTimer(self)
        self._date_timer.setInterval(60000)
        self._date_timer.timeout.connect(self._refresh_default_range)
        self._date_timer.start()
        self._build_ui()
        self.set_plcs(plcs)
        self._set_default_range()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        filters = QHBoxLayout()
        self.plc_combo = QComboBox()
        self.plc_combo.setMinimumWidth(180)
        self.from_edit = QLineEdit()
        self.from_edit.setPlaceholderText(t("hist.from_ph"))
        self.to_edit = QLineEdit()
        self.to_edit.setPlaceholderText(t("hist.to_ph"))
        self.refresh_btn = QPushButton(t("btn.refresh"))
        self.refresh_btn.setObjectName("Primary")
        self.export_btn = QPushButton(t("btn.export"))
        self.clear_btn = QPushButton(t("hist.clear"))
        self.clear_btn.setObjectName("Danger")
        filters.addWidget(QLabel("PLC:"))
        filters.addWidget(self.plc_combo)
        filters.addWidget(self.from_edit, 1)
        filters.addWidget(self.to_edit, 1)
        filters.addWidget(self.refresh_btn)
        filters.addWidget(self.export_btn)
        filters.addWidget(self.clear_btn)

        self.summary_label = QLabel(t("hist.none"))
        self.summary_label.setObjectName("Hint")

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            [
                t("hist.col_time"),
                t("hist.col_plc"),
                t("hist.col_level"),
                t("hist.col_cat"),
                t("hist.col_msg"),
            ]
        )
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        for col in range(5):
            header.setSectionResizeMode(col, header.ResizeMode.Interactive)
        header.setStretchLastSection(False)
        widths = _DEFAULT_WIDTHS
        if self.store is not None:
            saved = self.store.settings.column_widths.get("history")
            if isinstance(saved, list) and len(saved) == 5:
                widths = tuple(saved)
        for col, width in enumerate(widths):
            self.table.setColumnWidth(col, int(width))
        header.sectionResized.connect(self._on_section_resized)

        layout.addLayout(filters)
        layout.addWidget(self.summary_label)
        layout.addWidget(self.table, 1)

        self.refresh_btn.clicked.connect(self.refresh)
        self.export_btn.clicked.connect(self._export)
        self.clear_btn.clicked.connect(self._clear)

    def _on_section_resized(self, *_args) -> None:
        if self.store is not None:
            self._width_timer.start()

    def _save_widths(self) -> None:
        if self.store is None:
            return
        header = self.table.horizontalHeader()
        widths = [header.sectionSize(c) for c in range(5)]
        self.store.settings.column_widths["history"] = widths
        try:
            self.store.save()
        except OSError:
            pass

    def _set_default_range(self) -> None:
        calendar = self._calendar()
        now = now_tehran()
        start = format_date(now - timedelta(days=7), calendar)
        end = format_date(now, calendar)
        self._auto_from = start
        self._auto_to = end
        self.from_edit.setText(start)
        self.to_edit.setText(end)

    def _refresh_default_range(self) -> None:
        calendar = self._calendar()
        end = format_date(now_tehran(), calendar)
        if not self._auto_to or end == self._auto_to:
            return
        untouched = (
            self.from_edit.text().strip() in ("", self._auto_from)
            and self.to_edit.text().strip() in ("", self._auto_to)
        )
        if untouched:
            self._set_default_range()

    def reset_filters(self) -> None:
        self._set_default_range()

    def _calendar(self) -> str:
        if self.store is None:
            return "jalali"
        return self.store.settings.calendar

    def set_plcs(self, plcs: list[PlcConfig]) -> None:
        current = self.plc_combo.currentData()
        self.plc_combo.blockSignals(True)
        self.plc_combo.clear()
        self.plc_combo.addItem(t("hist.all"), None)
        for p in plcs:
            self.plc_combo.addItem(p.name, p.id)
        idx = self.plc_combo.findData(current)
        self.plc_combo.setCurrentIndex(max(0, idx))
        self.plc_combo.blockSignals(False)

    def _filters(self) -> tuple[str | None, str | None, str | None]:
        calendar = self._calendar()
        return (
            self.plc_combo.currentData(),
            _parse_filter(self.from_edit.text(), calendar),
            _parse_filter(self.to_edit.text(), calendar, end_of_day=True),
        )

    def refresh(self) -> None:
        try:
            plc_id, ts_from, ts_to = self._filters()
        except ValueError as exc:
            QMessageBox.warning(self, t("err.title"), str(exc))
            return
        self._rows = self.db.query(plc_id, ts_from, ts_to)
        self._summary = self.db.summary(plc_id, ts_from, ts_to)
        self.table.setRowCount(len(self._rows))
        colors = level_colors()
        calendar = self._calendar()
        for row, (ts, plc_name, level, category, message) in enumerate(self._rows):
            items = [
                QTableWidgetItem(_fmt_ts(ts, calendar)),
                QTableWidgetItem(plc_name or "—"),
                QTableWidgetItem(level_label(level)),
                QTableWidgetItem(category_label(category)),
                QTableWidgetItem(message),
            ]
            items[2].setForeground(QBrush(QColor(colors.get(level, colors["info"]))))
            for col, item in enumerate(items):
                self.table.setItem(row, col, item)
        total = len(self._rows)
        errors = sum(1 for r in self._rows if r[2] == "error")
        warnings = sum(1 for r in self._rows if r[2] == "warning")
        self.summary_label.setText(
            t("hist.summary", total=total, errors=errors, warnings=warnings)
        )

    def _clear(self) -> None:
        answer = QMessageBox.question(
            self, t("hist.clear"), t("hist.clear_confirm")
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.db.clear()
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(
                self, t("err.title"), t("hist.clear_failed", exc=exc)
            )
            return
        self._rows = []
        self._summary = []
        self.refresh()

    def _export(self) -> None:
        if not self._rows:
            self.refresh()
        if not self._rows:
            QMessageBox.information(self, t("btn.export"), t("hist.empty"))
            return
        default_name = t(
            "hist.default_name",
            date=format_date(now_tehran(), self._calendar()),
        )
        path, _ = QFileDialog.getSaveFileName(
            self, t("hist.save_title"), default_name, "Excel (*.xlsx)"
        )
        if not path:
            return
        try:
            export_history(
                path, self._rows, self._summary, calendar=self._calendar()
            )
        except OSError as exc:
            QMessageBox.critical(self, t("err.title"), t("hist.save_fail", exc=exc))
            return
        QMessageBox.information(self, t("btn.export"), t("hist.exported", path=path))
