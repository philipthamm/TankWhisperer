# TankWhisperer

![TankWhisperer — Local liquid tank monitoring](branding/banner.svg)

[![CI](https://github.com/philipthamm/TankWhisperer/actions/workflows/ci.yml/badge.svg)](https://github.com/philipthamm/TankWhisperer/actions/workflows/ci.yml)

TankWhisperer measures the liquid level in one rectangular tank with an ultrasonic TRIG/ECHO probe and shows the estimated volume through a local web dashboard and JSON API. It runs offline and includes guided calibration, signal diagnostics, SQLite history and CSV export.

![Desktop dashboard in demo mode](docs/screenshots/dashboard-desktop.png)

<img src="docs/screenshots/dashboard-mobile.png" width="300" alt="Mobile dashboard in demo mode, showing 1,875 liters and 62.5 percent full">

**Status.** The original Raspberry Pi Model B with its 26-pin header and Raspberry Pi OS Lite 32-bit is the target. Hardware qualification, the exact Walfront sensor revision, electrical levels and heating oil suitability remain open. The screenshots are from the application with deterministic demo readings.

```mermaid
flowchart LR
    S[TRIG / ECHO sensor] --> M[Measurement worker]
    M --> C[Median and calibration]
    C --> L[Latest reading]
    C --> H[(SQLite history)]
    L --> A[REST API]
    H --> A
    A --> U[Dashboard and Home Assistant]
```

## Hardware

| Item | Requirement |
| --- | --- |
| Raspberry Pi and SD card | Original Model B, ARMv6, 26-pin header |
| Probe and controller | Walfront 5 V waterproof ultrasonic TRIG/ECHO module. Exact PCB revision unverified |
| ECHO divider | R1 1.0 kΩ and R2 1.5 kΩ, both 1% |
| Power | Regulated Pi supply sized for the Pi, module and USB accessories |
| Network | Ethernet preferred for initial setup, or a supported USB Wi-Fi adapter such as a compatible TL-WN823N revision |
| Assembly | Bench jumpers and multimeter or oscilloscope, followed by secured insulated connections and a suitable enclosure |

| Physical pin | Signal | Connection |
| --- | --- | --- |
| 2 | 5 V | Module VCC |
| 6 | GND | Module GND and R2 ground |
| 16 | BCM23 | TRIG after verifying its input threshold |
| 18 | BCM24 | ECHO via the R1/R2 divider |

![Electrical wiring diagram with ECHO voltage divider](docs/hardware/wiring.png)

![Original Model B 26-pin GPIO header and pin 1 marker](docs/hardware/pi-header.png)

Read the [hardware guide](docs/hardware/README.md) before powering the module. Use a safe bench target first. The diagrams show the proposed wiring. A verified bench photo is pending.

## Install on the Pi

Flash Raspberry Pi OS Lite **32-bit** based on Trixie, configure network and SSH in Raspberry Pi Imager if needed, and confirm the model, architecture and GPIO character device. Ethernet simplifies the first boot. Follow the [installation guide](docs/installation.md) for the prerequisites and electrical bench checks.

```sh
sudo apt-get update
sudo apt-get install git
git clone https://github.com/philipthamm/TankWhisperer.git
cd TankWhisperer
sudo ./scripts/install.sh
systemctl status tankwhisperer
```

Use the random administrator password printed on first install. Open `http://<pi-ip>:8080` on your trusted LAN. If your Pi hostname is `tankwhisperer` and mDNS works, use `http://tankwhisperer.local:8080`. Keep the service off the public internet.

## Calibrate

1. In **Settings → Tank calibration**, request a bench reading and check sample quality.
2. Enter the distances from the probe face to your selected full and empty planes. Enter the capacity **between those planes**.
3. Review the preview and sensor minimum. Save and wait for a fresh reading.

![Mobile calibration with reference planes and live distance](docs/screenshots/calibration-mobile.png)

With an empty distance of 1,500 mm, a full distance of 300 mm and a calibrated capacity of 3,000 L, a reading of 750 mm gives a liquid height of 750 mm. Dividing by the 1,200 mm calibration span gives 62.5% and 1,875 L. See [calibration](docs/calibration.md) and [sensor troubleshooting](docs/troubleshooting.md).

## API and history

Set `TANKWHISPERER_READ_TOKEN` securely from the `read_token` field in the service credentials file, then call:

```sh
curl -fsS -H "Authorization: Bearer ${TANKWHISPERER_READ_TOKEN}" \
  http://tankwhisperer.local:8080/api/v1/measurement
```

The snapshot includes fields such as:

```json
{
  "volume_liters": 1875.0,
  "fill_percent": 62.5,
  "distance_mm": 750.0,
  "valid": true,
  "stale": false,
  "demo": false,
  "status": "ok",
  "measured_at": "2026-12-17T15:00:00Z",
  "age_seconds": 42,
  "config_revision": 1
}
```

Read clients should check `valid`, `stale` and `demo` before using a volume. See the [API guide](docs/api/README.md), [OpenAPI](docs/api/openapi.yaml) and [Home Assistant REST example](docs/integrations/home-assistant.md).

In **History**, choose a range from 24 hours to one year, select liters or percent, or download CSV. History defaults to 365 days and can be disabled in Settings. Configuration revisions interrupt chart lines and appear in CSV. See [backup, update and uninstall](docs/installation.md#backup-and-upgrade).

## Development and demo

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
python -m tankwhisperer --demo
```

Open `http://127.0.0.1:8080`. Demo mode uses loopback, fixture credentials and isolated data under `.demo/`. See [contributing and testing](CONTRIBUTING.md) to reproduce the screenshots, run CI checks and find the hardware release gates.

## Limitations and license

The estimate is for inventory monitoring. It provides no overfill protection, certified measurement, pump control or substitute for mandatory tank equipment. Waterproofing establishes neither chemical compatibility nor approval for heating oil, vapor exposure or hazardous locations. Establish suitability with the manufacturer and a qualified tank professional. Keep the existing safety equipment intact.

TankWhisperer is distributed under the [MIT license](LICENSE). See [third-party notices](NOTICE.md).
