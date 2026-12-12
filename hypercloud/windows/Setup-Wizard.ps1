#Requires -Version 5.1
<#
.SYNOPSIS
  HyperCloud PC setup wizard for Windows 11.
.DESCRIPTION
  Guides you through creating an eligible FREE Ubuntu cloud server in your
  web browser, then connects to it with SSH, uploads the HyperCloud project
  and installs all required components on the server.

  You never type Linux commands: every Linux-side step runs automatically
  over SSH from this wizard. Only Windows PowerShell commands and website
  clicks are asked of you.

  This wizard does not call cloud APIs, does not create cloud resources and
  does not launch paid hardware. Creating the server is done by you in the
  provider's own website so that you can see and confirm the free-tier label
  yourself. Free servers never include NVIDIA GPUs.
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File .\hypercloud\windows\Setup-Wizard.ps1
#>
[CmdletBinding()]
param(
    # Optional: skip the provider menu with an existing server, e.g. "ubuntu@203.0.113.10".
    [string]$Server,
    [ValidateRange(1024, 65535)]
    [int]$LocalPort = 16080
)

# Native tools (ssh, scp, tar) report problems on stderr; handle exit codes
# explicitly instead of letting redirected stderr become terminating errors.
$ErrorActionPreference = 'Continue'
$script:Target = ''
$script:PasswordMode = $false

function Say([string]$Text = '', [string]$Color = 'Gray') { Write-Host $Text -ForegroundColor $Color }
function Title([string]$Text) { Write-Host ''; Write-Host ("== $Text ==") -ForegroundColor Cyan }
function Note([string]$Text) { Write-Host ("   $Text") -ForegroundColor DarkGray }
function Ok([string]$Text) { Write-Host ("   [OK] $Text") -ForegroundColor Green }
function Warn([string]$Text) { Write-Host ("   [!] $Text") -ForegroundColor Yellow }

function Ask([string]$Text, [string]$Default = '') {
    $suffix = if ($Default) { " [$Default]" } else { '' }
    $answer = Read-Host ($Text + $suffix)
    if (-not $answer -and $Default) { return $Default }
    return $answer
}

function Ask-YesNo([string]$Text, [string]$Default = 'y') {
    return ((Ask $Text $Default) -match '^(y|yes)$')
}

function Require-Tool([string]$Name, [string]$Help) {
    if (Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue) { return }
    Warn "$Name was not found. $Help"
    throw "Missing required Windows component: $Name"
}

function Invoke-Remote([string]$Command, [switch]$TTY) {
    $options = @('-o', 'StrictHostKeyChecking=accept-new', '-o', 'ConnectTimeout=12')
    if (-not $script:PasswordMode) { $options += @('-o', 'BatchMode=yes') }
    if ($TTY) { $options += '-t' }
    if ($TTY) {
        & ssh @options @($script:Target, $Command)
        if ($LASTEXITCODE -ne 0) { throw "SSH command failed on $script:Target" }
        return @()
    }
    $output = @(& ssh @options @($script:Target, $Command) 2>&1 | ForEach-Object { "$_" })
    if ($LASTEXITCODE -ne 0) {
        throw ("SSH to $script:Target failed:`n" + ($output -join "`n"))
    }
    return $output
}

# ---------------------------------------------------------------- welcome ---
Write-Host ''
Write-Host '  HyperCloud PC - Windows 11 setup wizard' -ForegroundColor White
Write-Host '  ----------------------------------------' -ForegroundColor DarkGray
Say 'This wizard will:' 'White'
Say '   1. Guide you through creating an eligible FREE Ubuntu server in your browser.'
Say '   2. Create an SSH key on this PC and copy it for you.'
Say '   3. Connect to the server, upload HyperCloud and install everything remotely.'
Say '   4. Set up the Windows app (Start menu shortcut and dashboard).'
Write-Host ''
Say 'What this wizard will NOT do:' 'White'
Warn 'It never calls cloud APIs, never creates cloud resources and never launches'
Warn 'paid hardware. Server creation happens in the provider website so you can'
Warn 'confirm the free label yourself. If asked to "upgrade", click No.'
Warn 'FREE SERVERS NEVER INCLUDE NVIDIA GPUs. GPU readings will honestly show'
Warn '"Not detected" until you later attach a GPU server through the separate,'
Warn 'explicitly-confirmed paid preflight. This wizard never runs that preflight.'
Write-Host ''
if (-not (Ask-YesNo 'Continue with setup?' 'y')) { Say 'Stopped. Nothing was changed.'; exit 0 }

