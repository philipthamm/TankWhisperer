# Troubleshooting

| Symptom | Check |
| --- | --- |
| Not configured | Enter both reference distances and capacity in Settings. A tank value becomes available after a successful burst. |
| Sensor timeout | Review ground, voltage divider, power, trigger input threshold and actual pulse mode. Test a flat target within the measured operating range. |
| Out of range | Compare the raw distance with the validated sensor range and tank references. Inspect the mounting path. |
| Stale | Use Diagnostics to find the last successful and attempted readings. The dashboard identifies old values as last-known values. |
| Hardware error | Check `/dev/gpiochip*`, the gpio group and libgpiod v2 on the service device. Check Diagnostics for configuration errors and the journal for service startup errors. |
| Clock unsynchronized or unknown | Inspect `timedatectl status`, restore network/time synchronization and confirm UTC. Use monotonic age when interpreting a recent reading. |
| History unavailable | Check state directory permissions, free space and the SQLite file. Stop the service and back up the data before recovery. |
| Web page unreachable | Find the address using `hostname -I`, check the configured port and local firewall, and inspect `systemctl status tankwhisperer`. |

![Diagnostics desktop view in demo mode](screenshots/diagnostics-desktop.png)

[Installation and recovery](installation.md) · [Hardware validation](hardware/validation.md)
