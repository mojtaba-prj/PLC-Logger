from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from ..i18n import get_language, t
from .theme import is_dark

_LIGHT_CSS = """
<style>
body { font-size: 13px; line-height: 1.55; color: #1B1B1B; background: transparent; }
h1 { font-size: 21px; margin-bottom: 2px; }
h2 { font-size: 15px; border-bottom: 1px solid #E5E5E5; padding-bottom: 4px;
     margin-top: 22px; margin-bottom: 8px; }
code { background: #F3F3F3; padding: 1px 5px; border-radius: 4px;
       font-family: Consolas, monospace; font-size: 12px; }
table { border-collapse: collapse; width: 100%; margin: 8px 0; }
th, td { border: 1px solid #E0E0E0; padding: 5px 8px; vertical-align: top; }
th { background: #F5F5F5; }
.note { background: #EFF6FC; border-left: 4px solid #0067C0; padding: 8px 12px;
        border-radius: 4px; margin: 8px 0; }
.warn { background: #FFF4CE; border-left: 4px solid #9D5D00; padding: 8px 12px;
        border-radius: 4px; margin: 8px 0; }
li { margin-bottom: 3px; }
</style>
"""

_DARK_CSS = """
<style>
body { font-size: 13px; line-height: 1.55; color: #E8E8E8; background: transparent; }
h1 { font-size: 21px; margin-bottom: 2px; color: #FFFFFF; }
h2 { font-size: 15px; border-bottom: 1px solid #3A3A3A; padding-bottom: 4px;
     margin-top: 22px; margin-bottom: 8px; color: #FFFFFF; }
h3 { color: #F0F0F0; }
code { background: #2D2D2D; color: #E8E8E8; padding: 1px 5px; border-radius: 4px;
       font-family: Consolas, monospace; font-size: 12px; }
table { border-collapse: collapse; width: 100%; margin: 8px 0; }
th, td { border: 1px solid #3A3A3A; padding: 5px 8px; vertical-align: top; }
th { background: #2B2B2B; color: #F0F0F0; }
.note { background: #102A3A; border-left: 4px solid #4CC2FF; padding: 8px 12px;
        border-radius: 4px; margin: 8px 0; color: #E8E8E8; }
.warn { background: #3A2E10; border-left: 4px solid #FCE100; padding: 8px 12px;
        border-radius: 4px; margin: 8px 0; color: #F5F5F5; }
a { color: #4CC2FF; }
li { margin-bottom: 3px; }
</style>
"""


def _css() -> str:
    return _DARK_CSS if is_dark() else _LIGHT_CSS

