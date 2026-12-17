# Hardware qualification record

Status **pending**. No verified physical setup or bench photo is available.

| Acceptance item | Result to record |
| --- | --- |
| Device and OS | Model/revision, ARMv6, 32-bit Lite OS, kernel, Python and libgpiod versions |
| Sensor identity | PCB revision, labels, supply and GPIO voltages, trigger threshold and measured trigger pulse |
| Bench span | Reference and measured distance, error, repeatability and observed blind zone at each test point. Initial target ±20 mm |
| Failure behavior | Disconnected sensor, stuck ECHO, permission failure and response under concurrent GET traffic |
| Deployment | Clean install, start at boot, GPIO permissions, graceful restart and Wi-Fi recovery |
| 24-hour soak | RSS, average idle CPU, database growth, errors and network/power stability under HTTP traffic. Proposed targets below 80 MiB RSS and 5% idle CPU |
| Integration | Home Assistant volume/fill and unavailable behavior on timeout and stale readings |

Record the measured results, commands and an actual bench photo with the tested hardware revision before tagging a release. Evaluate alternative hardware-timed GPIO capture if the target misses the timing requirements.

Home Assistant Container 2026.12.2 passed the simulated normal-reading and ECHO-loss check on a development host. See the [integration notes](../integrations/home-assistant.md) for the observed values.
