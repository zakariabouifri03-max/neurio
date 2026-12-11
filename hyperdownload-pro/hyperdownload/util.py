"""Pure helpers: URL validation, filename handling and human-readable formatting."""
from __future__ import annotations

import hashlib
import posixpath
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

MAX_URL_LENGTH = 4000
_INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
             *(f"LPT{i}" for i in range(1, 10))}


def validate_url(text: str) -> str:
    """Return the normalised URL or raise ValueError with a user-facing message."""
    url = (text or "").strip()
    if not url:
        raise ValueError("Please enter a download URL.")
    if len(url) > MAX_URL_LENGTH:
        raise ValueError("The URL is too long.")
    if any(ch.isspace() for ch in url):
        raise ValueError("The URL must not contain spaces. Encode them as %20.")
    parts = urlsplit(url)
    if parts.scheme.lower() not in ("http", "https"):
        raise ValueError("Only http:// and https:// links are supported.")
    if not parts.hostname:
        raise ValueError("The URL has no host name.")
    try:
        parts.port  # noqa: B018 - raises ValueError for an invalid port
    except ValueError as exc:
        raise ValueError("The URL has an invalid port number.") from exc
    return url


def filename_from_content_disposition(value: str) -> str:
    if not value:
        return ""
    match = re.search(r"filename\*\s*=\s*[^']*'[^']*'([^;]+)", value, re.I)
    if match:
        return unquote(match.group(1).strip().strip('"'))
    match = re.search(r'filename\s*=\s*"([^"]+)"', value, re.I) or re.search(
        r"filename\s*=\s*([^;]+)", value, re.I)
    return match.group(1).strip() if match else ""


def filename_from_url(url: str) -> str:
    return unquote(posixpath.basename(urlsplit(url).path))


def sanitize_filename(name: str, default: str = "download.bin") -> str:
    """Make a name safe for NTFS: no path parts, reserved characters or device names."""
    name = name.replace("\\", "/").split("/")[-1]
    name = _INVALID_CHARS.sub("_", name).strip().rstrip(". ")
    if not name:
        return default
    stem, dot, ext = name.rpartition(".")
    if not dot:
        stem, ext = name, ""
    if stem.upper() in _RESERVED:
        stem = "_" + stem
    name = stem + (("." + ext) if ext else "")
    if len(name) > 200:
        keep = 200 - (len(ext) + 1 if ext else 0)
        name = stem[:keep] + (("." + ext) if ext else "")
    return name


def unique_path(path: str | Path) -> str:
    """Return `path` if free, otherwise `name (2).ext`, `name (3).ext`, ..."""
    path = Path(path)
    if not path.exists():
        return str(path)
    counter = 2
    while True:
        candidate = path.with_name(f"{path.stem} ({counter}){path.suffix}")
        if not candidate.exists():
            return str(candidate)
        counter += 1


def sha256_file(path: str | Path, chunk: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def fmt_bytes(num: float | None) -> str:
    if num is None:
        return "Unknown size"
    value = float(num)
    for unit in ("B", "KB", "MB", "GB"):
        if abs(value) < 1024:
            return f"{int(value)} B" if unit == "B" else f"{value:.2f} {unit}"
        value /= 1024
    return f"{value:.2f} TB"


def fmt_speed(bytes_per_s: float | None) -> str:
    return f"{(bytes_per_s or 0) / (1024 * 1024):.2f} MB/s"


def fmt_duration(seconds: float | None) -> str:
    if seconds is None or seconds != seconds or seconds < 0 or seconds == float("inf"):
        return "--:--"
    seconds = int(seconds)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}h {minutes:02d}m {secs:02d}s"
    if minutes:
        return f"{minutes}m {secs:02d}s"
    return f"{secs}s"


def fmt_eta(remaining: float | None, speed: float | None) -> str:
    if not remaining or not speed or speed <= 0:
        return "--:--"
    return fmt_duration(remaining / speed)