# -------------------------------------------------------------- preflight ---
Title 'Checking this Windows PC'
Require-Tool 'ssh.exe' 'Install "OpenSSH Client" from Windows Settings > Apps > Optional features.'
Require-Tool 'scp.exe' 'Install "OpenSSH Client" from Windows Settings > Apps > Optional features.'
Require-Tool 'tar.exe' 'tar.exe ships with Windows 11. Update Windows or install it from Optional features.'
Ok 'OpenSSH and tar are available.'

$project = Split-Path -Parent $PSScriptRoot                  # ...\hypercloud
$repoRoot = Split-Path -Parent $project                      # checkout root
if (-not (Test-Path (Join-Path $project 'install.sh'))) {
    throw 'install.sh not found. Run this wizard from the HyperCloud project folder: .\hypercloud\windows\Setup-Wizard.ps1'
}
Ok 'HyperCloud project folder found.'

# ------------------------------------------------- 1. obtain a free server ---
Title 'Step 1 of 5: Obtain a free Ubuntu server'
Say 'Free tiers change over time. The limits below are known as of December 2026.'
Say 'Always confirm the provider page shows a FREE / zero-cost label BEFORE you'
Say 'create anything, and delete the server in that website when you are done.'
Write-Host ''
Say 'Choose where to create the free server:' 'White'
Say '   1) Oracle Cloud Always Free  - 2 OCPU / 12 GB RAM (recommended)'
Say '   2) AWS free tier            - 1-2 GB RAM micro instance'
Say '   3) Azure free account       - 1 GB B1s, 750 h/month for 12 months'
Say '   4) Google Cloud free tier   - 1 GB e2-micro, small extra IP cost'
Say '   5) I already have an Ubuntu server'
Write-Host ''
$provider = Ask 'Choose 1-5' '1'

