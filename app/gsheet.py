from __future__ import annotations

import http.client
import json
import os
import queue
import threading
import time
import urllib.error
import urllib.request
import uuid
from http.cookiejar import CookieJar
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import urlsplit

from .i18n import t
from .net import ssl_context

_MAX_BATCH = 100
_QUEUE_LIMIT = 2000
_RETRIES = 2
_OUTBOX_MAX_BYTES = 50 * 1024 * 1024
_OUTBOX_RETRY_S = 20.0
_OUTBOX_BATCH = 500
_SYNC_CHUNK = 500
_SYNC_RETRY_S = 60.0
_MISSING = object()
_STOP = object()
_MAX_RESPONSE = 64 * 1024
_DROP_LOG_EVERY_S = 60.0
_USER_AGENT = "PLCLogger/1.1"


class GSheetError(RuntimeError):
    def __init__(self, message: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


class _RedirectHandler(urllib.request.HTTPRedirectHandler):
    """Follows Apps Script web-app redirects for POST requests.

    A web app answers a POST with 301/302/303 to a URL whose GET returns the
    doPost result. urllib's stock handler only redirects GET/HEAD and raises
    HTTPError for POST, so a successful write looked like a failure and was
    retried, duplicating rows. 307/308 keep the POST body.
    """

    max_redirections = 10

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if code in (307, 308):
            data = req.data
            method = req.get_method()
            drop = ("content-length", "host")
        elif code in (301, 302, 303):
            data = None
            method = "GET"
            drop = ("content-length", "host", "content-type")
        else:
            return None
        kept = {k: v for k, v in req.headers.items() if k.lower() not in drop}
        return urllib.request.Request(
            newurl,
            data=data,
            headers=kept,
            method=method,
            origin_req_host=req.origin_req_host,
            unverifiable=True,
        )


_OPENER = urllib.request.build_opener(
    _RedirectHandler(),
    urllib.request.HTTPSHandler(context=ssl_context()),
    urllib.request.HTTPCookieProcessor(CookieJar()),
)


def check_web_app_url(url: str) -> None:
    """Raises GSheetError if *url* cannot be a deployed Apps Script web app."""
    parts = urlsplit(url.strip())
    if parts.scheme != "https" or not parts.netloc:
        raise GSheetError(t("gsheet.err_url"), retryable=False)
    if parts.path.rstrip("/").endswith("/dev"):
        raise GSheetError(t("gsheet.err_dev"), retryable=False)


def _response_text(raw: bytes) -> str:
    text = raw.decode("utf-8", "replace").strip()
    if text.startswith(")]}'"):
        _, _, rest = text.partition("\n")
        text = rest.strip()
    return text


def _raise_response_error(text: str) -> None:
    raise GSheetError(
        t("gsheet.err_body", body=text[:200] or "-"),
        retryable=False,
    )


def _sheet_created(text: str) -> tuple[str, str]:
    try:
        data = json.loads(text)
    except ValueError:
        return "", ""
    if not isinstance(data, dict) or not data.get("created"):
        return "", ""
    return str(data.get("name") or ""), str(data.get("url") or "")


def post_json(url: str, payload: dict, timeout: float = 15.0) -> str:
    """POSTs *payload* and returns the web app response text.

    Raises GSheetError with a user-facing message on failure; ``retryable``
    tells the queue whether another attempt can help.
    """
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "User-Agent": _USER_AGENT,
        },
        method="POST",
    )
    try:
        with _OPENER.open(request, timeout=timeout) as response:
            final_url = response.geturl()
            raw = response.read(_MAX_RESPONSE)
    except urllib.error.HTTPError as exc:
        location = (exc.headers.get("Location", "") if exc.headers else "") or ""
        if "accounts.google.com" in location:
            raise GSheetError(t("gsheet.err_login"), retryable=False) from exc
        raise GSheetError(
            t("gsheet.err_http", code=exc.code),
            retryable=exc.code == 429 or exc.code >= 500,
        ) from exc
    except urllib.error.URLError as exc:
        raise GSheetError(str(exc.reason), retryable=True) from exc
    except (http.client.HTTPException, TimeoutError, OSError) as exc:
        raise GSheetError(str(exc), retryable=True) from exc

    if "accounts.google.com" in urlsplit(final_url).netloc:
        raise GSheetError(t("gsheet.err_login"), retryable=False)

    text = _response_text(raw)
    lowered = text.lower()
    if "servicelogin" in lowered:
        raise GSheetError(t("gsheet.err_login"), retryable=False)
    if "<html" in lowered or "<!doctype" in lowered:
        _raise_response_error(text)

    try:
        parsed = json.loads(text)
    except ValueError:
        parsed = None
    if isinstance(parsed, dict):
        if parsed.get("ok") is True:
            return text
        if parsed.get("ok") is False:
            message = str(parsed.get("message") or parsed.get("error") or "")
            if "forbidden" in message.lower():
                raise GSheetError(t("gsheet.err_forbidden"), retryable=False)
            raise GSheetError(
                message or t("gsheet.err_body", body=text[:200]), retryable=False
            )
    if lowered in ("ok", '"ok"'):
        return text
    if "forbidden" in lowered:
        raise GSheetError(t("gsheet.err_forbidden"), retryable=False)
    _raise_response_error(text)


