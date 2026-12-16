from __future__ import annotations

import threading
import time
from datetime import datetime
from pathlib import Path

from .i18n import set_language, t
from .lifecycle import (
    HEARTBEAT_INTERVAL_S,
    begin_session,
    closure_text,
    end_session,
    normalize_reason,
    outage_text,
    reason_level,
    touch_session,
)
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


def run_engine(stop_event: threading.Event, get_reason=None) -> None:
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
    started_at, previous = begin_session("service")
    if previous is not None:
        message = outage_text(previous, service=True)
        level = reason_level(previous.reason)
        db.add("", "PLC Logger", level, "service", message)
        _append_log(message)
    db.add("", "PLC Logger", "info", "app", t("service.started_db"))
    _append_log(t("service.started_db"))

    data_root = store.settings.data_root
    flush = float(store.settings.flush_interval_s)
    workers: dict[str, PlcWorker] = {}
    reason_code = "unexpected_stop"
    last_beat = time.monotonic()

    def make_events(name: str):
        def on_event(_pid: str, level: str, category: str, message: str) -> None:
            db.add(_pid, name, level, category, message)
            _append_log(f"[{level}] [{category}] {name}: {message}")

        return on_event

    try:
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
        while not stop_event.wait(1.0):
            if app is not None:
                app.processEvents()
            now_mono = time.monotonic()
            if now_mono - last_beat >= HEARTBEAT_INTERVAL_S:
                touch_session("service", started_at)
                last_beat = now_mono
        requested = None
        if get_reason is not None:
            try:
                requested = get_reason()
            except Exception:  # noqa: BLE001
                requested = None
        reason_code = normalize_reason(requested, "service_stop")
    except KeyboardInterrupt:
        reason_code = "service_stop"
    finally:
        end_session("service", reason_code, started_at)
        message = closure_text("service", reason_code)
        level = reason_level(reason_code)
        try:
            db.add("", "PLC Logger", level, "service", message)
        except Exception:  # noqa: BLE001
            pass
        _append_log(message)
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
            self._stop_reason = ""
            self._h_wait = win32event.CreateEvent(None, 0, 0, None)

        def _request_stop(self, reason: str) -> None:
            if self._stop_reason != "system_shutdown":
                self._stop_reason = reason
            self._stop_event.set()
            win32event.SetEvent(self._h_wait)

        def SvcStop(self):
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            self._request_stop("service_stop")

        def SvcShutdown(self):
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            self._request_stop("system_shutdown")

        def SvcDoRun(self):
            servicemanager.LogInfoMsg("PLC Logger service starting")
            _append_log("service starting")
            try:
                if _ENGINE_LOCK.acquire(blocking=False):
                    try:
                        run_engine(
                            self._stop_event,
                            get_reason=lambda: self._stop_reason,
                        )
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