$gcpKeyPrefix = ''
while ($true) {
    if ($provider -eq '1') {
        Title 'Oracle Cloud Always Free (recommended)'
        Say 'Website steps (all clicks - no commands):' 'White'
        Say '   1. Open https://signup.cloud.oracle.com and create a free account.'
        Note 'A card is used only for identity verification; it is not charged'
        Note 'unless you click Upgrade. Never click Upgrade.'
        Say '   2. Pick your home region carefully; Always Free resources must live in it.'
        Say '   3. Menu > Compute > Instances > Create instance. Name: hypercloud-pc'
        Say '   4. Change image > Canonical Ubuntu 24.04 (keep the Always Free-eligible label).'
        Say '   5. Change shape > VM.Standard.A1.Flex (Ampere A1): 2 OCPU, 12 GB memory.'
        Note 'That is the December 2026 Always Free maximum. Never pick GPU shapes'
        Note '(A10, A100, etc.) - those are paid.'
        Say '   6. Networking: let the console create a VCN with a public IPv4 address.'
        Say '      Under "Add SSH keys" choose "Paste SSH keys" and paste the key that'
        Say '      this wizard copies to your clipboard in the next step.'
        Say '   7. Boot volume size: 100 GB (fits the 200 GB Always Free storage pool'
        Note 'if this is your only volume).'
        Say '   8. On the final page confirm it says Always Free-eligible, then Create.'
        Say '   9. Wait until the state is Running, then copy the public IP address.'
        Write-Host ''
        Warn 'If you see "Out of host capacity", retry later or pick another availability'
        Warn 'domain - that is normal when the free pool is busy.'
        Warn 'Oracle may reclaim free instances left idle for 7 days. Open the HyperCloud'
        Warn 'dashboard regularly so the server is not considered idle.'
        break
    }
    if ($provider -eq '2') {
        Title 'AWS free tier'
        Say 'Website steps (all clicks - no commands):' 'White'
        Say '   1. Open https://console.aws.amazon.com and sign in (or create an account).'
        Say '   2. Go to EC2 > Launch instance. Name: hypercloud-pc'
        Say '   3. Application image: Ubuntu Server 24.04 LTS marked "Free tier eligible".'
        Say '   4. Instance type: ONLY a size marked "Free tier eligible" (usually'
        Note 't2.micro or t3.micro; newer accounts also list t4g.small and similar).'
        Note 'Never choose g4dn, g5 or g6 GPU instance types - those are paid.'
        Say '   5. Key pair > Create new or import > paste the public key copied next.'
        Say '   6. Network: allow SSH (port 22) from "My IP" only.'
        Say '   7. Storage: stay within the free allowance (30 GB on the classic tier).'
        Say '   8. Launch instance. Wait for Running, then copy the public IPv4 address.'
        Write-Host ''
        Warn 'AWS changed its Free Tier on 15 July 2025. Older accounts get 750 hours'
        Warn 'per month of t2/t3.micro for 12 months; newer accounts use a credit-based'
        Warn 'Free plan (6 months). Trust only the console''s "Free tier eligible" labels,'
        Warn 'and enable billing alerts under Billing > Free Tier. A public IPv4 address'
        Warn 'can incur small charges on newer accounts. Delete the instance when done.'
        break
    }
    if ($provider -eq '3') {
        Title 'Azure free account'
        Say 'Website steps (all clicks - no commands):' 'White'
        Say '   1. Open https://portal.azure.com (or create a free account).'
        Say '   2. Virtual machines > Create > Azure virtual machine.'
        Say '   3. Image: Ubuntu Server 24.04 LTS. Size: only a size offered in the free'
        Note 'list (B1s is the classic 750-hours-free size; new customers also see'
        Note 'B2pts v2 / B2ats v2). Keep the smallest free size.'
        Say '   4. Administrator: SSH public source. Username: ubuntu. Paste the key'
        Say '      copied in the next step. Inbound port: SSH (22) from My IP.'
        Say '   5. Review + create. Wait for Succeeded, then copy the public IP address.'
        Write-Host ''
        Warn 'New customers get 750 hours per month for 12 months plus a $200 credit'
        Warn 'valid 30 days. After 12 months the VM bills at normal rates - set a budget'
        Warn 'alert and delete it when done.'
        break
    }
    if ($provider -eq '4') {
        Title 'Google Cloud free tier'
        Say 'Website steps (all clicks - no commands):' 'White'
        Say '   1. Open https://console.cloud.google.com (create a free account).'
        Say '   2. Compute Engine > VM instances > Create instance.'
        Say '   3. Region: us-west1, us-central1 or us-east1 ONLY (the free regions).'
        Say '   4. Machine type: e2-micro. Boot disk: Ubuntu 24.04 LTS with a STANDARD'
        Note 'persistent disk (pd-standard), 30 GB. The console defaults to balanced or'
        Note 'SSD disks, which are billed - change it.'
        Say '   5. Security > SSH keys: paste the key in the format "ubuntu:ssh-ed25519 ..."'
        Say '      (this wizard copies it in the right format for Google Cloud).'
        Say '   6. Create. Wait for the green check, then copy the external IP address.'
        Write-Host ''
        Warn 'Google charges separately for external IPv4 addresses (about $0.005/hour)'
        Warn 'and they are NOT covered by the free tier - so this option is not strictly'
        Warn 'free for SSH access. The e2-micro has only 1 GB RAM, which is tight for a'
        Warn 'desktop. Oracle (option 1) is the better free choice.'
        $gcpKeyPrefix = 'ubuntu:'
        break
    }
    if ($provider -eq '5') {
        Title 'Existing server'
        Say 'Make sure it runs Ubuntu 24.04 LTS and that you can sign in with SSH.'
        Say 'The wizard takes over from here.'
        break
    }
    $provider = Ask 'Please choose 1-5' '1'
}