_GUIDE_EN = """
<h1>PLC Logger — User guide</h1>
<p>This application reads data from Siemens S7-1200 / S7-300 PLCs and other devices on a
schedule and stores every sample in Excel with date and time in the selected calendar
(Jalali, Gregorian or Hijri). Three
protocols are supported: OPC UA (native server on the PLC), direct S7 (Snap7) and
Modbus TCP.</p>

<h2>1. Quick start</h2>
<ol>
<li>On the first run, a <b>Sample PLC (Simulator)</b> is created automatically. It
writes real Excel files without any hardware, so you can try everything safely.</li>
<li>Select the PLC row and click <b>Edit</b> to open its settings, or click
<b>Add PLC</b> to create a new one.</li>
<li>In the tags page, add at least one data address (tag). Check the address format below.</li>
<li>Click <b>Start</b> (or <b>Start all</b>). The status column turns green and the
last sample time appears within a few seconds.</li>
<li>Click <b>Open folder</b> to see the generated Excel file in Explorer.</li>
<li>Right-click a PLC row for a quick menu (start/stop, read now, edit, tags, folder,
delete). <b>Delete</b> removes only the PLC definition; Excel files and history stay on
disk.</li>
</ol>
<div class="note">Tip: <b>Test connection</b> in the PLC window connects once and reads
the first tag, so you can verify wiring and addresses before starting collection.</div>

<h2>2. Adding a PLC — OPC UA</h2>
<ul>
<li><b>Endpoint URL</b>: e.g. <code>opc.tcp://192.168.0.10:4840</code>.</li>
<li><b>Security</b>: <code>None</code> for a simple test network, or
<code>Basic256Sha256</code> with Sign &amp; Encrypt for production.</li>
<li>For Basic256Sha256 the client certificate is generated automatically in
<code>%APPDATA%\\PLCLogger\\certs</code>. Export/import it into the PLC's trusted
certificates list (TIA Portal: OPC UA server → Security → Trusted client certificates).</li>
<li>Optionally enter a username and password if the server requires authentication.</li>
</ul>
<p>In TIA Portal enable the OPC UA server (CPU properties → OPC UA → Server) and make
sure the interface is activated on the correct network.</p>

<h2>3. Adding a PLC — direct S7</h2>
<ul>
<li>Enter the PLC IP address. Port is usually <code>102</code>.</li>
<li>Defaults: S7-1200 → Rack <code>0</code>, Slot <code>1</code>;
S7-300 → Rack <code>0</code>, Slot <code>2</code>.</li>
<li>S7-300 has no native OPC UA server, so use direct S7 for it.</li>
</ul>
<div class="warn">In TIA Portal the CPU must allow PUT/GET communication
(CPU properties → Protection &amp; Security → Connection mechanisms → permit PUT/GET).
For S7-1200 also disable "Optimized block access" in the DB properties, otherwise
direct reads fail.</div>

<h3>Modbus TCP</h3>
<ul>
<li>Enter the Modbus server <b>IP</b> and <b>port</b> (default <code>502</code>).</li>
<li><b>Unit / Slave ID</b> is usually <code>1</code> for a PLC/ gateway; use the RTU
slave number when a Modbus TCP-to-RTU gateway is in front of the device.</li>
<li><b>32-bit byte order</b> decides how two holding registers form Int32/UInt32/Float:
<code>ABCD</code> (big-endian, default), <code>BADC</code>, <code>CDAB</code> or
<code>DCBA</code>. If a Float32 looks wrong, try another order.</li>
<li>Tag addresses: <code>HR:0</code> (holding register), <code>IR:10</code> (input
register), <code>C:5</code> (coil) and <code>DI:3</code> (discrete input). Classic
references <code>40001</code> / <code>30001</code> / <code>10001</code> /
<code>00001</code> are also accepted.</li>
<li>For a single bit inside a register use a bit suffix with data type Bool, e.g.
<code>HR:10.3</code>.</li>
<li>Data types map as: Bool (bit/coil), Byte (0–255), Int (Int16), Word (UInt16),
DInt (Int32), DWord (UInt32) and Real (Float32).</li>
<li><b>String</b> tags read <code>ceil(length / 2)</code> registers as UTF-8 text
(e.g. length 16 → 8 registers); a NUL byte ends the text. Use HR/IR without a bit suffix.</li>
</ul>
<div class="note">Modbus is read-only in this app (functions 1–4). Leave a small gap
between tags of different devices; requests are sent per tag with a timeout per PLC.</div>

<h2>4. Tags and addresses</h2>
<table>
<tr><th>Address</th><th>Data type</th><th>Meaning</th></tr>
<tr><td><code>DB1.DBD0</code></td><td>Real / DInt / DWord</td><td>Double word in data block 1, byte 0</td></tr>
<tr><td><code>DB1.DBX0.0</code></td><td>Bool</td><td>Bit 0 of byte 0 in DB1</td></tr>
<tr><td><code>DB1.DBW2</code></td><td>Int / Word</td><td>Word in DB1, byte 2</td></tr>
<tr><td><code>MW20</code></td><td>Int / Word</td><td>Memory word 20</td></tr>
<tr><td><code>M10.0</code></td><td>Bool</td><td>Memory bit 10.0</td></tr>
<tr><td><code>I0.0</code> / <code>QW2</code></td><td>Bool / Word</td><td>Input / output area</td></tr>
<tr><td><code>DB1.DBB10</code></td><td>String</td><td>Siemens String in DB1, byte 10 (tag max length)</td></tr>
</table>
<p>For OPC UA, the address is the NodeId, e.g.
<code>ns=3;s="DB1".Temperature</code> or <code>ns=4;i=1234</code>.</p>
<p><b>String tags:</b> OPC UA reads any text node (no length needed); S7 reads a Siemens
String from a byte address (<code>DBB/MB/IB/QB</code>, max 254 chars); Modbus reads UTF-8
text from HR/IR registers. Scale and offset apply to numeric tags only.</p>

<h2>5. Scaling and units</h2>
<p>Each tag can be converted to engineering units. The stored value is:</p>
<p><code>value = raw × scale + offset</code></p>
<table>
<tr><th>Signal</th><th>Raw range</th><th>Scale</th><th>Offset</th><th>Unit</th></tr>
<tr><td>Level 0–100 %</td><td>0–27648</td><td>0.0036169</td><td>0</td><td>%</td></tr>
<tr><td>Pressure 0–16 bar</td><td>0–27648</td><td>0.0005787</td><td>0</td><td>bar</td></tr>
<tr><td>Temperature in tenths of °C</td><td>253 → 25.3</td><td>0.1</td><td>0</td><td>°C</td></tr>
</table>
<p>The unit is appended to the Excel column header, e.g. <code>Temperature (°C)</code>.</p>

<h2>6. Scheduling</h2>
<ul>
<li><b>Seconds</b> — fast values, e.g. every 2 s. The minimum is 0.1 s; lower
values are clamped. Very small intervals are limited by the PLC and network
response time, so pick a value your device can sustain.</li>
<li><b>Minutes</b> — process trends, e.g. every 5 min.</li>
<li><b>Hours</b> — slowly changing counters, e.g. every 1 h.</li>
<li><b>Days</b> — every N × 24 h from the start of collection.</li>
<li><b>Monthly</b> — once a month on a chosen day of the calendar selected in
Settings (Jalali, Gregorian or Hijri) and a chosen time, e.g. day 1 at 08:00.
If the month has fewer days, its last day is used.</li>
</ul>
<div class="note">All schedules use the Tehran time zone. In monthly mode the app waits
for the scheduled moment; <b>Read now</b> forces an extra sample at any time.</div>

<h3>Trigger bits (edge or ON condition)</h3>
<p>The PLC → <b>Trigger condition</b> tab lets you add one or more bit addresses. When the
list is not empty, data rows are written only when the trigger condition holds; the
schedule still defines how often the PLC is read. <b>Any trigger</b>: each bit writes a
row on its own rising edge (0 → 1). <b>All triggers</b>: every bit must be high and the
group must have just risen. <b>One bit ON</b>: a row is written on every sample while at
least one selected bit is high. <b>Several bits ON</b>: a row is written on every sample
while all selected bits are high. In the two edge modes the first read after connecting
only initializes the states, so data starts on the next real edge. Choose a schedule
interval shorter than the trigger pulse width, otherwise a short pulse can be missed. An
empty list records every scheduled sample as before.</p>
<p>Use normal bit addresses: <code>DB1.DBX0.0</code> or <code>M10.0</code> (S7),
<code>C:5</code>, <code>DI:3</code> or <code>HR:0.3</code> (Modbus), or the OPC UA
NodeId. <b>Read now</b> always writes a sample immediately, even when trigger bits are
configured and no edge is present. The <b>Last activation</b> column in the trigger
table shows the latest time each bit went high (or was first seen high after
connecting); the timestamp is saved in the PLC configuration and survives restarts.</p>

<h3>Deadband (exception reporting)</h3>
<p>Each tag has a <b>Deadband</b> value in the tag dialog. With 0 (default) every
scheduled sample is written. With a positive value a sample is written only when at
least one tag changes by its deadband or more (engineering units, after scaling). For
Bool tags use 1 to record only on state changes. For String tags a positive deadband
writes only when the text changes. This keeps Excel files small for slow
signals. <b>Read now</b> always writes a row. When trigger bits are configured they
decide recording and the deadband is ignored.</p>

<h2>7. Excel storage</h2>
<p>Each PLC has its own folder and its own storage settings:</p>
<table>
<tr><th>Mode</th><th>File</th><th>Sheets</th></tr>
<tr><td>Monthly (default)</td><td><code>PLC1_1405-09.xlsx</code></td><td>One sheet per day (selected calendar): <code>1405-09-18</code></td></tr>
<tr><td>Daily</td><td><code>PLC1_1405-09-18.xlsx</code></td><td><code>1405-09-18</code></td></tr>
<tr><td>Single rotating</td><td><code>PLC1.xlsx</code></td><td><code>data</code>, <code>data-2</code>, …</td></tr>
</table>
<ul>
<li>When a sheet reaches <b>Max rows</b>, a new sheet is created (<code>1405-09-18-2</code>).</li>
<li>When a file reaches <b>Max file size</b>, a new part file is created (<code>PLC1_1405-09_p2.xlsx</code>).</li>
<li>Data is flushed to disk every <i>Flush interval</i> seconds (default 30) and when
the worker stops, so a power loss loses at most the last flush window.</li>
<li>The date column follows the calendar selected in Settings (Jalali by default);
enable <b>milliseconds</b> if you need them.</li>
<li>Every row also stores <b>UTC</b> (ISO 8601), a per-sheet <b>Seq</b> number, a
<b>Quality</b> flag (<code>Good</code>, <code>Uncertain</code> or <code>Gap</code>) and a
<b>Note</b> column (gap duration). Quality is <code>Uncertain</code> when some tags could
not be read or OPC UA returned a non-good StatusCode. After a disconnection a
<code>Gap</code> row marks the outage; it is written when the connection returns, so
trigger idle time is not counted. Gap rows are filled light red; cells of tags that
could not be read are filled light amber and the Note lists them. Older files gain
these columns automatically on
the next write; earlier rows stay blank.</li>
<li><b>File name pattern</b>: in the PLC storage page you can set a custom file name,
e.g. <code>{name}_{date}</code>. Available tokens: <code>{name}</code>,
<code>{year}</code>, <code>{month}</code>, <code>{day}</code>, <code>{ym}</code>
(1405-09) and <code>{date}</code> (1405-09-18), all in the selected calendar. Leave
empty to keep the default name.</li>
</ul>
<div class="warn">If the Excel file is open in Excel, the app first tries to close that
workbook (via COM) before saving and logs it. If it cannot close it (e.g. a modal
dialog is open in Excel), every sample is also written to a temporary buffer
(<code>excel_pending.jsonl</code> in the PLC folder) and moved into Excel automatically
as soon as the file is free, including after an app restart. Nothing is dropped.</div>

<h3>Google Sheets mirroring</h3>
<p>Each PLC mirrors its rows into Google Sheets automatically. No Google password or
API key is needed: deploy the receiver once and paste its URL and secret into the PLC
storage page. The receiver creates a Google Sheet named after the local Excel file
(for example <code>Line1_1405-09</code>) in the Google Drive of the account that
authorized the script, and later batches keep appending to that same file.</p>
<ol>
<li>Open <b>script.google.com</b> and create a <b>new project</b>; no spreadsheet is
needed.</li>
<li>Delete the default code, paste the receiver script below, replace
<code>CHANGE_ME</code> with a long random secret and save.</li>
<li><b>Deploy → New deployment → Web app</b>: Execute as <i>Me</i>, Who has access
<i>Anyone</i>. Click Deploy and authorize.</li>
<li>Copy the <b>Web app URL</b>. It must end with <code>/exec</code>; the
<code>/dev</code> link needs a Google sign-in and will not work.</li>
<li>In PLC → Storage → Google Sheets paste the /exec URL and the same secret, press
<b>Test connection</b>, then save.</li>
<li>Start collection. The first batch creates the Google Sheet named after the local
Excel file; inside it, a tab for the selected-calendar date (for example
<code>1405-09-18</code>) receives the header row and samples. The event log reports the
created file with a link.</li>
<li><b>Max rows per sheet file</b> (optional): when a new date tab starts and the
current Google Sheet already holds this many data rows, the receiver creates the next
part (<code>Line1_1405-09_p2</code>, <code>_p3</code>, …) and continues there. A tab is
never split between files, so reconnect sync stays exact. 0 = no limit.</li>
</ol>
<div class="note">To use one fixed spreadsheet instead (for example a shared file),
create it, share it with the account that authorized the script, paste its id from the
URL into <code>SPREADSHEET_ID</code> and deploy a new version. Automatic files stay in
the authorizing account's Drive; share them if other people need access.</div>
<div class="note">After editing the script, publish a new version from
Deploy → Manage deployments → Edit → Version: New version. If the tag list changes after
a tab already has data, that tab keeps its old headers; the next date tab starts with the
current headers.</div>
<div class="note">The receiver also checks Drive trash: if the remembered Google Sheet was
deleted (moved to trash), the next write creates a fresh file automatically. That check
uses DriveApp, so Google may ask you to authorize Drive access once after updating.
Deleting the file permanently has the same effect.</div>
<pre><code dir="ltr">/**
 * PLC Logger -> Google Sheets receiver (Apps Script).
 *
 * Setup
 * 1. Open https://script.google.com and create a new standalone project
 *    (no spreadsheet is needed; the receiver creates one per local Excel file).
 * 2. Paste this file, replace CHANGE_ME with a long random secret and save.
 * 3. Deploy -> New deployment -> Web app:
 *    Execute as: Me, Who has access: Anyone.
 * 4. Copy the Web app URL (it ends with /exec) into PLC Logger.
 *
 * Behaviour
 * - Each local Excel file (e.g. Line1_1405-09.xlsx) gets a Google Sheet with
 *   the same base name in the Drive of the account that authorized the script.
 * - The spreadsheet id is remembered in script properties, so later batches
 *   keep appending to the same file.
 * - PLC Logger may send max_rows. When the current spreadsheet already holds
 *   at least that many data rows and a new tab (a new day) starts, the
 *   receiver creates the next part (Line1_1405-09_p2) and writes there.
 *   Tabs are never split between parts, so a reconnect can reconcile each tab
 *   in the part that holds it.
 * - When the app reconnects after an outage it asks for the current row count
 *   ("op":"info"), sends only missing rows or, if the sheet differs, rewrites
 *   the tab ("op":"sync") so the Google Sheet exactly matches the Excel file.
 * - Set SPREADSHEET_ID to force one fixed spreadsheet instead (no rotating).
 */

var SECRET = 'CHANGE_ME';
var RECEIVER_VERSION = '1.2.0';

// Optional: write everything into one existing spreadsheet (paste its id).
// Leave empty to create one Google Sheet per local Excel file automatically.
var SPREADSHEET_ID = '';

function doPost(e) {
  var lock = LockService.getScriptLock();
  try {
    if (!e) return reply(false, 'empty request');
    if (!e.postData) return reply(false, 'empty request');
    var data = JSON.parse(e.postData.contents);
    if (String(data.token) !== SECRET) return reply(false, 'forbidden');
    if (data.ping) return reply(true, 'ok', {receiver: RECEIVER_VERSION});

    lock.waitLock(30000);

    if (data.op === 'info') return infoReply_(data);

    var cache = null;
    var key = data.batch_id ? 'plc_' + data.batch_id : '';
    try {
      cache = CacheService.getScriptCache();
    } catch (ignore) {}
    if (cache) {
      if (key) {
        if (cache.get(key)) return reply(true, 'duplicate');
      }
    }

    var target = targetForWrite_(data);
    var ss = target.ss;
    var sh = target.sh;

    var headers = data.headers || [];
    var rows = data.rows || [];
    if (data.op === 'sync' && data.reset) {
      if (sh.getLastRow() > 0) sh.clearContents();
    }
    if (headers.length) {
      if (sh.getLastRow() === 0) {
        sh.getRange(1, 1, 1, headers.length).setValues([headers]);
        sh.setFrozenRows(1);
      }
    }
    if (rows.length) {
      var width = headers.length;
      if (!width) width = rows[0].length;
      var out = [];
      for (var r = 0; r &lt; rows.length; r++) {
        var row = rows[r].slice(0, width);
        while (row.length != width) row.push('');
        out.push(row);
      }
      sh.getRange(sh.getLastRow() + 1, 1, out.length, width).setValues(out);
    }
    if (target.created) removeDefaultSheet_(ss, sh);

    if (cache) {
      if (key) cache.put(key, '1', 21600);
    }
    return reply(true, 'ok', {
      created: target.created,
      name: ss.getName(),
      url: ss.getUrl(),
      rows: dataRows_(sh),
    });
  } catch (err) {
    return reply(false, String(err));
  } finally {
    try {
      lock.releaseLock();
    } catch (ignore2) {}
  }
}

// Current state of a tab, used to compute what a reconnect has to send.
function infoReply_(data) {
  var file = String(data.file || data.sheet || 'PLC Logger');
  var sheet = sheetName_(data.sheet || 'data');
  var headers = [];
  var rows = 0;
  var url = '';
  var name = '';
  var found = findTab_(file, sheet);
  var ss = found ? found.ss : currentPart_(file, false);
  if (ss) {
    url = ss.getUrl();
    name = ss.getName();
    var sh = ss.getSheetByName(sheet);
    if (sh && sh.getLastRow() > 0) {
      headers = sh.getRange(1, 1, 1, sh.getLastColumn()).getValues()[0];
      rows = dataRows_(sh);
    }
  }
  return reply(true, 'info', {
    rows: rows,
    headers: headers,
    url: url,
    name: name,
  });
}

function dataRows_(sh) {
  return Math.max(0, sh.getLastRow() - 1);
}

// Picks the part (Google spreadsheet) that owns this tab and the tab itself.
// Existing tabs stay where they were written; a new tab goes to the current
// part unless that part already reached max_rows, in which case the next part
// is created so tabs (days) are never split across files.
function targetForWrite_(data) {
  var file = String(data.file || data.sheet || 'PLC Logger');
  var sheet = sheetName_(data.sheet || 'data');
  var found = findTab_(file, sheet);
  if (found) return {ss: found.ss, sh: found.sh, created: false};

  var max = maxRows_(data);
  var created = false;
  var ss;
  var part = 0;
  if (SPREADSHEET_ID) {
    ss = SpreadsheetApp.openById(SPREADSHEET_ID);
    if (isTrashed_(SPREADSHEET_ID)) {
      throw new Error(
        'SPREADSHEET_ID points to a deleted file. Update SPREADSHEET_ID and deploy a new version.'
      );
    }
    part = 0;
  } else {
    part = partCount_(file);
    if (!part) {
      ss = createPart_(file, 1);
      created = true;
      part = 1;
    } else {
      ss = openPart_(file, part);
      if (!ss) {
        ss = createPart_(file, part);
        created = true;
      }
      if (max > 0 && totalDataRows_(ss) >= max) {
        part = part + 1;
        ss = createPart_(file, part);
        created = true;
      }
    }
  }

  var sh = ss.getSheetByName(sheet);
  if (!sh) sh = ss.insertSheet(sheet);
  rememberTab_(file, sheet, part);
  return {ss: ss, sh: sh, created: created};
}

function maxRows_(data) {
  var n = Number(data.max_rows || 0);
  if (!isFinite(n) || n &lt;= 0) return 0;
  return Math.floor(n);
}

function totalDataRows_(ss) {
  var all = ss.getSheets();
  var total = 0;
  for (var i = 0; i &lt; all.length; i++) total += dataRows_(all[i]);
  return total;
}

// ---------------------------------------------------------------- part store
function openPart_(file, n) {
  if (SPREADSHEET_ID) {
    try {
      var fixed = SpreadsheetApp.openById(SPREADSHEET_ID);
      if (isTrashed_(SPREADSHEET_ID)) return null;
      return fixed;
    } catch (err) {
      return null;
    }
  }
  var props = PropertiesService.getScriptProperties();
  var mapKey = n &lt;= 1 ? 'sheet:' + file : 'part:' + file + ':' + n;
  var id = props.getProperty(mapKey);
  if (!id) return null;
  try {
    var ss = SpreadsheetApp.openById(id);
    // A file in Drive's trash can still be opened by id; treat it as gone
    // so a fresh spreadsheet is created and the mirror stays visible.
    if (isTrashed_(id)) {
      props.deleteProperty(mapKey);
      return null;
    }
    return ss;
  } catch (err) {
    // The file was deleted or is no longer accessible: forget it.
    props.deleteProperty(mapKey);
    return null;
  }
}

function isTrashed_(id) {
  try {
    return DriveApp.getFileById(String(id)).isTrashed();
  } catch (err) {
    var message = String(err).toLowerCase();
    if (message.indexOf('not found') >= 0 || message.indexOf('no item') >= 0) {
      return true;
    }
    // Missing DriveApp authorization must not drop a healthy mapping.
    return false;
  }
}

function currentPart_(file, create) {
  var n = partCount_(file);
  if (!n) {
    return create ? createPart_(file, 1) : null;
  }
  var ss = openPart_(file, n);
  if (!ss && create) ss = createPart_(file, n);
  return ss;
}

function partCount_(file) {
  if (SPREADSHEET_ID) return 1;
  var props = PropertiesService.getScriptProperties();
  var raw = props.getProperty('parts:' + file);
  var n = parseInt(raw, 10);
  if (isFinite(n) && n > 0) return n;
  return props.getProperty('sheet:' + file) ? 1 : 0;
}

function createPart_(file, n) {
  var props = PropertiesService.getScriptProperties();
  var title = baseTitle_(file);
  if (n > 1) title = title + '_p' + n;
  var ss = SpreadsheetApp.create(title.substring(0, 100));
  if (n &lt;= 1) props.setProperty('sheet:' + file, ss.getId());
  else props.setProperty('part:' + file + ':' + n, ss.getId());
  props.setProperty('parts:' + file, String(n));
  return ss;
}

function findTab_(file, sheet) {
  if (SPREADSHEET_ID) {
    var ss = openPart_(file, 1);
    if (ss) {
      var sh = ss.getSheetByName(sheet);
      if (sh) return {ss: ss, sh: sh, part: 0};
    }
    return null;
  }
  var props = PropertiesService.getScriptProperties();
  var mapped = parseInt(props.getProperty(tabKey_(file, sheet)), 10);
  if (isFinite(mapped) && mapped > 0) {
    var part = openPart_(file, mapped);
    if (part) {
      var tab = part.getSheetByName(sheet);
      if (tab) return {ss: part, sh: tab, part: mapped};
    }
  }
  var count = partCount_(file);
  for (var n = count; n >= 1; n--) {
    var candidate = openPart_(file, n);
    if (!candidate) continue;
    var entry = candidate.getSheetByName(sheet);
    if (entry) {
      rememberTab_(file, sheet, n);
      return {ss: candidate, sh: entry, part: n};
    }
  }
  return null;
}

function rememberTab_(file, sheet, part) {
  if (SPREADSHEET_ID || !part) return;
  PropertiesService.getScriptProperties().setProperty(
    tabKey_(file, sheet), String(part)
  );
}

function tabKey_(file, sheet) {
  return 'tab:' + file + '::' + sheet;
}

function baseTitle_(file) {
  var title = file.replace(/\\.xlsx$/i, '').substring(0, 100);
  return title || 'PLC Logger';
}

function sheetName_(value) {
  var name = String(value).replace(/[\\[\\]:*?\\/\\\\]/g, '-').substring(0, 100);
  return name || 'data';
}

function removeDefaultSheet_(ss, keep) {
  var all = ss.getSheets();
  for (var i = 0; i &lt; all.length; i++) {
    var sheet = all[i];
    if (sheet.getName() !== keep.getName()) {
      if (sheet.getLastRow() === 0) {
        try {
          ss.deleteSheet(sheet);
        } catch (ignore) {}
      }
    }
  }
}

function doGet() {
  return reply(true, 'PLC Logger receiver is running');
}

function reply(ok, message, extra) {
  var body = {ok: ok, message: message};
  if (extra) {
    if (extra.created) body.created = true;
    if (extra.name) body.name = extra.name;
    if (extra.url) body.url = extra.url;
    if (extra.receiver) body.receiver = extra.receiver;
    if (typeof extra.rows === 'number') body.rows = extra.rows;
    if (Array.isArray(extra.headers)) body.headers = extra.headers;
  }
  return ContentService
    .createTextOutput(JSON.stringify(body))
    .setMimeType(ContentService.MimeType.JSON);
}
</code></pre>
<div class="note">The app follows Google's POST redirects, retries only temporary
failures and queues rows locally (50 MB cap) when Google is unreachable. If the app
shows “Google returned a sign-in page”, the deployment access is not <i>Anyone</i>;
update the deployment and press Test connection again. After an internet outage the app
asks each sheet for its current row count and copies every row written while offline; if
the Google tab differs from the Excel file (edited manually or missing rows), it is
rewritten from the local file.</div>

<h2>8. Status, log and errors</h2>
<table>
<tr><th>Status</th><th>Meaning</th></tr>
<tr><td>Connected</td><td>Reading data on schedule.</td></tr>
<tr><td>Connecting</td><td>Trying to connect or between retries.</td></tr>
<tr><td>Error / Disconnected</td><td>Connection or read failed; see the tooltip and live log.</td></tr>
<tr><td>Stopped</td><td>Collection is stopped by the user.</td></tr>
</table>
<p>A failing tag does not stop the other tags: it is logged once and skipped until it
works again. If <i>all</i> tags fail, the connection is considered broken and retried
every <i>Retry interval</i>.</p>
<p>Use <b>Read now</b> to take an immediate sample without waiting for the schedule.</p>
<p>The live log shows the full date and time of every line in the selected calendar, so
messages from yesterday or after a restart are easy to tell apart.</p>
<p>The <b>Samples today</b> and per-PLC <b>Errors</b> counters are saved when the app quits
(and every few seconds while running), so they survive a restart. Only the samples
counter resets at the start of each new day in the selected calendar; error counters
keep accumulating. Use <b>Clear errors</b> (or right-click a PLC row → Clear errors) to
reset the selected PLC's counter to zero after a confirmation; the reset is saved
immediately and recorded in the history.</p>

<h2>9. History and reports</h2>
<p>The second tab keeps a permanent log of connections, disconnections, tag errors,
configuration changes and storage problems in a local database. Filter by PLC and by
date range in the selected calendar (format <code>YYYY-MM-DD</code>, e.g.
<code>1405-09-18</code> or <code>2026-12-09</code>), then export to Excel. The export
contains an <i>Events</i> sheet and a per-PLC <i>Summary</i> sheet.</p>
<p>The date range starts on the current day and moves to the new date automatically at
midnight in the selected calendar. As soon as you change either date it stops following
the clock; press <b>Today</b> (or clear the fields) to follow it again.</p>
<p><b>Clear history</b> deletes all stored communication events after a confirmation.
This cannot be undone but does not touch Excel files or the sample/error counters.</p>

<h2>10. Tray, autostart and notifications</h2>
<ul>
<li>Closing the window hides the app in the system tray; collection continues.</li>
<li>Right-click the tray icon to show the window, start/stop all, or quit.</li>
<li>Enable <b>Start automatically with Windows</b> in Settings to run minimized at login.</li>
<li>When a connection drops you get a tray notification (can be disabled per PLC).</li>
<li><b>About</b> (top bar) shows the app version, developer email and the GitHub page.
It also has a <b>Check for updates</b> button; enable <i>Check for updates on startup</i>
in Settings to be told when a newer release exists. If the release includes an installer,
the About window can download and start it; the app then closes so the installer can
finish. The installer closes any still-running copy, replaces only the program files
and offers to start the app again. Settings and data are kept.</li>
</ul>

<h2>11. Appearance, sleep, service and backups</h2>
<ul>
<li><b>Calendar</b>: Settings → Calendar selects Jalali (Shamsi), Gregorian (Miladi) or
Hijri (Qamari) for dates in Excel, file and sheet names, history and reports. UTC
columns never change. Hijri is computed arithmetically and may differ by a day from
local moon sighting.</li>
<li><b>Theme</b>: Settings → Theme switches between Fluent light and dark immediately;
the choice is saved.</li>
<li><b>Prevent sleep</b>: Settings → Prevent system sleep keeps Windows awake while
collection is running (the display may still turn off).</li>
<li><b>Column widths</b>: drag any column border in the PLC list, log and history
tables; widths are remembered per table.</li>
<li><b>Windows service</b>: Settings → Windows service installs a background service
that collects data without the window, starts with Windows and keeps running after
logoff. It needs administrator rights; status/log is in
<code>%APPDATA%\\PLCLogger\\service.log</code>. Command line:
<code>python service.py install|start|stop|remove|status|run</code>.
Keep either the app or the service running for a given PLC, not both, to avoid duplicate rows.</li>
<li><b>Backup / restore</b>: Settings → Backup &amp; restore saves all settings, PLC
definitions, tags, trigger bits and storage options into a ZIP. Restoring replaces the
current configuration (Excel data and history database are kept).</li>
</ul>

<h2>12. Troubleshooting</h2>
<table>
<tr><th>Problem</th><th>Solution</th></tr>
<tr><td>S7 connection refused</td><td>Ping the PLC, check rack/slot, port 102, firewall, and PUT/GET permission.</td></tr>
<tr><td>S7 reads fail while connected</td><td>Disable "Optimized block access" on the DB; check DB number and byte offset.</td></tr>
<tr><td>OPC UA "BadSecurityChecksFailed"</td><td>Trust the generated client certificate in the PLC and use the same security policy.</td></tr>
<tr><td>OPC UA "BadNodeIdUnknown"</td><td>Check namespace index and the exact NodeId (e.g. <code>ns=3;s="DB1".Temp</code>).</td></tr>
<tr><td>Excel file is not updating</td><td>Close the file in Excel; check the live log for storage errors.</td></tr>
<tr><td>Monthly sample did not run</td><td>Check that the worker is started and the day/time is correct; the next sample time is shown in the status tooltip.</td></tr>
<tr><td>Modbus "illegal data address"</td><td>Check the area (HR/IR/C/DI), the zero-based offset (40001 → HR:0) and the register count of the data type.</td></tr>
<tr><td>Modbus float looks wrong</td><td>Try another 32-bit byte order (ABCD, BADC, CDAB, DCBA) in the PLC window.</td></tr>
<tr><td>Service install fails</td><td>Run the app as administrator; pywin32 must be installed. Check the error text and <code>service.log</code>.</td></tr>
</table>

<h2>13. Practical tips</h2>
<ul>
<li>Start with the simulator to confirm storage and folder settings.</li>
<li>Add one tag first, verify it with <b>Test connection</b>, then add the rest.</li>
<li>Use scaling so the Excel data is directly usable in reports.</li>
<li>Keep collection intervals reasonable; each sample is written to Excel and also
appears in the live log.</li>
</ul>
"""

