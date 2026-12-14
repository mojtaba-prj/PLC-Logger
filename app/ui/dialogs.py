from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from PySide6.QtCore import QThread, QTime, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTimeEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import winservice
from ..calendars import format_datetime
from ..gsheet import probe as gsheet_probe
from ..i18n import t
from ..models import (
    CONN_MODBUS,
    CONN_OPCUA,
    CONN_S7,
    CONN_SIM,
    MODBUS_ORDERS,
    S7_DTYPES,
    S7_MODELS,
    PlcConfig,
    Schedule,
    Settings,
    StorageConfig,
    Tag,
    Trigger,
    conn_label,
    storage_label,
)
from ..modbus import parse_modbus_address
from ..store import CERTS_DIR, Store
from ..worker import PlcWorker, parse_s7_address


def _hint_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("Hint")
    label.setWordWrap(True)
    label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    return label


class TagDialog(QDialog):
    def __init__(self, parent=None, tag: Tag | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("tag.edit_title") if tag else t("tag.new_title"))
        self.setMinimumWidth(420)
        self._result: Tag | None = None

        self.name_edit = QLineEdit(tag.name if tag else "")
        self.name_edit.setPlaceholderText(t("tag.name_ph"))
        self.addr_edit = QLineEdit(tag.address if tag else "")
        self.addr_edit.setPlaceholderText(t("tag.address_ph"))
        self.dtype_combo = QComboBox()
        self.dtype_combo.addItems(S7_DTYPES)
        self.dtype_combo.setCurrentText(tag.dtype if tag else "Real")
        self.scale_spin = QDoubleSpinBox()
        self.scale_spin.setRange(-1e9, 1e9)
        self.scale_spin.setDecimals(6)
        self.scale_spin.setValue(tag.scale if tag else 1.0)
        self.offset_spin = QDoubleSpinBox()
        self.offset_spin.setRange(-1e9, 1e9)
        self.offset_spin.setDecimals(6)
        self.offset_spin.setValue(tag.offset if tag else 0.0)
        self.deadband_spin = QDoubleSpinBox()
        self.deadband_spin.setRange(0, 1e9)
        self.deadband_spin.setDecimals(6)
        self.deadband_spin.setValue(tag.deadband if tag else 0.0)
        self.unit_edit = QLineEdit(tag.unit if tag else "")
        self.unit_edit.setPlaceholderText(t("tag.unit_ph"))
        self.unit_edit.setMaxLength(16)
        self.length_spin = QSpinBox()
        self.length_spin.setRange(1, 254)
        self.length_spin.setValue(tag.length if tag else 16)
        self.length_spin.setEnabled(self.dtype_combo.currentText() == "String")
        self.dtype_combo.currentTextChanged.connect(
            lambda text: self.length_spin.setEnabled(text == "String")
        )

        form = QFormLayout()
        form.addRow(t("tag.name"), self.name_edit)
        form.addRow(t("tag.address"), self.addr_edit)
        form.addRow(t("tag.dtype"), self.dtype_combo)
        form.addRow(t("tag.length"), self.length_spin)
        form.addRow(t("tag.scale"), self.scale_spin)
        form.addRow(t("tag.offset"), self.offset_spin)
        form.addRow(t("tag.deadband"), self.deadband_spin)
        form.addRow(t("tag.unit"), self.unit_edit)

        hint = _hint_label(t("tag.hint"))

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton(t("btn.cancel"))
        ok = QPushButton(t("btn.ok"))
        ok.setObjectName("Primary")
        cancel.clicked.connect(self.reject)
        ok.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(ok)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.addLayout(form)
        layout.addWidget(hint)
        layout.addLayout(buttons)

    def accept(self) -> None:
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, t("err.title"), t("tag.err_name"))
            return
        self._result = Tag(
            name=name,
            address=self.addr_edit.text().strip(),
            dtype=self.dtype_combo.currentText(),
            scale=self.scale_spin.value(),
            offset=self.offset_spin.value(),
            unit=self.unit_edit.text().strip(),
            deadband=self.deadband_spin.value(),
            length=self.length_spin.value(),
        )
        super().accept()

    @property
    def tag(self) -> Tag | None:
        return self._result


class TriggerDialog(QDialog):
    def __init__(self, parent=None, trigger: Trigger | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(
            t("trigger.edit_title") if trigger else t("trigger.new_title")
        )
        self.setMinimumWidth(440)
        self._trigger = trigger
        self._result: Trigger | None = None

        self.name_edit = QLineEdit(trigger.name if trigger else "")
        self.name_edit.setPlaceholderText(t("trigger.name_ph"))
        self.addr_edit = QLineEdit(trigger.address if trigger else "")
        self.addr_edit.setPlaceholderText(t("trigger.address_ph"))

        form = QFormLayout()
        form.addRow(t("trigger.name"), self.name_edit)
        form.addRow(t("trigger.address"), self.addr_edit)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton(t("btn.cancel"))
        ok = QPushButton(t("btn.ok"))
        ok.setObjectName("Primary")
        cancel.clicked.connect(self.reject)
        ok.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(ok)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.addLayout(form)
        layout.addWidget(_hint_label(t("trigger.addr_hint")))
        layout.addLayout(buttons)

    def accept(self) -> None:
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, t("err.title"), t("trigger.err_name"))
            return
        address = self.addr_edit.text().strip()
        if not address:
            QMessageBox.warning(self, t("err.title"), t("trigger.err_addr"))
            return
        last_on = ""
        if self._trigger is not None and name == self._trigger.name:
            last_on = self._trigger.last_on
        self._result = Trigger(name, address, last_on=last_on)
        super().accept()

    @property
    def trigger(self) -> Trigger | None:
        return self._result


class _TestThread(QThread):
    done = Signal(bool, str)

    def __init__(self, plc: PlcConfig, parent=None) -> None:
        super().__init__(parent)
        self.plc = plc

    def run(self) -> None:
        ok, msg = PlcWorker.test_connection(self.plc)
        self.done.emit(ok, msg)