Write-Host ''
Say 'Create the server now in the website shown above if you have not already.'
Say 'Do not run any commands on the server - the wizard does everything by SSH.'
$null = Read-Host 'Press Enter when the server shows Running and you have its public IP address'

# --------------------------------------------------------------- 2. ssh key ---
Title 'Step 2 of 5: SSH key'
$keyDir = Join-Path $env:USERPROFILE '.ssh'
$keyPath = Join-Path $keyDir 'id_ed25519'
$pubPath = "$keyPath.pub"
if ((Test-Path $pubPath) -and (Ask-YesNo 'An SSH key already exists on this PC. Reuse it?' 'y')) {
    Ok 'Reusing your existing SSH key.'
}
else {
    New-Item -ItemType Directory -Path $keyDir -Force | Out-Null
    # '""' passes an empty passphrase through Windows PowerShell 5.1 quoting.
    & ssh-keygen -q -t ed25519 -f $keyPath -N '""' -C 'hypercloud-pc'
    if ($LASTEXITCODE -ne 0) { throw 'ssh-keygen failed.' }
    Ok 'New SSH key created. Keep the private key file on this PC only.'
}
$publicKey = (Get-Content $pubPath -Raw).Trim()
$clipValue = $gcpKeyPrefix + $publicKey
try { Set-Clipboard -Value $clipValue; Ok 'Public key copied to the clipboard.' } catch { Warn 'Clipboard not available - copy the key below manually.' }
Say 'Your public key (safe to share; the provider needs it):' 'White'
Say "   $clipValue" 'Yellow'
if ($provider -ne '5') {
    Note 'Paste it in the "SSH key" field of the server form shown in Step 1,'
    Note 'then finish creating the server if you have not already.'
}

# -------------------------------------------------------------- 3. connect ---
Title 'Step 3 of 5: Connect with SSH'
if ($Server) {
    $script:Target = $Server
    Say "Using server from parameters: $script:Target"
}
else {
    $hostName = Ask 'Server public IP address (or DNS name)'
    $defaultUser = if ($provider -eq '3') { 'azureuser' } else { 'ubuntu' }
    $sshUser = Ask 'SSH user name' $defaultUser
    $script:Target = "$sshUser@$hostName"
}
$script:PasswordMode = -not (Ask-YesNo 'Does SSH sign-in use your SSH key automatically? (answer n for password sign-in)' 'y')
if ($script:PasswordMode) {
    Warn 'Windows will ask for the SSH password at each sign-in prompt. Type it'
    Warn 'when asked; nothing appears while typing.'
}
Say "Testing SSH to $script:Target ..." 'White'
while ($true) {
    try {
        $null = Invoke-Remote 'echo HyperCloud-connected'
        Ok 'SSH connection works.'
        break
    }
    catch {
        $firstLine = ($_.Exception.Message -split '\n')[0]
        Warn "Could not connect: $firstLine"
        Warn 'Check that the server is Running, the IP address is correct and that the'
        Warn 'security group / firewall allows SSH (port 22) from this PC.'
        if (-not (Ask-YesNo 'Try the connection again?' 'y')) { throw 'Stopped: SSH connection unavailable.' }
        $retryHost = Ask 'Server address (user@host or host)' $script:Target
        $script:Target = $retryHost
    }
}

