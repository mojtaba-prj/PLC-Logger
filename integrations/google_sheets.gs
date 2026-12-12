/**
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
      for (var r = 0; r < rows.length; r++) {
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
  if (!isFinite(n) || n <= 0) return 0;
  return Math.floor(n);
}

function totalDataRows_(ss) {
  var all = ss.getSheets();
  var total = 0;
  for (var i = 0; i < all.length; i++) total += dataRows_(all[i]);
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
  var mapKey = n <= 1 ? 'sheet:' + file : 'part:' + file + ':' + n;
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
  if (n <= 1) props.setProperty('sheet:' + file, ss.getId());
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
  var title = file.replace(/\.xlsx$/i, '').substring(0, 100);
  return title || 'PLC Logger';
}

function sheetName_(value) {
  var name = String(value).replace(/[\[\]:*?\/\\]/g, '-').substring(0, 100);
  return name || 'data';
}

function removeDefaultSheet_(ss, keep) {
  var all = ss.getSheets();
  for (var i = 0; i < all.length; i++) {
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
