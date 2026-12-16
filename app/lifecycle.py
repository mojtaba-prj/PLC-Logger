from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .i18n import t

REASONS = (
    "app_user_exit",
    "app_external_exit",
    "service_stop",
    "system_shutdown",
    "power_loss",
    "unexpected_stop",
)
WARNING_REASONS = {"system_shutdown", "power_loss", "unexpected_stop"}
HEARTBEAT_INTERVAL_S = 10.0
_SOURCES = ("app", "service")
_EVENT_RE = re.compile(r"<Event\b.*?</Event>", re.DOTALL | re.IGNORECASE)
_EVENT_TIME_RE = re.compile(
    r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:\d{2})?$"
)


@dataclass(frozen=True)
class PreviousSession:
    reason: str
    ended_at: datetime


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds")


def _parse(value) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def normalize_reason(value, default: str | None = None) -> str | None:
    if isinstance(value, str):
        code = value.strip()
        if code in REASONS:
            return code
    return default


def reason_label(code) -> str:
    normalized = normalize_reason(code, "unexpected_stop")
    return t(f"lifecycle.reason.{normalized}")


def reason_level(code) -> str:
    normalized = normalize_reason(code, "unexpected_stop")
    return "warning" if normalized in WARNING_REASONS else "info"


def _state_path(source: str) -> Path:
    if source not in _SOURCES:
        raise ValueError(f"unknown lifecycle source: {source}")
    from .store import APP_DIR

    return Path(APP_DIR) / f"lifecycle_{source}.json"


def _load_state(path: Path):
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return raw if isinstance(raw, dict) else None


def _write_state(path: Path, state: dict) -> bool:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def begin_session(
    source: str, resume: bool = False, now: datetime | None = None
) -> tuple[str, PreviousSession | None]:
    now = now or _now()
    path = _state_path(source)
    raw = _load_state(path)
    started = _iso(now)
    previous: PreviousSession | None = None

    if raw:
        old_started_raw = raw.get("started_at")
        old_started = _parse(old_started_raw)
        last_seen = _parse(raw.get("last_seen")) or old_started
        if raw.get("active") is True:
            if resume:
                if isinstance(old_started_raw, str) and old_started_raw:
                    started = old_started_raw
            else:
                ended = last_seen or now
                previous = PreviousSession(_classify_unclean(ended, now), ended)
        else:
            closed = _parse(raw.get("closed_at")) or last_seen or old_started
            reason = normalize_reason(raw.get("reason"), "unexpected_stop")
            if closed is not None:
                previous = PreviousSession(reason, closed)

    state = {
        "active": True,
        "started_at": started,
        "last_seen": _iso(now),
        "closed_at": None,
        "reason": None,
    }
    _write_state(path, state)
    return started, previous


def touch_session(source: str, started_at: str, now: datetime | None = None) -> None:
    if not started_at:
        return
    now = now or _now()
    path = _state_path(source)
    state = _load_state(path)
    if not state or state.get("active") is not True:
        return
    if state.get("started_at") != started_at:
        return
    state["last_seen"] = _iso(now)
    _write_state(path, state)


def end_session(
    source: str,
    reason: str,
    started_at: str | None = None,
    now: datetime | None = None,
) -> bool:
    now = now or _now()
    path = _state_path(source)
    state = _load_state(path) or {}
    if (
        state.get("active") is True
        and started_at
        and state.get("started_at") != started_at
    ):
        return False
    stamp = _iso(now)
    state["active"] = False
    state["started_at"] = state.get("started_at") or started_at or stamp
    state["last_seen"] = stamp
    state["closed_at"] = stamp
    state["reason"] = normalize_reason(reason, "unexpected_stop")
    return _write_state(path, state)


def format_duration(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    total = int(seconds)
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts: list[str] = []
    for value, unit in ((days, "day"), (hours, "hour"), (minutes, "minute"), (secs, "second")):
        if value or (unit == "second" and not parts):
            parts.append(t(f"lifecycle.dur_{unit}", n=value))
    return t("lifecycle.dur_sep").join(parts)


def outage_text(
    previous: PreviousSession, service: bool = False, now: datetime | None = None
) -> str:
    now = now or _now()
    duration = format_duration((now - previous.ended_at).total_seconds())
    key = "lifecycle.service_report" if service else "lifecycle.app_report"
    return t(key, reason=reason_label(previous.reason), duration=duration)


def closure_text(source: str, reason) -> str:
    code = normalize_reason(reason, "unexpected_stop")
    key = "log.app_closed_reason" if source == "app" else "service.stopped_reason"
    return t(key, reason=reason_label(code))


def _parse_event_time(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    match = _EVENT_TIME_RE.match(value.strip())
    if not match:
        return None
    try:
        base = datetime.fromisoformat(match.group(1))
    except ValueError:
        return None
    frac = (match.group(2) or "")[:6].ljust(6, "0")
    tz_text = match.group(3) or "Z"
    if tz_text == "Z":
        tz = timezone.utc
    else:
        try:
            tz = datetime.fromisoformat("2000-01-01T00:00:00" + tz_text).tzinfo
        except ValueError:
            tz = timezone.utc
    return base.replace(microsecond=int(frac), tzinfo=tz).astimezone(timezone.utc)


def _recent_system_events(limit: int = 30) -> list[tuple[int, datetime]]:
    if not sys.platform.startswith("win"):
        return []
    query = "*[System[(EventID=41 or EventID=6008 or EventID=1074 or EventID=6006)]]"
    cmd = [
        "wevtutil",
        "qe",
        "System",
        f"/q:{query}",
        "/rd:true",
        f"/c:{limit}",
        "/f:xml",
    ]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=4,
        creationflags=flags,
        check=False,
    )
    if proc.returncode != 0:
        return []
    events: list[tuple[int, datetime]] = []
    for block in _EVENT_RE.findall(proc.stdout or ""):
        try:
            root = ET.fromstring(block.strip())
        except ET.ParseError:
            continue
        event_id = None
        stamp = None
        for elem in root.iter():
            tag = elem.tag.rsplit("}", 1)[-1]
            if tag == "EventID" and event_id is None:
                try:
                    event_id = int((elem.text or "").strip())
                except ValueError:
                    pass
            elif tag == "TimeCreated" and stamp is None:
                stamp = _parse_event_time(elem.attrib.get("SystemTime"))
        if event_id is not None and stamp is not None:
            events.append((event_id, stamp))
    return events


def _classify_unclean(ended_at: datetime, now: datetime) -> str:
    if not sys.platform.startswith("win"):
        return "unexpected_stop"
    try:
        events = _recent_system_events()
    except Exception:  # noqa: BLE001
        events = []
    lower = ended_at - timedelta(seconds=30)
    upper = now + timedelta(seconds=60)
    window = [
        (event_id, stamp)
        for event_id, stamp in events
        if lower <= stamp <= upper
    ]
    if any(event_id in (41, 6008) for event_id, _stamp in window):
        return "power_loss"
    if any(
        event_id in (1074, 6006)
        and ended_at - timedelta(seconds=30) <= stamp <= ended_at + timedelta(seconds=180)
        for event_id, stamp in window
    ):
        return "system_shutdown"
    return "unexpected_stop"
