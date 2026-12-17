#!/usr/bin/env bash
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run the uninstaller as root." >&2; exit 1; }
if [[ -f /etc/systemd/system/tankwhisperer.service ]]; then
    systemctl disable --now tankwhisperer.service
    rm /etc/systemd/system/tankwhisperer.service
    systemctl daemon-reload
fi
rm -rf /opt/tankwhisperer
echo "TankWhisperer removed. Configuration and history are preserved."