# -------------------------------------------------------------- 4. inspect ---
Title 'Step 4 of 5: Check the server'
Note 'Running remote checks over SSH. This is automatic - no typing needed.'
$probe = 'echo hc_mem_kb=$(grep MemTotal /proc/meminfo | tr -dc 0-9); echo hc_cpus=$(nproc); echo hc_disk_gb=$(df -BG --output=size / | tail -1 | tr -dc 0-9); echo hc_os=$(. /etc/os-release; echo $PRETTY_NAME); if command -v nvidia-smi >/dev/null 2>&1; then echo hc_gpu=yes; echo hc_gpu_name=$(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1); else echo hc_gpu=no; fi'
$info = @{}
foreach ($line in (Invoke-Remote $probe)) {
    $parts = $line -split '=', 2
    if ($parts.Count -eq 2 -and $parts[0] -like 'hc_*') { $info[$parts[0]] = $parts[1] }
}
$memGB = [Math]::Round(([double]$info['hc_mem_kb']) / 1048576, 1)
$cpus = [int]$info['hc_cpus']
$diskGB = [int]$info['hc_disk_gb']
$osName = [string]$info['hc_os']
Say ("   Operating system : $osName")
Say ("   Memory           : $memGB GB")
Say ("   CPU              : $cpus vCPU")
Say ("   Root disk        : $diskGB GB")
if ($osName -notmatch '24\.04') {
    Warn 'The installer requires Ubuntu 24.04 LTS. This server is different, so the'
    Warn 'install step will stop. Recreate the server with Ubuntu 24.04 to continue.'
    if (-not (Ask-YesNo 'Try installing anyway?' 'n')) { throw 'Stopped: Ubuntu 24.04 LTS is required.' }
}
if ($memGB -ge 16) { Ok 'Memory meets the 16 GB target.' }
else { Warn "Memory is below the 16 GB target - normal for free tiers. The dashboard shows the real value." }
if ($cpus -ge 8) { Ok 'CPU meets the 8 vCPU target.' }
else { Warn "CPU is below the 8 vCPU target - normal for free tiers." }
if ($diskGB -ge 100) { Ok 'Disk meets the 100 GB target.' }
else { Warn "Disk is below the 100 GB target." }
if ($info['hc_gpu'] -eq 'yes') {
    Warn ("This server reports an NVIDIA GPU: " + $info['hc_gpu_name'] + '. The dashboard will show the real device.')
}
else {
    Ok 'No NVIDIA GPU detected - expected on a free server. The dashboard will show'
    Ok '"Not detected" truthfully. GPU features need a GPU server later (paid, with confirmation).'
}

if ($memGB -lt 2.5) {
    Write-Host ''
    Warn "With only $memGB GB RAM the Linux desktop may run out of memory during install."
    if (Ask-YesNo 'Create a 2 GB swap file on the server to help it run?' 'y') {
        $swap = 'if [ ! -f /swapfile ]; then sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile; fi; grep -q ^/swapfile /etc/fstab || echo /swapfile none swap sw 0 0 | sudo tee -a /etc/fstab'
        Invoke-Remote $swap -TTY
        Ok 'Swap file ready.'
    }
}

# --------------------------------------------------------------- 5. upload ---
Title 'Step 5 of 5: Upload and install HyperCloud'
$archive = Join-Path $env:TEMP 'hypercloud-setup.tgz'
Say 'Packing the HyperCloud project on this PC...' 'White'
& tar -czf $archive -C $repoRoot hypercloud
if ($LASTEXITCODE -ne 0) { throw 'Could not create the upload archive with tar.' }
$archiveKB = [Math]::Round((Get-Item $archive).Length / 1024)
Ok "Archive created ($archiveKB KB)."

Say "Copying it to $script:Target ..." 'White'
$scpOptions = @('-o', 'StrictHostKeyChecking=accept-new', '-o', 'ConnectTimeout=12')
if (-not $script:PasswordMode) { $scpOptions += @('-o', 'BatchMode=yes') }
& scp @scpOptions $archive "${script:Target}:hypercloud-setup.tgz"
if ($LASTEXITCODE -ne 0) { throw 'Upload failed. Check free disk space and try again.' }
$null = Invoke-Remote 'tar -xzf hypercloud-setup.tgz && test -f hypercloud/install.sh && echo hc_upload=ok'
Ok 'Project uploaded and unpacked on the server.'

