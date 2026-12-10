from __future__ import annotations

import threading
import time
from datetime import datetime
from pathlib import Path

from .i18n import set_language, t
from .power import prevent_sleep

try:  # pywin32 is optional at runtime (not needed for the GUI)
    import servicemanager
    import win32event
    import win32service
    import win32serviceutil

    SERVICE_AVAILABLE = True
except ImportError:  # pragma: no cover
    SERVICE_AVAILABLE = False

SERVICE_NAME = "PLCLoggerService"
SERVICE_DISPLAY = "PLC Logger"
SERVICE_DESCRIPTION = "Scheduled PLC data collection into Excel (OPC UA / S7 / Modbus)."

_ENGINE_LOCK = threading.Lock()


def _append_log(line: str) -> None:
    from .store import APP_DIR

    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with (APP_DIR / "service.log").open("a", encoding="utf-8") as handle:
            handle.write(f"[{stamp}] {line}\n")
    except OSError:
        pass


def run_engine(stop_event: threading.Event) -> None:
    from PySide6.QtCore import QCoreApplication

    from .history_db import HistoryDB
    from .store import DB_PATH, Store
    from .worker import PlcWorker

    app = QCoreApplication.instance() or QCoreApplication([])
    store = Store.load()
    set_language(store.settings.language)
    if store.settings.prevent_sleep:
        prevent_sleep(True)
    db = HistoryDB(DB_PATH)
    db.add("", "PLC Logger", "info", "app", t("service.started_db"))
    _append_log(t("service.started_db"))

    data_root = store.settings.data_root
    flush = float(store.settings.flush_interval_s)
    workers: dict[str, PlcWorker] = {}

    def make_events(name: str):
        def on_event(_pid: str, level: str, category: str, message: str) -> None:
            db.add(_pid, name, level, category, message)
            _append_log(f"[{level}] [{category}] {name}: {message}")

        return on_event

    for plc in store.plcs:
        if not plc.enabled:
            continue
        worker = PlcWorker(
            plc, data_root, flush, calendar=store.settings.calendar
        )
        worker.eventLogged.connect(make_events(plc.name))
        worker.statusChanged.connect(
            lambda _pid, state, detail, name=plc.name: _append_log(
                f"[{state}] {name} {detail}".strip()
            )
        )
        worker.finished.connect(
            lambda name=plc.name: _append_log(f"[stopped] {name}")
        )
        workers[plc.id] = worker
        worker.start()

    _append_log(t("service.running", n=len(workers)))
    try:
        while not stop_event.wait(1.0):
            if app is not None:
                app.processEvents()
    finally:
        for worker in workers.values():
            worker.stop()
        for worker in workers.values():
            worker.wait(10000)
        db.add("", "PLC Logger", "info", "app", t("service.stopped_db"))
        _append_log(t("service.stopped_db"))
        db.close()
        prevent_sleep(False)


if SERVICE_AVAILABLE:

    class PlcLoggerService(win32serviceutil.ServiceFramework):
        _svc_name_ = SERVICE_NAME
        _svc_display_name_ = SERVICE_DISPLAY
        _svc_description_ = SERVICE_DESCRIPTION

        def __init__(self, args):
            super().__init__(args)
            self._stop_event = threading.Event()
            self._h_wait = win32event.CreateEvent(None, 0, 0, None)

        def SvcStop(self):
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            self._stop_event.set()
            win32event.SetEvent(self._h_wait)

        def SvcDoRun(self):
            servicemanager.LogInfoMsg("PLC Logger service starting")
            _append_log("service starting")
            try:
                if _ENGINE_LOCK.acquire(blocking=False):
                    try:
                        run_engine(self._stop_event)
                    finally:
                        _ENGINE_LOCK.release()
                else:
                    _append_log("another engine instance is already running")
            except Exception as exc:  # noqa: BLE001
                servicemanager.LogErrorMsg(f"PLC Logger service error: {exc}")
                _append_log(f"fatal: {exc}")
            finally:
                servicemanager.LogInfoMsg("PLC Logger service stopped")
                _append_log("service stopped")

else:  # pragma: no cover

    class PlcLoggerService:  # type: ignore[no-redef]
        pass
