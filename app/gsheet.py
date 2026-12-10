from __future__ import annotations

import json
import os
import queue
import threading
import time
import urllib.request
from pathlib import Path
from typing import Callable, Optional

from .i18n import t

_MAX_BATCH = 100
_QUEUE_LIMIT = 2000
_RETRIES = 2
_OUTBOX_MAX_BYTES = 50 * 1024 * 1024
_OUTBOX_RETRY_S = 20.0
_OUTBOX_BATCH = 500
_MISSING = object()


class GoogleSheetSync:
    """Posts Excel rows to a Google Apps Script web app in a daemon thread.

    Failed rows are stored in a local JSONL outbox and retried automatically,
    so a network or Google outage does not lose mirrored data.
    """

    def __init__(
        self,
        url: str,
        token: str = "",
        on_log: Optional[Callable[[str], None]] = None,
        timeout: float = 15.0,
        outbox: str | os.PathLike | None = None,
    ) -> None:
        self.url = url.strip()
        self.token = token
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
        self._flushing = False
        self._retry_at = 0.0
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
            self._persist([payload])

    def close(self) -> None:
        if not self.enabled:
            return
        self._stop.set()
        leftovers: list[dict] = []
        while True:
            try:
                leftovers.append(self._queue.get_nowait())
            except queue.Empty:
                break
        if leftovers:
            self._persist(leftovers)
        self._thread.join(timeout=3.0)

    # ----------------------------------------------------------------- private
    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                first = self._queue.get(timeout=1.0)
            except queue.Empty:
                first = _MISSING
            if first is _MISSING:
                if self._outbox is not None and time.monotonic() >= self._retry_at:
                    self._flush_outbox()
                continue
            batch = [first]
            while len(batch) < _MAX_BATCH:
                try:
                    batch.append(self._queue.get_nowait())
                except queue.Empty:
                    break
            try:
                ok = self._post_batch(batch)
            except Exception as exc:  # noqa: BLE001 - keep the sync thread alive
                self._log(t("gsheet.failed", exc=exc))
                ok = False
            if not ok:
                self._persist(batch)
                self._retry_at = time.monotonic() + _OUTBOX_RETRY_S
            if self._outbox is not None and time.monotonic() >= self._retry_at:
                self._flush_outbox()

    def _post_batch(self, batch: list[dict]) -> bool:
        groups: dict[tuple[str, str], list[dict]] = {}
        for item in batch:
            key = (item.get("file", ""), item.get("sheet", ""))
            groups.setdefault(key, []).append(item)
        ok = True
        for (file_name, sheet), items in groups.items():
            payload = {
                "token": self.token,
                "file": file_name,
                "sheet": sheet,
                "headers": items[0].get("headers", []),
                "rows": [row for item in items for row in item.get("rows", [])],
            }
            if not self._post(payload):
                ok = False
        return ok

    def _post(self, payload: dict) -> bool:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        error: Exception | None = None
        for attempt in range(_RETRIES):
            request = urllib.request.Request(
                self.url,
                data=data,
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as resp:
                    body = resp.read(200).decode("utf-8", "replace").strip()
                if "forbidden" in body.lower():
                    raise RuntimeError(body or "forbidden")
                error = None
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
        with self._lock:
            recovered = self._post_failed > 0
            self._post_failed = 0
            self._retry_at = 0.0
        if recovered:
            self._log(t("gsheet.recovered"))
        return True

    # ------------------------------------------------------------------ outbox
    def _persist(self, items: list[dict]) -> None:
        if not items:
            return
        if self._outbox is None:
            if not self._disk_warned:
                self._disk_warned = True
                self._log(t("gsheet.outbox_disk", exc="no outbox path"))
            return
        rows = sum(len(item.get("rows", [])) for item in items)
        data = "".join(
            json.dumps(item, ensure_ascii=False) + "\n" for item in items
        )
        with self._outbox_lock:
            try:
                self._outbox.parent.mkdir(parents=True, exist_ok=True)
                self._trim_locked(len(data))
                with open(self._outbox, "a", encoding="utf-8") as fh:
                    fh.write(data)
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
        payload = "".join(line + "\n" for line in keep)
        tmp = self._outbox.with_name(self._outbox.name + ".tmp")
        tmp.write_text(payload, encoding="utf-8")
        os.replace(tmp, self._outbox)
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
        items: list[dict] = []
        for raw in batch_lines:
            try:
                payload = json.loads(raw)
            except ValueError:
                continue
            if isinstance(payload, dict):
                items.append(payload)
        try:
            success = self._post_batch(items) if items else True
        except Exception as exc:  # noqa: BLE001 - keep the sync thread alive
            self._log(t("gsheet.failed", exc=exc))
            success = False
        with self._outbox_lock:
            self._flushing = False
            if success:
                try:
                    current = [
                        line
                        for line in self._outbox.read_text(
                            encoding="utf-8"
                        ).splitlines()
                        if line.strip()
                    ]
                    rest = current[len(batch_lines) :]
                    if rest:
                        tmp = self._outbox.with_name(self._outbox.name + ".tmp")
                        tmp.write_text(
                            "".join(line + "\n" for line in rest), encoding="utf-8"
                        )
                        os.replace(tmp, self._outbox)
                    else:
                        self._outbox.unlink(missing_ok=True)
                except OSError:
                    pass
        if success:
            self._retry_at = 0.0
            if self._outbox_warned:
                self._outbox_warned = False
                self._log(t("gsheet.outbox_sent"))
        else:
            self._retry_at = time.monotonic() + _OUTBOX_RETRY_S
