# Installation and maintenance

Flash [Raspberry Pi OS Lite (32-bit)](https://www.raspberrypi.com/software/operating-systems/) based on Trixie. Set a hostname and user, enable SSH if needed and start on Ethernet. For USB Wi-Fi, confirm the adapter revision and driver and verify that the supply remains stable with the adapter fitted.

```sh
tr -d '\000' </proc/device-tree/model
uname -m
cat /etc/os-release
python3 --version
ls -l /dev/gpiochip*
hostname -I
```

The installer expects an original Model B, `armv6l`, `armhf`, the Trixie release and Python libgpiod v2 (`gpiod.request_lines`). The original target still needs qualification. Read the [bench wiring guide](hardware/README.md), power down before assembly, and verify the sensor separately before connecting ECHO.

```sh
sudo apt-get update
sudo apt-get install git
git clone https://github.com/philipthamm/TankWhisperer.git
cd TankWhisperer
sudo ./scripts/install.sh
systemctl status tankwhisperer
sudo journalctl -u tankwhisperer -n 40
```

The installer provisions a non-root GPIO service account and a unique password. Store that password securely and sign in at `http://<pi-ip>:8080`. Fresh installations need [calibration](calibration.md). On a trusted LAN, open TCP 8080 only to the intended client subnet. Set `TANK_PORT`, `TANK_BIND` or `TANK_GPIO_CHIP` in `/etc/tankwhisperer/service.env` and restart to apply changes. Use `/dev/gpiochipN` for chip paths.

The read-only bearer token is in the restricted `/etc/tankwhisperer/credentials.json`. Enable unauthenticated reads in Settings only for a trusted isolated LAN. Keep credentials and tokens out of URLs and shell history. For HTTPS termination, keep the service on loopback and use a trusted reverse proxy or VPN. A systemd drop-in can add `--secure-cookie --trusted-proxy 127.0.0.1` for a loopback proxy to the service command when the browser accesses it exclusively over HTTPS. Configure the proxy to set `X-Forwarded-Proto` and `X-Forwarded-Host` itself and preserve the browser origin. Verify login and CSRF with your proxy.

## Passwordless LAN settings

To let browsers on a trusted isolated network open and save settings without signing in, set `TANK_PASSWORDLESS_SETTINGS_HOSTS` in `/etc/tankwhisperer/service.env` and restart the service. Give the exact comma-separated IP addresses or hostnames you use to reach the Pi, without port numbers. For example, `TANK_PASSWORDLESS_SETTINGS_HOSTS=192.168.1.40,tankwhisperer.local` allows those HTTP host names. An empty value restores the default administrator requirement. Saving settings and requesting a calibration reading still require a same-origin form token. Diagnostics continue to require administrator sign-in.

## Activity LED and WLAN recovery

After installation, run the hardware setup to enable the ACT LED indicator and WLAN recovery. Connect the Pi to Wi-Fi through NetworkManager before setting up recovery. The recovery script supports USB adapters using the `rtl8192cu` driver.

```sh
sudo ./scripts/setup-hardware.sh --act-led --wifi-interface wlan0
```

You can pass either option on its own. While TankWhisperer runs, the ACT LED alternates between 500 ms on and 500 ms off when Ethernet or Wi-Fi has an active link and a usable IP address. During a network outage, it blinks three times for 100 ms each, with 100 ms between flashes and a 500 ms pause after the third flash. The normal blink resumes when the local connection returns. When the application stops, the LED returns to the SD-card activity trigger.

The recovery timer checks WLAN about every 30 seconds. When the connection drops, it asks NetworkManager to reconnect using the profile detected during setup. If WLAN remains offline for at least two minutes, the timer can rebind the same USB adapter to its driver. It waits at least five minutes between driver resets and respects a manually disabled Wi-Fi radio. Run setup again if you change the NetworkManager profile, adapter or USB port, or to update these optional services after a repository upgrade.

```sh
systemctl status tankwhisperer-act-led.service tankwhisperer-wifi-recover.timer
sudo journalctl -u tankwhisperer-wifi-recover.service
```

## Backup and upgrade

The settings export contains configuration without passwords or tokens. For a complete backup, stop the service and copy `/etc/tankwhisperer` and `/var/lib/tankwhisperer` to restricted storage, then restart. An automated upgrade backs up configuration, SQLite data, the application and service unit under `/var/backups/tankwhisperer.*`.

```sh
git pull --ff-only
sudo ./scripts/update.sh
sudo systemctl status tankwhisperer
```

To recover configuration, stop the service, preserve the current files, copy a known-good configuration backup into place with ownership `tankwhisperer:tankwhisperer` and mode `0600`, then restart. An unreadable configuration with a readable last-known-good backup starts from the backup and reports recovery in diagnostics. If both are invalid, diagnostics report the error and a new valid configuration can be saved using the settings screen. Moving both files out of the config directory while stopped resets calibration. Review old history before resetting, as it retains the previous revisions.

For password recovery, stop the service, move `credentials.json` to restricted backup storage, then run `sudo -u tankwhisperer /usr/bin/python3 -m tankwhisperer --init-credentials` from `/opt/tankwhisperer` before restarting. This also rotates the bearer token and session secret.

Run `sudo ./scripts/uninstall.sh` to remove the application and any installed hardware services. Settings, credentials, history and the service account are preserved so they can be used after reinstalling.

Set `TANK_MONITOR_EVENTS=1` in the service environment to enable local tank event detection. The monitor checks at least every ten seconds once calibrated. The configured measurement interval still controls scheduled history storage. An external client can read the [event API](api/README.md#tank-events) to deliver notifications. A sustained drop is a possible leak, and persistent sensor movement can produce a similar signature. Inspect the installation in response to an alert.