Say 'Installing the Linux desktop and HyperCloud service on the server...' 'White'
Say 'This downloads Ubuntu packages and can take 5-15 minutes.'
Warn 'If the server asks for a sudo password, type it and press Enter (nothing'
Warn 'appears on screen while typing). Most free servers do not ask.'
$installArgs = $scpOptions  # same base options
if ($script:PasswordMode) { $installArgs = @('-o', 'StrictHostKeyChecking=accept-new', '-o', 'ConnectTimeout=12') }
& ssh @installArgs -t @($script:Target, 'sudo bash hypercloud/install.sh')
if ($LASTEXITCODE -ne 0) {
    Warn 'The installer reported a problem. Recent server log:'
    $null = Invoke-Remote 'sudo journalctl -u hypercloud -n 20 --no-pager 2>/dev/null || tail -n 20 hypercloud-setup.tgz 2>/dev/null || true'
    throw 'Installation failed on the server.'
}
Ok 'Installer finished. Checking the HyperCloud service...'
for ($n = 0; $n -lt 20; $n++) {
    $state = (Invoke-Remote 'systemctl is-active hypercloud 2>/dev/null || echo inactive') -join ''
    if ($state.Trim() -eq 'active') { break }
    Start-Sleep -Seconds 3
}
if ($state.Trim() -ne 'active') { throw 'The HyperCloud service did not become active. Run the wizard again or check the server log.' }
Ok 'HyperCloud service is running on the server.'

# ------------------------------------------------------ Windows app / end ---
Title 'Windows app setup'
$launcher = Join-Path $PSScriptRoot 'HyperCloud.ps1'
if (Ask-YesNo 'Create the "HyperCloud PC" Start menu shortcut?' 'y') {
    & powershell -NoProfile -ExecutionPolicy Bypass -File $launcher -Server $script:Target -LocalPort $LocalPort -Install
    Ok 'Start menu shortcut installed for this Windows user.'
}
Say 'Daily use - open PowerShell and run:' 'White'
Say ("   .\hypercloud\windows\HyperCloud.ps1 -Server $script:Target") 'Yellow'
Note "Or download HyperCloud.ps1 from the dashboard and run .\HyperCloud.ps1 -Server $script:Target"
Note "Add -Install for the Start menu shortcut, -LocalPort PORT if $LocalPort is busy."
if (Ask-YesNo 'Open the HyperCloud dashboard now?' 'y') {
    Start-Process powershell -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $launcher + '"'), '-Server', $script:Target, '-LocalPort', $LocalPort
    Say 'The dashboard opens in its own window with a private SSH tunnel.'
    Say 'Closing that window closes the tunnel, not the server.'
}

Title 'All done'
Ok "Server       : $script:Target"
Ok 'Installed   : XFCE desktop, TigerVNC + noVNC remote display, HyperCloud dashboard and service'
Ok 'Access      : SSH tunnel only - the desktop port is never published'
Write-Host ''
Say 'Please remember:' 'White'
Warn '- This wizard created no cloud resources and launched nothing paid. The'
Warn '  server exists only because you created it in the provider website.'
Warn '- Keep using only the free-tier options shown in Step 1, and delete the'
Warn '  server in that website when you no longer need it (storage can cost'
Warn '  money even while a server is stopped).'
Warn '- Free servers have no NVIDIA GPU. The dashboard will show real hardware'
Warn '  only - no invented GPU. The cost monitor shows "unknown" without a'
Warn '  provider quote; that is not a claim of zero cost.'
Warn '- Oracle may reclaim free instances left idle; open the dashboard regularly.'
Say 'Enjoy HyperCloud PC.' 'White'
