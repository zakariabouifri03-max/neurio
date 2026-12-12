# HyperCloud PC

A single-user Ubuntu workstation with a private XFCE desktop, a Windows launcher and a live dashboard. This is separate from the game at the repository root. **Installing the software does not allocate RAM, a GPU or a cloud instance.** The dashboard shows the machine running the agent, even if it is below target.

## Windows 11 setup wizard (no local Linux)

If your only computer runs Windows 11 and you have no server yet, use the interactive wizard. From PowerShell in the repository root run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\hypercloud\windows\Setup-Wizard.ps1
```

The wizard shows only Windows commands and website steps. It walks you through creating an **eligible free** Ubuntu server in your browser, generates and copies an SSH key, connects over SSH, uploads this project and runs the installer on the server. Every Linux-side command executes automatically over SSH — you never type one. It also installs the Windows launcher below as a Start menu shortcut.

Safety and honesty rules built into the wizard:

- It never calls cloud APIs, never creates cloud resources and never launches paid hardware. Server creation happens manually in the provider's own website so you can confirm the free-tier label yourself (December 2026 limits shown: Oracle Always Free Ampere A1 at 2 OCPU / 12 GB RAM, AWS free-tier micro instances, Azure 750 h/month B1s, Google e2-micro — verify current terms before creating).
- **Free servers never include NVIDIA GPUs.** The dashboard will truthfully show "Not detected"; GPU and CUDA features only appear on a GPU server obtained later through the separate, explicitly-confirmed paid preflight. This wizard never runs that preflight.
- After connecting, it checks the actual server RAM, vCPU, disk and OS against the target hardware and reports the real values — it never upgrades hardware on its own. On very small free instances it offers (your choice) a 2 GB swap file so the desktop can run.
- The wizard warns about free-tier traps such as idle-instance reclamation and paid public-IP charges, and reminds you to delete the server in the provider console when done.

## Use an existing workstation

1. Use a dedicated Ubuntu **24.04 LTS** machine with an SSH account, private network access, sudo and access to Ubuntu packages (including universe). For CUDA, the host must already have an accessible NVIDIA GPU and compatible driver. This installer does not install a kernel driver or buy hardware.
2. From a checkout, copy the `hypercloud` directory to the server. Replace `my-workstation` with your configured SSH destination. On Windows use OpenSSH; configure the identity and any private gateway in your SSH client.

   ```sh
   scp -r hypercloud my-workstation:
   ssh -t my-workstation 'sudo bash hypercloud/install.sh'
   ```

   Review the scripts before installing. This copies the agent to `/opt/hypercloud`, installs the packages in `ubuntu-packages.txt` and enables `hypercloud.service` as the invoking non-root desktop account. To inspect startup, run `systemctl status hypercloud` and `journalctl -u hypercloud`. Reinstalling restarts the session; save work first.

3. On **Windows 10/11**, use PowerShell, OpenSSH Client and Microsoft Edge. From the checkout run:

   ```powershell
   .\hypercloud\windows\HyperCloud.ps1 -Server my-workstation
   ```

   Or download the same script from **Remote desktop → Windows launcher** and run `.\HyperCloud.ps1 -Server my-workstation` from that folder. Use `-Install` to add a per-user Start menu shortcut instead of connecting immediately; use `-LocalPort` if port 16080 is occupied. Follow your Windows script signing policy. The launcher uses normal SSH host verification and opens the dashboard in an Edge app window. No provider credentials go to the browser. Closing the window closes the tunnel, **not** the server.

   Alternatively, keep `ssh -N -L 127.0.0.1:16080:127.0.0.1:6080 my-workstation` open and visit `http://127.0.0.1:16080/` on the client.

4. Choose **Open desktop** to connect to the actual XFCE session. TigerVNC starts at **1920 × 1080**. Pick a reported display mode, or *Fit window* to request remote resizing. *Adaptive* adjusts noVNC quality and Tight compression based on request latency and the browser's network hints, if available. The display uses TCP backpressure, not a fixed target bitrate. *Disconnect* leaves applications running.

**Private access only:** the desktop service listens on the server's loopback port 6080. X11 does not listen on TCP, and TigerVNC uses a private Unix socket instead of a TCP port. The SSH/private port forward is the authentication boundary; local users on either machine can access a local listener. Use trusted single-user machines. Do not publish the port or forward it publicly. The display and metrics use the same origin. There is no browser-based command runner or launch endpoint.

## Optional: validate a new AWS EC2 workstation

AWS EC2 is the supported provisioning adapter. Run it **on the operator's computer**, not on the agent. Python 3.11+, `python -m pip install 'boto3>=1.44,<2'` and an authenticated AWS profile are required. Use an account allowed to describe the selected EC2 resources and read AWS Price List products. Only an intentional paid launch needs `RunInstances` and associated permissions. No launch is part of installation or container startup.

Supply an existing default-tenancy VPC with a private subnet reachable via SSH (for example through your VPN), outbound access for Ubuntu packages, a restricted SSH-only security group, an existing EC2 key-pair **name**, and the regional AMI ID for an Amazon-owned **Deep Learning Base OSS Nvidia Driver GPU AMI (Ubuntu 24.04)**. Choose a full-GPU instance type offered in that zone. Check the image release and your workload's driver/toolkit requirements. Use a standard commercial AWS region, not a Local Zone. Substitute your selections below:

