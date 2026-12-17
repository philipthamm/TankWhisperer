#!/usr/bin/env bash
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run the updater as root." >&2; exit 1; }
systemctl cat tankwhisperer.service >/dev/null
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
umask 077
backup=$(mktemp -d /var/backups/tankwhisperer.XXXXXXXX)
systemctl stop tankwhisperer.service
trap 'systemctl start tankwhisperer.service' EXIT
cp -a /etc/tankwhisperer "$backup/config"
cp -a /var/lib/tankwhisperer "$backup/data"
cp -a /opt/tankwhisperer "$backup/application"
cp -a /etc/systemd/system/tankwhisperer.service "$backup/"
echo "Backup saved to $backup."
"$source_dir/scripts/install.sh"
trap - EXIT
