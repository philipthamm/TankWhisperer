#!/usr/bin/env bash
set -euo pipefail

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID -eq 0 ]] || { echo "Run the installer as root." >&2; exit 1; }
architecture=$(uname -m)
model=$(tr -d '\000' </proc/device-tree/model 2>/dev/null || true)
[[ $architecture == armv6l && $model =~ ^Raspberry\ Pi\ Model\ B([[:space:]]|$) ]] || {
    echo "Expected an original Raspberry Pi Model B with a 32-bit ARMv6 OS." >&2
    exit 1
}
# shellcheck source=/dev/null
. /etc/os-release
[[ ${VERSION_CODENAME:-} == trixie && $(dpkg --print-architecture) == armhf ]] || {
    echo "Expected Raspberry Pi OS Lite 32-bit based on Trixie." >&2
    exit 1
}
apt-get update
apt-get install -y --no-install-recommends python3-flask python3-waitress python3-libgpiod
/usr/bin/python3 -c 'from flask import Flask; from waitress import create_server; from gpiod import request_lines'
getent group gpio >/dev/null
getent group tankwhisperer >/dev/null || groupadd --system tankwhisperer
id tankwhisperer >/dev/null 2>&1 || useradd --system --gid tankwhisperer --home-dir /var/lib/tankwhisperer --shell /usr/sbin/nologin tankwhisperer
usermod -aG gpio tankwhisperer
install -d -m 0755 /opt/tankwhisperer
install -d -o tankwhisperer -g tankwhisperer -m 0700 /etc/tankwhisperer /var/lib/tankwhisperer
gpio_chip=/dev/gpiochip0
if [[ -f /etc/tankwhisperer/service.env ]]; then
    configured_chip=$(sed -n 's/^TANK_GPIO_CHIP=\(\/dev\/gpiochip[0-9][0-9]*\)$/\1/p' /etc/tankwhisperer/service.env)
    gpio_chip=${configured_chip:-$gpio_chip}
fi
if ! runuser -u tankwhisperer -- test -r "$gpio_chip" || ! runuser -u tankwhisperer -- test -w "$gpio_chip"; then
    echo "The service account needs read and write access to $gpio_chip." >&2
    exit 1
fi
stage=$(mktemp -d /opt/tankwhisperer/.stage.XXXXXX)
trap 'rm -rf -- "$stage"' EXIT
cp -R -- "$source_dir/tankwhisperer" "$stage/"
find "$stage" -name __pycache__ -type d -prune -exec rm -rf -- {} +
chmod -R a+rX "$stage"
install -m 0644 "$source_dir/deploy/tankwhisperer.service" /etc/systemd/system/tankwhisperer.service
systemctl daemon-reload
systemctl stop tankwhisperer.service
if [[ -d /opt/tankwhisperer/tankwhisperer ]]; then
    mv /opt/tankwhisperer/tankwhisperer "$stage/previous"
fi
mv "$stage/tankwhisperer" /opt/tankwhisperer/
if ! (cd /opt/tankwhisperer && runuser -u tankwhisperer -- /usr/bin/python3 -m tankwhisperer --init-credentials) ||
   ! systemctl enable --now tankwhisperer.service; then
    rm -rf /opt/tankwhisperer/tankwhisperer
    if [[ -d $stage/previous ]]; then
        mv "$stage/previous" /opt/tankwhisperer/tankwhisperer
        systemctl start tankwhisperer.service || true
    fi
    echo "Installation failed. Inspect the system journal." >&2
    exit 1
fi
echo "TankWhisperer is installed. Check systemctl status tankwhisperer."
