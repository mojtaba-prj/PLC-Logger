from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo

    TEHRAN = ZoneInfo("Asia/Tehran")
except Exception:  # pragma: no cover
    TEHRAN = timezone(timedelta(hours=3, minutes=30))

from .i18n import t


def now_tehran() -> datetime:
    return datetime.now(TEHRAN)


CONN_OPCUA = "opcua"
CONN_S7 = "s7"
CONN_MODBUS = "modbus"
CONN_SIM = "sim"

S7_MODELS = ["S7-1200", "S7-300"]
S7_DTYPES = ["Bool", "Byte", "Int", "Word", "DInt", "DWord", "Real", "String"]
STRING_MAX_LEN = 254
MODBUS_ORDERS = ("ABCD", "BADC", "CDAB", "DCBA")
SCHEDULE_MODES = ("seconds", "minutes", "hours", "days", "monthly")
TRIGGER_MODES = ("any", "all", "on_any", "on_all")
_UNIT_SECONDS = {"seconds": 1.0, "minutes": 60.0, "hours": 3600.0, "days": 86400.0}


def conn_label(key: str) -> str:
    return t(f"conn.{key}")


def storage_label(mode: str) -> str:
    return t(f"storage.{mode}")


def level_label(level: str) -> str:
    return t(f"level.{level}")


def category_label(category: str) -> str:
    return t(f"cat.{category}")


def _int(v, default: int) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _float(v, default: float) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _bool(v, default: bool) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on")
    return default


@dataclass
class Schedule:
    mode: str = "seconds"
    value: float = 5.0
    month_day: int = 1
    month_time: str = "08:00"

    def interval_seconds(self) -> float:
        if self.mode == "monthly":
            return 0.0
        return max(0.1, self.value * _UNIT_SECONDS.get(self.mode, 1.0))

    def next_delay(
        self, now: datetime | None = None, calendar: str = "jalali"
    ) -> float:
        if self.mode != "monthly":
            return self.interval_seconds()
        from . import calendars

        now = now or now_tehran()
        try:
            hh, mm = (int(part) for part in self.month_time.split(":"))
        except (TypeError, ValueError):
            hh, mm = 8, 0
        hh = min(23, max(0, hh))
        mm = min(59, max(0, mm))
        day = max(1, min(31, int(self.month_day)))
        year, month, _ = calendars.date_parts(now, calendar)
        for add in range(3):
            target_year, target_month = calendars.add_months(year, month, add)
            target_day = min(
                day,
                calendars.month_length(target_year, target_month, calendar),
            )
            g = calendars.date_from_parts(
                target_year, target_month, target_day, calendar
            )
            cand = datetime(g.year, g.month, g.day, hh, mm, tzinfo=TEHRAN)
            delta = (cand - now).total_seconds()
            if delta > 0:
                return max(1.0, delta)
        return 86400.0

    def to_dict(self) -> dict:
        return {
            "mode": self.mode,
            "value": self.value,
            "month_day": self.month_day,
            "month_time": self.month_time,
        }

    @classmethod
    def from_dict(cls, d: dict, legacy_interval: float = 5.0) -> "Schedule":
        mode = str(d.get("mode") or "seconds")
        if mode not in SCHEDULE_MODES:
            mode = "seconds"
        time_text = str(d.get("month_time") or "08:00")
        return cls(
            mode=mode,
            value=max(0.1, _float(d.get("value"), legacy_interval)),
            month_day=max(1, min(31, _int(d.get("month_day"), 1))),
            month_time=time_text,
        )


def describe_schedule(sched: Schedule) -> str:
    if sched.mode == "monthly":
        return t("sched.monthly_desc", d=sched.month_day, time=sched.month_time)
    key = {
        "seconds": "sched.every_s",
        "minutes": "sched.every_min",
        "hours": "sched.every_h",
        "days": "sched.every_d",
    }.get(sched.mode, "sched.every_s")
    return t(key, v=f"{sched.value:g}")


@dataclass
class Tag:
    name: str
    address: str = ""
    dtype: str = "Real"
    scale: float = 1.0
    offset: float = 0.0
    unit: str = ""
    deadband: float = 0.0
    length: int = 16

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "address": self.address,
            "dtype": self.dtype,
            "scale": self.scale,
            "offset": self.offset,
            "unit": self.unit,
            "deadband": self.deadband,
            "length": self.length,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Tag":
        return cls(
            name=str(d.get("name") or "Tag"),
            address=str(d.get("address") or ""),
            dtype=str(d.get("dtype") or "Real"),
            scale=_float(d.get("scale"), 1.0),
            offset=_float(d.get("offset"), 0.0),
            unit=str(d.get("unit") or ""),
            deadband=max(0.0, _float(d.get("deadband"), 0.0)),
            length=min(STRING_MAX_LEN, max(1, _int(d.get("length"), 16))),
        )


