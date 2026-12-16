from __future__ import annotations

import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Callable, Optional

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .calendars import date_parts, format_date, normalize_calendar
from .excel_util import close_excel_workbook
from .gsheet import GoogleSheetSync
from .i18n import t, variants
from .models import PlcConfig, TEHRAN

_INVALID_FS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_INVALID_SHEET = re.compile(r"[\[\]:*?/\\]")
_MISSING_FILL = PatternFill("solid", fgColor="FFF3CD")
_GAP_FILL = PatternFill("solid", fgColor="F8D7DA")
_META_KEYS = ("excel.utc", "excel.seq", "excel.quality", "excel.note")
_META_HEADERS = set()
for _key in _META_KEYS:
    _META_HEADERS.update(variants(_key))


def _meta_headers() -> list[str]:
    return [t(key) for key in _META_KEYS]


def _utc_text(when: datetime) -> str:
    utc = when.astimezone(timezone.utc)
    return utc.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _disk_full(exc: BaseException) -> bool:
    return getattr(exc, "errno", None) == 28 or getattr(exc, "winerror", None) in (
        39,
        112,
    )


def _atomic_write(path: Path, data: bytes) -> None:
    tmp = Path(str(path) + ".tmp")
    try:
        with open(tmp, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def safe_filename(name: str) -> str:
    return _INVALID_FS.sub("_", name).strip(" .") or "PLC"


def safe_sheet_title(title: str) -> str:
    return _INVALID_SHEET.sub("-", title).strip()[:31] or "data"


def tag_header(tag) -> str:
    return f"{tag.name} ({tag.unit})" if tag.unit else tag.name


class ExcelWriter:
    """Stores samples in Excel with dates in the selected calendar.

    Modes: monthly (daily sheets) / daily / single rotating file.
    Sheets rotate on max_rows, files rotate on max_size_mb.
    """

    def __init__(
        self,
        plc: PlcConfig,
        root: str,
        flush_interval: float = 30.0,
        on_log: Optional[Callable[[str], None]] = None,
        calendar: str = "jalali",
    ) -> None:
        self.plc = plc
        self.root = Path(root)
        self.calendar = normalize_calendar(calendar)
        base_dir = Path(plc.storage.folder) if plc.storage.folder else self.root
        self.dir = base_dir / safe_filename(plc.name)
        self.flush_interval = max(5.0, flush_interval)
        self._log = on_log or (lambda msg: None)
        self._lock = threading.RLock()
        self._wb = None
        self._ws = None
        self._path: Optional[Path] = None
        self._tag_columns: list[str] = []
        self._meta_start = 0
        self._rows_in_sheet = 0
        self._part = 1
        self._sheet_seq = 1
        self._month_key = ""
        self._day_key = ""
        self._need_new_sheet = False
        self._dirty = False
        self._pending: list[tuple[datetime, dict[str, Any], str, str]] = []
        self._lock_warned = False
        self._last_save = time.monotonic()
        self._touched: set[Path] = set()
        self._spool = self.dir / "excel_pending.jsonl"
        self._spool_loaded = False
        self._spool_saved = False
        self._raw_queue: list[dict[str, Any]] = []
        self._unsaved: list[tuple[Path, str, list[Any]]] = []
        self._gsync: Optional[GoogleSheetSync] = None
        if plc.storage.gsheet_url:
            self._gsync = GoogleSheetSync(
                plc.storage.gsheet_url,
                plc.storage.gsheet_token,
                on_log=self._log,
                outbox=self.dir / "gsheet_outbox.jsonl",
                source=self.local_sheets,
                max_rows=plc.storage.gsheet_max_rows,
            )

    # ------------------------------------------------------------------ public
    def append(
        self,
        values: dict[str, Any],
        when: Optional[datetime] = None,
        quality: str = "Good",
        note: str = "",
    ) -> None:
        with self._lock:
            self._pending.append(
                (when or datetime.now(TEHRAN), values, quality, note)
            )
            try:
                self._drain()
                self._maybe_flush()
            except Exception as exc:  # noqa: BLE001 - a sample must never be lost
                self._log(
                    t("storage.save_failed", path=self._path or self.dir, exc=exc)
                )
                self._save_spool()

    def append_gap(self, start: datetime, end: datetime) -> None:
        seconds = max(0.0, (end - start).total_seconds())
        with self._lock:
            self._pending.append(
                (end, {}, "Gap", f"gap {seconds:.0f}s")
            )
            try:
                self._drain()
                self._maybe_flush()
            except Exception as exc:  # noqa: BLE001 - a gap row must never be lost
                self._log(
                    t("storage.save_failed", path=self._path or self.dir, exc=exc)
                )
                self._save_spool()

    def _write_sample(
        self, when: datetime, values: dict[str, Any], quality: str, note: str
    ) -> None:
        year, month_no, day_no = date_parts(when, self.calendar)
        month = f"{year:04d}-{month_no:02d}"
        day = f"{year:04d}-{month_no:02d}-{day_no:02d}"
        if month != self._month_key:
            self._save_close()
            self._month_key = month
            self._part = 1
            self._sheet_seq = 1
            self._need_new_sheet = False
        if day != self._day_key:
            self._sheet_seq = 1
            self._need_new_sheet = False
            self._day_key = day
        if self._need_new_sheet:
            self._sheet_seq += 1
            self._need_new_sheet = False

        path, title = self._target(when)
        self._open(path, title)
        row = self._append_row(when, values, quality, note)
        if self._gsync is not None:
            self._gsync.push(
                {
                    "file": path.name,
                    "sheet": title,
                    "headers": [
                        t("excel.date"),
                        t("excel.time"),
                        *self._tag_columns,
                        *_meta_headers(),
                    ],
                    "rows": [row],
                }
            )

        max_rows = self.plc.storage.max_rows
        if max_rows > 0 and self._rows_in_sheet >= max_rows:
            self._need_new_sheet = True

    def _drain(self) -> bool:
        if not self._spool_loaded:
            self._load_spool()
        try:
            if not self._flush_raw():
                return False
            while self._pending:
                when, values, quality, note = self._pending[0]
                try:
                    self._write_sample(when, values, quality, note)
                except PermissionError:
                    self._locked()
                    return False
                self._pending.pop(0)
                self._lock_warned = False
                self._spool_saved = False
        except Exception as exc:  # noqa: BLE001 - keep samples buffered/spooled
            self._log(t("storage.save_failed", path=self._path or self.dir, exc=exc))
            self._save_spool()
            return False
        return True

    def flush(self, force: bool = False) -> None:
        with self._lock:
            self._drain()
            self._save()

    def close(self) -> None:
        with self._lock:
            try:
                self._drain()
                self._save_close()
            except Exception as exc:  # noqa: BLE001
                self._log(t("storage.save_failed", path=self._path or self.dir, exc=exc))
            finally:
                if self._pending or self._raw_queue or self._unsaved:
                    self._save_spool()
        if self._gsync is not None:
            self._gsync.close()

    def local_sheets(self) -> list[dict[str, Any]]:
        """Reads this session's workbooks (or the newest one) for a sheet sync.

        Older rotated files are skipped so a long history does not turn a
        reconnect into hundreds of Google requests.
        """
        # Disk I/O must not run under self._lock: holding it stalls appends.
        live_path: Optional[Path] = None
        live_sheets: list[dict[str, Any]] = []
        with self._lock:
            self._drain()
            paths = sorted(self._touched)
            if not paths:
                try:
                    files = [
                        p
                        for p in self.dir.glob("*.xlsx")
                        if not p.name.startswith("~$")
                    ]
                    if files:
                        paths = [max(files, key=lambda p: p.stat().st_mtime_ns)]
                except OSError:
                    paths = []
            if self._wb is not None and self._path is not None:
                live_path = self._path
                for ws in self._wb.worksheets:
                    payload = self._sheet_payload(self._path, ws)
                    if payload is not None:
                        live_sheets.append(payload)
        sheets: list[dict[str, Any]] = []
        for path in paths:
            if live_path is not None and path == live_path:
                sheets.extend(live_sheets)
                continue
            try:
                wb = load_workbook(path, read_only=True, data_only=True)
            except Exception:  # noqa: BLE001 - skip locked or damaged files
                continue
            try:
                for ws in wb.worksheets:
                    payload = self._sheet_payload(path, ws)
                    if payload is not None:
                        sheets.append(payload)
            except Exception:  # noqa: BLE001 - keep other sheets/files
                continue
            finally:
                wb.close()
        return sheets

    @staticmethod
    def _sheet_payload(path: Path, ws: Any) -> Optional[dict[str, Any]]:
        try:
            rows_iter = ws.iter_rows(values_only=True)
            header = next(rows_iter, None)
            if header is None:
                return None
            headers = ["" if v is None else str(v) for v in header]
            while headers and headers[-1] == "":
                headers.pop()
            if not headers:
                return None
            rows: list[list[Any]] = []
            for raw in rows_iter:
                row = list(raw[: len(headers)])
                if any(v is not None and v != "" for v in row):
                    rows.append(row)
            return {
                "file": path.name,
                "sheet": ws.title,
                "headers": headers,
                "rows": rows,
            }
        except Exception:  # noqa: BLE001 - keep other sheets/files
            return None

    # ----------------------------------------------------------------- private
    def _pattern_stem(self, when: datetime) -> str:
        pattern = self.plc.storage.file_pattern.strip()
        if not pattern:
            return ""
        year, month, day = date_parts(when, self.calendar)
        mapping = {
            "name": self.plc.name,
            "ym": f"{year:04d}-{month:02d}",
            "date": f"{year:04d}-{month:02d}-{day:02d}",
            "year": f"{year:04d}",
            "month": f"{month:02d}",
            "day": f"{day:02d}",
        }

        def replace(match: re.Match) -> str:
            return mapping.get(match.group(1), match.group(0))

        stem = re.sub(r"\{([A-Za-z_]+)\}", replace, pattern)
        if stem.lower().endswith(".xlsx"):
            stem = stem[:-5]
        return safe_filename(stem)

    def _target(self, when: datetime) -> tuple[Path, str]:
        mode = self.plc.storage.mode
        name = safe_filename(self.plc.name)
        custom = self._pattern_stem(when)
        year, month, day = date_parts(when, self.calendar)
        ym = f"{year:04d}-{month:02d}"
        date_text = f"{ym}-{day:02d}"
        if custom:
            base = self.dir / f"{custom}.xlsx"
        elif mode == "monthly":
            base = self.dir / f"{name}_{ym}.xlsx"
        elif mode == "daily":
            base = self.dir / f"{name}_{date_text}.xlsx"
        else:
            base = self.dir / f"{name}.xlsx"
        if self._part > 1:
            base = base.with_name(f"{base.stem}_p{self._part}{base.suffix}")
        if mode == "single":
            title = "data" if self._sheet_seq == 1 else f"data-{self._sheet_seq}"
        else:
            title = date_text
            if self._sheet_seq > 1:
                title = f"{title}-{self._sheet_seq}"
        return base, safe_sheet_title(title)

    def _open(self, path: Path, title: str) -> None:
        if (
            self._wb is not None
            and self._path == path
            and self._ws is not None
            and self._ws.title == title
        ):
            return
        self._save_close()
        self.dir.mkdir(parents=True, exist_ok=True)
        if path.exists():
            try:
                wb = load_workbook(path)
            except PermissionError:
                if close_excel_workbook(path):
                    self._log(t("excel.closed_for_write", path=path))
                wb = load_workbook(path)
        else:
            wb = Workbook()
            wb.remove(wb.active)
        ws = wb[title] if title in wb.sheetnames else wb.create_sheet(title)
        self._wb, self._ws, self._path = wb, ws, path
        self._touched.add(path)
        self._sync_header()

    def _sync_header(self) -> None:
        ws = self._ws
        existing: list[str] = []
        if ws.max_row >= 1 and ws.max_column >= 1:
            for col in range(1, ws.max_column + 1):
                v = ws.cell(row=1, column=col).value
                existing.append(str(v) if v is not None else "")
        tags = [tag_header(tg) for tg in self.plc.tags]
        meta = _meta_headers()
        fresh = all(v == "" for v in existing)
        if fresh:
            header = [t("excel.date"), t("excel.time"), *tags, *meta]
            for i, name in enumerate(header, start=1):
                ws.cell(row=1, column=i, value=name)
            self._tag_columns = list(tags)
            self._meta_start = len(header) - len(meta) + 1
            self._style_header()
        else:
            meta_idx = self._find_meta_start(existing)
            if meta_idx is not None:
                tag_cols = [h for h in existing[2:meta_idx] if h]
                meta_col = meta_idx + 1
                new_tags = [name for name in tags if name not in tag_cols]
                if new_tags:
                    ws.insert_cols(meta_col, len(new_tags))
                    for i, name in enumerate(new_tags):
                        ws.cell(row=1, column=meta_col + i, value=name)
                    meta_col += len(new_tags)
                    tag_cols.extend(new_tags)
                for i, name in enumerate(meta):
                    ws.cell(row=1, column=meta_col + i, value=name)
                self._tag_columns = tag_cols
                self._meta_start = meta_col
                self._style_header()
            else:
                tag_cols = [h for h in existing[2:] if h]
                new_tags = [name for name in tags if name not in tag_cols]
                if new_tags:
                    start = max(2, len(existing)) + 1
                    for i, name in enumerate(new_tags, start=start):
                        ws.cell(row=1, column=i, value=name)
                    tag_cols.extend(new_tags)
                meta_col = max(2, len(existing) + len(new_tags)) + 1
                for i, name in enumerate(meta):
                    ws.cell(row=1, column=meta_col + i, value=name)
                self._tag_columns = tag_cols
                self._meta_start = meta_col
                self._style_header()
        self._rows_in_sheet = max(0, ws.max_row - 1) if not fresh else 0

    @staticmethod
    def _find_meta_start(existing: list[str]) -> Optional[int]:
        for i in range(2, len(existing) - 3):
            block = existing[i : i + 4]
            if len(set(block)) == 4 and all(h in _META_HEADERS for h in block):
                return i
        return None

    def _style_header(self) -> None:
        ws = self._ws
        font = Font(bold=True, color="374151")
        fill = PatternFill("solid", fgColor="F3F4F6")
        last_col = self._meta_start + 3
        for col in range(1, max(2, last_col) + 1):
            c = ws.cell(row=1, column=col)
            if c.value is None:
                continue
            c.font = font
            c.fill = fill
            c.alignment = Alignment(horizontal="center", vertical="center")
        ws.freeze_panes = "A2"
        ws.column_dimensions["A"].width = 12
        ws.column_dimensions["B"].width = 12
        for i in range(3, self._meta_start):
            ws.column_dimensions[get_column_letter(i)].width = 18
        meta_widths = (22, 8, 11, 30)
        for i, width in enumerate(meta_widths):
            ws.column_dimensions[get_column_letter(self._meta_start + i)].width = width

    def _append_row(
        self,
        when: datetime,
        values: dict[str, Any],
        quality: str,
        note: str,
    ) -> list[Any]:
        local = when.astimezone(TEHRAN)
        date_str = format_date(local, self.calendar)
        time_str = local.strftime("%H:%M:%S")
        if self.plc.storage.timestamp_ms:
            time_str += f".{local.microsecond // 1000:03d}"
        row = [date_str, time_str]
        for header in self._tag_columns:
            row.append(self._to_cell(self._lookup(values, header)))
        while len(row) < self._meta_start - 1:
            row.append(None)
        row.extend([_utc_text(when), self._rows_in_sheet + 1, quality, note])
        self._ws.append(row)
        row_idx = self._ws.max_row
        if quality == "Gap":
            for col in range(1, len(row) + 1):
                self._ws.cell(row=row_idx, column=col).fill = _GAP_FILL
        elif quality != "Good":
            for col in range(3, self._meta_start):
                cell = self._ws.cell(row=row_idx, column=col)
                if cell.value is None:
                    cell.fill = _MISSING_FILL
            self._ws.cell(row=row_idx, column=self._meta_start + 2).fill = (
                _MISSING_FILL
            )
        self._rows_in_sheet += 1
        self._dirty = True
        self._unsaved.append((self._path, self._ws.title, row))
        return row

    def _lookup(self, values: dict[str, Any], header: str) -> Any:
        for tag in self.plc.tags:
            if tag_header(tag) == header:
                return values.get(tag.name)
        return values.get(header)

    @staticmethod
    def _to_cell(value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            return round(value, 6)
        if isinstance(value, (list, tuple, dict, set)):
            return str(value)[:32000]
        s = str(value)
        if s.startswith("="):
            s = "'" + s
        return s[:32000]

    def _maybe_flush(self) -> None:
        if self._dirty and (time.monotonic() - self._last_save) >= self.flush_interval:
            self._save()

    def _write_file(self) -> None:
        data = BytesIO()
        self._wb.save(data)
        _atomic_write(self._path, data.getvalue())

    def _save(self) -> None:
        if not self._dirty or self._wb is None or self._path is None:
            return
        try:
            try:
                self._write_file()
            except PermissionError:
                if not close_excel_workbook(self._path):
                    raise
                self._log(t("excel.closed_for_write", path=self._path))
                self._write_file()
            self._dirty = False
            self._last_save = time.monotonic()
            self._unsaved.clear()
        except Exception as exc:  # noqa: BLE001
            if _disk_full(exc):
                self._log(t("storage.disk_full", path=self._path, exc=exc))
            else:
                self._log(t("storage.save_failed", path=self._path, exc=exc))
            self._save_spool()
            return
        if self._pending or self._raw_queue:
            if self._spool.exists():
                self._save_spool()
        else:
            self._remove_spool()
        limit_mb = self.plc.storage.max_size_mb
        try:
            size_mb = self._path.stat().st_size / (1024 * 1024)
        except OSError:
            size_mb = 0
        if limit_mb > 0 and size_mb >= limit_mb:
            self._part += 1
            self._sheet_seq = 1
            self._need_new_sheet = False
            self._wb = None
            self._ws = None
            self._path = None

    def _save_close(self) -> None:
        self._save()
        if self._dirty:
            if self._unsaved:
                self._raw_queue.extend(
                    {"path": path, "sheet": title, "row": row}
                    for path, title, row in self._unsaved
                )
                self._unsaved.clear()
            self._save_spool()
        self._wb = None
        self._ws = None
        self._path = None
        self._tag_columns = []
        self._rows_in_sheet = 0
        self._dirty = False

    # ------------------------------------------------------------------- spool
    def _locked(self) -> None:
        if not self._lock_warned:
            self._lock_warned = True
            buffered = len(self._pending) + len(self._raw_queue) + len(self._unsaved)
            self._log(t("excel.pending_locked", n=buffered))
        self._save_spool()

    def _spool_path_rel(self, path: Path) -> str:
        try:
            return str(path.relative_to(self.dir))
        except ValueError:
            return str(path)

    def _spool_entries(self) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        for item in self._raw_queue:
            entry: dict[str, Any] = {
                "raw": True,
                "path": self._spool_path_rel(Path(item["path"])),
                "sheet": item["sheet"],
                "row": item["row"],
            }
            if item.get("tag_columns"):
                entry["tag_columns"] = list(item["tag_columns"])
            entries.append(entry)
        for path, title, row in self._unsaved:
            entry = {
                "raw": True,
                "path": self._spool_path_rel(path),
                "sheet": title,
                "row": row,
            }
            if self._tag_columns:
                entry["tag_columns"] = list(self._tag_columns)
            entries.append(entry)
        for when, values, quality, note in self._pending:
            entries.append(
                {
                    "when": when.isoformat(),
                    "values": values,
                    "quality": quality,
                    "note": note,
                }
            )
        return entries

    def _save_spool(self) -> None:
        entries = self._spool_entries()
        if not entries:
            self._remove_spool()
            return
        data = "".join(
            json.dumps(entry, ensure_ascii=False, default=str) + "\n"
            for entry in entries
        )
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            _atomic_write(self._spool, data.encode("utf-8"))
        except OSError as exc:
            self._log(t("excel.spool_error", path=self._spool, exc=exc))
            return
        if not self._spool_saved:
            self._spool_saved = True
            self._log(t("excel.spool_saved", n=len(entries), path=self._spool))

    def _remove_spool(self) -> None:
        try:
            self._spool.unlink(missing_ok=True)
        except OSError:
            return
        self._spool_saved = False

    def _load_spool(self) -> None:
        self._spool_loaded = True
        try:
            text = self._spool.read_text(encoding="utf-8")
            mtime = self._spool.stat().st_mtime
        except OSError:
            return
        try:
            fallback_when = datetime.fromtimestamp(mtime, tz=TEHRAN)
        except (OverflowError, OSError, ValueError):
            fallback_when = datetime.now(TEHRAN)
        raws: list[dict[str, Any]] = []
        pending: list[tuple[datetime, dict[str, Any], str, str]] = []
        skipped = 0
        for line in text.splitlines():
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                skipped += 1
                continue
            if not isinstance(entry, dict):
                skipped += 1
                continue
            if entry.get("raw"):
                raw_tags = entry.get("tag_columns")
                raws.append(
                    {
                        "path": Path(str(entry.get("path") or "")),
                        "sheet": str(entry.get("sheet") or "data"),
                        "row": list(entry.get("row") or []),
                        "tag_columns": (
                            [str(v) for v in raw_tags]
                            if isinstance(raw_tags, list)
                            else None
                        ),
                    }
                )
            elif isinstance(entry.get("values"), dict):
                try:
                    when = datetime.fromisoformat(str(entry.get("when")))
                except ValueError:
                    when = fallback_when
                pending.append(
                    (
                        when,
                        entry["values"],
                        str(entry.get("quality") or "Good"),
                        str(entry.get("note") or ""),
                    )
                )
            else:
                skipped += 1
        self._raw_queue = raws + self._raw_queue
        self._pending = pending + self._pending
        if skipped:
            self._log(
                t("excel.spool_skipped", n=skipped, path=self._spool)
            )
        if raws or pending:
            self._log(t("excel.spool_restored", n=len(raws) + len(pending), path=self._spool))

    def _align_raw_row(
        self, row: list[Any], old_tags: Optional[list[str]]
    ) -> list[Any]:
        meta_n = 4
        expected = 2 + len(self._tag_columns) + meta_n
        if len(row) == expected and (
            old_tags is None or list(old_tags) == list(self._tag_columns)
        ):
            return row
        if len(row) < 2 + meta_n:
            return row
        head = list(row[:2])
        meta = list(row[-meta_n:])
        old_count = len(row) - 2 - meta_n
        old_vals = list(row[2 : 2 + old_count])
        new_vals: list[Optional[Any]] = [None] * len(self._tag_columns)
        if old_tags:
            positions = {name: i for i, name in enumerate(self._tag_columns)}
            for i, name in enumerate(old_tags[:old_count]):
                target = positions.get(name)
                if target is not None:
                    new_vals[target] = old_vals[i]
        elif old_count == len(self._tag_columns):
            new_vals = old_vals
        return head + new_vals + meta

    def _flush_raw(self) -> bool:
        while self._raw_queue:
            item = self._raw_queue[0]
            path = Path(item["path"])
            if not path.is_absolute():
                path = self.dir / path
            title = str(item["sheet"])
            row = list(item["row"])
            try:
                self._open(path, title)
                row = self._align_raw_row(row, item.get("tag_columns"))
                self._ws.append(row)
                self._rows_in_sheet += 1
                self._dirty = True
                self._unsaved.append((path, title, row))
            except PermissionError:
                self._locked()
                return False
            except Exception as exc:  # noqa: BLE001
                self._log(t("storage.save_failed", path=path, exc=exc))
                self._save_spool()
                return False
            self._raw_queue.pop(0)
        return True
