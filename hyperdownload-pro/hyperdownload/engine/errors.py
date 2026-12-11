"""Exception hierarchy used by the download engine."""


class DownloadError(Exception):
    """Base class for all engine errors."""


class RetryableError(DownloadError):
    """A transient problem (network drop, 5xx, 429). The engine retries these."""

    def __init__(self, message: str, retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class FatalError(DownloadError):
    """A permanent problem (expired link, 404, disk error, corrupted data). No retry."""


class RangeNotSupported(DownloadError):
    """The server claimed range support but did not honour a Range request.

    The engine falls back to a single connection instead of splitting the file.
    """


class RemoteChanged(FatalError):
    """The file on the server changed while it was being downloaded."""


class UserStop(Exception):
    """Raised internally when the user cancels a download that awaits a decision."""