class _GsTestThread(QThread):
    done = Signal(bool, str)

    def __init__(self, url: str, token: str, parent=None) -> None:
        super().__init__(parent)
        self.url = url
        self.token = token

    def run(self) -> None:
        ok, msg = gsheet_probe(self.url, self.token)
        self.done.emit(ok, msg)


class PlcDialog(QDialog):
    def __init__(
        self,
        parent=None,
        plc: PlcConfig | None = None,
        existing_names: set[str] | None = None,
        initial_tab: int = 0,
        calendar: str = "jalali",
    ) -> None:
        super().__init__(parent)
        self._plc = plc
        self._existing_names = existing_names or set()
        self._calendar = calendar
        self._result: PlcConfig | None = None
        self._test_thread: _TestThread | None = None
        self._test_abort = False
        self._gs_thread: _GsTestThread | None = None
        self._gs_abort = False
        self.tags: list[Tag] = (
            [Tag.from_dict(tg.to_dict()) for tg in plc.tags] if plc else []
        )
        self.triggers: list[Trigger] = (
            [Trigger.from_dict(tg.to_dict()) for tg in plc.triggers] if plc else []
        )

        self.setWindowTitle(
            t("plc.new_title") if plc is None else t("plc.edit_title", name=plc.name)
        )
        self.resize(720, 700)
        self._build_ui()
        if plc:
            self._load(plc)
        if 0 <= initial_tab < self._tabs.count():
            self._tabs.setCurrentIndex(initial_tab)

    # ------------------------------------------------------------------ build
    def _build_ui(self) -> None:
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(t("plc.name_ph"))

        self.conn_combo = QComboBox()
        for key in (CONN_OPCUA, CONN_S7, CONN_MODBUS, CONN_SIM):
            self.conn_combo.addItem(conn_label(key), key)

        self.stack = QStackedWidget()
        self.stack.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum
        )
        self.stack.addWidget(self._build_opcua_page())
        self.stack.addWidget(self._build_s7_page())
        self.stack.addWidget(self._build_modbus_page())
        self.stack.addWidget(self._build_sim_page())
        self.conn_combo.currentIndexChanged.connect(self.stack.setCurrentIndex)

        conn_form = QFormLayout()
        conn_form.addRow(t("plc.name"), self.name_edit)
        conn_form.addRow(t("plc.conn_type"), self.conn_combo)
        conn_page = QWidget()
        conn_layout = QVBoxLayout(conn_page)
        conn_layout.setContentsMargins(0, 8, 0, 0)
        conn_layout.addLayout(conn_form)
        conn_layout.addWidget(self.stack)
        conn_layout.addWidget(self._build_schedule_group())

        self.enabled_check = QCheckBox(t("plc.enabled"))
        self.enabled_check.setChecked(True)
        self.notify_check = QCheckBox(t("plc.notify"))
        self.notify_check.setChecked(True)
        conn_layout.addWidget(self.enabled_check)
        conn_layout.addWidget(self.notify_check)
        conn_layout.addStretch(1)

        self._tabs = QTabWidget()
        self._tabs.addTab(conn_page, t("tab.conn"))
        self._tabs.addTab(self._build_tags_page(), t("tab.tags"))
        self._tabs.addTab(self._build_triggers_page(), t("tab.triggers"))
        self._tabs.addTab(self._build_storage_page(), t("tab.storage"))

        buttons = QHBoxLayout()
        self.test_btn = QPushButton(t("test.button"))
        self.test_btn.clicked.connect(self._test_connection)
        buttons.addWidget(self.test_btn)
        buttons.addStretch(1)
        cancel = QPushButton(t("btn.cancel"))
        save = QPushButton(t("btn.save"))
        save.setObjectName("Primary")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(save)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.addWidget(self._tabs)
        layout.addLayout(buttons)

    def _build_opcua_page(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        form.setContentsMargins(0, 8, 0, 0)
        self.url_edit = QLineEdit("opc.tcp://192.168.0.1:4840")
        self.sec_combo = QComboBox()
        self.sec_combo.addItems(["None", "Basic256Sha256"])
        self.user_edit = QLineEdit()
        self.pass_edit = QLineEdit()
        self.pass_edit.setEchoMode(QLineEdit.EchoMode.Password)
        hint = _hint_label(t("opcua.hint", certs=CERTS_DIR))
        form.addRow(t("opcua.url"), self.url_edit)
        form.addRow(t("opcua.security"), self.sec_combo)
        form.addRow(t("opcua.user"), self.user_edit)
        form.addRow(t("opcua.pass"), self.pass_edit)
        form.addRow("", hint)
        return page

    def _build_s7_page(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        form.setContentsMargins(0, 8, 0, 0)
        self.s7_model_combo = QComboBox()
        self.s7_model_combo.addItems(S7_MODELS)
        self.s7_host_edit = QLineEdit("192.168.0.1")
        self.s7_rack_spin = QSpinBox()
        self.s7_rack_spin.setRange(0, 7)
        self.s7_slot_spin = QSpinBox()
        self.s7_slot_spin.setRange(0, 31)
        self.s7_slot_spin.setValue(1)
        self.s7_port_spin = QSpinBox()
        self.s7_port_spin.setRange(1, 65535)
        self.s7_port_spin.setValue(102)
        hint = _hint_label(t("s7.hint"))
        form.addRow(t("s7.model"), self.s7_model_combo)
        form.addRow(t("s7.host"), self.s7_host_edit)
        form.addRow(t("s7.rack"), self.s7_rack_spin)
        form.addRow(t("s7.slot"), self.s7_slot_spin)
        form.addRow(t("s7.port"), self.s7_port_spin)
        form.addRow("", hint)
        self.s7_model_combo.currentTextChanged.connect(self._on_s7_model)
        return page

    def _build_modbus_page(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        form.setContentsMargins(0, 8, 0, 0)
        self.modbus_host_edit = QLineEdit("192.168.0.1")
        self.modbus_port_spin = QSpinBox()
        self.modbus_port_spin.setRange(1, 65535)
        self.modbus_port_spin.setValue(502)
        self.modbus_unit_spin = QSpinBox()
        self.modbus_unit_spin.setRange(1, 255)
        self.modbus_unit_spin.setValue(1)
        self.modbus_order_combo = QComboBox()
        for order in MODBUS_ORDERS:
            self.modbus_order_combo.addItem(
                t(f"modbus.order_{order.lower()}"), order
            )
        hint = _hint_label(t("modbus.hint"))
        form.addRow(t("modbus.host"), self.modbus_host_edit)
        form.addRow(t("modbus.port"), self.modbus_port_spin)
        form.addRow(t("modbus.unit"), self.modbus_unit_spin)
        form.addRow(t("modbus.order"), self.modbus_order_combo)
        form.addRow(hint)
        return page

    def _build_sim_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.addWidget(_hint_label(t("sim.hint")))
        layout.addStretch(1)
        return page

    def _build_schedule_group(self) -> QWidget:
        group = QGroupBox(t("sched.group"))
        layout = QVBoxLayout(group)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem(t("sched.seconds"), "seconds")
        self.mode_combo.addItem(t("sched.minutes"), "minutes")
        self.mode_combo.addItem(t("sched.hours"), "hours")
        self.mode_combo.addItem(t("sched.days"), "days")
        self.mode_combo.addItem(t("sched.monthly"), "monthly")
        self.mode_combo.currentIndexChanged.connect(self._on_sched_mode)

        self.value_spin = QDoubleSpinBox()
        self.value_spin.setRange(0.1, 86400)
        self.value_spin.setDecimals(1)
        self.value_spin.setValue(5.0)
        self.value_row = QWidget()
        value_layout = QHBoxLayout(self.value_row)
        value_layout.setContentsMargins(0, 0, 0, 0)
        value_layout.addWidget(QLabel(t("sched.every")))
        value_layout.addWidget(self.value_spin, 1)
        value_layout.addStretch(1)

        self.day_spin = QSpinBox()
        self.day_spin.setRange(1, 31)
        self.day_spin.setValue(1)
        self.time_edit = QTimeEdit(QTime(8, 0))
        self.time_edit.setDisplayFormat("HH:mm")
        self.month_row = QWidget()
        month_layout = QHBoxLayout(self.month_row)
        month_layout.setContentsMargins(0, 0, 0, 0)
        month_layout.addWidget(QLabel(t("sched.day")))
        month_layout.addWidget(self.day_spin)
        month_layout.addSpacing(12)
        month_layout.addWidget(QLabel(t("sched.time")))
        month_layout.addWidget(self.time_edit)
        month_layout.addStretch(1)

        self.sched_note = _hint_label(t("sched.note"))

        self.timeout_spin = QDoubleSpinBox()
        self.timeout_spin.setRange(1, 120)
        self.timeout_spin.setDecimals(0)
        self.timeout_spin.setValue(5)
        self.timeout_spin.setSuffix(t("suffix.s"))
        self.retry_spin = QDoubleSpinBox()
        self.retry_spin.setRange(2, 3600)
        self.retry_spin.setDecimals(0)
        self.retry_spin.setValue(15)
        self.retry_spin.setSuffix(t("suffix.s"))

        form = QFormLayout()
        form.addRow(t("sched.label"), self.mode_combo)
        form.addRow(self.value_row)
        form.addRow(self.month_row)
        form.addRow(t("timeout.label"), self.timeout_spin)
        form.addRow(t("retry.label"), self.retry_spin)

        layout.addLayout(form)
        layout.addWidget(self.sched_note)
        self._on_sched_mode()
        return group

    def _build_tags_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 8, 0, 0)

        self.tags_table = QTableWidget(0, 6)
        self.tags_table.setHorizontalHeaderLabels(
            [
                t("tags.name"),
                t("tags.address"),
                t("tags.dtype"),
                t("tags.unit"),
                t("tags.scale"),
                t("tags.deadband"),
            ]
        )
        hdr = self.tags_table.horizontalHeader()
        for col in range(6):
            hdr.setSectionResizeMode(col, QHeaderView.ResizeMode.Interactive)
        hdr.setStretchLastSection(False)
        for col, width in enumerate((140, 170, 65, 55, 95, 70)):
            self.tags_table.setColumnWidth(col, width)
        self.tags_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tags_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tags_table.doubleClicked.connect(self._edit_tag)

        btn_row = QHBoxLayout()
        add_btn = QPushButton(t("tags.add"))
        add_btn.setObjectName("Primary")
        edit_btn = QPushButton(t("tags.edit"))
        del_btn = QPushButton(t("tags.del"))
        del_btn.setObjectName("Danger")
        add_btn.clicked.connect(self._add_tag)
        edit_btn.clicked.connect(self._edit_tag)
        del_btn.clicked.connect(self._remove_tag)
        btn_row.addWidget(add_btn)
        btn_row.addWidget(edit_btn)
        btn_row.addWidget(del_btn)
        btn_row.addStretch(1)

        hint = _hint_label(t("tags.hint"))

        layout.addWidget(self.tags_table)
        layout.addLayout(btn_row)
        layout.addWidget(hint)
        return page

    def _build_triggers_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)

        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel(t("trigger.mode")))
        self.trigger_mode_combo = QComboBox()
        self.trigger_mode_combo.addItem(t("trigger.mode_any"), "any")
        self.trigger_mode_combo.addItem(t("trigger.mode_all"), "all")
        self.trigger_mode_combo.addItem(t("trigger.mode_on_any"), "on_any")
        self.trigger_mode_combo.addItem(t("trigger.mode_on_all"), "on_all")
        self.trigger_mode_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.trigger_mode_combo.setMinimumContentsLength(18)
        mode_row.addWidget(self.trigger_mode_combo, 1)
        layout.addLayout(mode_row)

        self.triggers_table = QTableWidget(0, 3)
        self.triggers_table.setHorizontalHeaderLabels(
            [t("tags.name"), t("tags.address"), t("trigger.last_on")]
        )
        hdr = self.triggers_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        self.triggers_table.setColumnWidth(0, 170)
        self.triggers_table.setColumnWidth(2, 160)
        self.triggers_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.triggers_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.triggers_table.doubleClicked.connect(self._edit_trigger)
        layout.addWidget(self.triggers_table, 1)

        btn_row = QHBoxLayout()
        add_btn = QPushButton(t("trigger.add"))
        add_btn.setObjectName("Primary")
        edit_btn = QPushButton(t("trigger.edit"))
        del_btn = QPushButton(t("trigger.del"))
        del_btn.setObjectName("Danger")
        add_btn.clicked.connect(self._add_trigger)
        edit_btn.clicked.connect(self._edit_trigger)
        del_btn.clicked.connect(self._remove_trigger)
        btn_row.addWidget(add_btn)
        btn_row.addWidget(edit_btn)
        btn_row.addWidget(del_btn)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)
        layout.addWidget(_hint_label(t("trigger.hint")))
        return page

    def _format_last_on(self, value: str) -> str:
        if not value:
            return "—"
        try:
            dt = datetime.fromisoformat(value)
        except ValueError:
            return "—"
        return format_datetime(dt, self._calendar)

    def _refresh_triggers(self) -> None:
        self.triggers_table.setRowCount(len(self.triggers))
        for i, trigger in enumerate(self.triggers):
            self.triggers_table.setItem(i, 0, QTableWidgetItem(trigger.name))
            self.triggers_table.setItem(i, 1, QTableWidgetItem(trigger.address))
            self.triggers_table.setItem(
                i, 2, QTableWidgetItem(self._format_last_on(trigger.last_on))
            )

    def _add_trigger(self) -> None:
        dlg = TriggerDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.trigger:
            if any(tg.name == dlg.trigger.name for tg in self.triggers):
                QMessageBox.warning(self, t("err.title"), t("trigger.err_dup"))
                return
            self.triggers.append(dlg.trigger)
            self._refresh_triggers()

    def _edit_trigger(self) -> None:
        row = self.triggers_table.currentRow()
        if row < 0 or row >= len(self.triggers):
            return
        dlg = TriggerDialog(self, self.triggers[row])
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.trigger:
            if any(
                i != row and tg.name == dlg.trigger.name
                for i, tg in enumerate(self.triggers)
            ):
                QMessageBox.warning(self, t("err.title"), t("trigger.err_dup"))
                return
            self.triggers[row] = dlg.trigger
            self._refresh_triggers()

    def _remove_trigger(self) -> None:
        row = self.triggers_table.currentRow()
        if 0 <= row < len(self.triggers):
            self.triggers.pop(row)
            self._refresh_triggers()

    def _build_storage_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 8, 0, 0)
        form = QFormLayout()

        self.storage_mode_combo = QComboBox()
        self.storage_mode_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.storage_mode_combo.setMinimumContentsLength(12)
        for key in ("monthly", "daily", "single"):
            self.storage_mode_combo.addItem(storage_label(key), key)

        self.max_rows_spin = QSpinBox()
        self.max_rows_spin.setRange(0, 1000000)
        self.max_rows_spin.setSingleStep(1000)
        self.max_rows_spin.setValue(50000)
        self.max_rows_spin.setSpecialValueText(t("storage.unlimited"))

        self.max_size_spin = QSpinBox()
        self.max_size_spin.setRange(0, 2048)
        self.max_size_spin.setValue(20)
        self.max_size_spin.setSuffix(" MB")
        self.max_size_spin.setSpecialValueText(t("storage.unlimited"))

        folder_row = QHBoxLayout()
        self.folder_edit = QLineEdit()
        self.folder_edit.setPlaceholderText(t("storage.folder_ph"))
        browse = QPushButton(t("btn.browse"))
        browse.clicked.connect(self._browse_folder)
        folder_row.addWidget(self.folder_edit)
        folder_row.addWidget(browse)

        self.ms_check = QCheckBox(t("storage.ms"))

        self.pattern_edit = QLineEdit()
        self.pattern_edit.setPlaceholderText(t("storage.pattern_ph"))

        form.addRow(t("storage.mode"), self.storage_mode_combo)
        form.addRow(t("storage.max_rows"), self.max_rows_spin)
        form.addRow(t("storage.max_size"), self.max_size_spin)
        form.addRow(t("storage.folder"), folder_row)
        form.addRow(t("storage.pattern"), self.pattern_edit)
        form.addRow(self.ms_check)

        hint = _hint_label(t("storage.hint"))
        pattern_hint = _hint_label(t("storage.pattern_hint"))

        layout.addLayout(form)
        layout.addWidget(pattern_hint)
        layout.addWidget(hint)
        layout.addWidget(self._build_gsheet_group())
        layout.addStretch(1)
        return page

    def _build_gsheet_group(self) -> QWidget:
        group = QGroupBox(t("gsheet.group"))
        layout = QVBoxLayout(group)
        form = QFormLayout()
        self.gsheet_url_edit = QLineEdit()
        self.gsheet_url_edit.setPlaceholderText(t("gsheet.url_ph"))
        self.gsheet_token_edit = QLineEdit()
        self.gsheet_token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.gsheet_max_spin = QSpinBox()
        self.gsheet_max_spin.setRange(0, 1000000)
        self.gsheet_max_spin.setSingleStep(1000)
        self.gsheet_max_spin.setValue(0)
        self.gsheet_max_spin.setSpecialValueText(t("storage.unlimited"))
        self.gsheet_max_spin.setToolTip(t("gsheet.max_rows_hint"))
        self.gsheet_test_btn = QPushButton(t("gsheet.test"))
        self.gsheet_test_btn.clicked.connect(self._test_gsheet)
        url_row = QHBoxLayout()
        url_row.addWidget(self.gsheet_url_edit, 1)
        url_row.addWidget(self.gsheet_test_btn)
        form.addRow(t("gsheet.url"), url_row)
        form.addRow(t("gsheet.token"), self.gsheet_token_edit)
        form.addRow(t("gsheet.max_rows"), self.gsheet_max_spin)
        layout.addLayout(form)
        layout.addWidget(_hint_label(t("gsheet.hint")))
        return group

    # ------------------------------------------------------------------- load
    def _load(self, plc: PlcConfig) -> None:
        self.name_edit.setText(plc.name)
        idx = self.conn_combo.findData(plc.conn_type)
        self.conn_combo.setCurrentIndex(max(0, idx))
        self.stack.setCurrentIndex(max(0, idx))
        self.timeout_spin.setValue(plc.timeout_s)
        self.retry_spin.setValue(plc.retry_s)
        self.enabled_check.setChecked(plc.enabled)
        self.notify_check.setChecked(plc.notify_disconnect)
        self.url_edit.setText(plc.opcua_url)
        si = self.sec_combo.findText(plc.opcua_security)
        self.sec_combo.setCurrentIndex(max(0, si))
        self.user_edit.setText(plc.opcua_user)
        self.pass_edit.setText(plc.opcua_password)
        mi = self.s7_model_combo.findText(plc.s7_model)
        self.s7_model_combo.setCurrentIndex(max(0, mi))
        self.s7_host_edit.setText(plc.s7_host)
        self.s7_rack_spin.setValue(plc.s7_rack)
        self.s7_slot_spin.setValue(plc.s7_slot)
        self.s7_port_spin.setValue(plc.s7_port)
        self.modbus_host_edit.setText(plc.modbus_host)
        self.modbus_port_spin.setValue(plc.modbus_port)
        self.modbus_unit_spin.setValue(plc.modbus_unit)
        oi = self.modbus_order_combo.findData(plc.modbus_order)
        self.modbus_order_combo.setCurrentIndex(max(0, oi))

        sched = plc.schedule
        self.mode_combo.setCurrentIndex(max(0, self.mode_combo.findData(sched.mode)))
        self.value_spin.setValue(sched.value)
        self.day_spin.setValue(sched.month_day)
        time = QTime.fromString(sched.month_time, "HH:mm")
        if time.isValid():
            self.time_edit.setTime(time)

        self.storage_mode_combo.setCurrentIndex(
            max(0, self.storage_mode_combo.findData(plc.storage.mode))
        )
        self.max_rows_spin.setValue(plc.storage.max_rows)
        self.max_size_spin.setValue(plc.storage.max_size_mb)
        self.folder_edit.setText(plc.storage.folder)
        self.pattern_edit.setText(plc.storage.file_pattern)
        self.ms_check.setChecked(plc.storage.timestamp_ms)
        self.gsheet_url_edit.setText(plc.storage.gsheet_url)
        self.gsheet_token_edit.setText(plc.storage.gsheet_token)
        self.gsheet_max_spin.setValue(plc.storage.gsheet_max_rows)
        mode_index = self.trigger_mode_combo.findData(plc.trigger_mode)
        self.trigger_mode_combo.setCurrentIndex(max(0, mode_index))
        self._refresh_tags()
        self._refresh_triggers()

    def _refresh_tags(self) -> None:
        self.tags_table.setRowCount(len(self.tags))
        for i, tag in enumerate(self.tags):
            scale_text = ""
            if tag.scale != 1.0 or tag.offset != 0.0:
                scale_text = f"×{tag.scale:g} {tag.offset:+g}"
            self.tags_table.setItem(i, 0, QTableWidgetItem(tag.name))
            self.tags_table.setItem(i, 1, QTableWidgetItem(tag.address))
            dtype_text = (
                f"{tag.dtype} ({tag.length})" if tag.dtype == "String" else tag.dtype
            )
            self.tags_table.setItem(i, 2, QTableWidgetItem(dtype_text))
            self.tags_table.setItem(i, 3, QTableWidgetItem(tag.unit))
            self.tags_table.setItem(i, 4, QTableWidgetItem(scale_text))
            deadband_text = f"{tag.deadband:g}" if tag.deadband > 0 else ""
            self.tags_table.setItem(i, 5, QTableWidgetItem(deadband_text))

    # ----------------------------------------------------------------- actions
    def _on_s7_model(self, model: str) -> None:
        if model == "S7-300":
            self.s7_slot_spin.setValue(2)
        else:
            self.s7_slot_spin.setValue(1)

    def _on_sched_mode(self) -> None:
        mode = self.mode_combo.currentData() or "seconds"
        monthly = mode == "monthly"
        self.value_row.setVisible(not monthly)
        self.month_row.setVisible(monthly)
        self.sched_note.setVisible(monthly)
        if monthly:
            return
        ranges = {
            "seconds": (0.1, 86400.0, 1),
            "minutes": (1.0, 1440.0, 0),
            "hours": (1.0, 720.0, 0),
            "days": (1.0, 365.0, 0),
        }
        suffixes = {
            "seconds": t("suffix.s"),
            "minutes": t("suffix.min"),
            "hours": t("suffix.h"),
            "days": t("suffix.d"),
        }
        low, high, decimals = ranges[mode]
        self.value_spin.setDecimals(decimals)
        self.value_spin.setRange(low, high)
        self.value_spin.setSingleStep(0.1 if mode == "seconds" else 1.0)
        self.value_spin.setSuffix(suffixes[mode])

    def _add_tag(self) -> None:
        dlg = TagDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.tag:
            if any(tg.name == dlg.tag.name for tg in self.tags):
                QMessageBox.warning(self, t("err.title"), t("tag.err_dup"))
                return
            self.tags.append(dlg.tag)
            self._refresh_tags()

    def _edit_tag(self) -> None:
        row = self.tags_table.currentRow()
        if row < 0 or row >= len(self.tags):
            return
        dlg = TagDialog(self, self.tags[row])
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.tag:
            if any(i != row and tg.name == dlg.tag.name for i, tg in enumerate(self.tags)):
                QMessageBox.warning(self, t("err.title"), t("tag.err_dup"))
                return
            self.tags[row] = dlg.tag
            self._refresh_tags()

    def _remove_tag(self) -> None:
        row = self.tags_table.currentRow()
        if 0 <= row < len(self.tags):
            self.tags.pop(row)
            self._refresh_tags()

    def _browse_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, t("settings.select_storage"))
        if path:
            self.folder_edit.setText(path)

    # -------------------------------------------------------------------- test
    def _collect(self) -> PlcConfig:
        plc = (
            PlcConfig.from_dict(self._plc.to_dict())
            if self._plc
            else PlcConfig(id=uuid.uuid4().hex, name="PLC")
        )
        plc.name = self.name_edit.text().strip() or "PLC"
        plc.conn_type = self.conn_combo.currentData()
        mode = self.mode_combo.currentData() or "seconds"
        plc.schedule = Schedule(
            mode=mode,
            value=self.value_spin.value() if mode != "monthly" else 1.0,
            month_day=self.day_spin.value(),
            month_time=self.time_edit.time().toString("HH:mm"),
        )
        plc.timeout_s = self.timeout_spin.value()
        plc.retry_s = self.retry_spin.value()
        plc.enabled = self.enabled_check.isChecked()
        plc.notify_disconnect = self.notify_check.isChecked()
        plc.opcua_url = self.url_edit.text().strip()
        plc.opcua_security = self.sec_combo.currentText()
        plc.opcua_user = self.user_edit.text().strip()
        plc.opcua_password = self.pass_edit.text()
        plc.s7_model = self.s7_model_combo.currentText()
        plc.s7_host = self.s7_host_edit.text().strip()
        plc.s7_rack = self.s7_rack_spin.value()
        plc.s7_slot = self.s7_slot_spin.value()
        plc.s7_port = self.s7_port_spin.value()
        plc.modbus_host = self.modbus_host_edit.text().strip()
        plc.modbus_port = self.modbus_port_spin.value()
        plc.modbus_unit = self.modbus_unit_spin.value()
        plc.modbus_order = self.modbus_order_combo.currentData() or "ABCD"
        plc.storage = StorageConfig(
            mode=self.storage_mode_combo.currentData(),
            max_rows=self.max_rows_spin.value(),
            max_size_mb=self.max_size_spin.value(),
            folder=self.folder_edit.text().strip(),
            timestamp_ms=self.ms_check.isChecked(),
            file_pattern=self.pattern_edit.text().strip(),
            gsheet_url=self.gsheet_url_edit.text().strip(),
            gsheet_token=self.gsheet_token_edit.text(),
            gsheet_max_rows=self.gsheet_max_spin.value(),
        )
        plc.tags = [Tag.from_dict(tg.to_dict()) for tg in self.tags]
        plc.triggers = [Trigger.from_dict(tg.to_dict()) for tg in self.triggers]
        plc.trigger_mode = self.trigger_mode_combo.currentData() or "any"
        return plc

    def _test_connection(self) -> None:
        if self._test_thread is not None and self._test_thread.isRunning():
            return
        self._test_abort = False
        self.test_btn.setEnabled(False)
        self.test_btn.setText(t("test.running"))
        thread = _TestThread(self._collect())
        thread.done.connect(self._on_test_done)
        thread.finished.connect(lambda th=thread: self._on_test_finished(th))
        self._test_thread = thread
        thread.start()

    def _on_test_done(self, ok: bool, msg: str) -> None:
        if self._test_abort:
            return
        self.test_btn.setEnabled(True)
        self.test_btn.setText(t("test.button"))
        if ok:
            QMessageBox.information(self, t("test.title"), msg)
        else:
            QMessageBox.warning(self, t("test.title"), t("test.fail", msg=msg))

    def _on_test_finished(self, thread: _TestThread) -> None:
        if self._test_thread is thread:
            self._test_thread = None
        thread.deleteLater()

    def _wait_test_thread(self) -> None:
        thread = self._test_thread
        if thread is None:
            return
        self._test_abort = True
        try:
            if thread.isRunning():
                thread.wait(20000)
        except RuntimeError:
            pass

    def _test_gsheet(self) -> None:
        if self._gs_thread is not None and self._gs_thread.isRunning():
            return
        url = self.gsheet_url_edit.text().strip()
        if not url:
            QMessageBox.warning(self, t("err.title"), t("gsheet.test_no_url"))
            return
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.netloc:
            QMessageBox.warning(self, t("err.title"), t("err.gsheet_url"))
            return
        if parts.path.rstrip("/").endswith("/dev"):
            QMessageBox.warning(self, t("err.title"), t("gsheet.err_dev"))
            return
        self._gs_abort = False
        self.gsheet_test_btn.setEnabled(False)
        self.gsheet_test_btn.setText(t("gsheet.testing"))
        thread = _GsTestThread(url, self.gsheet_token_edit.text())
        thread.done.connect(self._on_gs_test_done)
        thread.finished.connect(lambda th=thread: self._on_gs_test_finished(th))
        self._gs_thread = thread
        thread.start()

    def _on_gs_test_done(self, ok: bool, msg: str) -> None:
        if self._gs_abort:
            return
        self.gsheet_test_btn.setEnabled(True)
        self.gsheet_test_btn.setText(t("gsheet.test"))
        if ok:
            if msg:
                QMessageBox.warning(self, t("gsheet.group"), msg)
            else:
                QMessageBox.information(self, t("gsheet.group"), t("gsheet.test_ok"))
        else:
            QMessageBox.warning(
                self, t("gsheet.group"), t("gsheet.test_fail", exc=msg)
            )

    def _on_gs_test_finished(self, thread: _GsTestThread) -> None:
        if self._gs_thread is thread:
            self._gs_thread = None
        thread.deleteLater()

    def _wait_gs_thread(self) -> None:
        thread = self._gs_thread
        if thread is None:
            return
        self._gs_abort = True
        try:
            if thread.isRunning():
                thread.wait(20000)
        except RuntimeError:
            pass

    def reject(self) -> None:
        self._wait_test_thread()
        self._wait_gs_thread()
        super().reject()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._wait_test_thread()
        self._wait_gs_thread()
        super().closeEvent(event)

    # ------------------------------------------------------------------ accept
    def accept(self) -> None:
        self._wait_test_thread()
        self._wait_gs_thread()
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, t("err.title"), t("err.name"))
            return
        if name.lower() in {n.lower() for n in self._existing_names}:
            QMessageBox.warning(self, t("err.title"), t("err.name_dup"))
            return
        conn = self.conn_combo.currentData()
        if conn != CONN_SIM:
            if not self.tags:
                QMessageBox.warning(self, t("err.title"), t("err.tags"))
                return
            for tag in self.tags:
                if not tag.address.strip():
                    QMessageBox.warning(
                        self, t("err.title"), t("err.tag_addr", name=tag.name)
                    )
                    return
        if conn == CONN_OPCUA and not self.url_edit.text().strip():
            QMessageBox.warning(self, t("err.title"), t("err.url"))
            return
        if conn == CONN_S7 and not self.s7_host_edit.text().strip():
            QMessageBox.warning(self, t("err.title"), t("err.ip"))
            return
        if conn == CONN_MODBUS and not self.modbus_host_edit.text().strip():
            QMessageBox.warning(self, t("err.title"), t("err.ip"))
            return
        if conn in (CONN_S7, CONN_MODBUS):
            for trigger in self.triggers:
                try:
                    if conn == CONN_S7:
                        spec = parse_s7_address(trigger.address)
                        if spec["kind"] != "X":
                            QMessageBox.warning(
                                self,
                                t("err.title"),
                                t("err.trigger_bit", addr=trigger.address),
                            )
                            return
                    else:
                        parse_modbus_address(trigger.address)
                except ValueError as exc:
                    QMessageBox.warning(
                        self,
                        t("err.title"),
                        t("err.trigger_addr", name=trigger.name, exc=exc),
                    )
                    return
        gsheet_url = self.gsheet_url_edit.text().strip()
        if gsheet_url:
            parts = urlsplit(gsheet_url)
            if parts.scheme != "https" or not parts.netloc:
                QMessageBox.warning(self, t("err.title"), t("err.gsheet_url"))
                return
            if parts.path.rstrip("/").endswith("/dev"):
                QMessageBox.warning(self, t("err.title"), t("gsheet.err_dev"))
                return
        self._result = self._collect()
        super().accept()

    @property
    def plc(self) -> PlcConfig | None:
        return self._result


