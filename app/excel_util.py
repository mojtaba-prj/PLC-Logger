from __future__ import annotations

import threading
from pathlib import Path


def close_excel_workbook(path: str | Path, timeout: float = 5.0) -> bool:
    """Closes only the workbook matching *path* in a running Excel instance.

    Returns True when a matching open workbook was found and closed.
    Safe to call on machines without Excel or pywin32.  COM calls run in a
    daemon thread so a busy Excel or a modal dialog cannot block the caller
    forever; workbooks with unsaved user changes are left untouched.
    """
    target = str(Path(path).resolve()).lower()
    result = {"closed": False}

    def worker() -> None:
        try:
            import pythoncom
            import win32com.client
        except ImportError:
            return
        try:
            pythoncom.CoInitialize()
        except Exception:  # noqa: BLE001
            return
        try:
            try:
                excel = win32com.client.GetActiveObject("Excel.Application")
            except Exception:  # noqa: BLE001 - Excel not running / RPC unavailable
                return
            try:
                workbooks = list(excel.Workbooks)
            except Exception:  # noqa: BLE001
                return
            for workbook in workbooks:
                try:
                    full_name = str(workbook.FullName).lower()
                    if full_name != target:
                        continue
                    if not bool(workbook.Saved):
                        continue
                    workbook.Close(SaveChanges=False)
                    result["closed"] = True
                except Exception:  # noqa: BLE001 - modal dialog or busy
                    continue
        finally:
            try:
                pythoncom.CoUninitialize()
            except Exception:  # noqa: BLE001
                pass

    thread = threading.Thread(
        target=worker, name="excel-close", daemon=True
    )
    thread.start()
    thread.join(timeout=max(0.05, float(timeout)))
    return bool(result["closed"])
