#!/usr/bin/env bash
# Run as the desktop user, never as root. All session files are private to that user.
set -euo pipefail
cd "$(dirname "$0")/.."
if (( EUID == 0 )); then echo 'Run HyperCloud as a desktop user, not root.' >&2; exit 1; fi
umask 077
state="${XDG_STATE_HOME:-$HOME/.local/state}/hypercloud"
mkdir -p "$state"
chmod 700 "$state"
exec 9>"$state/lock"
flock -n 9 || exit 0
export DISPLAY=:1 XAUTHORITY="$state/Xauthority"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-$state/runtime}"
mkdir -p "$XDG_RUNTIME_DIR"
unset SESSION_MANAGER DBUS_SESSION_BUS_ADDRESS
socket="$state/desktop.sock"
rm -f "$socket"
touch "$XAUTHORITY"
xauth add "$DISPLAY" . "$(mcookie)"

children=()
cleanup() {
    if (( ${#children[@]} )); then kill "${children[@]}" 2>/dev/null || true; fi
    rm -f "$socket"
}
trap cleanup EXIT
trap 'exit 0' TERM INT
# RFB is confined to a 0600 Unix socket. No TCP VNC listener or X11 listener.
Xtigervnc "$DISPLAY" -desktop HyperCloud -geometry 1920x1080 -depth 24 \
    -auth "$XAUTHORITY" -nolisten tcp -rfbport -1 -rfbunixpath "$socket" \
    -SecurityTypes None -AcceptSetDesktopSize=1 -AlwaysShared=1 9>&- &
children+=("$!")
for _ in {1..50}; do
    if [[ -S "$socket" ]] && xrandr --current >/dev/null 2>&1; then break; fi
    sleep .2
done
if [[ ! -S "$socket" ]] || ! xrandr --current >/dev/null; then
    echo 'X server failed to start' >&2
    exit 1
fi
dbus-run-session -- startxfce4 9>&- &
children+=("$!")
python3 -m hypercloud.server --desktop "$socket" 9>&- &
children+=("$!")
wait -n
