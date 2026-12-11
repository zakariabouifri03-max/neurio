"""Inspect a URL before downloading: size, Range support, file name and validators."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

import aiohttp

from hyperdownload.engine.errors import FatalError, RetryableError
from hyperdownload.util import (filename_from_content_disposition, filename_from_url,
                                sanitize_filename)

_CONTENT_RANGE = re.compile(r"^\s*bytes\s+(\d+)-(\d+)/(\d+|\*)\s*$", re.I)
_UNSATISFIED = re.compile(r"^\s*bytes\s+\*/(\d+)\s*$", re.I)


@dataclass
class ProbeResult:
    final_url: str
    total_size: Optional[int]
    supports_range: bool
    filename: str
    etag: str = ""
    last_modified: str = ""


def http_error_message(status: int) -> str:
    if status in (401, 403):
        return f"Access denied (HTTP {status}). The download link may have expired."
    if status in (404, 410):
        return f"File not found (HTTP {status}). The link may be invalid or expired."
    if status == 451:
        return "The file is unavailable for legal reasons (HTTP 451)."
    if status == 429:
        return "The server is limiting requests (HTTP 429)."
    if status >= 500:
        return f"Server error (HTTP {status}). Try again later."
    return f"Unexpected HTTP status {status}."


def retry_after_seconds(headers) -> float | None:
    value = headers.get("Retry-After", "")
    return float(value) if value.isdigit() else None


def raise_for_status(status: int, headers) -> None:
    """Translate a failing HTTP status into a retryable or fatal engine error."""
    if status in (401, 403, 404, 410, 451):
        raise FatalError(http_error_message(status))
    if status == 429 or status >= 500:
        raise RetryableError(http_error_message(status), retry_after_seconds(headers))


async def probe(session: aiohttp.ClientSession, url: str,
                timeout: aiohttp.ClientTimeout) -> ProbeResult:
    """Ask for the first byte with `Range: bytes=0-0`.

    A 206 reply with a valid Content-Range proves range support and gives the exact
    total size. A 200 reply means the server ignores ranges, so the file must be
    downloaded through one connection.
    """
    headers = {"Range": "bytes=0-0"}
    async with session.get(url, headers=headers, allow_redirects=True, timeout=timeout) as resp:
        status = resp.status
        total: Optional[int]
        supports = False
        if status == 206:
            match = _CONTENT_RANGE.match(resp.headers.get("Content-Range", ""))
            if match and int(match.group(1)) == 0 and match.group(3) != "*":
                total = int(match.group(3))
                supports = True
            else:
                total = None
        elif status == 200:
            total = resp.content_length if resp.content_length is not None else None
        elif status == 416:
            match = _UNSATISFIED.match(resp.headers.get("Content-Range", ""))
            total = int(match.group(1)) if match else 0
        else:
            raise_for_status(status, resp.headers)
            raise FatalError(f"Unexpected HTTP status {status}.")

        name = (filename_from_content_disposition(resp.headers.get("Content-Disposition", ""))
                or filename_from_url(str(resp.url)))
        return ProbeResult(
            final_url=str(resp.url),
            total_size=total,
            supports_range=supports,
            filename=sanitize_filename(name, default=""),
            etag=resp.headers.get("ETag", ""),
            last_modified=resp.headers.get("Last-Modified", ""),
        )
