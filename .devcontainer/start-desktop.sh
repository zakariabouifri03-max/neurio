#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
umask 077
mkdir -p "$HOME/.local/state/hypercloud"
nohup bash hypercloud/run.sh </dev/null >>"$HOME/.local/state/hypercloud/desktop.log" 2>&1 &
