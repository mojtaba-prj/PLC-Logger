from __future__ import annotations

import threading
import time
from datetime import datetime
from pathlib import Path

from .engine_lock import EngineLease, describe_owner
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
_LOG_LOCK = threading.Lock()
_LOG_HANDLE = None


def _append_log(line: str) -> None:
    global _LOG_HANDLE
    from .store import APP_DIR

    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    text = f"[{stamp}] {line}\n"
    with _LOG_LOCK:
        for _attempt in range(2):
            try:
                APP_DIR.mkdir(parents=True, exist_ok=True)
                if _LOG_HANDLE is None or _LOG_HANDLE.closed:
                    _LOG_HANDLE = (APP_DIR / "service.log").open(
                        "a", encoding="utf-8", buffering=1
                    )
                _LOG_HANDLE.write(text)
                _LOG_HANDLE.flush()
                return
            except (OSError, ValueError):
                try:
                    if _LOG_HANDLE is not None:
                        _LOG_HANDLE.close()
                except (OSError, ValueError):
                    pass
                _LOG_HANDLE = None


def run_engine(stop_event: threading.Event, get_reason=None) -> None:
    from PySide6.QtCore import QCoreApplication

    from .store import Store
    from .worker import PlcWorker

    app = QCoreApplication.instance() or QCoreApplication([])
    store = Store.load()
    set_language(store.settings.language)
    if store.settings.prevent_sleep:
        prevent_sleep(True)
    lease = EngineLease("service")
    if not lease.acquire():
        busy_msg = t(
            "engine.busy", owner=describe_owner(EngineLease.current_owner())
        )
        _append_log(busy_msg)
        while not stop_event.wait(2.0):
            if lease.acquire():
                break
        if not lease.held:
            prevent_sleep(False)
            _append_log(t("service.stopped_db"))
            return
    try:
        _run_engine_body(store, stop_event, get_reason)
    finally:
        lease.release()


def _run_engine_body(store, stop_event: threading.Event, get_reason=None) -> None:
    from PySide6.QtCore import QCoreApplication

    from .history_db import HistoryDB
    from .store import DB_PATH
    from .worker import PlcWorker

    app = QCoreApplication.instance() or QCoreApplication([])
    db = HistoryDB(DB_PATH)
    started_at, previous = begin_session("service")
    if previous is not None:
        message = outage_text(previous, service=True)
        level = reason_level(previous.reason)
        try:
            db.add("", "PLC Logger", level, "service", message)
        except Exception:  # noqa: BLE001
            pass
        _append_log(message)
    if store.load_error:
        try:
            db.add("", "PLC Logger", "error", "app", store.load_error)
        except Exception:  # noqa: BLE001
            pass
        _append_log(store.load_error)
    try:
        db.add("", "PLC Logger", "info", "app", t("service.started_db"))
    except Exception:  # noqa: BLE001
        pass
    _append_log(t("service.started_db"))

    data_root = store.settings.data_root
    flush = float(store.settings.flush_interval_s)
    workers: dict[str, PlcWorker] = {}
    reason_code = "unexpected_stop"
    last_beat = time.monotonic()

    def make_events(name: str):
        def on_event(_pid: str, level: str, category: str, message: str) -> None:
            try:
                db.add(_pid, name, level, category, message)
            except Exception:  # noqa: BLE001
                pass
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
                try:
                    app.processEvents()
                except Exception:  # noqa: BLE001
                    pass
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
        for worker in workers.values():
            worker.stop()
        stuck: list[str] = []
        for pid, worker in workers.items():
            if not worker.wait(10000) or worker.isRunning():
                plc = store.plc_by_id(pid)
                stuck.append(plc.name if plc is not None else pid)
        if stuck:
            stuck_msg = t("log.workers_stuck", names=", ".join(stuck))
            _append_log(stuck_msg)
            try:
                db.add("", "PLC Logger", "error", "service", stuck_msg)
            except Exception:  # noqa: BLE001
                pass
        try:
            end_session("service", reason_code, started_at)
        except Exception:  # noqa: BLE001
            pass
        message = closure_text("service", reason_code)
        level = reason_level(reason_code)
        try:
            db.add("", "PLC Logger", level, "service", message)
        except Exception:  # noqa: BLE001
            pass
        _append_log(message)
        try:
            db.add("", "PLC Logger", "info", "app", t("service.stopped_db"))
        except Exception:  # noqa: BLE001
            pass
        _append_log(t("service.stopped_db"))
        try:
            db.close()
        except Exception:  # noqa: BLE001
            pass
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