@dataclass
class Trigger:
    name: str
    address: str = ""
    last_on: str = ""

    def to_dict(self) -> dict:
        return {"name": self.name, "address": self.address, "last_on": self.last_on}

    @classmethod
    def from_dict(cls, d: dict) -> "Trigger":
        raw = str(d.get("last_on") or "").strip()
        last_on = ""
        if raw:
            try:
                last_on = datetime.fromisoformat(raw).isoformat(timespec="seconds")
            except ValueError:
                last_on = ""
        return cls(
            name=str(d.get("name") or "Trigger"),
            address=str(d.get("address") or ""),
            last_on=last_on,
        )


@dataclass
class StorageConfig:
    mode: str = "monthly"
    max_rows: int = 50000
    max_size_mb: int = 20
    folder: str = ""
    timestamp_ms: bool = False
    file_pattern: str = ""
    gsheet_url: str = ""
    gsheet_token: str = ""
    gsheet_max_rows: int = 0

    def to_dict(self) -> dict:
        return {
            "mode": self.mode,
            "max_rows": self.max_rows,
            "max_size_mb": self.max_size_mb,
            "folder": self.folder,
            "timestamp_ms": self.timestamp_ms,
            "file_pattern": self.file_pattern,
            "gsheet_url": self.gsheet_url,
            "gsheet_token": self.gsheet_token,
            "gsheet_max_rows": self.gsheet_max_rows,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "StorageConfig":
        return cls(
            mode=str(d.get("mode") or "monthly"),
            max_rows=max(0, _int(d.get("max_rows"), 50000)),
            max_size_mb=max(0, _int(d.get("max_size_mb"), 20)),
            folder=str(d.get("folder") or ""),
            timestamp_ms=_bool(d.get("timestamp_ms"), False),
            file_pattern=str(d.get("file_pattern") or "").strip()[:120],
            gsheet_url=str(d.get("gsheet_url") or "").strip(),
            gsheet_token=str(d.get("gsheet_token") or ""),
            gsheet_max_rows=max(0, _int(d.get("gsheet_max_rows"), 0)),
        )


@dataclass
class PlcConfig:
    id: str
    name: str
    conn_type: str = CONN_OPCUA
    enabled: bool = True
    schedule: Schedule = field(default_factory=Schedule)
    timeout_s: float = 5.0
    retry_s: float = 15.0
    notify_disconnect: bool = True
    # OPC UA
    opcua_url: str = "opc.tcp://192.168.0.1:4840"
    opcua_security: str = "None"
    opcua_user: str = ""
    opcua_password: str = ""
    # S7 direct
    s7_host: str = "192.168.0.1"
    s7_model: str = "S7-1200"
    s7_rack: int = 0
    s7_slot: int = 1
    s7_port: int = 102
    # Modbus TCP
    modbus_host: str = "192.168.0.1"
    modbus_port: int = 502
    modbus_unit: int = 1
    modbus_order: str = "ABCD"
    # storage / tags / triggers
    storage: StorageConfig = field(default_factory=StorageConfig)
    tags: list = field(default_factory=list)
    triggers: list = field(default_factory=list)
    trigger_mode: str = "any"

    @property
    def interval_s(self) -> float:
        return self.schedule.interval_seconds()

    @property
    def endpoint(self) -> str:
        if self.conn_type == CONN_OPCUA:
            return self.opcua_url
        if self.conn_type == CONN_S7:
            return f"{self.s7_host} · {self.s7_model}"
        if self.conn_type == CONN_MODBUS:
            return t(
                "modbus.endpoint",
                host=self.modbus_host,
                port=self.modbus_port,
                unit=self.modbus_unit,
            )
        return t("conn.sim_local")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "conn_type": self.conn_type,
            "enabled": self.enabled,
            "schedule": self.schedule.to_dict(),
            "timeout_s": self.timeout_s,
            "retry_s": self.retry_s,
            "notify_disconnect": self.notify_disconnect,
            "opcua_url": self.opcua_url,
            "opcua_security": self.opcua_security,
            "opcua_user": self.opcua_user,
            "opcua_password": self.opcua_password,
            "s7_host": self.s7_host,
            "s7_model": self.s7_model,
            "s7_rack": self.s7_rack,
            "s7_slot": self.s7_slot,
            "s7_port": self.s7_port,
            "modbus_host": self.modbus_host,
            "modbus_port": self.modbus_port,
            "modbus_unit": self.modbus_unit,
            "modbus_order": self.modbus_order,
            "storage": self.storage.to_dict(),
            "tags": [tg.to_dict() for tg in self.tags],
            "triggers": [tg.to_dict() for tg in self.triggers],
            "trigger_mode": self.trigger_mode,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "PlcConfig":
        tags: list[Tag] = []
        seen_tags: set[str] = set()
        for item in d.get("tags") or []:
            if not isinstance(item, dict):
                continue
            tag = Tag.from_dict(item)
            base = tag.name
            suffix = 2
            while tag.name in seen_tags:
                tag.name = f"{base} ({suffix})"
                suffix += 1
            seen_tags.add(tag.name)
            tags.append(tag)
        triggers: list[Trigger] = []
        seen_triggers: set[str] = set()
        for item in d.get("triggers") or []:
            if not isinstance(item, dict):
                continue
            trigger = Trigger.from_dict(item)
            if not trigger.address.strip() or trigger.name in seen_triggers:
                continue
            seen_triggers.add(trigger.name)
            triggers.append(trigger)
        trigger_mode = str(d.get("trigger_mode") or "any").lower()
        if trigger_mode not in TRIGGER_MODES:
            trigger_mode = "any"
        storage = StorageConfig.from_dict(d.get("storage") or {})
        legacy_interval = _float(d.get("interval_s"), 5.0)
        if isinstance(d.get("schedule"), dict):
            schedule = Schedule.from_dict(d["schedule"], legacy_interval)
        else:
            schedule = Schedule(mode="seconds", value=max(0.1, legacy_interval))
        return cls(
            id=str(d.get("id") or uuid.uuid4().hex),
            name=str(d.get("name") or "PLC"),
            conn_type=str(d.get("conn_type") or CONN_OPCUA),
            enabled=_bool(d.get("enabled"), True),
            schedule=schedule,
            timeout_s=max(0.5, _float(d.get("timeout_s"), 5.0)),
            retry_s=max(1.0, _float(d.get("retry_s"), 15.0)),
            notify_disconnect=_bool(d.get("notify_disconnect"), True),
            opcua_url=str(d.get("opcua_url") or "opc.tcp://192.168.0.1:4840"),
            opcua_security=str(d.get("opcua_security") or "None"),
            opcua_user=str(d.get("opcua_user") or ""),
            opcua_password=str(d.get("opcua_password") or ""),
            s7_host=str(d.get("s7_host") or "192.168.0.1"),
            s7_model=str(d.get("s7_model") or "S7-1200"),
            s7_rack=_int(d.get("s7_rack"), 0),
            s7_slot=_int(d.get("s7_slot"), 1),
            s7_port=_int(d.get("s7_port"), 102),
            modbus_host=str(d.get("modbus_host") or "192.168.0.1"),
            modbus_port=min(65535, max(1, _int(d.get("modbus_port"), 502))),
            modbus_unit=min(255, max(1, _int(d.get("modbus_unit"), 1))),
            modbus_order=(
                str(d.get("modbus_order") or "ABCD").upper()
                if str(d.get("modbus_order") or "ABCD").upper() in MODBUS_ORDERS
                else "ABCD"
            ),
            storage=storage,
            tags=tags,
            triggers=triggers,
            trigger_mode=trigger_mode,
        )

    @staticmethod
    def new_sample() -> "PlcConfig":
        return PlcConfig(
            id=uuid.uuid4().hex,
            name=t("sample.name"),
            conn_type=CONN_SIM,
            schedule=Schedule(mode="seconds", value=2.0),
            tags=[
                Tag(t("sample.temp"), "DB1.DBD0", "Real", unit="°C"),
                Tag(t("sample.pressure"), "DB1.DBD4", "Real", unit="bar"),
                Tag(t("sample.status"), "DB1.DBX8.0", "Bool"),
                Tag(t("sample.mode"), "DB1.DBB10", "String", length=8),
            ],
        )


@dataclass
class Settings:
    data_root: str = ""
    autostart: bool = False
    autostart_minimized: bool = True
    notifications: bool = True
    flush_interval_s: int = 30
    language: str = "en"
    theme: str = "light"
    calendar: str = "jalali"
    prevent_sleep: bool = False
    check_updates: bool = True
    column_widths: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "data_root": self.data_root,
            "autostart": self.autostart,
            "autostart_minimized": self.autostart_minimized,
            "notifications": self.notifications,
            "flush_interval_s": self.flush_interval_s,
            "language": self.language,
            "theme": self.theme,
            "calendar": self.calendar,
            "prevent_sleep": self.prevent_sleep,
            "check_updates": self.check_updates,
            "column_widths": self.column_widths,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Settings":
        lang = str(d.get("language") or "en").lower()
        cal = str(d.get("calendar") or "jalali").lower()
        if cal not in ("jalali", "gregorian", "hijri"):
            cal = "jalali"
        widths = d.get("column_widths")
        if not isinstance(widths, dict):
            widths = {}
        clean_widths = {}
        for key, value in widths.items():
            if isinstance(value, list) and all(
                isinstance(w, int) and 20 <= w <= 2000 for w in value
            ):
                clean_widths[str(key)] = value
        return cls(
            data_root=str(d.get("data_root") or ""),
            autostart=_bool(d.get("autostart"), False),
            autostart_minimized=_bool(d.get("autostart_minimized"), True),
            notifications=_bool(d.get("notifications"), True),
            flush_interval_s=min(600, max(5, _int(d.get("flush_interval_s"), 30))),
            language="fa" if lang.startswith("fa") else "en",
            theme="dark" if str(d.get("theme") or "light").lower() == "dark" else "light",
            calendar=cal,
            prevent_sleep=_bool(d.get("prevent_sleep"), False),
            check_updates=_bool(d.get("check_updates"), True),
            column_widths=clean_widths,
        )