class SettingsDialog(QDialog):
    def __init__(
        self,
        parent=None,
        settings: Settings | None = None,
        store: Store | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("settings.title"))
        self.resize(660, 760)
        self.setMinimumWidth(620)
        self._settings = settings or Settings()
        self._store = store
        self._result: Settings | None = None
        self._pending_restore: tuple[Settings, list[PlcConfig]] | None = None
        self.restored = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(8)

        form = QFormLayout()
        self.root_edit = QLineEdit(self._settings.data_root)
        browse = QPushButton(t("btn.browse"))
        browse.clicked.connect(self._browse)
        open_btn = QPushButton(t("btn.open"))
        open_btn.clicked.connect(self._open_folder)
        row = QHBoxLayout()
        row.addWidget(self.root_edit)
        row.addWidget(browse)
        row.addWidget(open_btn)
        form.addRow(t("settings.data_root"), row)

        self.flush_spin = QSpinBox()
        self.flush_spin.setRange(5, 600)
        self.flush_spin.setValue(self._settings.flush_interval_s)
        self.flush_spin.setSuffix(t("suffix.s"))
        form.addRow(t("settings.flush"), self.flush_spin)

        self.lang_combo = QComboBox()
        self.lang_combo.addItem("English", "en")
        self.lang_combo.addItem("فارسی", "fa")
        self.lang_combo.setCurrentIndex(
            0 if self._settings.language != "fa" else 1
        )
        form.addRow(t("settings.language"), self.lang_combo)

        self.cal_combo = QComboBox()
        for key in ("jalali", "gregorian", "hijri"):
            self.cal_combo.addItem(t(f"settings.cal_{key}"), key)
        self.cal_combo.setCurrentIndex(
            max(0, self.cal_combo.findData(self._settings.calendar))
        )
        form.addRow(t("settings.calendar"), self.cal_combo)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem(t("settings.theme_light"), "light")
        self.theme_combo.addItem(t("settings.theme_dark"), "dark")
        self.theme_combo.setCurrentIndex(
            0 if self._settings.theme != "dark" else 1
        )
        form.addRow(t("settings.theme"), self.theme_combo)

        layout.addLayout(form)
        layout.addWidget(_hint_label(t("settings.language_hint")))
        layout.addWidget(_hint_label(t("settings.calendar_hint")))

        self.autostart_check = QCheckBox(t("settings.autostart"))
        self.autostart_check.setChecked(self._settings.autostart)
        self.autostart_min_check = QCheckBox(t("settings.autostart_min"))
        self.autostart_min_check.setChecked(self._settings.autostart_minimized)
        self.autostart_check.toggled.connect(self.autostart_min_check.setEnabled)
        self.autostart_min_check.setEnabled(self._settings.autostart)
        self.prevent_sleep_check = QCheckBox(t("settings.prevent_sleep"))
        self.prevent_sleep_check.setChecked(self._settings.prevent_sleep)
        self.notify_check = QCheckBox(t("settings.notify"))
        self.notify_check.setChecked(self._settings.notifications)
        self.update_check = QCheckBox(t("settings.check_updates"))
        self.update_check.setChecked(self._settings.check_updates)
        layout.addWidget(self.autostart_check)
        layout.addWidget(self.autostart_min_check)
        layout.addWidget(self.prevent_sleep_check)
        layout.addWidget(self.notify_check)
        layout.addWidget(self.update_check)

        layout.addWidget(self._build_backup_group())
        layout.addWidget(self._build_service_group())
        layout.addWidget(_hint_label(t("settings.hint")))

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton(t("btn.cancel"))
        save = QPushButton(t("btn.save"))
        save.setObjectName("Primary")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

        self._refresh_service_status()

    def _build_backup_group(self) -> QWidget:
        group = QGroupBox(t("backup.group"))
        layout = QVBoxLayout(group)
        row = QHBoxLayout()
        self.backup_btn = QPushButton(t("backup.do"))
        self.restore_btn = QPushButton(t("backup.restore"))
        self.backup_btn.clicked.connect(self._backup)
        self.restore_btn.clicked.connect(self._restore)
        enabled = self._store is not None
        self.backup_btn.setEnabled(enabled)
        self.restore_btn.setEnabled(enabled)
        row.addWidget(self.backup_btn)
        row.addWidget(self.restore_btn)
        row.addStretch(1)
        layout.addLayout(row)
        layout.addWidget(_hint_label(t("backup.hint")))
        return group

    def _build_service_group(self) -> QWidget:
        group = QGroupBox(t("service.group"))
        layout = QVBoxLayout(group)
        self.service_status = QLabel("—")
        self.service_status.setObjectName("Hint")
        layout.addWidget(self.service_status)
        row = QHBoxLayout()
        self.service_install_btn = QPushButton(t("service.install"))
        self.service_start_btn = QPushButton(t("service.start"))
        self.service_stop_btn = QPushButton(t("service.stop"))
        self.service_remove_btn = QPushButton(t("service.remove"))
        self.service_remove_btn.setObjectName("Danger")
        self.service_install_btn.clicked.connect(
            lambda: self._service_action("install")
        )
        self.service_start_btn.clicked.connect(lambda: self._service_action("start"))
        self.service_stop_btn.clicked.connect(lambda: self._service_action("stop"))
        self.service_remove_btn.clicked.connect(
            lambda: self._service_action("remove")
        )
        for button in (
            self.service_install_btn,
            self.service_start_btn,
            self.service_stop_btn,
            self.service_remove_btn,
        ):
            row.addWidget(button)
        row.addStretch(1)
        layout.addLayout(row)
        layout.addWidget(_hint_label(t("service.hint")))
        return group

    def _refresh_service_status(self) -> None:
        if not winservice.available():
            self.service_status.setText(t("service.unavailable"))
            for button in (
                self.service_install_btn,
                self.service_start_btn,
                self.service_stop_btn,
                self.service_remove_btn,
            ):
                button.setEnabled(False)
            return
        state = winservice.status()
        text = {
            "running": t("service.running"),
            "stopped": t("service.stopped"),
            "pending": t("service.pending"),
        }.get(state, t("service.not_installed"))
        self.service_status.setText(f"{t('service.status')} {text}")
        self.service_start_btn.setEnabled(state in ("stopped", None))
        self.service_stop_btn.setEnabled(state in ("running", "pending"))
        self.service_remove_btn.setEnabled(state in ("stopped", None))
        self.service_install_btn.setEnabled(state != "running")

    def _service_action(self, action: str) -> None:
        func = getattr(winservice, action)
        ok, message = func()
        if not ok:
            QMessageBox.warning(
                self, t("service.group"), t("service.error", msg=message)
            )
        self._refresh_service_status()

    def _backup(self) -> None:
        if self._store is None:
            return
        name = t(
            "backup.default_name", date=datetime.now().strftime("%Y%m%d-%H%M")
        )
        path, _ = QFileDialog.getSaveFileName(
            self,
            t("backup.save_title"),
            str(Path.home() / name),
            "ZIP (*.zip)",
        )
        if not path:
            return
        try:
            self._store.export_backup(path, settings=self._collect_settings())
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(
                self, t("backup.group"), t("backup.failed", exc=exc)
            )
            return
        QMessageBox.information(
            self, t("backup.group"), t("backup.done", path=path)
        )

    def _restore(self) -> None:
        if self._store is None:
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            t("backup.open_title"),
            str(Path.home()),
            "ZIP (*.zip);;All files (*)",
        )
        if not path:
            return
        if (
            QMessageBox.question(
                self, t("backup.restore"), t("backup.confirm")
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        try:
            settings, plcs = Store.read_backup(path)
        except ValueError as exc:
            QMessageBox.critical(
                self, t("backup.group"), t("backup.failed", exc=exc)
            )
            return
        self._pending_restore = (settings, plcs)
        self._settings = settings
        self._apply_settings_to_widgets(settings)
        QMessageBox.information(
            self, t("backup.group"), t("backup.restored")
        )

    def _apply_settings_to_widgets(self, settings: Settings) -> None:
        self.root_edit.setText(settings.data_root)
        self.flush_spin.setValue(settings.flush_interval_s)
        self.lang_combo.setCurrentIndex(0 if settings.language != "fa" else 1)
        self.cal_combo.setCurrentIndex(
            max(0, self.cal_combo.findData(settings.calendar))
        )
        self.theme_combo.setCurrentIndex(0 if settings.theme != "dark" else 1)
        self.autostart_check.setChecked(settings.autostart)
        self.autostart_min_check.setChecked(settings.autostart_minimized)
        self.autostart_min_check.setEnabled(settings.autostart)
        self.prevent_sleep_check.setChecked(settings.prevent_sleep)
        self.notify_check.setChecked(settings.notifications)

    def _browse(self) -> None:
        path = QFileDialog.getExistingDirectory(self, t("settings.select_folder"))
        if path:
            self.root_edit.setText(path)

    def _open_folder(self) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        folder = Path(self.root_edit.text().strip())
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def _collect_settings(self) -> Settings:
        return Settings(
            data_root=self.root_edit.text().strip(),
            autostart=self.autostart_check.isChecked(),
            autostart_minimized=self.autostart_min_check.isChecked(),
            notifications=self.notify_check.isChecked(),
            flush_interval_s=self.flush_spin.value(),
            language=self.lang_combo.currentData(),
            theme=self.theme_combo.currentData(),
            calendar=self.cal_combo.currentData(),
            prevent_sleep=self.prevent_sleep_check.isChecked(),
            check_updates=self.update_check.isChecked(),
            column_widths=self._settings.column_widths,
        )

    def accept(self) -> None:
        if not self.root_edit.text().strip():
            QMessageBox.warning(self, t("err.title"), t("settings.err_root"))
            return
        self._result = self._collect_settings()
        if self._pending_restore is not None and self._store is not None:
            self._store.apply_backup(self._result, self._pending_restore[1])
            self.restored = True
        super().accept()

    @property
    def settings(self) -> Settings | None:
        return self._result
