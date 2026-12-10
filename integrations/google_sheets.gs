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
 * - Set SPREADSHEET_ID to force one fixed spreadsheet instead.
 */

var SECRET = 'CHANGE_ME';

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
    if (data.ping) return reply(true, 'ok');

    lock.waitLock(30000);

    var target = targetSpreadsheet_(data);
    var ss = target.ss;

    var cache = null;
    var key = data.batch_id ? 'plc_' + data.batch_id : '';
    try {
      cache = CacheService.getScriptCache();
    } catch (ignore) {}
    if (cache) {
      if (key) {
        if (cache.get(key)) return reply(true, 'duplicate', {url: ss.getUrl()});
      }
    }

    var name = sheetName_(data.sheet || 'data');
    var sh = ss.getSheetByName(name);
    if (!sh) sh = ss.insertSheet(name);

    var headers = data.headers || [];
    var rows = data.rows || [];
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
    });
  } catch (err) {
    return reply(false, String(err));
  } finally {
    try {
      lock.releaseLock();
    } catch (ignore2) {}
  }
}

function targetSpreadsheet_(data) {
  if (SPREADSHEET_ID) {
    return {ss: SpreadsheetApp.openById(SPREADSHEET_ID), created: false};
  }
  var props = PropertiesService.getScriptProperties();
  var file = String(data.file || data.sheet || 'PLC Logger');
  var mapKey = 'sheet:' + file;
  var id = props.getProperty(mapKey);
  if (id) {
    try {
      return {ss: SpreadsheetApp.openById(id), created: false};
    } catch (err) {
      // The file was deleted or is no longer accessible: create it again.
      props.deleteProperty(mapKey);
    }
  }
  var title = file.replace(/\.xlsx$/i, '').substring(0, 100);
  if (!title) title = 'PLC Logger';
  var ss = SpreadsheetApp.create(title);
  props.setProperty(mapKey, ss.getId());
  return {ss: ss, created: true};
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
  }
  return ContentService
    .createTextOutput(JSON.stringify(body))
    .setMimeType(ContentService.MimeType.JSON);
}
