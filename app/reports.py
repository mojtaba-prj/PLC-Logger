from __future__ import annotations

from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from .calendars import format_date
from .i18n import t
from .models import TEHRAN, category_label, level_label


def _fmt_ts(ts: str, calendar: str) -> tuple[str, str]:
    try:
        dt = datetime.fromisoformat(ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=TEHRAN)
        local = dt.astimezone(TEHRAN)
        return format_date(dt, calendar), local.strftime("%H:%M:%S")
    except (TypeError, ValueError):
        return str(ts), ""


def _style_header(ws, widths: list[int]) -> None:
    font = Font(bold=True, color="374151")
    fill = PatternFill("solid", fgColor="F3F4F6")
    for col, width in enumerate(widths, start=1):
        cell = ws.cell(row=1, column=col)
        cell.font = font
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[cell.column_letter].width = width
    ws.freeze_panes = "A2"


def export_history(
    path: str | Path,
    rows: list[tuple],
    summary: list[tuple],
    calendar: str = "jalali",
) -> None:
    """rows: (ts, plc_name, level, category, message)
    summary: (plc_name, errors, warnings, total, last_ts)
    """
    wb = Workbook()
    ws = wb.active
    ws.title = t("report.events")
    headers = [
        t("report.h_date"),
        t("report.h_time"),
        t("report.h_plc"),
        t("report.h_level"),
        t("report.h_cat"),
        t("report.h_msg"),
    ]
    ws.append(headers)
    for ts, plc_name, level, category, message in rows:
        jdate, jtime = _fmt_ts(ts, calendar)
        ws.append(
            [
                jdate,
                jtime,
                plc_name or "—",
                level_label(level),
                category_label(category),
                message,
            ]
        )
    _style_header(ws, [14, 12, 18, 10, 14, 70])

    ws2 = wb.create_sheet(t("report.summary"))
    ws2.append(
        [
            t("report.h_plc"),
            t("report.h_errors"),
            t("report.h_warnings"),
            t("report.h_total"),
            t("report.h_last"),
        ]
    )
    for plc_name, errors, warnings, total, last_ts in summary:
        jdate, jtime = _fmt_ts(last_ts or "", calendar)
        ws2.append(
            [plc_name or "—", errors, warnings, total, f"{jdate} {jtime}".strip()]
        )
    _style_header(ws2, [20, 12, 12, 14, 22])

    wb.save(str(path))
