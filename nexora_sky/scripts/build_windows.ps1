# Build NEXORA-SKY.exe and NEXORA-SKY-Setup.exe on Windows.
# Requires: Python 3.11, pip install -e .[windows,ui,dev], Inno Setup 6 (iscc on PATH).
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
python -m pytest nexora_sky/tests -q
if ($LASTEXITCODE -ne 0) { throw "tests failed; build aborted" }
python -m PyInstaller --noconfirm packaging/nexora_sky.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
iscc packaging/installer.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
Write-Host "Built dist\NEXORA-SKY-Setup.exe"
