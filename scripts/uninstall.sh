#!/usr/bin/env bash
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run the uninstaller as root." >&2; exit 1; }
for unit in tankwhisperer-wifi-recover.timer tankwhisperer-act-led.service; do
    if [[ -f /etc/systemd/system/$unit ]]; then
        systemctl disable --now "$unit"
    fi
done
rm -f -- /etc/systemd/system/tankwhisperer-{act-led.service,wifi-recover.service,wifi-recover.timer}
rm -f -- /etc/tankwhisperer-wifi-recover.conf /usr/local/sbin/tankwhisperer-wifi-recover /usr/local/sbin/tankwhisperer-act-led
if [[ -f /etc/systemd/system/tankwhisperer.service ]]; then
    systemctl disable --now tankwhisperer.service
    rm /etc/systemd/system/tankwhisperer.service
fi
systemctl daemon-reload
rm -rf /opt/tankwhisperer
echo "TankWhisperer removed. Configuration and history are preserved."
