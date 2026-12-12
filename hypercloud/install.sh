#!/usr/bin/env bash
# Install from a reviewed checkout on an existing Ubuntu 24.04 workstation.
set -euo pipefail
cd "$(dirname "$0")"
user="${SUDO_USER:-}"
if (( EUID != 0 )) || [[ ! "$user" =~ ^[a-z_][a-z0-9_-]*$ || "$user" == root ]]; then
    echo 'From the desktop account run: sudo bash hypercloud/install.sh' >&2; exit 1
fi
# shellcheck source=/dev/null
. /etc/os-release
[[ "$ID:$VERSION_ID" == ubuntu:24.04 ]] || { echo 'Ubuntu 24.04 LTS required.' >&2; exit 1; }
apt-get update
mapfile -t packages <ubuntu-packages.txt
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${packages[@]}"
install -d /opt/hypercloud/windows
install -m644 __init__.py gpu.py metrics.py desktop.py server.py /opt/hypercloud/
install -m644 windows/HyperCloud.ps1 /opt/hypercloud/windows/
cp -R static /opt/hypercloud/
install -m755 run.sh /opt/hypercloud/
install -m755 hypercloud-gl /usr/local/bin/
cat >/etc/systemd/system/hypercloud.service <<UNIT
[Unit]
Description=HyperCloud PC private Linux desktop
After=network.target

[Service]
User=$user
WorkingDirectory=/opt
ExecStart=/opt/hypercloud/run.sh
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable hypercloud.service
systemctl restart hypercloud.service