```sh
python -m hypercloud.provision --region REGION --type INSTANCE_TYPE --ami AMI_ID --subnet SUBNET_ID --security-group GROUP_ID --key KEY_NAME --storage-gib 100 --min-compute 7.5
```

This **read-only** command checks the provider responses before quoting:

- Exact zonal offering, subnet, security group and key pair; On-Demand Nitro, ≥8 vCPUs and ≥16 GiB RAM.
- Full, non-fractional NVIDIA GPU from the supported EC2 matrix (G4dn/T4, G5/A10G or G6/L4). The model-to-compute-capability map is a preflight compatibility check only. Set `--min-compute` for the application. The image check restricts the owner, driver image family, architecture, virtualization, image restrictions and disk layout; it does not assert a running driver version.
- Encrypted, optimized gp3 SSD root volume ≥100 GiB, large enough for the image. The primary network card must advertise ≥8 Gbit/s peak (1 GB/s, decimal). Burst limits, routing, endpoints and the client link all affect real throughput. A passing check does not guarantee sustained speed, account quota or current capacity.
- Unambiguous positive USD Linux On-Demand compute and gp3 storage prices. Unknown or incompatible configurations stop the flow rather than switching machines.

**Only if you choose to pay**, rerun the same command with `--launch`. It rechecks the selection and requires typing the exact price-bound confirmation at an interactive terminal within two minutes. It requests one private instance, no public IPv4 or new networking. It records the provider quote through cloud-init. After boot and cloud-init completion, install the agent using the existing workstation steps above. The image, hardware and pricing must be available in your own account and region.

**Cost monitor** uses the launch quote in `/etc/hypercloud/pricing.json` and Linux uptime. It estimates compute plus prorated storage for this boot only (730 hours per month). It does not include prior boots, network transfer, other services, minimum charges, discounts or taxes. It is not an invoice or an automatic price refresh. After a plan or price change, check the provider and update/remove the old quote. Existing servers without a quote show **unknown**, never free. For an existing contract, an administrator can supply the same JSON fields: `source`, `quoted_at` (ISO 8601), `hourly` (USD compute rate), `storage_monthly` (total USD storage rate), using actual provider prices.

Stop or terminate the machine in the EC2 console when done. Storage can still cost money while stopped. Back up your work before termination: the configured root disk is deleted on termination.

## What is measured

- The agent samples Linux about every two seconds. It keeps ten minutes in memory, not simulated graphs. CPU is derived from `/proc/stat` deltas or a cgroup v2 CPU quota and usage, RAM from `MemAvailable` with cgroup limits and reclaimable cache, storage from the root filesystem, and download/upload from byte deltas on the default network interface. Disk free space excludes reserved blocks. Dashboard sizes use decimal units. The header shows the dashboard connection and HTTP round trip, not VNC status.
- `nvidia-smi` must return real devices. Unsupported fields remain unknown. The agent reports actual model, driver, VRAM used/free/total, utilization and temperature when supported. **Performance → GPU** selects a device. No accessible device, failed query or stale connection means no current GPU reading.
- CUDA is a separate, time-bounded `libcuda` probe: the driver must initialize and retain a real primary context on the matching GPU UUID. It is rechecked approximately every 30 seconds and when the visible devices change. The reported API level is not a toolkit version. Install a matching CUDA runtime/toolkit for your applications.
- An XFCE stream does not imply 3D acceleration. For NVIDIA OpenGL on a supported server, install VirtualGL 3 with access to NVIDIA EGL devices and run `hypercloud-gl PROGRAM` from the XFCE terminal. The helper checks the native renderer first, then VirtualGL's EGL backend, and refuses a software renderer. CUDA applications run directly; they do not require VirtualGL.

## Development and tests

- Rebuild `.devcontainer` to run Ubuntu, XFCE and the private dashboard on forwarded port **6080**. The container uses the host allocation; it does not select a paid machine. On an existing compatible NVIDIA Docker host with NVIDIA Container Toolkit, opt in by adding `"runArgs": ["--gpus", "all"]` to your local dev container configuration before rebuilding. Verify access with `nvidia-smi` inside the container. Logs: `~/.local/state/hypercloud/desktop.log`.
- For **read-only monitoring** on Linux with Python 3.11+ and `/proc`, use a virtual environment and the commands below from the repo root. `--preview` listens on all interfaces at port 6080 and exposes system readings; use only in a trusted preview environment. It has **no** desktop socket, resize or provisioning routes. Do not use the game's static HTTP server for the dashboard.

   ```sh
   python3 -m pip install -r hypercloud/requirements.txt
   python3 -m unittest discover -s hypercloud/tests -v
   python3 -m hypercloud.server --preview
   ```

Tests use local telemetry, temporary sockets and isolated GPU/provider fixtures. They do not launch machines. The frontend has no build step or external CDN. Inter and Lucide license notices are in `static/`; noVNC comes from Ubuntu.
