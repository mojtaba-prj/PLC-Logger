# PLC Data Logger

**English** | [فارسی](#فارسی)

A Windows desktop data logger for industrial PLCs. It samples data from Siemens S7-1200 / S7-300 (over OPC UA or the native S7 protocol) and any Modbus TCP device, and stores every sample in Excel with dates in a selectable calendar (Jalali / Gregorian / Hijri) plus UTC, data-quality flags, sequence numbers and gap markers. The UI is fully bilingual (English / Persian with RTL layout) and the same data can be mirrored to Google Sheets with an offline store-and-forward queue.

> Built for factory benches and production lines where operators want a dependable Excel log without writing any code.

---

## Table of contents

- [Screenshots](#screenshots)
- [Features](#features)
- [Supported connections](#supported-connections)
- [How sampling works](#how-sampling-works)
- [Data quality & timestamps](#data-quality--timestamps)
- [Deadband (exception reporting)](#deadband-exception-reporting)
- [Excel output](#excel-output)
- [Google Sheets mirroring](#google-sheets-mirroring)
- [Reports & history](#reports--history)
- [Windows service & autostart](#windows-service--autostart)
- [Installation](#installation)
- [Configuration & data locations](#configuration--data-locations)
- [Project structure](#project-structure)
- [Troubleshooting](#troubleshooting)
- [License](#license)

---

## Screenshots

### Main window

![Main window — PLC list, statistics and live log](docs/screenshots/main-en.png)

### Tags table

![Tags table in the PLC editor](docs/screenshots/tags-en.png)

### Communication history

![Communication history with filters and level colors](docs/screenshots/history-en.png)

## Features

- **Four connection types** — OPC UA (Siemens), direct S7 / Snap7 (Siemens), Modbus TCP, and a built-in simulator for offline testing.
- **Multiple PLCs at once** — each PLC has its own connection, schedule, tags, triggers and storage folder; enable, start/stop, read-now, edit and delete from the list (also via right-click menu).
- **Flexible scheduling** — seconds (down to 0.1 s, network permitting), minutes, hours, days, or monthly at a chosen day and time in the selected calendar.
- **Tag scaling** — per tag name, address, data type, unit, scale and offset (`value × scale + offset`).
- **String (text) tags** — read text values with a per-tag max length: OPC UA text nodes, Siemens String from byte addresses (`DBB`/`MB`/`IB`/`QB`) or UTF-8 text from Modbus `HR`/`IR` registers. Text is stored as-is in Excel and Google Sheets; a positive deadband writes only when the text changes.
- **Trigger conditions** — one or more trigger bits (Bool) per PLC; record on a rising edge (`ANY` / `ALL`) or continuously while bits stay on (`One bit ON` / `Several bits ON`). The triggers table also records the **last activation** date/time of each bit (persisted in the PLC configuration).
- **Per-tag deadband** — write a row only when values actually change by more than the configured amount.
- **Industrial timestamps & quality** — local time in the selected calendar, UTC ISO-8601 with milliseconds, per-sheet sequence numbers, `Good` / `Uncertain` / `Gap` quality and gap rows with the outage duration. Gap rows are filled light red, and cells of tags that could not be read are filled light amber with the tag names listed in the Note column.
- **Selectable calendar** — Jalali (Shamsi), Gregorian (Miladi) or Hijri (Qamari) from Settings → Calendar; applies to Excel dates, sheet and file names, history filters and reports. UTC columns never change.
- **Excel storage** — monthly / daily / single-file modes, sheet rotation by row count, file rotation by size, custom file-name patterns, atomic saves, safe handling of files opened in Excel.
- **Crash-safe storage & recovery** — every save is atomic with `fsync`, buffered samples are spooled to disk (and realigned by tag name when the tag list changes), a damaged `config.json` is backed up and restored from `config.json.bak` instead of wiping PLCs, and the engine lease prevents the GUI and Windows service from writing to the same files at once. Google Sheets retries reuse a stable `batch_id` so retried batches are never duplicated, and the COM close of a locked workbook is time-limited and never discards unsaved user edits.
- **Google Sheets live mirroring** — the Apps Script receiver auto-creates a Google Sheet named after each local Excel file and appends rows to it, rotating to a new part file (`_p2`, `_p3`, …) when an optional max-rows limit is reached; a persistent JSONL outbox (50 MB cap) queues everything while offline and flushes automatically on reconnect or next startup, followed by a full Excel-to-sheet reconciliation.
- **Communication history** — SQLite event log (info / warning / error) with filtering, per-PLC filters, and Excel report export.
- **Persistent counters** — "samples today" (resets at midnight) and per-PLC error counts survive restarts; each PLC's error count can be cleared individually (toolbar or right-click) after a confirmation, saved immediately and recorded in the history.
- **Bilingual Fluent-style UI** — English and Persian (RTL), light and dark themes, system tray, disconnect notifications. The live log shows the full date and time of each line, and the history date range advances automatically at midnight until you edit it.
- **About & updates** — an About window with version, developer email and GitHub link; it can check GitHub for a newer release, download the installer and start it. Startup checks are optional in Settings.
- **Operations** — optional Windows service mode, autostart with Windows, prevent-sleep option, and full configuration backup/restore as a `.zip`. The installer closes a running copy first (gracefully via `--quit`), replaces only the program files, then offers to start the app again; settings and logged data stay in `%APPDATA%\PLCLogger`.

## Supported connections

| Type | Library | Typical target | Address format | Notes |
|---|---|---|---|---|
| OPC UA | `asyncua` | S7-1200 / S7-300 with OPC UA server | NodeId, e.g. `ns=3;s="DB1"."Temp"` | Security `None` or `Basic256Sha256`; username/password; client certificate generated automatically |
| S7 direct | `python-snap7` | S7-1200 / S7-300 / S7-400 | `DB1.DBD0`, `DB1.DBX8.0`, `M10.0`, `I0.1`, `Q0.0` | Rack / slot configurable; DBs must be **non-optimized** in TIA Portal |
| Modbus TCP | built-in client | Any Modbus TCP device | `HR:0`, `IR:10`, `C:5`, `DI:3`, bit suffix `HR:0.3`, or classic `40001 / 30001 / 10001 / 00001` | Unit ID and word order (`ABCD`, `BADC`, `CDAB`, `DCBA`) for 32-bit / float values |
| Simulator | internal | — | — | Generates smooth sine-like values for demos and UI testing |

Data types: `Bool`, `Byte`, `Int`, `Word`, `DInt`, `DWord`, `Real` and `String`. String tags read a Siemens String in S7 (byte address, max 254 chars), UTF-8 text from Modbus registers (`ceil(length/2)` registers) or any text node in OPC UA; scale and offset apply to numeric tags only.

For OPC UA security, a self-signed client certificate is created in `%APPDATA%\PLCLogger\certs` (`client_cert.pem` / `client_key.pem`). Trust that certificate in the PLC before connecting with `Basic256Sha256`.

## How sampling works

1. The worker connects and then wakes up on the PLC's schedule.
2. If the PLC has triggers, the trigger bits are read first. A sample is taken only when the trigger condition holds: on a rising edge (off → on) for `ANY` / `ALL`, or on every scheduled read while at least one (`One bit ON`) or all (`Several bits ON`) selected bits are high.
3. All tags are read. Failed tag reads mark the sample as `Uncertain`; a failed connection marks the PLC as down and schedules a retry.
4. Values are scaled, the deadband is evaluated (scheduled mode only), and the row is written to Excel and optionally pushed to Google Sheets.
5. Any read failure that produces an exception is logged to the communication history and, if enabled, shown as a tray notification.

`Read now` always writes one sample immediately, bypassing the schedule, triggers and deadband.

## Data quality & timestamps

Every data row contains:

| Column | Example | Meaning |
|---|---|---|
| Date | `1405-09-18` | Date in the selected calendar (Jalali shown; default), local Asia/Tehran |
| Time | `13:42:05.123` | Local time; milliseconds if enabled |
| *(tag columns)* | `Temp (°C)` | Engineering value after scale/offset |
| UTC (ISO) | `2026-12-09T10:12:05.123Z` | Absolute timestamp, no ambiguity across time zones or DST |
| Seq | `1842` | Row number inside the sheet (survives restarts) |
| Quality | `Good` / `Uncertain` / `Gap` | OPC UA StatusCode severity or read/connection state |
| Note | `gap 95s` | Gap duration on recovery rows |

- **Good** — all tags read with a good status.
- **Uncertain** — at least one tag read failed or returned a non-good OPC UA status; the rest of the row is still valid.
- **Gap** — an explicit marker row written when the connection comes back: it records how long the PLC was unreachable, then normal logging continues. The outage ends at reconnection, so with trigger conditions the idle time until the next trigger edge is not counted as a gap. Because suppressed samples (deadband) have dedicated rows too, a gap row never hides missing data.

Older Excel files are upgraded automatically on the next write: missing meta columns and new tags are appended in place, and existing rows are left untouched.

## Deadband (exception reporting)

Configured per tag, in engineering units:

| Value | Behaviour |
|---|---|
| `0` | Write every sample (default, backwards compatible) |
| `> 0` | Write only when the change vs. the last written value is ≥ deadband |
| `1` on a `Bool` tag | Write only when the bit changes state |

A row is written if **any** tag passes. If nothing passes, the sample is skipped (no row). Small changes accumulate because comparison is against the last **written** value, not the previous poll.

Priority: triggers override the deadband (a trigger edge always writes), and `Read now` always writes.

## Excel output

- Default folder: `<Data folder>\<PLC name>\`.
- Default names (Jalali shown; the selected calendar is used):
  - `monthly` — `Line1_1405-09.xlsx` with one sheet per day (`1405-09-18`)
  - `daily` — `Line1_1405-09-18.xlsx`
  - `single` — `Line1.xlsx` with sheets `data`, `data-2`, … when rotating
- Rotation: new sheet after **max rows**; new file part `_p2` after **max size MB**.
- Custom name pattern with tokens: `{name}`, `{ym}` (1405-09), `{date}` (1405-09-18), `{year}`, `{month}`, `{day}` (all in the selected calendar) — e.g. `Line1_{date}_shiftA`.
- Writes are buffered (flush interval, default 30 s), saved atomically via a temp file + rename.
- If the workbook is open in Excel, rows are also buffered in `excel_pending.jsonl` inside the PLC folder and moved into the workbook automatically once the file is free — even after an app restart (a single log warning instead of data loss).
- The header is localized (English or Persian) and rewritten when the UI language changes; existing data columns are preserved.

## Google Sheets mirroring

Each PLC can mirror every written row into Google Sheets automatically. The app posts batches to a Google Apps Script web app, so no Google password, OAuth client or API key is stored in the app. The receiver creates a Google Sheet named after the local Excel file (for example `Line1_1405-09`) in the Drive of the account that authorized the script, remembers its id, and keeps appending to it. Apps Script answers a POST with a redirect; the app follows it correctly and retries only temporary network failures.

### Setup (one time)

1. Open **script.google.com** and create a **new project**. No spreadsheet is needed; the receiver creates one per local Excel file.
2. Delete the default code and paste [integrations/google_sheets.gs](integrations/google_sheets.gs). Replace `CHANGE_ME` with a long random secret and save.
3. **Deploy → New deployment → Web app**: Execute as **Me**, Who has access **Anyone**. Click Deploy and authorize.
4. Copy the **Web app URL**. It must end with `/exec`; the `/dev` link requires a Google sign-in and cannot be used.
5. In the app: PLC → **Storage → Google Sheets**, paste the `/exec` URL and the same secret, click **Test connection**, then save. The test sends a ping only and reports the exact problem (sign-in page, wrong token, HTTP error).
6. Start collection. The first batch creates a Google Sheet named after the local Excel file; inside it, a tab named with the selected-calendar date (for example `1405-09-18`) receives the header row and later samples append to it. The event log reports the created file and its link.
7. Optional: set **Max rows per sheet file** in the same Google Sheets section. When a new date tab starts and the current Google Sheet already holds that many data rows, the receiver creates the next part (`Line1_1405-09_p2`, `_p3`, …) and continues there. Tabs are never split between files, so reconnect sync stays exact. `0` = no limit; a fixed `SPREADSHEET_ID` disables rotation.

To write into one fixed spreadsheet instead (for example a shared file), create it, share it with the authorizing account, paste its id from the URL into `SPREADSHEET_ID` and deploy a new version. Automatically created files stay in that account's Drive; share them if others need access.

After editing the script, publish it again with **Deploy → Manage deployments → Edit → Version: New version**. If the tag list changes after a tab already has data, that tab keeps its old header row; the next date tab starts with the current headers.

Each batch is JSON:

```json
{
  "token": "my-secret",
  "batch_id": "5f0c...",
  "file": "Line1_1405-09.xlsx",
  "sheet": "1405-09-18",
  "headers": ["Date", "Time", "Temp (°C)", "UTC (ISO)", "Seq", "Quality", "Note"],
  "rows": [["1405-09-18", "13:42:05", 21.5, "2026-12-09T10:12:05.000Z", 1, "Good", ""]],
  "max_rows": 50000
}
```

Reliability:

- Rows that fail to upload are appended to `gsheet_outbox.jsonl` inside the PLC folder.
- The outbox is retried every 20 s and at application startup; it is flushed automatically when Google is reachable again.
- After every reconnect (and at startup) the app asks each sheet for its current row count (`op: "info"`) and sends the rows written while offline; if the tab differs from the Excel file — edited manually, missing rows or more rows than the local file — the tab is rewritten from the Excel file (`op: "sync"`), so the mirror always ends up complete.
- The receiver locks concurrent writes and ignores duplicate retries via `batch_id`, so a lost response does not duplicate rows.
- If **Max rows per sheet file** is set, a new day tab opens a new Google Sheet part (`_p2`, `_p3`, …) once the current part is full; existing tabs stay in the part that holds them, so sync remains exact.
- Cap: 50 MB. When exceeded, the oldest half is dropped and a warning is logged; the reconnect sync then fills the gap from the Excel file.
- A disk-full or write error is logged once (`storage.disk_full`) instead of silently dropping data.
- The outbox contains only mirrored data rows — never the URL token or credentials.

## Reports & history

- Every connection event, tag error, gap, export, service action and Google Sheets state change is stored in a local SQLite database (`history.db`).
- **Close & outage log** — when the application closes, the service stops, or Windows shuts down (or loses power), the log records the cause (`application closed by user`, `application closed externally`, `service stopped`, `Windows shutdown or restart`, `power outage or unexpected system shutdown`, or `unexpected termination`). On the next start the previous outage is reported with its duration, detected from the saved session state and, for unclean stops, the Windows System event log.
- The *Reports & communication history* tab filters by PLC, level and date range, shows per-PLC summaries (errors, warnings, totals, last event) and exports everything to a styled Excel report with dates in the selected calendar.
- The history can be cleared from the UI; counters (samples today, error counts) are persisted separately in `stats.json`.

## Windows service & autostart

For unattended logging (no logged-in session), install the data engine as a Windows service:

```bat
python service.py install
python service.py start
python service.py status
python service.py stop
python service.py remove
```

- Requires **Administrator** and `pywin32` (installed with `requirements.txt` on Windows).
- Service name: `PLCLoggerService`, display name: `PLC Logger`, automatic (delayed) start.
- The service runs the same configuration (`config.json`) and uses the data folder of the user who installed it.
- `python service.py run` runs the engine in the console for debugging.
- The packaged installer ships the desktop app only; install from source to use service mode.

Autostart (per user, minimized to tray) is available in the app settings and uses the Windows registry.

## Installation

**Easy way (recommended):** download `PLCLogger-Setup-<version>.exe` from [Releases](https://github.com/mojtaba-prj/PLC-Logger/releases/latest) and run it. It installs per user (no administrator rights needed), adds a Start Menu shortcut and an optional desktop shortcut, and runs on Windows 10/11 x64. Settings and data stay in `%APPDATA%\PLCLogger` and `Documents\PLC_Log_Data`.

**From source** (Python 3.10+, tested with 3.15):

```bat
git clone https://github.com/mojtaba-prj/PLC-Logger.git
cd PLC-Logger
python -m pip install -r requirements.txt
python main.py
```

or double-click `run.bat` (uses `pythonw` to start without a console window).

Useful flags:

```bat
python main.py --minimized   :: start in the system tray
python main.py --smoke       :: build the UI and exit (quick check)
```

First launch creates a simulator PLC so you can see data flowing immediately.

## Configuration & data locations

| Item | Path |
|---|---|
| Settings, PLCs, credentials | `%APPDATA%\PLCLogger\config.json` |
| Persistent counters | `%APPDATA%\PLCLogger\stats.json` |
| Communication history | `%APPDATA%\PLCLogger\history.db` |
| OPC UA client certificate | `%APPDATA%\PLCLogger\certs\` |
| Default data folder | `Documents\PLC_Log_Data\<PLC name>\` |
| Google Sheets outbox | `<PLC folder>\gsheet_outbox.jsonl` |
| Excel locked-file buffer | `<PLC folder>\excel_pending.jsonl` |

**Security note:** OPC UA usernames/passwords and the Google Sheets token are stored in `config.json` in plain text on the local machine (they are never part of this repository). Protect your Windows account, or use OPC UA security + per-PLC tokens and rotate them if the machine is shared. Settings backup (`.zip`) also contains these values — treat backups as confidential.

## Project structure

```
main.py                  GUI entry point (tray, themes, i18n)
service.py               Windows service control (install/start/stop/…)
run.bat                  Launch without console
app/
  models.py              PLC / tag / schedule / storage models
  store.py               Config, runtime counters, backup/restore
  worker.py              Sampling engine (OPC UA, S7, Modbus, simulator)
  calendars.py           Jalali / Gregorian / Hijri date conversion and formatting
  excel_writer.py        Excel writer, rotation, meta columns, upgrades
  gsheet.py              Google Sheets sync + persistent outbox
  history_db.py          SQLite event log
  reports.py             Excel report export
  modbus.py              Modbus TCP client and address parser
  certs.py               Self-signed OPC UA client certificate
  autostart.py           Registry autostart
  power.py               Prevent-sleep helper
  service.py             Headless engine used by the Windows service
  winservice.py          pywin32 service wrapper
  i18n.py                English / Persian strings
  ui/                    Main window, dialogs, guide, themes
packaging/               PyInstaller spec, Inno Setup installer script, icon, version info
integrations/            Apps Script receiver for Google Sheets mirroring
docs/screenshots/        UI screenshots used in this README
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| OPC UA: certificate rejected | Enable OPC UA server in TIA Portal, trust `client_cert.pem` on the PLC, then reconnect |
| S7: `optimized block access` error | Disable *Optimized block access* for the DB in TIA Portal, or use OPC UA |
| S7-300 cannot be reached | Check rack/slot (typ. 0/2), port 102 and PG/OP access |
| Modbus: illegal data address | Verify area and offset; some devices use 0-based offsets |
| Rows not written, Excel file open | Close the workbook; samples are buffered in `excel_pending.jsonl` and written automatically afterwards (even after an app restart) |
| Google Sheets test says token rejected | The token in the app must equal `SECRET` in the script; save the script, then deploy a new version |
| Google Sheets test shows a sign-in page | Deployment access is not **Anyone**; edit the deployment (Deploy → Manage deployments → Edit) |
| Google Sheets `/dev` URL rejected | Copy the `/exec` URL instead; `/dev` always requires a Google sign-in |
| Interval below 1 s unstable | Network/Python scheduling limits — raise the interval or use a faster PLC cycle |
| Persian text shows as squares in screenshots | Rendering-only issue in offscreen captures; the real UI uses system fonts |

## License

MIT © 2026 Mojtaba Hosseini — see [LICENSE](LICENSE).

---

<div dir="rtl" align="right">

# PLC Logger — دیتالاگر صنعتی پی‌ال‌سی

یک برنامهٔ ویندوزی برای ثبت داده‌های صنعتی از PLCهای زیمنس (S7-1200 و S7-300) از طریق OPC UA یا پروتکل مستقیم S7، و هر دستگاه Modbus TCP. هر نمونه در فایل اکسل با تاریخ در تقویم انتخابی (هجری شمسی، میلادی یا هجری قمری) و UTC، کیفیت داده، شمارهٔ ترتیب و علامت‌گذاری قطعی ذخیره می‌شود. رابط کاربری کاملاً دوزبانه (انگلیسی/فارسی با چیدمان راست‌به‌چپ) است و همان داده‌ها می‌توانند با صف آفلاین پایدار به Google Sheets هم منتقل شوند.

## تصاویر برنامه

### صفحهٔ اصلی

![صفحهٔ اصلی — فهرست PLC، آمار و لاگ زنده](docs/screenshots/main-fa.png)

### جدول تگ‌ها

![جدول تگ‌ها در ویرایشگر PLC](docs/screenshots/tags-fa.png)

### تاریخچهٔ ارتباطات

![تاریخچهٔ ارتباطات با فیلترها و رنگ‌بندی سطح](docs/screenshots/history-fa.png)

- **چهار نوع اتصال:** OPC UA زیمنس، S7 مستقیم (Snap7)، Modbus TCP و شبیه‌ساز داخلی برای تست بدون سخت‌افزار.
- **چند PLC هم‌زمان:** هر PLC اتصال، زمان‌بندی، تگ‌ها، تریگرها و پوشهٔ ذخیرهٔ مستقل دارد؛ شروع/توقف، خواندن فوری، ویرایش و حذف (هم از منوی راست‌کلیک).
- **زمان‌بندی انعطاف‌پذیر:** ثانیه (تا ۰٫۱ ثانیه بسته به شبکه)، دقیقه، ساعت، روز، یا ماهانه در روز و ساعت مشخص بر اساس تقویم انتخابی.
- **مقیاس‌گذاری تگ:** نام، آدرس، نوع داده، واحد، ضریب و آفست (`مقدار × ضریب + آفست`).
- **تگ متنی (String):** خواندن متن با حداکثر طول مشخص برای هر تگ: گرهٔ متنی OPC UA، رشتهٔ Siemens در آدرس بایتی (`DBB`/`MB`/`IB`/`QB`) یا متن UTF-8 از رجیسترهای `HR`/`IR` در Modbus. متن بدون تغییر در اکسل و Google Sheets ذخیره می‌شود و باند مردهٔ مثبت یعنی ثبت فقط هنگام تغییر متن.
- **شرط تریگر:** یک یا چند بیت Bool؛ ثبت با لبهٔ بالا رونده (ANY / ALL) یا به‌صورت پیوسته تا وقتی بیت‌ها روشن می‌مانند (یک بیت روشن / چند بیت روشن). جدول تریگرها ستون **آخرین فعال‌سازی** را برای هر بیت نشان می‌دهد و این زمان در تنظیمات PLC ذخیره می‌ماند.
- **Deadband برای هر تگ:** ردیف فقط وقتی نوشته می‌شود که مقدار به‌اندازهٔ کافی تغییر کرده باشد.
- **زمان استاندارد و کیفیت داده:** زمان محلی در تقویم انتخابی، UTC ISO-8601 با میلی‌ثانیه، شمارهٔ ترتیب در هر شیت، کیفیت Good/Uncertain/Gap و ردیف Gap با مدت قطعی. ردیف‌های Gap قرمز روشن و خانه‌های تگ‌هایی که خوانده نشده‌اند زرد روشن رنگ می‌شوند و نام آن‌ها در ستون یادداشت می‌آید.
- **تقویم انتخابی:** هجری شمسی، میلادی یا هجری قمری از مسیر تنظیمات ← تقویم؛ روی تاریخ در اکسل، نام فایل و شیت، فیلتر تاریخچه و گزارش‌ها اعمال می‌شود و ستون UTC تغییری نمی‌کند.
- **ذخیره در اکسل:** حالت ماهانه/روزانه/تک‌فایل، چرخش شیت بر اساس تعداد ردیف، چرخش فایل بر اساس حجم، الگوی نام دلخواه، ذخیرهٔ اتمیک و رفتار امن وقتی فایل در Excel باز است.
- **ذخیره‌سازی مقاوم و بازیابی:** هر ذخیره اتمیک و همراه با `fsync` است، نمونه‌های بافرشده در فایل موقت روی دیسک نگهداری و پس از تغییر فهرست تگ‌ها بر اساس نام تگ هم‌تراز می‌شوند، فایل `config.json` خراب پیش از بازیابی از `config.json.bak` نسخهٔ پشتیبان می‌گیرد و PLCها پاک نمی‌شوند، و قفل موتور از نوشتن هم‌زمان برنامه و سرویس روی یک فایل جلوگیری می‌کند. تلاش‌های مجدد Google Sheets از `batch_id` ثابت استفاده می‌کنند تا دسته‌ای تکراری ثبت نشود و بستن فایل قفل‌شده در Excel دارای مهلت زمانی است و تغییرات ذخیره‌نشدهٔ کاربر را دور نمی‌ریزد.
- **آینهٔ Google Sheets:** گیرندهٔ Apps Script برای هر فایل اکسل محلی یک Google Sheet هم‌نام می‌سازد و ردیف‌ها را به آن اضافه می‌کند؛ با رسیدن به سقف سطر اختیاری، فایل بعدی (`_p2`، `_p3`، …) ساخته می‌شود. صف پایدار JSONL (سقف ۵۰ مگابایت) هنگام قطعی اینترنت و تخلیهٔ خودکار پس از اتصال یا در شروع بعدی، به‌همراه سینک کامل فایل اکسل با شیت.
- **تاریخچهٔ ارتباطات:** پایگاه SQLite با فیلتر PLC/سطح/بازهٔ زمانی و خروجی گزارش اکسل.
- **شمارنده‌های ماندگار:** «نمونه‌های امروز» (ریست روزانه) و تعداد خطای هر PLC پس از بستن برنامه حفظ می‌شوند؛ شمارنده خطای هر PLC را می‌توان جداگانه (از نوار ابزار یا راست‌کلیک) پس از تأیید پاک کرد؛ صفر شدن فوراً ذخیره و در تاریخچه ثبت می‌شود.
- **رابط دوزبانه:** انگلیسی/فارسی راست‌به‌چپ، تم روشن و تاریک، سینی سیستم و اعلان قطعی. لاگ زنده تاریخ کامل و ساعت هر سطر را نشان می‌دهد و بازهٔ تاریخ در تاریخچه تا زمانی که تغییر نکرده باشد، نیمه‌شب خودکار به روز جدید می‌رود.
- **درباره و به‌روزرسانی:** پنجرهٔ «درباره» با نسخه، ایمیل توسعه‌دهنده و لینک گیت‌هاب؛ بررسی نسخه جدید در گیت‌هاب، دانلود فایل نصب و اجرای آن. بررسی خودکار در شروع اجرا از تنظیمات قابل خاموش‌کردن است.
- **قابلیت‌های عملیاتی:** اجرا به‌صورت سرویس ویندوز، اجرا هنگام بالا آمدن ویندوز، جلوگیری از خواب سیستم و پشتیبان‌گیری/بازیابی کامل تنظیمات. نصب‌کننده ابتدا نمونهٔ باز را می‌بندد (به‌صورت امن با `--quit`)، فقط فایل‌های برنامه را جای‌گزین می‌کند و در پایان امکان اجرای دوباره را می‌دهد؛ تنظیمات و داده‌ها در `%APPDATA%\PLCLogger` دست‌نخورده می‌مانند.

## اتصال‌های پشتیبانی‌شده

| نوع | کتابخانه | آدرس‌دهی | نکته |
|---|---|---|---|
| OPC UA | `asyncua` | NodeId مثل `ns=3;s="DB1"."Temp"` | امنیت None یا Basic256Sha256 با یوزر/پس و گواهی خودامضا |
| S7 مستقیم | `python-snap7` | `DB1.DBD0`، `DB1.DBX8.0`، `M10.0`، `I0.1`، `Q0.0` | بلاک‌های DB باید در TIA Portal غیر Optimized باشند |
| Modbus TCP | کلاینت داخلی | `HR:0`، `IR:10`، `C:5`، `DI:3`، بیت `HR:0.3` یا `40001/30001/10001/00001` | Unit ID و ترتیب کلمات ABCD/BADC/CDAB/DCBA |
| شبیه‌ساز | داخلی | — | تولید مقادیر شبیه‌سازی‌شده برای دمو و تست |

انواع داده: `Bool`، `Byte`، `Int`، `Word`، `DInt`، `DWord`، `Real` و `String`. تگ String رشتهٔ Siemens را در S7 (آدرس بایتی، حداکثر ۲۵۴ کاراکتر)، متن UTF-8 را از رجیسترهای Modbus (`ceil(طول/۲)` رجیستر) یا هر گرهٔ متنی OPC UA می‌خواند؛ ضریب و آفست فقط برای تگ‌های عددی است.

برای OPC UA امن، گواهی خودامضای کلاینت در `%APPDATA%\PLCLogger\certs` ساخته می‌شود؛ آن را در PLC مورد اعتماد قرار دهید.

## نحوهٔ نمونه‌برداری

1. اتصال برقرار و سپس طبق زمان‌بندی PLC بیدار می‌شود.
2. اگر تریگر تعریف شده باشد، ابتدا بیت‌ها خوانده می‌شوند و نمونه فقط وقتی ثبت می‌شود که شرط تریگر برقرار باشد: با لبهٔ بالا رونده (خاموش→روشن) در حالت ANY / ALL، یا در هر خواندن زمان‌بندی‌شده تا وقتی دست‌کم یک بیت (یک بیت روشن) یا همهٔ بیت‌ها (چند بیت روشن) بالا هستند.
3. همهٔ تگ‌ها خوانده می‌شوند؛ خطای خواندن تگ کیفیت را `Uncertain` و خطای اتصال PLC را «قطع» می‌کند و تلاش مجدد زمان‌بندی می‌شود.
4. مقدارها مقیاس‌گذاری، Deadband بررسی و ردیف در اکسل (و در صورت تنظیم، Google Sheets) نوشته می‌شود.
5. خطاها در تاریخچهٔ ارتباطات ثبت و در صورت فعال بودن به‌صورت اعلان سیستم نشان داده می‌شوند.

دکمهٔ **خواندن فوری** همیشه یک نمونهٔ فوری می‌نویسد و زمان‌بندی، تریگر و Deadband را نادیده می‌گیرد.

## کیفیت داده و زمان

- **تاریخ/ساعت در تقویم انتخابی:** زمان محلی تهران، با میلی‌ثانیه در صورت فعال بودن گزینه.
- **UTC (ISO):** مثل `2026-12-09T10:12:05.123Z`؛ بدون ابهام بین مناطق زمانی و تغییر ساعت.
- **Seq:** شمارهٔ ردیف داخل شیت (پس از ری‌استارت هم ادامه می‌یابد).
- **Quality:** `Good` (همه‌چیز سالم)، `Uncertain` (خطای خواندن یک یا چند تگ)، `Gap` (ردیف نشانگر قطعی).
- **Note:** در ردیف Gap مدت قطعی نوشته می‌شود (مثل `gap 95s`).

ردیف Gap هنگام بازگشت ارتباط نوشته می‌شود تا هیچ بازهٔ گم‌شده‌ای در لاگ پنهان نماند. پایان قطعی همان لحظهٔ برقراری مجدد است؛ بنابراین در حالت تریگر، زمان انتظار تا فعال‌شدن تریگر بعدی جزو Gap حساب نمی‌شود. فایل‌های اکسل قدیمی هنگام نوشتن بعدی به‌طور خودکار ارتقا می‌یابند: ستون‌های جدید و تگ‌های تازه در جای مناسب اضافه می‌شوند و ردیف‌های قبلی دست نمی‌خورند.

## Deadband (ثبت استثنا)

برای هر تگ بر حسب واحد مهندسی:

| مقدار | رفتار |
|---|---|
| `0` | هر نمونه نوشته می‌شود (پیش‌فرض) |
| `> 0` | فقط وقتی تغییر نسبت به آخرین مقدار نوشته‌شده ≥ Deadband باشد |
| `1` روی تگ Bool | فقط با تغییر وضعیت بیت |

اگر حداقل یک تگ شرط را رد کند، ردیف نوشته می‌شود؛ در غیر این صورت نمونه حذف می‌شود. چون مقایسه با آخرین مقدار **نوشته‌شده** است، تغییرهای کوچک تجمیع می‌شوند.

اولویت: تریگر بر Deadband مقدم است (لبهٔ تریگر همیشه می‌نویسد) و «خواندن فوری» همیشه می‌نویسد.

## خروجی اکسل

- پوشهٔ پیش‌فرض: `<پوشهٔ داده>\<نام PLC>\`.
- نام‌گذاری پیش‌فرض (نمونه با تقویم شمسی؛ تاریخ‌ها از تقویم انتخابی می‌آیند): ماهانه → `Line1_1405-09.xlsx` با یک شیت برای هر روز (`1405-09-18`)؛ روزانه → `Line1_1405-09-18.xlsx`؛ تک‌فایل → `Line1.xlsx` با شیت‌های `data`، `data-2` و…
- چرخش: شیت جدید پس از **حداکثر ردیف**؛ فایل جدید `_p2` پس از **حداکثر حجم**.
- الگوی نام دلخواه با توکن‌های `{name}`، `{ym}`، `{date}`، `{year}`، `{month}`، `{day}` (همه بر اساس تقویم انتخابی).
- نوشتن با بافر (پیش‌فرض هر ۳۰ ثانیه) و ذخیرهٔ اتمیک؛ اگر فایل در Excel باز باشد، ردیف‌ها در `excel_pending.jsonl` داخل پوشهٔ PLC هم ذخیره می‌شوند و به‌محض آزاد شدن فایل — حتی پس از بسته و باز شدن برنامه — خودکار به اکسل منتقل می‌شوند (بدون از دست رفتن داده).
- عنوان ستون‌ها با زبان رابط هماهنگ است و هنگام تغییر زبان بازنویسی می‌شود؛ داده‌های قبلی حفظ می‌شوند.

## آینهٔ Google Sheets

هر PLC می‌تواند همهٔ ردیف‌های نوشته‌شده را به‌صورت خودکار در Google Sheets ثبت کند. برنامه دسته‌ها را به Web App ساخته‌شده با Google Apps Script می‌فرستد؛ بنابراین هیچ رمز گوگل، OAuth یا کلید API در برنامه ذخیره نمی‌شود. گیرنده یک Google Sheet هم‌نام فایل اکسل محلی (مثلاً `Line1_1405-09`) در Drive حسابی که اسکریپت را تأیید کرده می‌سازد، شناسهٔ آن را نگه می‌دارد و دسته‌های بعدی را به همان فایل اضافه می‌کند. Apps Script به POST با یک ریدایرکت پاسخ می‌دهد؛ برنامه آن را درست دنبال می‌کند و فقط خطاهای موقت شبکه را دوباره تلاش می‌کند.

### راه‌اندازی (یک بار)

1. **script.google.com** را باز کنید و یک **پروژهٔ جدید** بسازید. به فایل شیت از قبل ساخته‌شده نیازی نیست؛ گیرنده برای هر فایل اکسل محلی یکی می‌سازد.
2. کد پیش‌فرض را پاک کنید و محتوای [integrations/google_sheets.gs](integrations/google_sheets.gs) را جای‌گذاری کنید. مقدار `CHANGE_ME` را با یک رمز طولانی تصادفی عوض و ذخیره کنید.
3. **Deploy → New deployment → Web app**: گزینهٔ Execute as روی **Me** و Who has access روی **Anyone** باشد. Deploy را بزنید و اجازهٔ دسترسی را تأیید کنید.
4. آدرس **Web app** را کپی کنید؛ باید به `/exec` ختم شود. لینک `/dev` نیازمند ورود با حساب گوگل است و کار نمی‌کند.
5. در برنامه: PLC → **Storage → Google Sheets**، آدرس `/exec` و همان رمز را وارد کنید، **Test connection** را بزنید و ذخیره کنید. این آزمایش فقط یک ping می‌فرستد و مشکل دقیق را نشان می‌دهد (صفحهٔ ورود، توکن اشتباه، خطای HTTP).
6. جمع‌آوری را شروع کنید. اولین دسته یک Google Sheet با نام فایل اکسل محلی می‌سازد؛ داخل آن شیتی با تاریخ تقویم انتخابی (مثلاً `1405-09-18`) سرستون‌ها را می‌گیرد و نمونه‌های بعدی به آن اضافه می‌شوند. لاگ رویدادها فایل ساخته‌شده و لینک آن را نشان می‌دهد.
7. اختیاری: در همان بخش Google Sheets مقدار **حداکثر سطر در هر فایل شیت** را تنظیم کنید. وقتی شیت یک روز جدید شروع شود و فایل گوگل‌شیت فعلی این تعداد سطر داده داشته باشد، گیرنده فایل بعدی (`Line1_1405-09_p2`، `_p3`، …) را می‌سازد و ادامه را در آن می‌نویسد. یک شیت هرگز بین دو فایل تقسیم نمی‌شود تا سینک پس از قطعی دقیق بماند. `0` = بدون محدودیت؛ با `SPREADSHEET_ID` ثابت، چرخش غیرفعال است.

برای استفاده از یک شیت ثابت (مثلاً فایل اشتراکی)، آن را بسازید، با حساب تأییدکنندهٔ اسکریپت به اشتراک بگذارید، شناسهٔ آن را از URL در `SPREADSHEET_ID` بگذارید و نسخهٔ جدید Deploy کنید. فایل‌های خودکار در Drive همان حساب می‌مانند؛ برای دسترسی دیگران آن‌ها را به اشتراک بگذارید.

پس از هر ویرایش اسکریپت، از **Deploy → Manage deployments → Edit → Version: New version** نسخهٔ جدید منتشر کنید. اگر فهرست تگ‌ها بعد از پرشدن یک شیت تغییر کند، همان شیت سرستون‌های قبلی را نگه می‌دارد؛ شیت تاریخ بعدی با سرستون‌های جدید ساخته می‌شود.

قالب هر دسته JSON است:

```json
{
  "token": "my-secret",
  "batch_id": "5f0c...",
  "file": "Line1_1405-09.xlsx",
  "sheet": "1405-09-18",
  "headers": ["Date", "Time", "Temp (°C)", "UTC (ISO)", "Seq", "Quality", "Note"],
  "rows": [["1405-09-18", "13:42:05", 21.5, "2026-12-09T10:12:05.000Z", 1, "Good", ""]],
  "max_rows": 50000
}
```

پایداری:

- ردیف‌های ارسال‌نشده در `gsheet_outbox.jsonl` داخل پوشهٔ همان PLC ذخیره می‌شوند.
- تلاش مجدد هر ۲۰ ثانیه و در شروع برنامه؛ پس از برقراری دسترسی به گوگل، صف خودکار تخلیه می‌شود.
- پس از هر اتصال دوباره (و در شروع برنامه) تعداد سطرهای فعلی هر شیت از گیرنده پرسیده می‌شود (`op: "info"`) و سطرهایی که در زمان قطعی نوشته شده‌اند ارسال می‌گردند؛ اگر شیت با فایل اکسل اختلاف داشته باشد — ویرایش دستی، سطر کمتر یا سطر بیشتر — شیت از روی فایل اکسل بازنویسی می‌شود (`op: "sync"`) تا آینه همیشه کامل باشد.
- گیرنده نوشتن‌های هم‌زمان را قفل می‌کند و تلاش‌های تکراری را با `batch_id` نادیده می‌گیرد تا پاسخ گم‌شده باعث تکرار سطر نشود.
- اگر **حداکثر سطر در هر فایل شیت** تنظیم شده باشد، شیت هر روز جدید پس از پرشدن فایل فعلی در یک فایل گوگل‌شیت تازه (`_p2`، `_p3`، …) نوشته می‌شود؛ شیت‌های قبلی در همان فایل خود می‌مانند تا سینک دقیق بماند.
- سقف ۵۰ مگابایت؛ در صورت عبور، قدیمی‌ترین نصف حذف و هشدار ثبت می‌شود و سینک پس از اتصال، این فاصله را از فایل اکسل پر می‌کند.
- خطای پر بودن دیسک یک بار در لاگ ثبت می‌شود (`storage.disk_full`).
- صف فقط شامل ردیف‌های داده است و توکن یا رمز در آن ذخیره نمی‌شود.

## گزارش و تاریخچه

- هر رویداد اتصال، خطای تگ، Gap، خروجی گرفتن، عملیات سرویس و وضعیت Google Sheets در پایگاه SQLite محلی (`history.db`) ثبت می‌شود.
- **ثبت علت بسته شدن و وقفه:** هنگام بسته شدن برنامه، توقف سرویس یا خاموش شدن ویندوز (یا قطع برق)، علت در لاگ نوشته می‌شود (بسته شدن توسط کاربر، بسته شدن بیرونی، توقف سرویس، خاموش شدن یا راه‌اندازی مجدد ویندوز، قطع برق یا خاموشی غیرمنتظره، یا بسته شدن غیرمنتظره). در شروع بعدی، وقفهٔ قبلی همراه با مدت آن گزارش می‌شود؛ تشخیص از وضعیت ذخیره‌شدهٔ نشست و برای توقف‌های غیرعادی از رویدادنگار System ویندوز انجام می‌گیرد.
- تب «گزارش و تاریخچه ارتباطات» فیلتر بر اساس PLC، سطح و بازهٔ زمانی، خلاصهٔ هر PLC (خطا، هشدار، تعداد، آخرین رویداد) و خروجی اکسل با تاریخ در تقویم انتخابی دارد.
- تاریخچه از رابط کاربری قابل پاک‌سازی است؛ شمارنده‌ها جداگانه در `stats.json` نگهداری می‌شوند.

## سرویس ویندوز و اجرای خودکار

```bat
python service.py install
python service.py start
python service.py status
python service.py stop
python service.py remove
```

- نیازمند دسترسی Administrator و `pywin32`.
- نام سرویس `PLCLoggerService` با نمایش «PLC Logger» و شروع خودکار (تأخیری).
- سرویس همان `config.json` را استفاده می‌کند و پوشهٔ داده متعلق به کاربر نصب‌کننده است.
- `python service.py run` موتور را در کنسول برای عیب‌یابی اجرا می‌کند.
- نسخهٔ نصبی فقط برنامهٔ دسکتاپ را دارد؛ برای حالت سرویس، نصب از سورس لازم است.

اجرای خودکار هنگام بالا آمدن ویندوز (به‌صورت مینیمایز در سینی سیستم) از تنظیمات برنامه و از طریق رجیستری ویندوز فعال می‌شود.

## نصب

**روش ساده (پیشنهادی):** فایل `PLCLogger-Setup-<version>.exe` را از [انتشارها](https://github.com/mojtaba-prj/PLC-Logger/releases/latest) دانلود و اجرا کنید. نصب در پوشهٔ کاربر انجام می‌شود (بدون نیاز به دسترسی مدیر)، میان‌بر منوی Start و به‌صورت اختیاری میان‌بر دسکتاپ ساخته می‌شود و روی ویندوز ۱۰/۱۱ ۶۴بیتی اجرا می‌شود. تنظیمات و داده‌ها در `%APPDATA%\PLCLogger` و `Documents\PLC_Log_Data` باقی می‌مانند.

**از سورس** (پایتون ۳٫۱۰ به بالا، تست‌شده با ۳٫۱۵):

```bat
git clone https://github.com/mojtaba-prj/PLC-Logger.git
cd PLC-Logger
python -m pip install -r requirements.txt
python main.py
```

یا فقط `run.bat` را اجرا کنید. در اولین اجرا یک PLC شبیه‌ساز ساخته می‌شود تا بلافاصله جریان داده را ببینید.

## مسیر تنظیمات و داده‌ها

| مورد | مسیر |
|---|---|
| تنظیمات، PLCها، اعتبارنامه‌ها | `%APPDATA%\PLCLogger\config.json` |
| شمارنده‌های ماندگار | `%APPDATA%\PLCLogger\stats.json` |
| تاریخچهٔ ارتباطات | `%APPDATA%\PLCLogger\history.db` |
| گواهی OPC UA | `%APPDATA%\PLCLogger\certs\` |
| پوشهٔ دادهٔ پیش‌فرض | `Documents\PLC_Log_Data\<نام PLC>\` |
| صف Google Sheets | `<پوشهٔ PLC>\gsheet_outbox.jsonl` |
| بافر فایل قفل‌شدهٔ اکسل | `<پوشهٔ PLC>\excel_pending.jsonl` |

**هشدار امنیتی:** نام کاربری/رمز OPC UA و توکن Google Sheets به‌صورت متن ساده در `config.json` روی همان رایانه ذخیره می‌شوند (هرگز در این مخزن قرار ندارند). از حساب ویندوز محافظت کنید و در محیط‌های اشتراکی توکن‌ها را دوره‌ای تغییر دهید. فایل پشتیبان `.zip` نیز شامل همین مقادیر است و باید محرمانه بماند.

## عیب‌یابی

| نشانه | راه‌حل |
|---|---|
| OPC UA: گواهی رد می‌شود | سرور OPC UA را در TIA فعال و `client_cert.pem` را در PLC مورد اعتماد کنید |
| S7: خطای Optimized block | در TIA گزینهٔ Optimized block access بلاک DB را خاموش کنید یا از OPC UA استفاده کنید |
| S7-300 متصل نمی‌شود | Rack/Slot (معمولاً 0/2)، پورت 102 و دسترسی PG/OP را بررسی کنید |
| Modbus: illegal data address | ناحیه و آفست را بررسی کنید؛ بعضی دستگاه‌ها آفست صفرمبنا دارند |
| ردیف نوشته نمی‌شود، فایل اکسل باز است | فایل را ببندید؛ نمونه‌ها در `excel_pending.jsonl` بافر می‌شوند و بعد از آزاد شدن (حتی پس از باز شدن مجدد برنامه) خودکار نوشته می‌شوند |
| Google Sheets توکن را رد می‌کند | توکن برنامه باید با `SECRET` در اسکریپت یکسان باشد؛ ذخیره و نسخهٔ جدید Deploy کنید |
| Google Sheets صفحهٔ ورود نشان می‌دهد | دسترسی نشر روی **Anyone** نیست؛ از Deploy → Manage deployments → Edit اصلاح کنید |
| آدرس `/dev` رد می‌شود | آدرس `/exec` را کپی کنید؛ لینک `/dev` همیشه ورود گوگل می‌خواهد |
| فاصلهٔ کمتر از ۱ ثانیه ناپایدار است | محدودیت زمان‌بندی شبکه/پایتون؛ فاصله را بیشتر کنید |

## مجوز

MIT © ۲۰۲۶ مجتبی حسینی — فایل [LICENSE](LICENSE).

</div>
