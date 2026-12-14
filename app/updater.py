from __future__ import annotations

import json
import re
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .net import ssl_context
from .version import GITHUB_URL

_API_URL = "https://api.github.com/repos/mojtaba-prj/PLC-Logger/releases/latest"
_VERSION_RE = re.compile(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?")


class UpdateError(Exception):
    pass


@dataclass
class Release:
    version: str
    tag: str
    page_url: str
    installer_url: str = ""
    notes: str = ""


def parse_version(text: str) -> tuple[int, int, int]:
    match = _VERSION_RE.search(text or "")
    if not match:
        return (0, 0, 0)
    return tuple(int(part or 0) for part in match.groups())  # type: ignore[return-value]


def is_newer(latest: str, current: str) -> bool:
    return parse_version(latest) > parse_version(current)


def _request(url: str, timeout: float) -> urllib.request.Request:
    return urllib.request.Request(
        url,
        headers={
            "User-Agent": "PLCLogger-updater",
            "Accept": "application/vnd.github+json",
        },
    )


def check_latest(current: str, timeout: float = 20.0) -> Optional[Release]:
    """Returns the newest release when it is newer than *current*."""
    try:
        with urllib.request.urlopen(
            _request(_API_URL, timeout), timeout=timeout, context=ssl_context()
        ) as r:
            data = json.load(r)
    except urllib.error.HTTPError as exc:
        raise UpdateError(f"GitHub returned HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise UpdateError(str(exc)) from exc
    except ValueError as exc:
        raise UpdateError("Invalid response from GitHub") from exc
    if not isinstance(data, dict):
        raise UpdateError("Invalid response from GitHub")
    tag = str(data.get("tag_name") or "")
    version = "%d.%d.%d" % parse_version(tag)
    if not is_newer(version, current):
        return None
    installer = ""
    for asset in data.get("assets") or []:
        name = str(asset.get("name") or "")
        url = str(asset.get("browser_download_url") or "")
        if name.lower().startswith("plclogger-setup-") and name.lower().endswith(".exe"):
            installer = url
            break
    return Release(
        version=version,
        tag=tag,
        page_url=str(data.get("html_url") or GITHUB_URL + "/releases"),
        installer_url=installer,
        notes=str(data.get("body") or ""),
    )


def download_installer(release: Release, timeout: float = 120.0) -> Path:
    if not release.installer_url.startswith("https://"):
        raise UpdateError("No installer asset in the release")
    name = release.installer_url.rsplit("/", 1)[-1] or f"PLCLogger-Setup-{release.version}.exe"
    if not name.lower().endswith(".exe"):
        name += ".exe"
    dest = Path(tempfile.gettempdir()) / name
    tmp = dest.with_suffix(".part")
    try:
        with urllib.request.urlopen(
            _request(release.installer_url, timeout),
            timeout=timeout,
            context=ssl_context(),
        ) as src, open(tmp, "wb") as out:
            while True:
                chunk = src.read(262144)
                if not chunk:
                    break
                out.write(chunk)
        tmp.replace(dest)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise UpdateError(str(exc)) from exc
    return dest
