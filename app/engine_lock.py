from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .i18n import t

try:
    import msvcrt
except ImportError:  # pragma: no cover - non-Windows
    msvcrt = None
    try:
        import fcntl
    except ImportError:
        fcntl = None


def lock_path() -> Path:
    from .store import APP_DIR

    return Path(APP_DIR) / "engine.lock"


def _try_lock(handle) -> bool:
    try:
        handle.seek(0)
        if msvcrt is not None:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:  # pragma: no cover - non-Windows
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _unlock(handle) -> None:
    handle.seek(0)
    if msvcrt is not None:
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:  # pragma: no cover - non-Windows
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class EngineLease:
    """Cross-process lock ensuring only one engine (GUI or service) logs at a time."""

    def __init__(self, owner: str, path: str | Path | None = None) -> None:
        self.owner = owner
        self.path = Path(path) if path is not None else None
        self._handle = None

    @property
    def held(self) -> bool:
        return self._handle is not None

    def _target(self) -> Path:
        return self.path if self.path is not None else lock_path()

    def acquire(self) -> bool:
        if self._handle is not None:
            return True
        if msvcrt is None and fcntl is None:
            return True
        target = self._target()
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(target, os.O_RDWR | os.O_CREAT, 0o600)
            handle = os.fdopen(fd, "r+b")
        except OSError:
            return False
        if not _try_lock(handle):
            try:
                handle.close()
            except OSError:
                pass
            return False
        try:
            info = json.dumps(
                {"owner": self.owner, "pid": os.getpid(), "acquired": time.time()}
            ).encode("utf-8")
            handle.seek(0)
            handle.truncate()
            handle.write(info)
            handle.flush()
            os.fsync(handle.fileno())
        except OSError:
            try:
                _unlock(handle)
            except OSError:
                pass
            try:
                handle.close()
            except OSError:
                pass
            return False
        self._handle = handle
        return True

    def release(self) -> None:
        handle = self._handle
        if handle is None:
            return
        self._handle = None
        try:
            _unlock(handle)
        except OSError:
            pass
        try:
            handle.close()
        except OSError:
            pass

    @classmethod
    def current_owner(cls, path: str | Path | None = None) -> str | None:
        if msvcrt is None and fcntl is None:
            return None
        target = Path(path) if path is not None else lock_path()
        try:
            handle = target.open("r+b")
        except OSError:
            return None
        try:
            if _try_lock(handle):
                try:
                    _unlock(handle)
                except OSError:
                    pass
                return None
            handle.seek(0)
            raw = handle.read(4096)
        except OSError:
            return None
        finally:
            try:
                handle.close()
            except OSError:
                pass
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None
        owner = data.get("owner") if isinstance(data, dict) else None
        return owner if isinstance(owner, str) else None


def describe_owner(owner: str | None) -> str:
    if owner == "service":
        return t("engine.owner_service")
    if owner == "app":
        return t("engine.owner_app")
    return ""
