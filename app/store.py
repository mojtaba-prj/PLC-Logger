from __future__ import annotations

import json
import os
import shutil
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .i18n import t
from .models import PlcConfig, Settings

APP_DIR = Path(os.environ.get("APPDATA") or Path.home()) / "PLCLogger"
CONFIG_PATH = APP_DIR / "config.json"
CONFIG_BAK_PATH = APP_DIR / "config.json.bak"
STATS_PATH = APP_DIR / "stats.json"
DB_PATH = APP_DIR / "history.db"
CERTS_DIR = APP_DIR / "certs"


def _atomic_write(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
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


@dataclass
class RuntimeStats:
    """Counters that survive restarts (samples of the day and per-PLC errors)."""

    samples_date: str = ""
    samples_today: int = 0
    error_counts: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "samples_date": self.samples_date,
            "samples_today": self.samples_today,
            "error_counts": self.error_counts,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "RuntimeStats":
        raw = d.get("error_counts")
        counts: dict[str, int] = {}
        if isinstance(raw, dict):
            for key, value in raw.items():
                try:
                    value = int(value)
                except (TypeError, ValueError):
                    continue
                if value > 0:
                    counts[str(key)] = value
        try:
            samples = max(0, int(d.get("samples_today") or 0))
        except (TypeError, ValueError):
            samples = 0
        return cls(
            samples_date=str(d.get("samples_date") or ""),
            samples_today=samples,
            error_counts=counts,
        )


def load_runtime_stats(path: Path | None = None) -> RuntimeStats:
    target = path or STATS_PATH
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return RuntimeStats()
    if not isinstance(data, dict):
        return RuntimeStats()
    return RuntimeStats.from_dict(data)


def save_runtime_stats(stats: RuntimeStats, path: Path | None = None) -> None:
    target = path or STATS_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(stats.to_dict(), ensure_ascii=False, indent=2).encode("utf-8")
    _atomic_write(target, data)


def default_data_root() -> str:
    docs = Path.home() / "Documents"
    if not docs.exists():
        docs = Path.home()
    return str(docs / "PLC_Log_Data")


class Store:
    def __init__(self) -> None:
        self.plcs: list[PlcConfig] = []
        self.settings = Settings()
        self.stats = RuntimeStats()
        self.load_error = ""
        self.corrupt_copy = ""
        self.restored_from_backup = False

    @staticmethod
    def _parse_config(path: Path) -> tuple[Settings, list[PlcConfig]]:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("config root is not an object")
        raw_plcs = data.get("plcs")
        if raw_plcs is None:
            raw_plcs = []
        if not isinstance(raw_plcs, list):
            raise ValueError("plcs is not a list")
        settings = Settings.from_dict(data.get("settings") or {})
        plcs = [
            PlcConfig.from_dict(d)
            for d in raw_plcs
            if isinstance(d, dict)
        ]
        return settings, plcs

    @classmethod
    def load(cls) -> "Store":
        s = cls()
        APP_DIR.mkdir(parents=True, exist_ok=True)
        if CONFIG_PATH.exists():
            try:
                s.settings, s.plcs = cls._parse_config(CONFIG_PATH)
            except (OSError, ValueError, TypeError, AttributeError) as exc:
                s._recover_corrupt_config(exc)
        else:
            s.plcs = [PlcConfig.new_sample()]
            s.save()
        s.stats = load_runtime_stats()
        if not s.settings.data_root:
            s.settings.data_root = default_data_root()
        return s

    def _recover_corrupt_config(self, exc: Exception) -> None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        corrupt = CONFIG_PATH.with_name(f"config.corrupt-{stamp}.json")
        try:
            shutil.copy2(CONFIG_PATH, corrupt)
            self.corrupt_copy = str(corrupt)
        except OSError:
            self.corrupt_copy = str(CONFIG_PATH)
        restored = False
        if CONFIG_BAK_PATH.exists():
            try:
                self.settings, self.plcs = self._parse_config(CONFIG_BAK_PATH)
                _atomic_write(CONFIG_PATH, CONFIG_BAK_PATH.read_bytes())
                restored = True
            except (OSError, ValueError, TypeError, AttributeError):
                restored = False
        if restored:
            self.restored_from_backup = True
            self.load_error = t("store.corrupt_restored", path=corrupt)
            return
        self.settings = Settings()
        self.plcs = []
        self.load_error = t("store.corrupt", path=corrupt, exc=exc)

    def save_stats(self) -> None:
        save_runtime_stats(self.stats)

    def save(self) -> None:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            "settings": self.settings.to_dict(),
            "plcs": [p.to_dict() for p in self.plcs],
        }
        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        if CONFIG_PATH.exists():
            try:
                self._parse_config(CONFIG_PATH)
                _atomic_write(CONFIG_BAK_PATH, CONFIG_PATH.read_bytes())
            except (OSError, ValueError, TypeError, AttributeError):
                pass
        _atomic_write(CONFIG_PATH, data)

    def plc_by_id(self, plc_id: str) -> PlcConfig | None:
        for p in self.plcs:
            if p.id == plc_id:
                return p
        return None

    def backup_payload(self, settings: Settings | None = None) -> dict:
        return {
            "settings": (settings or self.settings).to_dict(),
            "plcs": [p.to_dict() for p in self.plcs],
        }

    def export_backup(self, path: str, settings: Settings | None = None) -> None:
        payload = self.backup_payload(settings)
        manifest = {
            "app": "PLC Logger",
            "kind": "settings-backup",
            "created": datetime.now().isoformat(timespec="seconds"),
        }
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(
                "manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2)
            )
            archive.writestr(
                "config.json", json.dumps(payload, ensure_ascii=False, indent=2)
            )

    @staticmethod
    def read_backup(path: str) -> tuple[Settings, list[PlcConfig]]:
        try:
            with zipfile.ZipFile(path) as archive:
                raw = archive.read("config.json")
        except (KeyError, zipfile.BadZipFile, OSError) as exc:
            raise ValueError(t("backup.invalid", exc=exc)) from exc
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise ValueError(t("backup.invalid", exc=exc)) from exc
        if not isinstance(data, dict) or not isinstance(data.get("plcs"), list):
            raise ValueError(t("backup.invalid", exc="missing plcs"))
        settings = Settings.from_dict(data.get("settings") or {})
        plcs = [
            PlcConfig.from_dict(item)
            for item in data["plcs"]
            if isinstance(item, dict)
        ]
        return settings, plcs

    def apply_backup(self, settings: Settings, plcs: list[PlcConfig]) -> None:
        self.settings = settings
        self.plcs = plcs
        self.save()
