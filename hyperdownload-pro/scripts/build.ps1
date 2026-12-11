# Windows wrapper: creates a virtual environment, installs dependencies and runs the build.
param([switch]$Installer)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
if (-not (Test-Path ".venv")) { py -3 -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if ($Installer) { & .\.venv\Scripts\python.exe scripts\build.py --installer }
else { & .\.venv\Scripts\python.exe scripts\build.py }
