from __future__ import annotations

import asyncio
import inspect
import math
import random
import re
import struct
import threading
import time
from datetime import datetime, timedelta
from typing import Any, Optional

from PySide6.QtCore import QThread, Signal

from .calendars import format_date, format_minute, normalize_calendar
from .excel_writer import ExcelWriter
from .i18n import t
from .models import (
    CONN_MODBUS,
    CONN_S7,
    CONN_SIM,
    STRING_MAX_LEN,
    PlcConfig,
    Tag,
    TEHRAN,
    now_tehran,
)
from .modbus import ModbusTcpClient, read_tag

_S7_DB_RE = re.compile(
    r"^DB(?P<db>\d+)\.(?P<kind>DBX|DBB|DBW|DBD)(?P<byte>\d+)(?:\.(?P<bit>\d+))?$",
    re.IGNORECASE,
)
_S7_AREA_RE = re.compile(
    r"^(?P<area>[MIQ])(?P<kind>[BWD])?(?P<byte>\d+)(?:\.(?P<bit>\d+))?$",
    re.IGNORECASE,
)

_SIZE = {"Bool": 1, "Byte": 1, "Int": 2, "Word": 2, "DInt": 4, "DWord": 4, "Real": 4}
_FMT = {"Int": ">h", "Word": ">H", "DInt": ">i", "DWord": ">I", "Real": ">f"}


def trigger_fired(
    prev: Optional[dict[str, bool]],
    states: dict[str, bool],
    names: list[str],
    mode: str,
) -> bool:
    """True when the trigger condition for this sample is met.

    ``any``/``all`` are edge modes: record once on a new 0 -> 1 edge.
    ``on_any``/``on_all`` are level modes: record on every sample while
    the selected bits stay high.
    """
    if not states:
        return False
    if mode == "on_any":
        return any(states.get(name, False) for name in names)
    if mode == "on_all":
        return all(states.get(name, False) for name in names)
    if prev is None:
        return False
    rising = any(value and not prev.get(name, False) for name, value in states.items())
    if mode == "all":
        return rising and all(states.get(name, False) for name in names)
    return rising


_MISSING = object()


def deadband_passes(
    tags: list[Tag],
    values: dict[str, Any],
    last: Optional[dict[str, Any]],
) -> bool:
    """True when at least one tag moved beyond its deadband (or always-write)."""
    if last is None:
        return True
    for tag in tags:
        if tag.name not in values:
            continue
        if tag.deadband <= 0:
            return True
        new = values[tag.name]
        old = last.get(tag.name, _MISSING)
        if old is _MISSING or old is None:
            return True
        if isinstance(new, bool) or isinstance(old, bool):
            if bool(new) != bool(old):
                return True
            continue
        if isinstance(new, (int, float)) and isinstance(old, (int, float)):
            if abs(float(new) - float(old)) >= tag.deadband:
                return True
        elif new != old:
            return True
    return False


def _opcua_session_timeout(timeout_s: float) -> int:
    """Keeps the OPC UA session alive well beyond a single request timeout."""
    return min(3600000, max(60000, int(max(0.5, float(timeout_s)) * 10) * 1000))


def _opcua_good(code) -> bool:
    try:
        return int(code) < 0x40000000
    except (TypeError, ValueError):
        return True


def _decode_text(raw: bytes) -> str:
    if not raw:
        return ""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def _opcua_text(raw: Any) -> str:
    if raw is None:
        return ""
    if isinstance(raw, (bytes, bytearray)):
        return _decode_text(bytes(raw)).rstrip("\x00")
    text = getattr(raw, "Text", None)
    if text is not None:
        return str(text)
    return str(raw)


def parse_s7_address(address: str) -> dict:
    """Parses S7 addresses such as DB1.DBD0 / DB1.DBX0.0 / M10.0 / MW20 / I0.0 / QW2."""
    addr = address.strip().upper()
    m = _S7_DB_RE.match(addr)
    if m:
        kind = m.group("kind")[2]  # X/B/W/D
        return {
            "area": "DB",
            "db": int(m.group("db")),
            "kind": kind,
            "start": int(m.group("byte")),
            "bit": int(m.group("bit") or 0),
        }
    m = _S7_AREA_RE.match(addr)
    if m:
        kind = m.group("kind") or ("X" if m.group("bit") is not None else "")
        if not kind:
            raise ValueError(t("err.s7_incomplete", addr=address))
        return {
            "area": m.group("area"),
            "db": 0,
            "kind": kind,
            "start": int(m.group("byte")),
            "bit": int(m.group("bit") or 0),
        }
    raise ValueError(t("err.s7_addr", addr=address))


