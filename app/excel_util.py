from __future__ import annotations

from pathlib import Path


def close_excel_workbook(path: str | Path) -> bool:
    """Closes only the workbook matching *path* in a running Excel instance.

    Returns True when a matching open workbook was found and closed.
    Safe to call on machines without Excel or pywin32.
    """
    target = str(Path(path).resolve()).lower()
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        return False

    pythoncom.CoInitialize()
    try:
        try:
            excel = win32com.client.GetActiveObject("Excel.Application")
        except Exception:  # noqa: BLE001 - Excel not running / RPC unavailable
            return False
        closed = False
        try:
            workbooks = list(excel.Workbooks)
        except Exception:  # noqa: BLE001
            return False
        for workbook in workbooks:
            try:
                full_name = str(workbook.FullName).lower()
            except Exception:  # noqa: BLE001
                continue
            if full_name == target:
                try:
                    workbook.Close(SaveChanges=False)
                    closed = True
                except Exception:  # noqa: BLE001 - modal dialog or busy
                    continue
        return closed
    finally:
        try:
            pythoncom.CoUninitialize()
        except Exception:  # noqa: BLE001
            pass