_GUIDE_FA = """
<h1>PLC Logger — راهنمای استفاده</h1>
<p>این برنامه داده PLC های زیمنس S7-1200 و S7-300 و سایر تجهیزات را به‌صورت زمان‌بندی‌شده
می‌خواند و هر نمونه را با تاریخ و ساعت بر اساس تقویم انتخاب‌شده (هجری شمسی، میلادی یا
هجری قمری) در اکسل ذخیره می‌کند. سه پروتکل پشتیبانی می‌شود:
OPC UA (سرور داخلی PLC)، S7 مستقیم (Snap7) و Modbus TCP.</p>

<h2>۱. شروع سریع</h2>
<ol>
<li>در اولین اجرا یک <b>PLC نمونه (شبیه‌ساز)</b> ساخته می‌شود که بدون سخت‌افزار، فایل اکسل
واقعی تولید می‌کند؛ می‌توانید همه امکانات را بی‌خطر امتحان کنید.</li>
<li>ردیف PLC را انتخاب کرده و <b>ویرایش</b> را بزنید یا با <b>افزودن PLC</b> یک PLC جدید بسازید.</li>
<li>در تب تگ‌ها حداقل یک آدرس داده اضافه کنید (قالب آدرس‌ها در بخش ۴ آمده است).</li>
<li><b>شروع</b> (یا <b>شروع همه</b>) را بزنید. ستون وضعیت سبز می‌شود و پس از چند ثانیه
زمان آخرین نمونه نمایش داده می‌شود.</li>
<li>با دکمه <b>باز کردن پوشه</b> فایل اکسل تولیدشده را در Explorer ببینید.</li>
<li>روی ردیف PLC راست‌کلیک کنید تا منوی سریع (شروع/توقف، خواندن فوری، ویرایش، تگ‌ها،
پوشه، حذف) باز شود. <b>حذف</b> فقط تعریف PLC را پاک می‌کند؛ فایل‌های اکسل و تاریخچه
روی دیسک باقی می‌مانند.</li>
</ol>
<div class="note">نکته: دکمه <b>تست اتصال</b> در پنجره PLC یک بار متصل می‌شود و اولین تگ را
می‌خواند؛ پیش از شروع جمع‌آوری، سیم‌بندی و آدرس‌ها را با آن بررسی کنید.</div>

<h2>۲. تعریف PLC — OPC UA</h2>
<ul>
<li><b>آدرس Endpoint</b>: مثلاً <code dir="ltr">opc.tcp://192.168.0.10:4840</code></li>
<li><b>سیاست امنیتی</b>: برای شبکه آزمایشی <code>None</code> و برای محیط واقعی
<code>Basic256Sha256</code> با Sign &amp; Encrypt.</li>
<li>در حالت Basic256Sha256 گواهی کلاینت خودکار در مسیر
<code dir="ltr">%APPDATA%\\PLCLogger\\certs</code> ساخته می‌شود. آن را در فهرست گواهی‌های
مورد اعتماد PLC وارد کنید (TIA Portal: OPC UA server ← Security ← Trusted client certificates).</li>
<li>در صورت نیاز نام کاربری و رمز عبور را وارد کنید.</li>
</ul>
<p>در TIA Portal سرور OPC UA را فعال کنید (Properties CPU ← OPC UA ← Server) و مطمئن شوید
رابط روی شبکه درست فعال است.</p>

<h2>۳. تعریف PLC — S7 مستقیم</h2>
<ul>
<li>آدرس IP را وارد کنید. پورت معمولاً <code>102</code> است.</li>
<li>پیش‌فرض: S7-1200 ← Rack <code>0</code> و Slot <code>1</code>؛
S7-300 ← Rack <code>0</code> و Slot <code>2</code>.</li>
<li>S7-300 سرور OPC UA داخلی ندارد؛ برای آن از S7 مستقیم استفاده کنید.</li>
</ul>
<div class="warn">در TIA Portal باید ارتباط PUT/GET مجاز باشد
(Properties CPU ← Protection &amp; Security ← Connection mechanisms ← permit PUT/GET).
برای S7-1200 گزینه «Optimized block access» در خواص DB را هم غیرفعال کنید،
وگرنه خواندن مستقیم ناموفق می‌شود.</div>

<h3>Modbus TCP</h3>
<ul>
<li><b>آدرس IP</b> و <b>پورت</b> سرور Modbus را وارد کنید (پیش‌فرض <code>502</code>).</li>
<li><b>شناسه واحد / اسلیو</b> معمولاً <code>1</code> است؛ اگر گیت‌وی Modbus TCP به RTU
دارید، شماره اسلیو دستگاه را وارد کنید.</li>
<li><b>ترتیب بایت ۳۲ بیتی</b> نحوه ترکیب دو رجیستر برای Int32/UInt32/Float را تعیین می‌کند:
<code>ABCD</code> (پیش‌فرض)، <code>BADC</code>، <code>CDAB</code> یا <code>DCBA</code>.
اگر Float32 نادرست بود، ترتیب دیگری را امتحان کنید.</li>
<li>آدرس تگ‌ها: <code>HR:0</code> (رجیستر نگهدارنده)، <code>IR:10</code> (رجیستر ورودی)،
<code>C:5</code> (کویل) و <code>DI:3</code> (ورودی دیجیتال). آدرس‌های کلاسیک
<code>40001</code> / <code>30001</code> / <code>10001</code> / <code>00001</code> هم پذیرفته می‌شوند.</li>
<li>برای یک بیت داخل رجیستر، با نوع Bool از پسوند بیت استفاده کنید؛ مثلاً <code>HR:10.3</code>.</li>
<li>نگاشت انواع داده: Bool (بیت/کویل)، Byte (۰ تا ۲۵۵)، Int (Int16)، Word (UInt16)،
DInt (Int32)، DWord (UInt32) و Real (Float32).</li>
<li>تگ <b>String</b> به اندازهٔ <code>ceil(طول / ۲)</code> رجیستر را به‌صورت متن UTF-8
می‌خواند (مثلاً طول ۱۶ ← ۸ رجیستر)؛ بایت NUL پایان متن است. از HR/IR بدون پسوند بیت
استفاده کنید.</li>
</ul>
<div class="note">خواندن Modbus در این برنامه فقط‌خواندنی است (توابع ۱ تا ۴). هر تگ
به‌صورت جداگانه با تایم‌اوت PLC خوانده می‌شود.</div>

<h2>۴. تگ‌ها و آدرس‌دهی</h2>
<table>
<tr><th>آدرس</th><th>نوع داده</th><th>معنی</th></tr>
<tr><td><code>DB1.DBD0</code></td><td>Real / DInt / DWord</td><td>دابل‌ورد در DB1، بایت ۰</td></tr>
<tr><td><code>DB1.DBX0.0</code></td><td>Bool</td><td>بیت ۰ از بایت ۰ در DB1</td></tr>
<tr><td><code>DB1.DBW2</code></td><td>Int / Word</td><td>ورد در DB1، بایت ۲</td></tr>
<tr><td><code>MW20</code></td><td>Int / Word</td><td>حافظه M، ورد ۲۰</td></tr>
<tr><td><code>M10.0</code></td><td>Bool</td><td>بیت حافظه ۱۰.۰</td></tr>
<tr><td><code>I0.0</code> / <code>QW2</code></td><td>Bool / Word</td><td>ناحیه ورودی / خروجی</td></tr>
<tr><td><code>DB1.DBB10</code></td><td>String</td><td>رشتهٔ Siemens در DB1، بایت ۱۰ (حداکثر طول تگ)</td></tr>
</table>
<p>در OPC UA آدرس همان NodeId است؛ مثلاً
<code dir="ltr">ns=3;s="DB1".Temperature</code> یا <code dir="ltr">ns=4;i=1234</code>.</p>
<p><b>تگ String:</b> در OPC UA هر گرهٔ متنی خوانده می‌شود (بدون نیاز به طول)؛ در S7 رشتهٔ
Siemens از آدرس بایتی (<code>DBB/MB/IB/QB</code>، حداکثر ۲۵۴ کاراکتر) خوانده می‌شود؛ در
Modbus متن UTF-8 از رجیسترهای HR/IR خوانده می‌شود. ضریب و آفست فقط برای تگ‌های عددی است.</p>

<h2>۵. مقیاس‌گذاری و واحد مهندسی</h2>
<p>برای هر تگ می‌توانید ضریب، آفست و واحد تعریف کنید. مقدار ذخیره‌شده برابر است با:</p>
<p><code>value = raw × scale + offset</code></p>
<table>
<tr><th>سیگنال</th><th>مقدار خام</th><th>ضریب</th><th>آفست</th><th>واحد</th></tr>
<tr><td>سطح ۰ تا ۱۰۰٪</td><td>0–27648</td><td>0.0036169</td><td>0</td><td>%</td></tr>
<tr><td>فشار ۰ تا ۱۶ بار</td><td>0–27648</td><td>0.0005787</td><td>0</td><td>bar</td></tr>
<tr><td>دما با واحد دهم درجه</td><td>253 → 25.3</td><td>0.1</td><td>0</td><td>°C</td></tr>
</table>
<p>واحد به سرستون اکسل اضافه می‌شود؛ مثلاً <code>دما (°C)</code>.</p>

<h2>۶. زمان‌بندی</h2>
<ul>
<li><b>ثانیه</b> — مقادیر سریع، مثلاً هر ۲ ثانیه. حداقل بازه ۰.۱ ثانیه است و
مقادیر کمتر به همین عدد محدود می‌شوند. بازه‌های بسیار کوچک تابع زمان پاسخ
PLC و شبکه هستند؛ مقداری انتخاب کنید که دستگاه پشتیبانی می‌کند.</li>
<li><b>دقیقه</b> — روند فرآیند، مثلاً هر ۵ دقیقه.</li>
<li><b>ساعت</b> — شمارنده‌های کند، مثلاً هر ۱ ساعت.</li>
<li><b>روز</b> — هر N × ۲۴ ساعت از زمان شروع جمع‌آوری.</li>
<li><b>ماهانه</b> — یک بار در ماه، در روز انتخاب‌شده از تقویمِ تنظیمات (هجری شمسی،
میلادی یا هجری قمری) و ساعت مشخص؛ مثلاً روز ۱ ساعت ۰۸:۰۰.
اگر ماه کوتاه‌تر باشد، آخرین روز ماه استفاده می‌شود.</li>
</ul>
<div class="note">همه زمان‌ها به وقت تهران هستند. در حالت ماهانه برنامه تا لحظه مقرر
صبر می‌کند؛ دکمه <b>خواندن فوری</b> در هر زمان یک نمونه اضافه می‌گیرد.</div>

<h3>بیت‌های تریگر (لبه یا شرط روشن بودن)</h3>
<p>در تب <b>شرط تریگر</b> پنجره PLC می‌توانید یک یا چند آدرس بیت اضافه کنید. تا وقتی
فهرست خالی است همه نمونه‌های زمان‌بندی‌شده ثبت می‌شوند؛ به‌محض افزودن بیت، سطر فقط
وقتی نوشته می‌شود که شرط تریگر برقرار باشد. زمان‌بندی همچنان تعیین می‌کند PLC هر چند
وقت خوانده شود. <b>هر تریگر</b>: بالا رفتن هر بیت یک سطر ثبت می‌کند. <b>همه تریگرها</b>:
باید همه بیت‌ها بالا باشند و گروه تازه بالا رفته باشد. <b>یک بیت روشن</b>: تا وقتی
دست‌کم یک بیت انتخاب‌شده بالا است، در هر نمونه یک سطر ثبت می‌شود. <b>چند بیت روشن</b>:
تا وقتی همه بیت‌های انتخاب‌شده بالا هستند، در هر نمونه یک سطر ثبت می‌شود. در دو حالت
لبه، اولین خواندن پس از اتصال فقط وضعیت را مقداردهی می‌کند و ثبت از لبه واقعی بعدی
شروع می‌شود. بازه زمان‌بندی را کوتاه‌تر از مدت پالس تریگر انتخاب کنید تا پالس‌های
کوتاه از دست نروند.</p>
<p>آدرس‌ها همان آدرس بیت‌های معمولی هستند: <code>DB1.DBX0.0</code> یا <code>M10.0</code>
برای S7، <code>C:5</code>، <code>DI:3</code> یا <code>HR:0.3</code> برای Modbus و
NodeId برای OPC UA. دکمه <b>خواندن فوری</b> همیشه بلافاصله یک نمونه در اکسل ثبت
می‌کند، حتی اگر بیت تریگر در آن لحظه لبه نداشته باشد. ستون <b>آخرین فعال‌سازی</b> در
جدول تریگرها آخرین زمانی را نشان می‌دهد که هر بیت بالا رفته (یا پس از اتصال اولین بار
بالا دیده شده)؛ این زمان در تنظیمات PLC ذخیره می‌شود و پس از راه‌اندازی مجدد باقی
می‌ماند.</p>

<h3>باند مرده (ثبت استثناها)</h3>
<p>هر تگ در پنجره ویرایش، مقدار <b>باند مرده</b> دارد. مقدار ۰ (پیش‌فرض) یعنی ثبت در
هر نمونه زمان‌بندی‌شده. با مقدار مثبت، سطر فقط وقتی نوشته می‌شود که دست‌کم یکی از
تگ‌ها به اندازه باند مرده یا بیشتر تغییر کند (در واحد مهندسی و پس از مقیاس‌گذاری).
برای تگ بولی مقدار ۱ بگذارید تا فقط با تغییر وضعیت ثبت شود. برای تگ String، باند مردهٔ
مثبت یعنی ثبت فقط هنگام تغییر متن. این کار حجم اکسل را برای
سیگنال‌های کند کم می‌کند. <b>خواندن فوری</b> همیشه یک سطر می‌نویسد. اگر بیت تریگر
تعریف شده باشد، تریگر ملاک ثبت است و باند مرده نادیده گرفته می‌شود.</p>

<h2>۷. ذخیره‌سازی اکسل</h2>
<p>هر PLC پوشه و تنظیمات ذخیره‌سازی مستقل دارد:</p>
<table>
<tr><th>حالت</th><th>نام فایل</th><th>شیت‌ها</th></tr>
<tr><td>ماهانه (پیش‌فرض)</td><td><code>PLC1_1405-09.xlsx</code></td><td>یک شیت برای هر روز (تقویم انتخابی): <code>1405-09-18</code></td></tr>
<tr><td>روزانه</td><td><code>PLC1_1405-09-18.xlsx</code></td><td><code>1405-09-18</code></td></tr>
<tr><td>تجمعی با چرخش</td><td><code>PLC1.xlsx</code></td><td><code>data</code>، <code>data-2</code>، …</td></tr>
</table>
<ul>
<li>با رسیدن به <b>حداکثر سطر</b> شیت جدید ساخته می‌شود (<code>1405-09-18-2</code>).</li>
<li>با رسیدن به <b>حداکثر حجم</b> فایل جدید ساخته می‌شود (<code>PLC1_1405-09_p2.xlsx</code>).</li>
<li>نوشتن روی دیسک هر «فاصله ذخیره موقت» (پیش‌فرض ۳۰ ثانیه) و هنگام توقف انجام می‌شود؛
در بدترین حالت فقط داده همان بازه را از دست می‌دهید.</li>
<li>ستون تاریخ بر اساس تقویم انتخاب‌شده در تنظیمات است (پیش‌فرض شمسی)؛ در صورت نیاز
میلی‌ثانیه را فعال کنید.</li>
<li>هر سطر این ستون‌ها را هم دارد: <b>UTC</b> (ISO 8601)، <b>شماره نمونه</b> در هر شیت،
<b>کیفیت</b> (<code>Good</code>، <code>Uncertain</code> یا <code>Gap</code>) و
<b>یادداشت</b> (مدت گپ). کیفیت وقتی <code>Uncertain</code> می‌شود که چند تگ خوانده
نشوند یا OPC UA کد StatusCode غیر Good برگرداند. پس از قطعی، یک سطر <code>Gap</code>
مدت قطعی را علامت می‌زند؛ این سطر هنگام بازگشت ارتباط نوشته می‌شود، بنابراین زمان
انتظار تریگر جزو گپ حساب نمی‌شود. ردیف‌های Gap قرمز روشن و خانه‌های تگ‌هایی که خوانده
نشده‌اند زرد روشن رنگ می‌شوند و نام آن‌ها در ستون یادداشت می‌آید. فایل‌های قدیمی در
نخستین نوشتن بعدی این ستون‌ها را خودکار
می‌گیرند؛ سطرهای قبلی خالی می‌مانند.</li>
<li><b>الگوی نام فایل</b>: در صفحه ذخیره‌سازی PLC می‌توانید نام فایل را دلخواه کنید؛
مثلاً <code>{name}_{date}</code>. کلمات قابل استفاده: <code>{name}</code>،
<code>{year}</code>، <code>{month}</code>، <code>{day}</code>، <code>{ym}</code>
(۱۴۰۵-۰۹) و <code>{date}</code> (۱۴۰۵-۰۹-۱۸) — همگی بر اساس تقویم انتخابی. خالی = نام پیش‌فرض.</li>
</ul>
<div class="warn">اگر فایل اکسل در اکسل باز باشد، برنامه نخست تلاش می‌کند همان Workbook را
(از طریق COM) ببندد و در لاگ ثبت می‌کند. اگر بستن ممکن نباشد (مثلاً پنجره مودال باز
باشد)، همهٔ نمونه‌ها در یک بافر موقت (<code>excel_pending.jsonl</code> در پوشه PLC)
نوشته می‌شوند و به‌محض آزاد شدن فایل — حتی بعد از بسته و باز شدن برنامه — خودکار به
اکسل منتقل می‌شوند. هیچ داده‌ای حذف نمی‌شود.</div>

<h3>همگام‌سازی با Google Sheets</h3>
<p>هر PLC سطرهایش را به‌صورت خودکار در Google Sheets ثبت می‌کند. به رمز گوگل یا کلید
API نیازی نیست: یک بار گیرنده را منتشر کنید و آدرس <code>/exec</code> و همان رمز را در
صفحهٔ ذخیره‌سازی PLC وارد کنید. گیرنده برای هر فایل اکسل محلی یک Google Sheet هم‌نام
(مثلاً <code>Line1_1405-09</code>) در Google Drive حسابی که اسکریپت را تأیید کرده
می‌سازد و دسته‌های بعدی را به همان فایل اضافه می‌کند.</p>
<ol>
<li><b>script.google.com</b> را باز کنید و یک <b>پروژهٔ جدید</b> بسازید؛ به فایل شیت
از قبل ساخته‌شده نیازی نیست.</li>
<li>کد پیش‌فرض را پاک کنید، اسکریپت گیرندهٔ زیر را جای‌گذاری کنید،
<code>CHANGE_ME</code> را با یک رمز طولانی تصادفی عوض و ذخیره کنید.</li>
<li><b>Deploy → New deployment → Web app</b>: اجرا به‌عنوان <i>Me</i> و دسترسی
<i>Anyone</i>؛ Deploy را بزنید و اجازهٔ دسترسی را تأیید کنید.</li>
<li>آدرس <b>Web app</b> را کپی کنید؛ باید به <code>/exec</code> ختم شود (لینک
<code>/dev</code> نیازمند ورود گوگل است و کار نمی‌کند).</li>
<li>در PLC → ذخیره‌سازی → Google Sheets آدرس /exec و همان رمز را وارد کنید،
<b>آزمایش اتصال</b> را بزنید و ذخیره کنید.</li>
<li>جمع‌آوری را شروع کنید. اولین دسته Google Sheet را با نام فایل اکسل محلی می‌سازد؛
داخل آن، شیتی با تاریخ تقویم انتخابی (مثلاً <code>1405-09-18</code>) سرستون‌ها و
نمونه‌ها را می‌گیرد. لاگ رویدادها نام فایل ساخته‌شده و لینک آن را نشان می‌دهد.</li>
<li><b>حداکثر سطر در هر فایل شیت</b> (اختیاری): وقتی شیت یک روز جدید شروع شود و فایل
گوگل‌شیت فعلی این تعداد سطر داده داشته باشد، گیرنده فایل بعدی
(<code>Line1_1405-09_p2</code>، <code>_p3</code>، …) را می‌سازد و ادامه را در آن
می‌نویسد. یک شیت هرگز بین دو فایل تقسیم نمی‌شود تا همگام‌سازی پس از قطعی دقیق بماند.
۰ = بدون محدودیت.</li>
</ol>
<div class="note">برای استفاده از یک شیت ثابت (مثلاً فایل اشتراکی)، آن را بسازید، با
حساب تأییدکنندهٔ اسکریپت به اشتراک بگذارید، شناسهٔ آن را از URL در
<code>SPREADSHEET_ID</code> بگذارید و نسخهٔ جدید Deploy کنید. فایل‌های خودکار در Drive
همان حساب می‌مانند؛ برای دسترسی دیگران آن‌ها را به اشتراک بگذارید.</div>
<div class="note">پس از ویرایش اسکریپت، از Deploy → Manage deployments → Edit →
Version: New version نسخهٔ جدید منتشر کنید. اگر فهرست تگ‌ها بعد از پرشدن یک شیت تغییر
کند، همان شیت سرستون‌های قبلی را نگه می‌دارد؛ شیت تاریخ بعدی با سرستون‌های جدید ساخته
می‌شود.</div>
<div class="note">گیرنده سطل زبالهٔ Drive را هم بررسی می‌کند: اگر Google Sheet به‌خاطر
سپرده‌شده حذف شده باشد، در نوشتن بعدی خودکار فایل تازه ساخته می‌شود. این بررسی از
DriveApp استفاده می‌کند، بنابراین گوگل ممکن است پس از به‌روزرسانی یک‌بار اجازهٔ دسترسی
Drive بخواهد. حذف کامل فایل هم همین نتیجه را دارد.</div>
<pre><code dir="ltr">/**
 * PLC Logger -> Google Sheets receiver (Apps Script).
 *
 * Setup
 * 1. Open https://script.google.com and create a new standalone project
 *    (no spreadsheet is needed; the receiver creates one per local Excel file).
 * 2. Paste this file, replace CHANGE_ME with a long random secret and save.
 * 3. Deploy -> New deployment -> Web app:
 *    Execute as: Me, Who has access: Anyone.
 * 4. Copy the Web app URL (it ends with /exec) into PLC Logger.
 *
 * Behaviour
 * - Each local Excel file (e.g. Line1_1405-09.xlsx) gets a Google Sheet with
 *   the same base name in the Drive of the account that authorized the script.
 * - The spreadsheet id is remembered in script properties, so later batches
 *   keep appending to the same file.
 * - PLC Logger may send max_rows. When the current spreadsheet already holds
 *   at least that many data rows and a new tab (a new day) starts, the
 *   receiver creates the next part (Line1_1405-09_p2) and writes there.
 *   Tabs are never split between parts, so a reconnect can reconcile each tab
 *   in the part that holds it.
 * - When the app reconnects after an outage it asks for the current row count
 *   ("op":"info"), sends only missing rows or, if the sheet differs, rewrites
 *   the tab ("op":"sync") so the Google Sheet exactly matches the Excel file.
 * - Set SPREADSHEET_ID to force one fixed spreadsheet instead (no rotating).
 */

var SECRET = 'CHANGE_ME';
var RECEIVER_VERSION = '1.2.0';

// Optional: write everything into one existing spreadsheet (paste its id).
// Leave empty to create one Google Sheet per local Excel file automatically.
var SPREADSHEET_ID = '';

function doPost(e) {
  var lock = LockService.getScriptLock();
  try {
    if (!e) return reply(false, 'empty request');
    if (!e.postData) return reply(false, 'empty request');
    var data = JSON.parse(e.postData.contents);
    if (String(data.token) !== SECRET) return reply(false, 'forbidden');
    if (data.ping) return reply(true, 'ok', {receiver: RECEIVER_VERSION});

    lock.waitLock(30000);

    if (data.op === 'info') return infoReply_(data);

    var cache = null;
    var key = data.batch_id ? 'plc_' + data.batch_id : '';
    try {
      cache = CacheService.getScriptCache();
    } catch (ignore) {}
    if (cache) {
      if (key) {
        if (cache.get(key)) return reply(true, 'duplicate');
      }
    }

    var target = targetForWrite_(data);
    var ss = target.ss;
    var sh = target.sh;

    var headers = data.headers || [];
    var rows = data.rows || [];
    if (data.op === 'sync' && data.reset) {
      if (sh.getLastRow() > 0) sh.clearContents();
    }
    if (headers.length) {
      if (sh.getLastRow() === 0) {
        sh.getRange(1, 1, 1, headers.length).setValues([headers]);
        sh.setFrozenRows(1);
      }
    }
    if (rows.length) {
      var width = headers.length;
      if (!width) width = rows[0].length;
      var out = [];
      for (var r = 0; r &lt; rows.length; r++) {
        var row = rows[r].slice(0, width);
        while (row.length != width) row.push('');
        out.push(row);
      }
      sh.getRange(sh.getLastRow() + 1, 1, out.length, width).setValues(out);
    }
    if (target.created) removeDefaultSheet_(ss, sh);

    if (cache) {
      if (key) cache.put(key, '1', 21600);
    }
    return reply(true, 'ok', {
      created: target.created,
      name: ss.getName(),
      url: ss.getUrl(),
      rows: dataRows_(sh),
    });
  } catch (err) {
    return reply(false, String(err));
  } finally {
    try {
      lock.releaseLock();
    } catch (ignore2) {}
  }
}

// Current state of a tab, used to compute what a reconnect has to send.
function infoReply_(data) {
  var file = String(data.file || data.sheet || 'PLC Logger');
  var sheet = sheetName_(data.sheet || 'data');
  var headers = [];
  var rows = 0;
  var url = '';
  var name = '';
  var found = findTab_(file, sheet);
  var ss = found ? found.ss : currentPart_(file, false);
  if (ss) {
    url = ss.getUrl();
    name = ss.getName();
    var sh = ss.getSheetByName(sheet);
    if (sh && sh.getLastRow() > 0) {
      headers = sh.getRange(1, 1, 1, sh.getLastColumn()).getValues()[0];
      rows = dataRows_(sh);
    }
  }
  return reply(true, 'info', {
    rows: rows,
    headers: headers,
    url: url,
    name: name,
  });
}

function dataRows_(sh) {
  return Math.max(0, sh.getLastRow() - 1);
}

// Picks the part (Google spreadsheet) that owns this tab and the tab itself.
// Existing tabs stay where they were written; a new tab goes to the current
// part unless that part already reached max_rows, in which case the next part
// is created so tabs (days) are never split across files.
function targetForWrite_(data) {
  var file = String(data.file || data.sheet || 'PLC Logger');
  var sheet = sheetName_(data.sheet || 'data');
  var found = findTab_(file, sheet);
  if (found) return {ss: found.ss, sh: found.sh, created: false};

  var max = maxRows_(data);
  var created = false;
  var ss;
  var part = 0;
  if (SPREADSHEET_ID) {
    ss = SpreadsheetApp.openById(SPREADSHEET_ID);
    if (isTrashed_(SPREADSHEET_ID)) {
      throw new Error(
        'SPREADSHEET_ID points to a deleted file. Update SPREADSHEET_ID and deploy a new version.'
      );
    }
    part = 0;
  } else {
    part = partCount_(file);
    if (!part) {
      ss = createPart_(file, 1);
      created = true;
      part = 1;
    } else {
      ss = openPart_(file, part);
      if (!ss) {
        ss = createPart_(file, part);
        created = true;
      }
      if (max > 0 && totalDataRows_(ss) >= max) {
        part = part + 1;
        ss = createPart_(file, part);
        created = true;
      }
    }
  }

  var sh = ss.getSheetByName(sheet);
  if (!sh) sh = ss.insertSheet(sheet);
  rememberTab_(file, sheet, part);
  return {ss: ss, sh: sh, created: created};
}

function maxRows_(data) {
  var n = Number(data.max_rows || 0);
  if (!isFinite(n) || n &lt;= 0) return 0;
  return Math.floor(n);
}

function totalDataRows_(ss) {
  var all = ss.getSheets();
  var total = 0;
  for (var i = 0; i &lt; all.length; i++) total += dataRows_(all[i]);
  return total;
}

// ---------------------------------------------------------------- part store
function openPart_(file, n) {
  if (SPREADSHEET_ID) {
    try {
      var fixed = SpreadsheetApp.openById(SPREADSHEET_ID);
      if (isTrashed_(SPREADSHEET_ID)) return null;
      return fixed;
    } catch (err) {
      return null;
    }
  }
  var props = PropertiesService.getScriptProperties();
  var mapKey = n &lt;= 1 ? 'sheet:' + file : 'part:' + file + ':' + n;
  var id = props.getProperty(mapKey);
  if (!id) return null;
  try {
    var ss = SpreadsheetApp.openById(id);
    // A file in Drive's trash can still be opened by id; treat it as gone
    // so a fresh spreadsheet is created and the mirror stays visible.
    if (isTrashed_(id)) {
      props.deleteProperty(mapKey);
      return null;
    }
    return ss;
  } catch (err) {
    // The file was deleted or is no longer accessible: forget it.
    props.deleteProperty(mapKey);
    return null;
  }
}

function isTrashed_(id) {
  try {
    return DriveApp.getFileById(String(id)).isTrashed();
  } catch (err) {
    var message = String(err).toLowerCase();
    if (message.indexOf('not found') >= 0 || message.indexOf('no item') >= 0) {
      return true;
    }
    // Missing DriveApp authorization must not drop a healthy mapping.
    return false;
  }
}

function currentPart_(file, create) {
  var n = partCount_(file);
  if (!n) {
    return create ? createPart_(file, 1) : null;
  }
  var ss = openPart_(file, n);
  if (!ss && create) ss = createPart_(file, n);
  return ss;
}

function partCount_(file) {
  if (SPREADSHEET_ID) return 1;
  var props = PropertiesService.getScriptProperties();
  var raw = props.getProperty('parts:' + file);
  var n = parseInt(raw, 10);
  if (isFinite(n) && n > 0) return n;
  return props.getProperty('sheet:' + file) ? 1 : 0;
}

function createPart_(file, n) {
  var props = PropertiesService.getScriptProperties();
  var title = baseTitle_(file);
  if (n > 1) title = title + '_p' + n;
  var ss = SpreadsheetApp.create(title.substring(0, 100));
  if (n &lt;= 1) props.setProperty('sheet:' + file, ss.getId());
  else props.setProperty('part:' + file + ':' + n, ss.getId());
  props.setProperty('parts:' + file, String(n));
  return ss;
}

function findTab_(file, sheet) {
  if (SPREADSHEET_ID) {
    var ss = openPart_(file, 1);
    if (ss) {
      var sh = ss.getSheetByName(sheet);
      if (sh) return {ss: ss, sh: sh, part: 0};
    }
    return null;
  }
  var props = PropertiesService.getScriptProperties();
  var mapped = parseInt(props.getProperty(tabKey_(file, sheet)), 10);
  if (isFinite(mapped) && mapped > 0) {
    var part = openPart_(file, mapped);
    if (part) {
      var tab = part.getSheetByName(sheet);
      if (tab) return {ss: part, sh: tab, part: mapped};
    }
  }
  var count = partCount_(file);
  for (var n = count; n >= 1; n--) {
    var candidate = openPart_(file, n);
    if (!candidate) continue;
    var entry = candidate.getSheetByName(sheet);
    if (entry) {
      rememberTab_(file, sheet, n);
      return {ss: candidate, sh: entry, part: n};
    }
  }
  return null;
}

function rememberTab_(file, sheet, part) {
  if (SPREADSHEET_ID || !part) return;
  PropertiesService.getScriptProperties().setProperty(
    tabKey_(file, sheet), String(part)
  );
}

function tabKey_(file, sheet) {
  return 'tab:' + file + '::' + sheet;
}

function baseTitle_(file) {
  var title = file.replace(/\\.xlsx$/i, '').substring(0, 100);
  return title || 'PLC Logger';
}

function sheetName_(value) {
  var name = String(value).replace(/[\\[\\]:*?\\/\\\\]/g, '-').substring(0, 100);
  return name || 'data';
}

function removeDefaultSheet_(ss, keep) {
  var all = ss.getSheets();
  for (var i = 0; i &lt; all.length; i++) {
    var sheet = all[i];
    if (sheet.getName() !== keep.getName()) {
      if (sheet.getLastRow() === 0) {
        try {
          ss.deleteSheet(sheet);
        } catch (ignore) {}
      }
    }
  }
}

function doGet() {
  return reply(true, 'PLC Logger receiver is running');
}

function reply(ok, message, extra) {
  var body = {ok: ok, message: message};
  if (extra) {
    if (extra.created) body.created = true;
    if (extra.name) body.name = extra.name;
    if (extra.url) body.url = extra.url;
    if (extra.receiver) body.receiver = extra.receiver;
    if (typeof extra.rows === 'number') body.rows = extra.rows;
    if (Array.isArray(extra.headers)) body.headers = extra.headers;
  }
  return ContentService
    .createTextOutput(JSON.stringify(body))
    .setMimeType(ContentService.MimeType.JSON);
}
</code></pre>
<div class="note">برنامه ریدایرکت‌های POST گوگل را دنبال می‌کند، فقط خطاهای موقت را
دوباره تلاش می‌کند و هنگام قطعی، سطرها را تا سقف ۵۰ مگابایت روی دیسک صف می‌کند. اگر
پیام «گوگل صفحهٔ ورود برگرداند» دیدید، دسترسی نشر روی Anyone نیست؛ تنظیم را اصلاح و
دوباره آزمایش کنید. پس از قطعی و وصل دوبارهٔ اینترنت، برنامه تعداد سطرهای فعلی هر شیت
را می‌پرسد و همهٔ سطرهایی را که در زمان قطعی نوشته شده‌اند منتقل می‌کند؛ اگر شیت گوگل
با فایل اکسل اختلاف داشته باشد (مثلاً دستی ویرایش شده یا سطر کم داشته باشد)، از روی
فایل اکسل بازنویسی می‌شود.</div>

<h2>۸. وضعیت، لاگ و خطاها</h2>
<table>
<tr><th>وضعیت</th><th>معنی</th></tr>
<tr><td>متصل</td><td>داده‌ها طبق زمان‌بندی خوانده می‌شوند.</td></tr>
<tr><td>در حال اتصال</td><td>تلاش برای اتصال یا فاصله بین تلاش‌ها.</td></tr>
<tr><td>خطا / قطع</td><td>اتصال یا خواندن ناموفق؛ Tooltip و لاگ زنده را ببینید.</td></tr>
<tr><td>متوقف</td><td>جمع‌آوری توسط کاربر متوقف شده است.</td></tr>
</table>
<p>خطای یک تگ بقیه تگ‌ها را متوقف نمی‌کند: یک بار در لاگ ثبت می‌شود و تا رفع مشکل
رد می‌شود. اگر <i>همه</i> تگ‌ها خطا بدهند، اتصال قطع تلقی شده و هر «فاصله تلاش مجدد»
دوباره وصل می‌شود.</p>
<p>با <b>خواندن فوری</b> بدون انتظار برای زمان‌بندی، یک نمونه فوری بگیرید.</p>
<p>لاگ زنده تاریخ کامل و ساعت هر سطر را در تقویم انتخابی نشان می‌دهد تا پیام‌های
دیروز یا پس از اجرای مجدد برنامه به‌راحتی از هم تشخیص داده شوند.</p>
<p>شمارنده <b>نمونه‌های امروز</b> و ستون <b>خطاها</b> هنگام خروج از برنامه (و هر چند
ثانیه حین اجرا) ذخیره می‌شوند و پس از اجرای مجدد باقی می‌مانند. فقط شمارنده نمونه‌ها
در شروع هر روز جدید در تقویم انتخابی صفر می‌شود؛ شمارنده خطاها تجمعی می‌ماند.</p>
<p>برای صفر کردن شمارنده خطای PLC انتخاب‌شده، از دکمه <b>پاک کردن خطاها</b> (یا راست‌کلیک
روی سطر PLC ← پاک کردن خطاها) استفاده کنید؛ پس از تأیید، صفر شدن فوراً ذخیره و در
تاریخچه ثبت می‌شود.</p>

<h2>۹. تاریخچه و گزارش</h2>
<p>تب دوم، سابقه دائمی اتصال/قطع، خطای تگ‌ها، تغییر تنظیمات و خطاهای ذخیره‌سازی را در یک
پایگاه‌داده محلی نگه می‌دارد. با PLC و بازه تاریخ در تقویم انتخابی (قالب
<code>YYYY-MM-DD</code>، مثل <code>1405-09-18</code> یا <code>2026-12-09</code>)
فیلتر کنید و خروجی اکسل بگیرید. فایل خروجی شامل شیت <i>رویدادها</i> و شیت <i>خلاصه</i>
برای هر PLC است.</p>
<p>بازه تاریخ با روز جاری شروع می‌شود و نیمه‌شب در تقویم انتخابی خودکار به روز جدید
می‌رود. به‌محض تغییر هر یک از تاریخ‌ها، دنبال‌کردن ساعت متوقف می‌شود؛ هر دو فیلد را
خالی کنید تا دوباره خودکار شود.</p>
<p>دکمه <b>پاک کردن تاریخچه</b> پس از تأیید، همه رویدادهای ارتباطی ذخیره‌شده را حذف
می‌کند. این عمل برگشت‌پذیر نیست اما به فایل‌های اکسل و شمارنده‌های نمونه/خطا کاری ندارد.</p>

<h2>۱۰. سینی سیستم، استارت خودکار و اعلان</h2>
<ul>
<li>بستن پنجره برنامه را در سینی سیستم نگه می‌دارد؛ جمع‌آوری ادامه می‌یابد.</li>
<li>راست‌کلیک روی آیکون سینی: نمایش پنجره، شروع/توقف همه، خروج.</li>
<li>در تنظیمات، <b>شروع خودکار با ویندوز</b> را فعال کنید تا برنامه در ورود به ویندوز
به‌صورت Minimize اجرا شود.</li>
<li>هنگام قطع ارتباط، اعلان سینی نمایش داده می‌شود (برای هر PLC قابل غیرفعال‌سازی است).</li>
<li><b>درباره</b> (نوار بالا): نسخه برنامه، ایمیل توسعه‌دهنده و صفحه گیت‌هاب را نشان
می‌دهد و دکمه <b>بررسی به‌روزرسانی</b> دارد. با فعال‌کردن <i>بررسی به‌روزرسانی در شروع</i>
در تنظیمات، وجود نسخه جدید اطلاع داده می‌شود. اگر نسخه جدید فایل نصب داشته باشد،
پنجره درباره آن را دانلود و اجرا می‌کند و برنامه برای تکمیل نصب بسته می‌شود. نصب‌کننده
هر نمونهٔ باز را می‌بندد، فقط فایل‌های برنامه را جای‌گزین می‌کند و امکان اجرای دوباره
را می‌دهد؛ تنظیمات و داده‌ها حفظ می‌شوند.</li>
</ul>

<h2>۱۱. ظاهر، خواب سیستم، سرویس و پشتیبان‌گیری</h2>
<ul>
<li><b>تقویم</b>: تنظیمات ← تقویم، بین هجری شمسی، میلادی و هجری قمری برای تاریخ
اکسل، نام فایل و شیت، تاریخچه و گزارش‌ها انتخاب می‌کند. ستون UTC تغییر نمی‌کند.
تاریخ هجری قمری محاسباتی است و ممکن است یک روز با رؤیت محلی ماه اختلاف داشته باشد.</li>
<li><b>تم</b>: تنظیمات ← تم، بین روشن و تاریک Fluent جابه‌جا می‌شود و فوراً اعمال و ذخیره می‌شود.</li>
<li><b>جلوگیری از خواب</b>: تنظیمات ← جلوگیری از خواب سیستم، تا زمانی که جمع‌آوری فعال است
از خواب رفتن ویندوز جلوگیری می‌کند (خاموش شدن نمایشگر همچنان ممکن است).</li>
<li><b>عرض ستون‌ها</b>: لبه هر ستون را در جدول PLC ها، لاگ و تاریخچه بکشید؛ عرض‌ها برای
هر جدول به‌خاطر سپرده می‌شود.</li>
<li><b>سرویس ویندوز</b>: تنظیمات ← سرویس ویندوز، یک سرویس پس‌زمینه نصب می‌کند که بدون پنجره
داده جمع می‌کند، با ویندوز شروع می‌شود و پس از خروج کاربر هم اجرا می‌ماند. نیازمند دسترسی
Administrator است؛ وضعیت و لاگ در <code dir="ltr">%APPDATA%\\PLCLogger\\service.log</code> است.
خط فرمان: <code dir="ltr">python service.py install|start|stop|remove|status|run</code>.
برای هر PLC فقط یکی از برنامه یا سرویس را فعال نگه دارید تا داده تکراری ثبت نشود.</li>
<li><b>پشتیبان‌گیری / بازیابی</b>: تنظیمات ← پشتیبان‌گیری، تمام تنظیمات، تعریف PLC ها،
تگ‌ها، بیت‌های تریگر و گزینه‌های ذخیره را در یک ZIP ذخیره می‌کند. بازیابی، تنظیمات فعلی
را جایگزین می‌کند (فایل‌های اکسل و پایگاه‌داده تاریخچه حفظ می‌شوند).</li>
</ul>

<h2>۱۲. رفع اشکال</h2>
<table>
<tr><th>مشکل</th><th>راه‌حل</th></tr>
<tr><td>اتصال S7 برقرار نمی‌شود</td><td>Ping PLC، بررسی Rack/Slot، پورت ۱۰۲، فایروال و مجوز PUT/GET.</td></tr>
<tr><td>اتصال S7 هست ولی خواندن خطا می‌دهد</td><td>«Optimized block access» را در DB غیرفعال کنید؛ شماره DB و بایت را بررسی کنید.</td></tr>
<tr><td>خطای OPC UA با BadSecurityChecksFailed</td><td>گواهی کلاینت تولیدشده را در PLC Trust کنید و همان سیاست امنیتی را انتخاب کنید.</td></tr>
<tr><td>خطای BadNodeIdUnknown</td><td>index فضای نام و NodeId دقیق را بررسی کنید (مثل <code dir="ltr">ns=3;s="DB1".Temp</code>).</td></tr>
<tr><td>فایل اکسل به‌روز نمی‌شود</td><td>فایل را در اکسل ببندید؛ لاگ زنده را برای خطای ذخیره‌سازی ببینید.</td></tr>
<tr><td>نمونه ماهانه اجرا نشد</td><td>از اجرا بودن PLC و صحت روز/ساعت مطمئن شوید؛ زمان نمونه بعدی در Tooltip وضعیت است.</td></tr>
<tr><td>خطای Modbus با illegal data address</td><td>ناحیه (HR/IR/C/DI)، آفست صفر‌مبنا (40001 ← HR:0) و تعداد رجیستر نوع داده را بررسی کنید.</td></tr>
<tr><td>مقدار Float در Modbus نادرست است</td><td>در پنجره PLC ترتیب بایت ۳۲ بیتی دیگری (ABCD، BADC، CDAB، DCBA) را امتحان کنید.</td></tr>
<tr><td>نصب سرویس ناموفق است</td><td>برنامه را با دسترسی Administrator اجرا کنید و از نصب pywin32 مطمئن شوید؛ متن خطا و <code>service.log</code> را ببینید.</td></tr>
</table>

<h2>۱۳. نکات کاربردی</h2>
<ul>
<li>ابتدا با شبیه‌ساز، مسیر پوشه و تنظیمات ذخیره‌سازی را تأیید کنید.</li>
<li>اول یک تگ اضافه کنید و با <b>تست اتصال</b> صحتش را ببینید، بعد بقیه تگ‌ها را اضافه کنید.</li>
<li>از مقیاس‌گذاری استفاده کنید تا داده اکسل مستقیماً قابل استفاده در گزارش باشد.</li>
<li>بازه جمع‌آوری را منطقی انتخاب کنید؛ هر نمونه هم در اکسل نوشته می‌شود و هم در لاگ زنده دیده می‌شود.</li>
</ul>
"""


class GuideDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("guide.title"))
        self.resize(940, 720)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(False)
        html = _GUIDE_FA if get_language() == "fa" else _GUIDE_EN
        direction = "rtl" if get_language() == "fa" else "ltr"
        browser.setHtml(
            f'<html dir="{direction}"><head>{_css()}</head><body>{html}</body></html>'
        )

        close_btn = QPushButton(t("btn.close"))
        close_btn.setObjectName("Primary")
        close_btn.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 10)
        layout.addWidget(browser, 1)
        layout.addLayout(row)