def _resolve_dtype(kind: str, tag_dtype: str) -> str:
    if kind == "X":
        return "Bool"
    if kind == "B":
        return "Byte"
    if kind == "W":
        return tag_dtype if tag_dtype in ("Int", "Word") else "Int"
    return tag_dtype if tag_dtype in ("Real", "DInt", "DWord") else "Real"


def _snap7_areas():
    try:
        from snap7.type import Areas  # python-snap7 >= 3
    except ImportError:  # pragma: no cover
        from snap7.types import Areas  # python-snap7 < 3
    return Areas


async def _apply_security(client) -> None:
    from asyncua import ua
    from asyncua.crypto.security_policies import SecurityPolicyBasic256Sha256

    from .certs import ensure_client_cert

    cert_path, key_path = ensure_client_cert()
    result = client.set_security(
        SecurityPolicyBasic256Sha256,
        certificate=cert_path,
        private_key=key_path,
        mode=ua.MessageSecurityMode.SignAndEncrypt,
    )
    if inspect.isawaitable(result):
        await result


class PlcWorker(QThread):
    statusChanged = Signal(str, str, str)  # plc_id, state, detail
    sampleReady = Signal(str, str, str, str)  # plc_id, calendar_date, time, summary
    eventLogged = Signal(str, str, str, str)  # plc_id, level, category, message
    triggerActivated = Signal(str, str, str)  # plc_id, trigger_name, iso_time

    def __init__(
        self,
        plc: PlcConfig,
        data_root: str,
        flush_interval: float = 30.0,
        parent=None,
        calendar: str = "jalali",
    ) -> None:
        super().__init__(parent)
        self.plc = PlcConfig.from_dict(plc.to_dict())
        self.data_root = data_root
        self.flush_interval = flush_interval
        self.calendar = normalize_calendar(calendar)
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._writer: Optional[ExcelWriter] = None
        self._tag_errors: set[str] = set()
        self._trigger_prev: Optional[dict[str, bool]] = None
        self._trigger_errors: set[str] = set()
        self._read_errors: set[str] = set()
        self._last_published: Optional[dict[str, Any]] = None
        self._force_sample = threading.Event()
        self._down_since: Optional[datetime] = None

    # ------------------------------------------------------------------ public
    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def request_sample(self) -> None:
        self._force_sample.set()
        self._wake.set()

    def run(self) -> None:  # noqa: C901
        pid = self.plc.id
        self._writer = ExcelWriter(
            self.plc,
            self.data_root,
            self.flush_interval,
            on_log=lambda m: self.eventLogged.emit(pid, "error", "storage", m),
            calendar=self.calendar,
        )
        self._set_state("connecting", t("state.connecting_detail"))
        self._log("info", "app", t("log.start", name=self.plc.name))
        try:
            if self.plc.conn_type == CONN_SIM:
                self._run_sim()
            elif self.plc.conn_type == CONN_S7:
                self._run_s7()
            elif self.plc.conn_type == CONN_MODBUS:
                self._run_modbus()
            else:
                asyncio.run(self._run_opcua())
        except Exception as exc:  # noqa: BLE001
            self._set_state("error", str(exc))
            self._log("error", "app", t("log.unexpected", exc=exc))
        finally:
            try:
                self._writer.close()
            except Exception as exc:  # noqa: BLE001
                self._log("error", "storage", t("log.storage_failed", exc=exc))
            self._log("info", "app", t("log.stopped", name=self.plc.name))
            self._set_state("stopped", t("state.stopped"))

    # ----------------------------------------------------------------- helpers
    def _set_state(self, state: str, detail: str = "") -> None:
        self.statusChanged.emit(self.plc.id, state, detail)

    def _log(self, level: str, category: str, message: str) -> None:
        self.eventLogged.emit(self.plc.id, level, category, message)

    def _mark_down(self) -> None:
        if self._down_since is None:
            self._down_since = now_tehran()

    def _close_gap(self) -> None:
        if self._down_since is None or self._writer is None:
            return
        when = now_tehran()
        gap_s = max(0.0, (when - self._down_since).total_seconds())
        self._writer.append_gap(self._down_since, when)
        self._log("warning", "connection", t("log.gap_closed", s=f"{gap_s:.0f}"))
        self._down_since = None

    def _quality(self) -> str:
        return "Uncertain" if self._read_errors else "Good"

    def _deadband_allows(self, values: dict[str, Any], forced: bool) -> bool:
        if forced or self.plc.triggers:
            return True
        if not any(tag.deadband > 0 for tag in self.plc.tags):
            return True
        return deadband_passes(self.plc.tags, values, self._last_published)

    def _publish(self, values: dict[str, Any], quality: str = "Good") -> None:
        when = now_tehran()
        try:
            assert self._writer is not None
            if self._down_since is not None:
                gap_s = max(0.0, (when - self._down_since).total_seconds())
                self._writer.append_gap(self._down_since, when)
                self._log("warning", "connection", t("log.gap_closed", s=f"{gap_s:.0f}"))
                self._down_since = None
            note = ""
            if self._read_errors:
                note = t(
                    "excel.missing_tags",
                    tags=", ".join(sorted(self._read_errors)),
                )
            self._writer.append(values, when, quality, note)
            self._last_published = dict(values)
        except Exception as exc:  # noqa: BLE001
            self._log("error", "storage", t("log.storage_failed", exc=exc))
        date_text = format_date(when, self.calendar)
        preview = ", ".join(
            f"{k}={str(v)[:40]}" for k, v in list(values.items())[:3]
        )
        self.sampleReady.emit(
            self.plc.id,
            date_text,
            when.astimezone(TEHRAN).strftime("%H:%M:%S"),
            preview,
        )

    def _trigger_fired(self, states: dict[str, bool]) -> bool:
        names = [tg.name for tg in self.plc.triggers]
        fired = trigger_fired(
            self._trigger_prev, states, names, self.plc.trigger_mode
        )
        prev = self._trigger_prev
        by_name = {tg.name: tg for tg in self.plc.triggers}
        activated: list[str] = []
        for name, value in states.items():
            if not value:
                continue
            trigger = by_name.get(name)
            if trigger is None:
                continue
            if prev is None:
                if trigger.last_on:
                    continue
            elif prev.get(name, False):
                continue
            activated.append(name)
        if activated:
            stamp = now_tehran().isoformat(timespec="seconds")
            for name in activated:
                by_name[name].last_on = stamp
                self.triggerActivated.emit(self.plc.id, name, stamp)
        if prev is None:
            self._trigger_prev = {}
        self._trigger_prev.update(states)
        return fired

    def _sim_trigger_states(self, elapsed: float) -> dict[str, bool]:
        high = (elapsed % 10.0) < 5.0
        return {tg.name: high for tg in self.plc.triggers}

    def _read_s7_triggers(self, client, Areas) -> dict[str, bool]:
        states: dict[str, bool] = {}
        failures = 0
        for trigger in self.plc.triggers:
            try:
                states[trigger.name] = bool(
                    self._read_s7_tag(client, Areas, trigger.address, "Bool")
                )
                self._trigger_errors.discard(trigger.name)
            except Exception as exc:  # noqa: BLE001
                failures += 1
                if trigger.name not in self._trigger_errors:
                    self._trigger_errors.add(trigger.name)
                    self._log(
                        "error",
                        "read",
                        t(
                            "log.trigger_failed",
                            name=trigger.name,
                            addr=trigger.address,
                            exc=exc,
                        ),
                    )
        if self.plc.triggers and failures == len(self.plc.triggers):
            raise RuntimeError(t("log.all_triggers_failed"))
        return states

    def _read_modbus_triggers(self, client) -> dict[str, bool]:
        states: dict[str, bool] = {}
        failures = 0
        for trigger in self.plc.triggers:
            try:
                states[trigger.name] = bool(
                    read_tag(
                        client,
                        Tag(trigger.name, trigger.address, "Bool"),
                        self.plc.modbus_order,
                    )
                )
                self._trigger_errors.discard(trigger.name)
            except Exception as exc:  # noqa: BLE001
                failures += 1
                if trigger.name not in self._trigger_errors:
                    self._trigger_errors.add(trigger.name)
                    self._log(
                        "error",
                        "read",
                        t(
                            "log.trigger_failed",
                            name=trigger.name,
                            addr=trigger.address,
                            exc=exc,
                        ),
                    )
        if self.plc.triggers and failures == len(self.plc.triggers):
            raise RuntimeError(t("log.all_triggers_failed"))
        return states

    async def _read_opcua_triggers(self, client) -> dict[str, bool]:
        states: dict[str, bool] = {}
        failures = 0
        for trigger in self.plc.triggers:
            try:
                node = client.get_node(trigger.address)
                states[trigger.name] = bool(await node.read_value())
                self._trigger_errors.discard(trigger.name)
            except Exception as exc:  # noqa: BLE001
                failures += 1
                if trigger.name not in self._trigger_errors:
                    self._trigger_errors.add(trigger.name)
                    self._log(
                        "error",
                        "read",
                        t(
                            "log.trigger_failed",
                            name=trigger.name,
                            addr=trigger.address,
                            exc=exc,
                        ),
                    )
        if self.plc.triggers and failures == len(self.plc.triggers):
            raise RuntimeError(t("log.all_triggers_failed"))
        return states

    @staticmethod
    def scale_value(tag, value: Any) -> Any:
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)) and (
            tag.scale != 1.0 or tag.offset != 0.0
        ):
            return round(value * tag.scale + tag.offset, 6)
        return value

    def _wait_initial(self) -> bool:
        if self.plc.schedule.mode != "monthly":
            return True
        delay = self.plc.schedule.next_delay(calendar=self.calendar)
        if delay > 1:
            self._set_state(
                "connected", t("state.waiting", when=self._when_text(delay))
            )
        return self._sleep_sync(delay)

    def _wait_next(self, elapsed: float) -> bool:
        sched = self.plc.schedule
        if sched.mode == "monthly":
            delay = sched.next_delay(calendar=self.calendar)
            if delay > 1:
                self._set_state(
                    "connected", t("state.waiting", when=self._when_text(delay))
                )
        else:
            delay = max(0.05, sched.interval_seconds() - elapsed)
        return self._sleep_sync(delay)

    async def _wait_initial_async(self) -> bool:
        if self.plc.schedule.mode != "monthly":
            return True
        delay = self.plc.schedule.next_delay(calendar=self.calendar)
        if delay > 1:
            self._set_state(
                "connected", t("state.waiting", when=self._when_text(delay))
            )
        return await self._sleep_async(delay)

    def _when_text(self, delay: float) -> str:
        when = now_tehran() + timedelta(seconds=delay)
        return format_minute(when, self.calendar)

    def _sleep_sync(self, seconds: float) -> bool:
        if seconds > 0:
            self._wake.wait(seconds)
        if self._stop.is_set():
            return False
        if self._wake.is_set():
            self._wake.clear()
        return True

    async def _sleep_async(self, seconds: float) -> bool:
        end = time.monotonic() + max(0.0, seconds)
        while not self._stop.is_set():
            if self._wake.is_set():
                self._wake.clear()
                break
            remain = end - time.monotonic()
            if remain <= 0:
                break
            await asyncio.sleep(min(1.0, remain))
        return not self._stop.is_set()

    # --------------------------------------------------------------- simulation
    def _run_sim(self) -> None:
        t0 = time.monotonic()
        self._set_state("connected", t("state.sim_active"))
        self._log("success", "connection", t("log.sim_started"))
        first = True
        while not self._stop.is_set():
            if first and not self._wait_initial():
                break
            started = time.monotonic()
            elapsed = started - t0
            forced = self._force_sample.is_set()
            if self.plc.triggers and not forced:
                if not self._trigger_fired(self._sim_trigger_states(elapsed)):
                    self._set_state("connected", t("state.trigger_wait"))
                    first = False
                    if not self._wait_next(time.monotonic() - started):
                        break
                    continue
                self._set_state("connected", t("state.sim_active"))
            values: dict[str, Any] = {}
            for tag in self.plc.tags:
                dt = tag.dtype
                if dt == "Bool":
                    raw = random.random() < 0.5
                elif dt in ("Int", "Word"):
                    raw = random.randint(0, 32000)
                elif dt in ("DInt", "DWord"):
                    raw = random.randint(0, 1000000)
                elif dt == "Byte":
                    raw = random.randint(0, 255)
                elif dt == "String":
                    raw = ("RUN", "STOP", "FAULT")[int(elapsed // 7) % 3]
                else:
                    raw = round(50 + 45 * math.sin(elapsed / 8.0), 3)
                values[tag.name] = self.scale_value(tag, raw)
            if forced:
                self._force_sample.clear()
            if not self._deadband_allows(values, forced):
                first = False
                if not self._wait_next(time.monotonic() - started):
                    break
                continue
            self._publish(values)
            first = False
            if not self._wait_next(time.monotonic() - started):
                break

    # --------------------------------------------------------------------- S7
    def _run_s7(self) -> None:
        try:
            import snap7
        except ImportError:
            self._set_state("error", "python-snap7 is not installed")
            self._log("error", "connection", "python-snap7 is not installed")
            return
        Areas = _snap7_areas()
        attempt = 0
        while not self._stop.is_set():
            attempt += 1
            client = None
            try:
                client = snap7.client.Client()
                try:
                    client.set_connection_type(3)  # Basic (S7-1200/1500 PUT/GET)
                except Exception:  # noqa: BLE001
                    pass
                client.connect(
                    self.plc.s7_host, self.plc.s7_rack, self.plc.s7_slot, self.plc.s7_port
                )
                self._set_state("connected", t("state.connected_detail"))
                self._log(
                    "success",
                    "connection",
                    t("log.s7_connected", host=self.plc.s7_host),
                )
                self._close_gap()
                attempt = 0
                self._tag_errors.clear()
                self._trigger_errors.clear()
                self._trigger_prev = None
                self._last_published = None
                first = True
                while not self._stop.is_set():
                    if first and not self._wait_initial():
                        break
                    started = time.monotonic()
                    forced = self._force_sample.is_set()
                    try:
                        if self.plc.triggers and not forced:
                            if not self._trigger_fired(
                                self._read_s7_triggers(client, Areas)
                            ):
                                self._set_state(
                                    "connected", t("state.trigger_wait")
                                )
                                first = False
                                if not self._wait_next(
                                    time.monotonic() - started
                                ):
                                    break
                                continue
                            self._set_state(
                                "connected", t("state.connected_detail")
                            )
                        values = self._read_s7_tags(client, Areas)
                    except Exception as exc:  # noqa: BLE001
                        self._mark_down()
                        self._set_state("error", t("state.read_error", exc=exc))
                        self._log(
                            "warning",
                            "connection",
                            t("log.s7_read_failed", exc=exc),
                        )
                        break
                    if forced:
                        self._force_sample.clear()
                    if not self._deadband_allows(values, forced):
                        first = False
                        if not self._wait_next(time.monotonic() - started):
                            break
                        continue
                    self._publish(values, self._quality())
                    first = False
                    if not self._wait_next(time.monotonic() - started):
                        break
            except Exception as exc:  # noqa: BLE001
                self._mark_down()
                self._set_state("error", t("state.conn_fail", exc=exc))
                if attempt == 1 or attempt % 20 == 0:
                    self._log(
                        "error",
                        "connection",
                        t("log.s7_failed", n=attempt, exc=exc),
                    )
            finally:
                if client is not None:
                    try:
                        client.disconnect()
                    except Exception:  # noqa: BLE001
                        pass
            if not self._stop.is_set():
                self._sleep_sync(self.plc.retry_s)

    def _read_s7_tags(self, client, Areas) -> dict[str, Any]:
        values: dict[str, Any] = {}
        failures = 0
        self._read_errors.clear()
        for tag in self.plc.tags:
            try:
                raw = self._read_s7_tag(
                    client, Areas, tag.address, tag.dtype, tag.length
                )
                values[tag.name] = self.scale_value(tag, raw)
                self._tag_errors.discard(tag.name)
            except Exception as exc:  # noqa: BLE001
                failures += 1
                self._read_errors.add(tag.name)
                if tag.name not in self._tag_errors:
                    self._tag_errors.add(tag.name)
                    self._log(
                        "error",
                        "read",
                        t("log.tag_failed", name=tag.name, addr=tag.address, exc=exc),
                    )
        if self.plc.tags and failures == len(self.plc.tags):
            raise RuntimeError(t("log.all_tags_failed"))
        return values

    @staticmethod
    def _s7_read_bytes(client, Areas, spec: dict, size: int):
        if spec["area"] == "DB":
            return client.db_read(spec["db"], spec["start"], size)
        area = {"M": Areas.MK, "I": Areas.PE, "Q": Areas.PA}[spec["area"]]
        return client.read_area(area, 0, spec["start"], size)

    @staticmethod
    def _read_s7_tag(
        client, Areas, address: str, tag_dtype: str, length: int = 0
    ) -> Any:
        spec = parse_s7_address(address)
        if tag_dtype == "String":
            if spec["kind"] != "B" or spec["bit"]:
                raise ValueError(t("err.s7_string_addr", addr=address))
            size = min(STRING_MAX_LEN, max(1, int(length) or 16)) + 2
            raw = bytes(PlcWorker._s7_read_bytes(client, Areas, spec, size))
            max_len = raw[0] if raw else 0
            if len(raw) >= 2 and 0 < max_len <= STRING_MAX_LEN and raw[1] <= max_len:
                payload = raw[2 : 2 + min(raw[1], size - 2)]
            else:
                payload = raw
            return _decode_text(payload.split(b"\x00", 1)[0])
        dtype = _resolve_dtype(spec["kind"], tag_dtype)
        size = _SIZE[dtype]
        data = PlcWorker._s7_read_bytes(client, Areas, spec, size)
        if dtype == "Bool":
            return bool(data[0] & (1 << spec["bit"]))
        if dtype == "Byte":
            return data[0]
        return struct.unpack(_FMT[dtype], bytes(data[:size]))[0]

    # ------------------------------------------------------------------ Modbus
    def _run_modbus(self) -> None:
        attempt = 0
        while not self._stop.is_set():
            attempt += 1
            client = None
            try:
                client = ModbusTcpClient(
                    self.plc.modbus_host,
                    self.plc.modbus_port,
                    self.plc.modbus_unit,
                    self.plc.timeout_s,
                )
                client.connect()
                self._set_state("connected", t("state.connected_detail"))
                self._log(
                    "success",
                    "connection",
                    t(
                        "log.modbus_connected",
                        host=self.plc.modbus_host,
                        port=self.plc.modbus_port,
                    ),
                )
                self._close_gap()
                attempt = 0
                self._tag_errors.clear()
                self._trigger_errors.clear()
                self._trigger_prev = None
                self._last_published = None
                first = True
                while not self._stop.is_set():
                    if first and not self._wait_initial():
                        break
                    started = time.monotonic()
                    forced = self._force_sample.is_set()
                    try:
                        if self.plc.triggers and not forced:
                            if not self._trigger_fired(
                                self._read_modbus_triggers(client)
                            ):
                                self._set_state(
                                    "connected", t("state.trigger_wait")
                                )
                                first = False
                                if not self._wait_next(
                                    time.monotonic() - started
                                ):
                                    break
                                continue
                            self._set_state(
                                "connected", t("state.connected_detail")
                            )
                        values = self._read_modbus_tags(client)
                    except Exception as exc:  # noqa: BLE001
                        self._mark_down()
                        self._set_state("error", t("state.read_error", exc=exc))
                        self._log(
                            "warning",
                            "connection",
                            t("log.modbus_read_failed", exc=exc),
                        )
                        break
                    if forced:
                        self._force_sample.clear()
                    if not self._deadband_allows(values, forced):
                        first = False
                        if not self._wait_next(time.monotonic() - started):
                            break
                        continue
                    self._publish(values, self._quality())
                    first = False
                    if not self._wait_next(time.monotonic() - started):
                        break
            except Exception as exc:  # noqa: BLE001
                self._mark_down()
                self._set_state("error", t("state.conn_fail", exc=exc))
                if attempt == 1 or attempt % 20 == 0:
                    self._log(
                        "error",
                        "connection",
                        t("log.modbus_failed", n=attempt, exc=exc),
                    )
            finally:
                if client is not None:
                    try:
                        client.close()
                    except Exception:  # noqa: BLE001
                        pass
            if not self._stop.is_set():
                self._sleep_sync(self.plc.retry_s)

    def _read_modbus_tags(self, client) -> dict[str, Any]:
        values: dict[str, Any] = {}
        failures = 0
        self._read_errors.clear()
        for tag in self.plc.tags:
            try:
                raw = read_tag(client, tag, self.plc.modbus_order)
                values[tag.name] = self.scale_value(tag, raw)
                self._tag_errors.discard(tag.name)
            except Exception as exc:  # noqa: BLE001
                failures += 1
                self._read_errors.add(tag.name)
                if tag.name not in self._tag_errors:
                    self._tag_errors.add(tag.name)
                    self._log(
                        "error",
                        "read",
                        t("log.tag_failed", name=tag.name, addr=tag.address, exc=exc),
                    )
        if self.plc.tags and failures == len(self.plc.tags):
            raise RuntimeError(t("log.all_tags_failed"))
        return values

    # ----------------------------------------------------------------- OPC UA
    async def _run_opcua(self) -> None:
        try:
            from asyncua import Client
        except ImportError:
            self._set_state("error", "asyncua is not installed")
            self._log("error", "connection", "asyncua is not installed")
            return
        attempt = 0
        while not self._stop.is_set():
            attempt += 1
            client = None
            try:
                client = Client(url=self.plc.opcua_url, timeout=self.plc.timeout_s)
                client.session_timeout = _opcua_session_timeout(self.plc.timeout_s)
                if self.plc.opcua_user:
                    client.set_user(self.plc.opcua_user)
                    client.set_password(self.plc.opcua_password or "")
                if self.plc.opcua_security and self.plc.opcua_security != "None":
                    await _apply_security(client)
                await client.connect()
                self._set_state("connected", t("state.connected_detail"))
                self._log(
                    "success",
                    "connection",
                    t("log.opcua_connected", url=self.plc.opcua_url),
                )
                self._close_gap()
                attempt = 0
                self._tag_errors.clear()
                self._trigger_errors.clear()
                self._trigger_prev = None
                self._last_published = None
                first = True
                while not self._stop.is_set():
                    if first and not await self._wait_initial_async():
                        break
                    started = time.monotonic()
                    forced = self._force_sample.is_set()
                    try:
                        if self.plc.triggers and not forced:
                            if not self._trigger_fired(
                                await self._read_opcua_triggers(client)
                            ):
                                self._set_state(
                                    "connected", t("state.trigger_wait")
                                )
                                first = False
                                if not await self._sleep_async(
                                    self._next_delay_async(
                                        time.monotonic() - started
                                    )
                                ):
                                    break
                                continue
                            self._set_state(
                                "connected", t("state.connected_detail")
                            )
                        values = await self._read_opcua_tags(client)
                    except Exception as exc:  # noqa: BLE001
                        self._mark_down()
                        self._set_state("error", t("state.read_error", exc=exc))
                        self._log(
                            "warning",
                            "connection",
                            t("log.opcua_read_failed", exc=exc),
                        )
                        break
                    if forced:
                        self._force_sample.clear()
                    if not self._deadband_allows(values, forced):
                        first = False
                        if not await self._sleep_async(
                            self._next_delay_async(time.monotonic() - started)
                        ):
                            break
                        continue
                    self._publish(values, self._quality())
                    first = False
                    if not await self._sleep_async(
                        self._next_delay_async(time.monotonic() - started)
                    ):
                        break
            except Exception as exc:  # noqa: BLE001
                self._mark_down()
                self._set_state("error", t("state.conn_fail", exc=exc))
                if attempt == 1 or attempt % 20 == 0:
                    self._log(
                        "error",
                        "connection",
                        t("log.opcua_failed", n=attempt, exc=exc),
                    )
            finally:
                if client is not None:
                    try:
                        await client.disconnect()
                    except Exception:  # noqa: BLE001
                        pass
            if not self._stop.is_set():
                await self._sleep_async(self.plc.retry_s)

    def _next_delay_async(self, elapsed: float) -> float:
        sched = self.plc.schedule
        if sched.mode == "monthly":
            delay = sched.next_delay(calendar=self.calendar)
            if delay > 1:
                self._set_state(
                    "connected", t("state.waiting", when=self._when_text(delay))
                )
            return delay
        return max(0.05, sched.interval_seconds() - elapsed)

    async def _read_opcua_tags(self, client) -> dict[str, Any]:
        values: dict[str, Any] = {}
        failures = 0
        self._read_errors.clear()
        for tag in self.plc.tags:
            try:
                node = client.get_node(tag.address)
                data = await node.read_data_value()
                if not _opcua_good(getattr(data, "StatusCode", 0)):
                    self._read_errors.add(tag.name)
                    values[tag.name] = None
                    continue
                variant = getattr(data, "Value", None)
                raw = variant.Value if variant is not None else None
                if tag.dtype == "String":
                    raw = _opcua_text(raw)
                values[tag.name] = self.scale_value(tag, raw)
                self._tag_errors.discard(tag.name)
            except Exception as exc:  # noqa: BLE001
                failures += 1
                self._read_errors.add(tag.name)
                if tag.name not in self._tag_errors:
                    self._tag_errors.add(tag.name)
                    self._log(
                        "error",
                        "read",
                        t("log.tag_failed", name=tag.name, addr=tag.address, exc=exc),
                    )
        if self.plc.tags and failures == len(self.plc.tags):
            raise RuntimeError(t("log.all_tags_failed"))
        return values

    # ----------------------------------------------------------- connection test
    @staticmethod
    def test_connection(plc: PlcConfig) -> tuple[bool, str]:
        if plc.conn_type == CONN_SIM:
            return True, t("test.sim")
        if plc.conn_type == CONN_MODBUS:
            client = None
            try:
                client = ModbusTcpClient(
                    plc.modbus_host,
                    plc.modbus_port,
                    plc.modbus_unit,
                    plc.timeout_s,
                )
                client.connect()
                tag = next((tg for tg in plc.tags if tg.address.strip()), None)
                if tag is not None:
                    read_tag(client, tag, plc.modbus_order)
                else:
                    client.read_holding_registers(0, 1)
                for trigger in plc.triggers:
                    read_tag(
                        client,
                        Tag(trigger.name, trigger.address, "Bool"),
                        plc.modbus_order,
                    )
                return True, t("test.ok")
            except Exception as exc:  # noqa: BLE001
                return False, str(exc)
            finally:
                if client is not None:
                    try:
                        client.close()
                    except Exception:  # noqa: BLE001
                        pass
        if plc.conn_type == CONN_S7:
            try:
                import snap7

                Areas = _snap7_areas()
                client = snap7.client.Client()
                try:
                    client.set_connection_type(3)
                except Exception:  # noqa: BLE001
                    pass
                client.connect(
                    plc.s7_host, plc.s7_rack, plc.s7_slot, plc.s7_port
                )
                try:
                    tag = next(
                        (tg for tg in plc.tags if tg.address.strip()), None
                    )
                    if tag is not None:
                        PlcWorker._read_s7_tag(
                            client, Areas, tag.address, tag.dtype, tag.length
                        )
                    for trigger in plc.triggers:
                        PlcWorker._read_s7_tag(
                            client, Areas, trigger.address, "Bool"
                        )
                finally:
                    client.disconnect()
                return True, t("test.ok")
            except Exception as exc:  # noqa: BLE001
                return False, str(exc)

        async def probe() -> None:
            from asyncua import Client

            client = Client(url=plc.opcua_url, timeout=plc.timeout_s)
            client.session_timeout = _opcua_session_timeout(plc.timeout_s)
            if plc.opcua_user:
                client.set_user(plc.opcua_user)
                client.set_password(plc.opcua_password or "")
            if plc.opcua_security and plc.opcua_security != "None":
                await _apply_security(client)
            await client.connect()
            try:
                tag = next((tg for tg in plc.tags if tg.address.strip()), None)
                if tag is not None:
                    await client.get_node(tag.address).read_value()
                for trigger in plc.triggers:
                    await client.get_node(trigger.address).read_value()
            finally:
                await client.disconnect()

        try:
            asyncio.run(probe())
            return True, t("test.ok")
        except Exception as exc:  # noqa: BLE001
            return False, str(exc)
