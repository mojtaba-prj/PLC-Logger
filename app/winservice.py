from __future__ import annotations

import os
from pathlib import Path

from .service import SERVICE_DESCRIPTION, SERVICE_DISPLAY, SERVICE_NAME
from .service import SERVICE_AVAILABLE, PlcLoggerService, run_engine  # noqa: F401

SHIM_MODULE = "plc_logger_service.py"
_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _shim_source() -> str:
    lines = [
        "import os",
        "import sys",
        f"sys.path.insert(0, {str(_PROJECT_ROOT)!r})",
    ]
    appdata = os.environ.get("APPDATA")
    if appdata:
        # The service runs as LocalSystem; pin the installing user's config dir.
        lines.append(f"os.environ['APPDATA'] = {appdata!r}")
    lines.append("from app.service import PlcLoggerService  # noqa: F401")
    return "\n".join(lines) + "\n"


def _write_shim() -> Path:
    import site

    candidates: list[Path] = []
    try:
        candidates.extend(Path(p) for p in site.getsitepackages())
    except Exception:  # noqa: BLE001
        pass
    try:
        candidates.append(Path(site.getusersitepackages()))
    except Exception:  # noqa: BLE001
        pass
    source = _shim_source()
    errors: list[str] = []
    for folder in candidates:
        try:
            folder.mkdir(parents=True, exist_ok=True)
            target = folder / SHIM_MODULE
            target.write_text(source, encoding="utf-8")
            return target
        except OSError as exc:
            errors.append(f"{folder}: {exc}")
    raise OSError("; ".join(errors) or "no writable Python site-packages")


def available() -> bool:
    return SERVICE_AVAILABLE


def status() -> str | None:
    if not SERVICE_AVAILABLE:
        return None
    try:
        import win32service
        import win32serviceutil

        state = win32serviceutil.QueryServiceStatus(SERVICE_NAME)[1]
        if state == win32service.SERVICE_RUNNING:
            return "running"
        if state in (
            win32service.SERVICE_START_PENDING,
            win32service.SERVICE_STOP_PENDING,
            win32service.SERVICE_CONTINUE_PENDING,
            win32service.SERVICE_PAUSE_PENDING,
            win32service.SERVICE_PAUSED,
        ):
            return "pending"
        return "stopped"
    except Exception:  # noqa: BLE001 - service not installed
        return None


def install() -> tuple[bool, str]:
    if not SERVICE_AVAILABLE:
        return False, "pywin32 is not installed"
    try:
        import win32service
        import win32serviceutil

        current = status()
        if current == "running":
            return False, "service is running; stop it before reinstalling"
        if current is not None:
            win32serviceutil.RemoveService(SERVICE_NAME)
        _write_shim()
        kwargs = {
            "startType": win32service.SERVICE_AUTO_START,
            "description": SERVICE_DESCRIPTION,
        }
        try:
            win32serviceutil.InstallService(
                "plc_logger_service.PlcLoggerService",
                SERVICE_NAME,
                SERVICE_DISPLAY,
                delayedstart=True,
                **kwargs,
            )
        except TypeError:
            win32serviceutil.InstallService(
                "plc_logger_service.PlcLoggerService",
                SERVICE_NAME,
                SERVICE_DISPLAY,
                **kwargs,
            )
        return True, ""
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def start() -> tuple[bool, str]:
    if not SERVICE_AVAILABLE:
        return False, "pywin32 is not installed"
    try:
        import win32serviceutil

        if status() != "running":
            win32serviceutil.StartService(SERVICE_NAME)
        return True, ""
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def stop() -> tuple[bool, str]:
    if not SERVICE_AVAILABLE:
        return False, "pywin32 is not installed"
    try:
        import win32serviceutil

        win32serviceutil.StopService(SERVICE_NAME)
        return True, ""
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def remove() -> tuple[bool, str]:
    if not SERVICE_AVAILABLE:
        return False, "pywin32 is not installed"
    try:
        import win32serviceutil

        current = status()
        if current == "running":
            return False, "service is running; stop it first"
        if current is not None:
            win32serviceutil.RemoveService(SERVICE_NAME)
        return True, ""
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