def probe(url: str, token: str = "", timeout: float = 15.0) -> tuple[bool, str]:
    """Checks the deployment URL and secret without writing any data."""
    try:
        check_web_app_url(url)
        text = post_json(url, {"token": token, "ping": True}, timeout)
        version = ""
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if isinstance(data, dict):
            version = str(data.get("receiver") or "")
        parts: tuple[int, ...] = ()
        try:
            parts = tuple(int(p) for p in version.split(".")[:3])
            parts = parts + (0,) * (3 - len(parts))
        except ValueError:
            parts = ()
        if not version:
            return True, t("gsheet.test_old")
        if parts and parts < (1, 2, 0):
            return True, t("gsheet.test_old")
        return True, ""
    except GSheetError as exc:
        return False, str(exc)
    except Exception as exc:  # noqa: BLE001 - surfaced to the dialog
        return False, str(exc)


class GoogleSheetSync:
    """Posts Excel rows to a Google Apps Script web app in a daemon thread.

    Failed rows are stored in a local JSONL outbox and retried automatically,
    so a network or Google outage does not lose mirrored data.  When a
    connection comes back (or at startup) the local Excel workbooks and the
    remote sheets are reconciled so any rows missed during the outage are
    copied over and duplicates or extra remote rows are removed.
    """

    def __init__(
        self,
        url: str,
        token: str = "",
        on_log: Optional[Callable[[str], None]] = None,
        timeout: float = 15.0,
        outbox: str | os.PathLike | None = None,
        source: Optional[Callable[[], list[dict[str, Any]]]] = None,
        max_rows: int = 0,
    ) -> None:
        self.url = url.strip()
        self.token = token
        self.max_rows = max(0, int(max_rows))
        self.timeout = timeout
        self._log = on_log or (lambda msg: None)
        self._queue: queue.Queue = queue.Queue(maxsize=_QUEUE_LIMIT)
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._post_failed = 0
        self._outbox = Path(outbox) if outbox else None
        self._outbox_lock = threading.Lock()
        self._outbox_warned = False
        self._disk_warned = False
        self._dropped_rows = 0
        self._dropped_at = 0.0
        self._flushing = False
        self._inflight: list[dict] = []
        self._inflight_claimed = False
        self._retry_at = 0.0
        self._source = source
        self._sync_needed = source is not None
        self._syncing = False
        self._sync_at = 0.0
        self._sync_old_warned = False
        self._closed = False
        self._outbox_queue: queue.Queue = queue.Queue()
        self._outbox_thread = threading.Thread(
            target=self._outbox_run, name="gsheet-outbox", daemon=True
        )
        self._outbox_thread.start()
        self._thread = threading.Thread(
            target=self._run, name="gsheet-sync", daemon=True
        )
        self._thread.start()

    @property
    def enabled(self) -> bool:
        return bool(self.url)

    def push(self, payload: dict) -> None:
        if not self.enabled:
            return
        try:
            self._queue.put_nowait(payload)
        except queue.Full:
            # Disk I/O must never block the PLC thread.
            self._submit_persist([payload])

    def close(self) -> None:
        if not self.enabled or self._closed:
            return
        self._closed = True
        self._stop.set()
        leftovers: list[dict] = []
        while True:
            try:
                leftovers.append(self._queue.get_nowait())
            except queue.Empty:
                break
        self._thread.join(timeout=3.0)
        inflight: list[dict] = []
        with self._lock:
            if self._inflight and self._thread.is_alive():
                inflight = self._inflight
                self._inflight = []
                self._inflight_claimed = True
        if leftovers:
            self._persist(leftovers)
        if inflight:
            self._persist(inflight)
        self._outbox_queue.put(_STOP)
        self._outbox_thread.join(timeout=5.0)
        if self._outbox_thread.is_alive():
            pending: list[dict] = []
            while True:
                try:
                    item = self._outbox_queue.get_nowait()
                except queue.Empty:
                    break
                if item is not _STOP and item:
                    pending.extend(item)
            if pending:
                self._persist(pending)

    # ----------------------------------------------------------------- private
    def _outbox_run(self) -> None:
        while True:
            item = self._outbox_queue.get()
            if item is _STOP:
                return
            try:
                self._persist(item)
            except Exception as exc:  # noqa: BLE001 - keep the writer alive
                self._log(t("gsheet.failed", exc=exc))

    def _submit_persist(self, items: list[dict]) -> None:
        if not items:
            return
        self._outbox_queue.put(self._stamped(items))

    def _stamped(self, items: list[dict]) -> list[dict]:
        out: list[dict] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("batch_id"):
                out.append(item)
            else:
                copy = dict(item)
                copy["batch_id"] = uuid.uuid4().hex
                out.append(copy)
        return out

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                first = self._queue.get(timeout=1.0)
            except queue.Empty:
                first = _MISSING
            if first is _MISSING:
                self._idle()
                continue
            batch = [first]
            while len(batch) < _MAX_BATCH:
                try:
                    batch.append(self._queue.get_nowait())
                except queue.Empty:
                    break
            try:
                groups = self._group_items(batch)
                plans = [
                    self._plan_group(file_name, sheet, items)
                    for (file_name, sheet), items in groups.items()
                ]
                inflight_items = [
                    item for _, stamped in plans for item in stamped
                ]
                with self._lock:
                    self._inflight = inflight_items
                    self._inflight_claimed = False
                ok = True
                failed: list[dict] = []
                for payload, stamped in plans:
                    if not self._post(payload):
                        ok = False
                        failed.extend(stamped)
            except Exception as exc:  # noqa: BLE001 - keep the sync thread alive
                self._log(t("gsheet.failed", exc=exc))
                ok = False
                failed = batch
                with self._lock:
                    if not self._inflight or not self._inflight_claimed:
                        self._inflight = []
            with self._lock:
                claimed = self._inflight_claimed
                self._inflight = []
                self._inflight_claimed = False
            if not ok and not claimed:
                self._persist(failed)
                self._retry_at = time.monotonic() + _OUTBOX_RETRY_S
            if self._outbox is not None and time.monotonic() >= self._retry_at:
                self._flush_outbox()

    def _group_items(self, batch: list[dict]) -> dict[tuple[str, str], list[dict]]:
        groups: dict[tuple[str, str], list[dict]] = {}
        for item in batch:
            if not isinstance(item, dict):
                continue
            key = (str(item.get("file", "")), str(item.get("sheet", "")))
            groups.setdefault(key, []).append(item)
        return groups

    def _plan_group(
        self, file_name: str, sheet: str, items: list[dict]
    ) -> tuple[dict, list[dict]]:
        batch_id = next(
            (str(item["batch_id"]) for item in items if item.get("batch_id")),
            "",
        ) or uuid.uuid4().hex
        stamped: list[dict] = []
        for item in items:
            copy = dict(item)
            copy["batch_id"] = batch_id
            stamped.append(copy)
        payload = {
            "token": self.token,
            "file": file_name,
            "sheet": sheet,
            "headers": items[0].get("headers", []),
            "rows": [row for item in items for row in item.get("rows", [])],
            "max_rows": self.max_rows,
            "batch_id": batch_id,
        }
        return payload, stamped

    def _post(self, payload: dict) -> bool:
        payload = dict(payload)
        if not payload.get("batch_id"):
            payload["batch_id"] = uuid.uuid4().hex
        error: Exception | None = None
        created_name = ""
        created_url = ""
        for attempt in range(_RETRIES):
            try:
                body = post_json(self.url, payload, self.timeout)
                created_name, created_url = _sheet_created(body)
                error = None
                break
            except GSheetError as exc:
                error = exc
                if not exc.retryable:
                    break
            except Exception as exc:  # noqa: BLE001 - background sync thread
                error = exc
            if attempt + 1 < _RETRIES:
                time.sleep(2.0)
        if error is not None:
            with self._lock:
                previous = self._post_failed
                self._post_failed += 1
            if previous == 0:
                self._log(t("gsheet.failed", exc=error))
            return False
        if created_url:
            self._log(
                t(
                    "gsheet.created",
                    name=created_name or "Google Sheets",
                    url=created_url,
                )
            )
        with self._lock:
            recovered = self._post_failed > 0
            self._post_failed = 0
            self._retry_at = 0.0
        if recovered:
            self._log(t("gsheet.recovered"))
            if not self._syncing:
                self._sync_needed = True
        return True

    # -------------------------------------------------------------------- sync
    def _idle(self) -> None:
        if self._outbox is not None and time.monotonic() >= self._retry_at:
            self._flush_outbox()
        if not self._sync_needed or self._syncing or self._stop.is_set():
            return
        if not self._queue.empty():
            return
        if self._retry_at > time.monotonic() or self._sync_at > time.monotonic():
            return
        if self._outbox is not None:
            try:
                if self._outbox.exists() and self._outbox.stat().st_size > 0:
                    return
            except OSError:
                return
        self._syncing = True
        try:
            self._sync_all()
        finally:
            self._syncing = False

    def _sync_all(self) -> None:
        if self._source is None:
            self._sync_needed = False
            return
        try:
            sheets = self._source()
        except Exception as exc:  # noqa: BLE001 - keep the sync thread alive
            self._log(t("gsheet.failed", exc=exc))
            self._sync_at = time.monotonic() + _SYNC_RETRY_S
            return
        self._sync_needed = False
        count = 0
        for item in sheets:
            if self._stop.is_set():
                return
            try:
                result = self._sync_sheet(item)
            except GSheetError as exc:
                self._log(t("gsheet.failed", exc=exc))
                self._sync_needed = True
                self._sync_at = time.monotonic() + _SYNC_RETRY_S
                return
            except Exception as exc:  # noqa: BLE001 - keep the sync thread alive
                self._log(t("gsheet.failed", exc=exc))
                self._sync_needed = True
                self._sync_at = time.monotonic() + _SYNC_RETRY_S
                return
            if result == "old":
                if not self._sync_old_warned:
                    self._sync_old_warned = True
                    self._log(t("gsheet.sync_old"))
                return
            if result:
                count += 1
        if count:
            self._log(t("gsheet.synced", n=count))

    def _sync_sheet(self, item: dict[str, Any]) -> str:
        file_name = str(item.get("file") or "")
        sheet = str(item.get("sheet") or "")
        headers = [str(h) for h in item.get("headers") or []]
        rows = list(item.get("rows") or [])
        if not file_name or not sheet or not headers:
            return ""
        info = self._remote_info(file_name, sheet)
        if info is None:
            return "old"
        remote_rows, remote_headers = info
        remote_headers = [str(v) for v in remote_headers]
        if len(remote_headers) < len(headers):
            remote_headers.extend([""] * (len(headers) - len(remote_headers)))
        else:
            remote_headers = remote_headers[: len(headers)]
        same = remote_headers == headers
        if same and remote_rows == len(rows):
            return ""
        if same and remote_rows < len(rows):
            if self._sync_rows(
                file_name, sheet, headers, rows[remote_rows:], reset=False
            ):
                return "tail"
            return self._sync_failed()
        if self._sync_rows(file_name, sheet, headers, rows, reset=True):
            return "rewrite"
        return self._sync_failed()

    def _sync_failed(self) -> str:
        self._sync_needed = True
        self._sync_at = time.monotonic() + _SYNC_RETRY_S
        return ""

    def _remote_info(
        self, file_name: str, sheet: str
    ) -> Optional[tuple[int, list[Any]]]:
        payload = {
            "token": self.token,
            "op": "info",
            "file": file_name,
            "sheet": sheet,
            "max_rows": self.max_rows,
        }
        text = post_json(self.url, payload, self.timeout)
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if not isinstance(data, dict) or "rows" not in data:
            return None
        try:
            rows = max(0, int(data.get("rows") or 0))
        except (TypeError, ValueError):
            rows = 0
        headers = data.get("headers")
        if not isinstance(headers, list):
            headers = []
        return rows, headers

    def _sync_rows(
        self,
        file_name: str,
        sheet: str,
        headers: list[str],
        rows: list[Any],
        reset: bool,
    ) -> bool:
        chunks = [
            rows[i : i + _SYNC_CHUNK] for i in range(0, len(rows), _SYNC_CHUNK)
        ] or [[]]
        for index, chunk in enumerate(chunks):
            if self._stop.is_set():
                return False
            payload = {
                "token": self.token,
                "op": "sync",
                "file": file_name,
                "sheet": sheet,
                "headers": headers,
                "rows": chunk,
                "reset": reset and index == 0,
                "max_rows": self.max_rows,
            }
            if not self._post(payload):
                return False
        return True

    # ------------------------------------------------------------------ outbox
    def _persist(self, items: list[dict]) -> None:
        if not items:
            return
        items = self._stamped(items)
        if not items:
            return
        if self._outbox is None:
            self._dropped_rows += sum(
                len(item.get("rows", [])) for item in items
            )
            now = time.monotonic()
            if self._dropped_at == 0.0 or now - self._dropped_at >= _DROP_LOG_EVERY_S:
                self._dropped_at = now
                self._log(t("gsheet.outbox_dropped", n=self._dropped_rows))
            return
        rows = sum(len(item.get("rows", [])) for item in items)
        data = "".join(
            json.dumps(item, ensure_ascii=False) + "\n" for item in items
        )
        with self._outbox_lock:
            try:
                self._outbox.parent.mkdir(parents=True, exist_ok=True)
                self._trim_locked(len(data))
                with open(
                    self._outbox, "a", encoding="utf-8", newline="\n"
                ) as fh:
                    fh.write(data)
                    fh.flush()
                    os.fsync(fh.fileno())
                self._disk_warned = False
            except OSError as exc:
                if not self._disk_warned:
                    self._disk_warned = True
                    self._log(t("gsheet.outbox_disk", exc=exc))
                return
            first = not self._outbox_warned
            self._outbox_warned = True
        if first:
            self._log(t("gsheet.outbox_saved", n=rows))

    def _trim_locked(self, incoming: int) -> None:
        try:
            size = self._outbox.stat().st_size
        except OSError:
            return
        if self._flushing or size + incoming <= _OUTBOX_MAX_BYTES:
            return
        try:
            text = self._outbox.read_text(encoding="utf-8")
        except OSError:
            return
        keep: list[str] = []
        kept = 0
        dropped = 0
        for raw in reversed(text.splitlines()):
            if not raw.strip():
                continue
            line_bytes = len(raw.encode("utf-8")) + 1
            if kept + line_bytes > _OUTBOX_MAX_BYTES // 2:
                dropped += 1
                continue
            keep.append(raw)
            kept += line_bytes
        keep.reverse()
        tmp = self._outbox.with_name(self._outbox.name + ".tmp")
        try:
            with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
                for line in keep:
                    fh.write(line + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self._outbox)
        except OSError:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            return
        if dropped:
            self._log(
                t(
                    "gsheet.outbox_trimmed",
                    mb=_OUTBOX_MAX_BYTES // (1024 * 1024),
                    n=dropped,
                )
            )

    def _flush_outbox(self) -> None:
        if self._outbox is None:
            return
        with self._outbox_lock:
            try:
                text = self._outbox.read_text(encoding="utf-8")
            except OSError:
                return
            lines = [line for line in text.splitlines() if line.strip()]
            if not lines:
                return
            batch_lines = lines[:_OUTBOX_BATCH]
            self._flushing = True
        groups: dict[tuple[str, str], list[tuple[int, dict]]] = {}
        succeeded: set[int] = set()
        for index, raw in enumerate(batch_lines):
            try:
                payload = json.loads(raw)
            except ValueError:
                succeeded.add(index)
                continue
            if not isinstance(payload, dict):
                succeeded.add(index)
                continue
            key = (str(payload.get("file", "")), str(payload.get("sheet", "")))
            groups.setdefault(key, []).append((index, payload))
        replacements: dict[int, str] = {}
        failed = False
        try:
            for (file_name, sheet), members in groups.items():
                payload, stamped = self._plan_group(
                    file_name, sheet, [item for _, item in members]
                )
                if self._post(payload):
                    succeeded.update(index for index, _ in members)
                else:
                    failed = True
                    for (index, _), item in zip(members, stamped):
                        replacements[index] = json.dumps(
                            item, ensure_ascii=False
                        )
        except Exception as exc:  # noqa: BLE001 - keep the sync thread alive
            self._log(t("gsheet.failed", exc=exc))
            failed = True
        remaining: list[str] = []
        with self._outbox_lock:
            try:
                current = [
                    line
                    for line in self._outbox.read_text(
                        encoding="utf-8"
                    ).splitlines()
                    if line.strip()
                ]
                tail = current[len(batch_lines) :]
                kept: list[str] = []
                for index, raw in enumerate(batch_lines):
                    if index in succeeded:
                        continue
                    kept.append(replacements.get(index, raw))
                kept.extend(tail)
                if kept:
                    tmp = self._outbox.with_name(self._outbox.name + ".tmp")
                    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
                        for line in kept:
                            fh.write(line + "\n")
                        fh.flush()
                        os.fsync(fh.fileno())
                    os.replace(tmp, self._outbox)
                else:
                    self._outbox.unlink(missing_ok=True)
                remaining = kept
            except OSError:
                remaining = []
            finally:
                self._flushing = False
        if failed:
            self._retry_at = time.monotonic() + _OUTBOX_RETRY_S
            return
        self._retry_at = 0.0
        if not remaining and self._outbox_warned:
            self._outbox_warned = False
            self._log(t("gsheet.outbox_sent"))
