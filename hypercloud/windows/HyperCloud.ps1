# HyperCloud PC for Windows 10/11: OpenSSH handles authentication and host keys.
[CmdletBinding()]
param(
    [ValidatePattern('^([A-Za-z0-9_][A-Za-z0-9_.-]*@)?[A-Za-z0-9][A-Za-z0-9.-]*$')]
    [Parameter(Mandatory=$true)] [string]$Server,
    [ValidateRange(1024,65535)] [int]$LocalPort = 16080,
    [switch]$Install
)
$ErrorActionPreference = 'Stop'
$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
          "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
          "$env:LOCALAPPDATA\Microsoft\Edge\Application\msedge.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) { throw 'Microsoft Edge is required.' }
$ssh = (Get-Command ssh.exe -CommandType Application).Source
$homeDir = Join-Path $env:LOCALAPPDATA 'HyperCloud'
if ($Install) {
    # Optional per-user shortcut; no keys, passwords or policy changes.
    $launcher = Join-Path $homeDir 'HyperCloud.ps1'
    New-Item -ItemType Directory -Path $homeDir -Force | Out-Null
    if ($PSCommandPath -ne $launcher) { Copy-Item -LiteralPath $PSCommandPath -Destination $launcher -Force }
    $programs = [Environment]::GetFolderPath('Programs')
    $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut("$programs\HyperCloud PC ($Server).lnk")
    $shortcut.TargetPath = (Get-Process -Id $PID).Path
    $shortcut.Arguments = "-NoProfile -File `"$launcher`" -Server $Server -LocalPort $LocalPort"
    $shortcut.Description = "HyperCloud PC - $Server"
    $shortcut.IconLocation = "$edge,0"
    $shortcut.Save()
    Write-Host 'Shortcut installed. Open HyperCloud PC from the Start menu.'
    return
}
$url = "http://127.0.0.1:$LocalPort"
$forward = "127.0.0.1:${LocalPort}:127.0.0.1:6080"
$tunnel = Start-Process $ssh -ArgumentList @('-N','-o','ExitOnForwardFailure=yes',
    '-o','ServerAliveInterval=20','-L',$forward,$Server) -NoNewWindow -PassThru
try {
    $ready = $false
    for ($n = 0; $n -lt 90; $n++) {
        if ($tunnel.HasExited) { throw 'The SSH tunnel closed. Check the host, key and local port.' }
        try {
            $sample = Invoke-RestMethod "$url/api/status" -TimeoutSec 2
            if ($sample.server.name -and !$tunnel.HasExited) { $ready = $true; break }
        } catch { Start-Sleep -Milliseconds 750 }
    }
    if (!$ready) { throw 'No live agent response. Check the hypercloud service on the server.' }
    # A dedicated Edge profile keeps app lifetime separate from regular browsing.
    $edgeProfile = Join-Path $homeDir "$Server-$LocalPort"
    Start-Process $edge -ArgumentList @("--app=$url/", "--user-data-dir=`"$edgeProfile`"",
        '--no-first-run','--disable-background-mode') -Wait
} finally {
    if (!$tunnel.HasExited) { $tunnel.Kill() }
    Write-Host 'Tunnel closed. The cloud server is still running and may still incur charges.'
}
