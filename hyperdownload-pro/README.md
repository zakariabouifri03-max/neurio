# HyperDownload Pro

A Windows download manager written in Python 3 with a PySide6 (Qt) dark interface.
It downloads HTTP and HTTPS files over parallel connections when the server supports
byte ranges, and falls back to a single safe connection when it does not.

## Features

- **Segmented downloads**: files are split into 8, 16 or 32 segments and fetched concurrently
  with `Range` requests. Segments are written at their byte offsets in one pre-allocated
  `.hdpart` file, so they are merged in order by construction; on completion the file is
  verified and renamed.
- **Safe splitting**: a file is split only if a `Range` probe returns `206` with a valid
  `Content-Range` that names the total size. Servers that ignore ranges (or answer a range
  request with `200`) are downloaded through one connection.
- **Resume**: progress per segment is saved in SQLite. Pausing, closing the app or a crash
  continues from the last saved byte (`Range: bytes=N-`). Changed ETag/Last-Modified/size
  restarts the file.
- **Retries**: transient errors (dropped connections, 5xx, 429 with `Retry-After`) are retried
  with exponential backoff. Expired or missing links (401/403/404/410/451) fail immediately
  with a clear message.
- **Integrity**: the final size must match the server-reported size; an optional SHA-256
  checksum is verified and a corrupt file is discarded.
- **Safe overwrite**: if the target name exists, you are asked to *Overwrite* (with a second
  confirmation), *Keep both*, or *Cancel*. Nothing is overwritten without confirmation.
- **Automatic connection optimisation**: the connection count rises while throughput improves
  and falls on errors or throughput drops (can be disabled).
- **Queue and priorities**: configurable number of simultaneous downloads; High/Normal/Low priority.
- **Bandwidth limit**: one global limit shared by all downloads (KB/s or MB/s, 0 = unlimited).
- **Dashboard**: current and average speed, total downloaded, active downloads, CPU, RAM,
  network usage and a real-time speed graph.
- **Pages**: Dashboard, Add Download (link check, options, drag-and-drop, paste), Active
  Downloads, Completed, Download History (search, filters, retry, bulk remove), Settings.

Speeds are always limited by your connection and the server. The application cannot exceed them.

## Project layout

```
run.py                      entry point
hyperdownload/
  app.py                    bootstrap (logging, database, window)
  config.py                 constants, data paths, Settings
  db.py                     SQLite store (downloads, segments, settings, lifetime totals)
  models.py                 Download record, Status, Priority
  util.py                   URL validation, file names, formatting, SHA-256
  system_stats.py           CPU / RAM / network sampling (psutil)
  engine/
    probe.py                first request: size, Range support, file name, validators
    segments.py             splitting a file into byte ranges
    job.py                  one download: workers, retries, resume, optimiser, finalisation
    limiter.py              global bandwidth limiter and traffic counter
    service.py              engine thread (asyncio loop) and thread-safe API
    errors.py               error types
  ui/
    main_window.py          navigation, drag-and-drop, conflict prompt, exit handling
    controller.py           application state, scheduler, statistics, engine events
    widgets.py              cards, animated progress bar, badges, speed graph
    icons.py                vector icons drawn with QPainter
    theme.py                dark theme (palette and style sheet)
    pages/                  dashboard, add, transfers (active/completed), history, settings
tests/                      unit and end-to-end engine tests with a local HTTP test server
scripts/build.py            tests + PyInstaller (+ optional Inno Setup)
scripts/build.ps1           Windows wrapper that creates a venv and runs build.py
HyperDownloadPro.spec       PyInstaller one-file windowed build
installer/HyperDownloadPro.iss   Inno Setup installer script
```

Data lives in `%LOCALAPPDATA%\HyperDownloadPro` (database `hyperdownload.db`, logs in `logs\`).
Set `HYPERDOWNLOAD_HOME` to use another folder.

## Run from source

Requires Python 3.10+ (Windows 10/11 recommended).

```powershell
py -3 -m venv .venv
.\.venv\Scripts\activate
python -m pip install -r requirements.txt
python run.py
```

## Tests

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q tests
```

The engine tests start a real local HTTP server (`tests/testserver.py`) that supports byte
ranges, ETags, redirects, chunked responses, and deliberately injected failures (dropped
connections, truncated bodies, 404/403/500/503, servers that ignore `Range`). They check
byte-exact results for 8/16/32 segments, resume after pause, retry behaviour, bandwidth
limiting, the overwrite confirmation flow, checksum verification and the optimiser.

## Building Windows EXE and installer

PyInstaller cannot cross-compile: build on Windows.

Open PowerShell **inside the project folder** first (the folder that contains `scripts`, `hyperdownload` and `README.md`). The commands use relative paths, so running them from another folder such as `C:\Users\<you>` fails with "The argument ... does not exist".

```powershell
cd path\to\neurio\hyperdownload-pro
powershell -ExecutionPolicy Bypass -File scripts\build.ps1            # tests + dist\HyperDownloadPro.exe
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Installer # also installer\Output\HyperDownloadPro-Setup-1.0.0.exe
```

If you are at the repository root instead, use `-File hyperdownload-pro\scripts\build.ps1`.

Or manually:

```powershell
python -m pip install -r requirements-dev.txt
python scripts\build.py                 # runs tests, then PyInstaller -> dist\HyperDownloadPro.exe
python scripts\build.py --installer     # needs Inno Setup 6 (ISCC.exe) on PATH
```

The installer is per-user by default (no administrator rights needed). Install Inno Setup 6
from https://jrsoftware.org/isinfo.php to build it.

## Limitations

- Downloads from pages that need a browser login or JavaScript-generated links are not supported;
  use the direct file link.
- SHA-256 verification is available per download; there is no automatic checksum lookup.
- Speed figures depend on your connection and the server.
