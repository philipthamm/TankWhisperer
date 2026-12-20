# TankWhisperer — Project Plan

> Local ultrasonic liquid tank monitoring for Raspberry Pi.

**Proposed repository:** `philipthamm/TankWhisperer`
**License:** MIT (proposed)
**Target:** Raspberry Pi 1 Model B, Raspberry Pi OS Lite (32-bit / ARMv6)
**Status:** Application implemented as a pre-release. Consult the milestone and acceptance checklists for remaining validation.

## 1. Objective

Build a lightweight, self-hosted application that measures the distance to a liquid surface with a waterproof ultrasonic probe, calculates the remaining volume of a rectangular tank, and exposes the results through a responsive web interface and a documented JSON REST API. The application must run reliably on an original Raspberry Pi Model B without additional computing hardware or cloud services.

The initial use case is domestic heating oil inventory monitoring, but the application and its branding must remain liquid-independent. Heating oil deployment is conditional on independently establishing the suitability of the probe and installation; the software is not an overfill alarm, safety device, certified measuring instrument, or replacement for any mandatory tank equipment.

### Language policy (mandatory)

All repository content must be written in English: source code identifiers, comments, docstrings, UI labels, validation errors, log messages, README, documentation, diagrams, image captions, examples, tests, commit messages, release notes, and issue templates. Do not introduce German text or localized UI strings in v1. User-defined tank names are not restricted.

## 2. Scope

### Version 1

- One ultrasonic TRIG/ECHO sensor connected to one Raspberry Pi; one tank with a constant horizontal cross-sectional area (upright rectangular tank).
- Configurable empty and full reference distances, reference capacity in liters, tank name, measurement interval and sensor limits.
- Periodic measurements with median filtering, timeouts, quality information, and stale-data detection.
- Current volume in liters, fill percentage, distance, liquid height relative to the empty reference, last successful measurement and device status.
- Lightweight responsive dashboard, guided calibration, settings and diagnostics, all accessible from a mobile browser on the local network.
- JSON REST API with stable versioned endpoints; example Home Assistant REST integration.
- Local measurement history and CSV export, with bounded retention and an option to disable storage.
- Persistent configuration, installation script, systemd service, mock/demo mode, automated tests, wiring diagrams, complete user documentation and original branding assets.

### Out of scope

Cylindrical or irregular tank profiles, multiple tanks/sensors, AI, cloud services, remote access through vendor services, automatic Wi-Fi provisioning, OTA web updates, pump/valve control, safety alarms, automatic fuel ordering, mobile native apps, and a heavy frontend framework. MQTT and Home Assistant MQTT discovery are candidates for a later release; REST is the required v1 integration.

## 3. Reference project and design direction

Reviewed the user's fork of [AI-on-the-edge-device](https://github.com/philipthamm/AI-on-the-edge-device), including its [README](https://github.com/philipthamm/AI-on-the-edge-device/blob/main/README.md), [web frontend directory](https://github.com/philipthamm/AI-on-the-edge-device/tree/main/sd-card/html), [documentation images](https://github.com/philipthamm/AI-on-the-edge-device/tree/main/images), and [license](https://github.com/philipthamm/AI-on-the-edge-device/blob/main/Licence.md).

Adopt the useful product patterns: a local embedded-device web UI, a prominent current measurement, a setup/calibration workflow, configuration pages, diagnostics, historical data/export, REST access, and illustrated onboarding. The reference frontend contains separate dashboard, graph, data export, setup, configuration and diagnostics resources. The reference README includes feature summaries, a workflow diagram, real installation photos and UI screenshots.

TankWhisperer must be an independent implementation, not a fork. The reference has a dual-use license restricting commercial use. Do not copy its code, images, CSS, icons, wording or other assets into the MIT-licensed repository. Use independently created visuals, a simpler navigation structure and fewer configuration options. The reference screenshots were identified in the repository but not visually inspected during this planning stage.

## 4. Hardware and electrical design

### Target hardware

| Component | Requirement |
| --- | --- |
| Raspberry Pi | Original Model B with 26-pin GPIO header; 32-bit ARMv6 OS |
| Ultrasonic sensor | Purchased Walfront 5 V waterproof probe with TRIG/ECHO controller board; likely JSN-SR04T family, exact revision unconfirmed |
| R1 | 1.0 kΩ, 1%, ECHO to GPIO node |
| R2 | 1.5 kΩ, 1%, GPIO node to GND |
| Networking | Ethernet or existing TP-Link TL-WN823N USB Wi-Fi adapter |
| Power | Stable regulated Raspberry Pi power supply; verify available current with Wi-Fi and sensor attached |
| Assembly | Jumper wires for bench testing; insulated, mechanically secured final connections and enclosure outside the tank |

Before powering the module, verify the PCB markings, pin order, actual ECHO high voltage, TRIG input threshold, pulse mode, operating range and probe material compatibility. Do not infer the physical pin order from online photos. The divider assumes a 5 V push-pull ECHO output; verify that the divided level is suitable for the Pi. If the board does not accept a 3.3 V TRIG signal, use a suitable unidirectional 3.3-to-5 V logic buffer. Use common ground. Never connect a 5 V output directly to a GPIO input.

### GPIO wiring (physical header pin numbers)

| Raspberry Pi pin | BCM signal | Connection |
| --- | --- | --- |
| 2 | 5 V supply | Module VCC |
| 6 | GND | Module GND and R2 ground |
| 16 | GPIO23 | Module TRIG, subject to threshold verification |
| 18 | GPIO24 | ECHO via voltage divider |

```text
Raspberry Pi Model B                         Ultrasonic module

Pin 2  (5 V)  -------------------------------- VCC
Pin 16 (BCM23) -------------------------------> TRIG
Pin 18 (BCM24) ----+----[ R1: 1.0 kΩ ]-------- ECHO
                  |
                [ R2: 1.5 kΩ ]
                  |
Pin 6  (GND) -----+-------------------------- GND
```

Nominal GPIO input voltage: `5.0 × 1.5 / (1.0 + 1.5) = 3.0 V`. At 5.25 V supply the nominal level is 3.15 V. Verify tolerances and the actual output level. The proposed 1.0 kΩ / 1.5 kΩ pair is deliberately more conservative than a divider that produces exactly 3.3 V at nominal supply.

### Required hardware documentation

Create original editable SVG diagrams and PNG previews:

- `docs/hardware/wiring.svg`: complete electrical schematic with physical pin numbers, BCM names, resistor values, common ground and signal directions.
- `docs/hardware/pi-header.svg`: top-view orientation of the original 26-pin header, pin 1 marker and highlighted pins 2, 6, 16, 18. Do not depict a 40-pin header as the target model.
- `docs/hardware/tank-installation.svg`: conceptual rectangular tank cross-section showing probe face, sound beam, surface, empty/full distances, blind zone and electronics outside the tank. Mark it as a conceptual diagram, not an approved tank installation procedure.
- `docs/hardware/bench-setup.jpg`: real photo of verified bench wiring, added when hardware is available. If absent, label diagrams as diagrams; do not generate fake photographs of a tested assembly.

### Tank installation constraints

- The probe must point vertically toward an unobstructed liquid surface. Avoid sidewalls, braces, fill pipes, splashing, foam and narrow mounting tubes that cause false echoes.
- Establish the real minimum and maximum measuring distances for the exact module. Similar JSN-SR04T boards have a roughly 20–25 cm blind zone, but revisions vary. Use conservative defaults of 250 mm and 4500 mm until verified. The full reference must be at or beyond the validated minimum distance, with adequate practical margin.
- A waterproof rating does not establish chemical resistance to heating oil or vapor exposure, suitability for hazardous locations, or approval for tank use. Check manufacturer documentation and applicable installation requirements with a qualified tank professional before introducing the probe into an oil tank. Do not modify the tank or compromise ventilation, sealing, overfill protection or other safety equipment. Keep electronics outside the tank; if suitability cannot be established, restrict testing to a safe bench/water setup or use an appropriate approved sensor.
- Never represent the estimated reading as a guaranteed safe fill limit.

Hardware references: [Raspberry Pi hardware documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html), [Raspberry Pi OS documentation](https://www.raspberrypi.com/documentation/computers/os.html), [original GPIO header reference](https://www.raspberrypi.com/news/pinout-for-gpio-connectors/), [TRIG/ECHO sensor reference (UMass)](https://make.cs.umass.edu/uc/ultrasonic.html). The generic sensor reference does not establish the purchased module's exact revision or suitability for heating oil.

## 5. Software architecture

```mermaid
flowchart LR
    A[Ultrasonic sensor] --> B[GPIO driver]
    B --> C[Measurement worker]
    C --> D[Validation and median filter]
    D --> E[Linear tank model]
    E --> F[Current snapshot]
    E --> G[(SQLite history)]
    H[(JSON configuration)] --> C
    H --> E
    F --> I[Flask REST API]
    G --> I
    H <--> I
    I --> J[Responsive web UI]
    I --> K[Home Assistant / REST clients]
```

### Technology choices

| Layer | Choice |
| --- | --- |
| Backend | Python 3, Flask, a lightweight production WSGI server such as Waitress |
| GPIO | Python libgpiod bindings using kernel edge timestamps where supported; isolate behind a driver interface |
| Frontend | HTML5, CSS, vanilla JavaScript, inline SVG tank illustration and lightweight SVG history graph |
| Configuration | Versioned JSON file, atomic replacement |
| History | Python standard-library SQLite |
| Deployment | systemd, non-root service account with GPIO permissions |
| Testing | pytest, simulated sensor, browser screenshot tests on a development machine |

Confirm the installed OS release, Python version, GPIO device availability, libgpiod API version and ARMv6 dependency availability on the actual Pi. Prefer distribution packages; avoid dependencies that require ARMv7/ARM64 wheels. Support a clearly documented libgpiod binding version on the target OS; if unavailable or unreliable, evaluate a hardware-timed alternative compatible with the original Pi (for example pigpio), not an unbounded Python busy loop. Measure timing and stability under concurrent web requests on real hardware before claiming support.

Do not install Docker, Node.js or a browser on the target device. Development-only tools may use Node.js for browser tests. No CDN assets, remote fonts, analytics or cloud dependencies at runtime.

Use a single production application process with a dedicated measurement thread, serialized hardware access and a thread-safe immutable snapshot. The REST API must never trigger synchronous GPIO measurement on a normal GET request. Disable the development reloader and multiple measurement workers. Shut down cleanly on SIGTERM, closing GPIO and database resources. Use monotonic time for durations and scheduling and UTC ISO 8601 for public timestamps. Identify unsynchronized wall-clock time in diagnostics; the original Pi has no battery-backed RTC by default.

## 6. Measurement and tank model

### Measurement pipeline

1. Initialize GPIO with TRIG low and ECHO input. Validate configuration and hardware availability.
2. Trigger the module with a pulse of at least the verified minimum duration (proposed 20 µs until revision is confirmed).
3. Capture ECHO rising and falling edge timestamps with bounded timeouts (proposed 60 ms acquisition deadline, adjusted to the verified module).
4. Calculate distance: `distance_mm = pulse_seconds × speed_of_sound_m_s × 1000 / 2`.
5. Use configurable ambient temperature (default 20 °C) and `speed_of_sound_m_s = 331.3 + 0.606 × temperature_c`. This is an approximation for air; do not claim correction for unknown vapor composition or temperature gradients.
6. Take a burst of 7 readings at least 100 ms apart (or longer if required by the verified module). Reject missing edges, invalid pulse widths and distances outside the validated sensor range. Require at least 4 valid readings; compute their median and dispersion. Expose valid/total counts and failure reason.
7. Reject values outside the calibrated range beyond a small configurable tolerance. Clamp only readings within the tolerance to the reference boundaries. Flag clamping explicitly. Do not turn a missing echo, blind-zone reading or outlier into a believable zero/full measurement.
8. Compute the tank values, update the snapshot and persist history at the configured interval. Default interval: 300 seconds.
9. On failure, preserve the last valid measurement, but mark it stale or invalid; never fabricate a new reading. Use bounded retry on the next cycle, not an infinite loop.

### Linear volume calculation

For a rectangular tank, define:

- `empty_distance_mm`: distance from the probe face to the selected zero-volume plane.
- `full_distance_mm`: distance from the probe face to the selected full-volume plane.
- `capacity_liters`: liquid volume between those two planes (not automatically the tank's nominal label capacity).
- `distance_mm`: filtered distance from the probe face to the liquid surface.

```text
height_range_mm = empty_distance_mm - full_distance_mm
liquid_height_mm = empty_distance_mm - distance_mm
fill_fraction = liquid_height_mm / height_range_mm
fill_percent = 100 * fill_fraction
volume_liters = capacity_liters * fill_fraction
```

After validation, clamp minor tolerated boundary deviations to `[0, 1]`. Preserve the measured distance separately. If the selected empty reference is above the true bottom, the result represents usable volume above that reference, not total physical inventory. If full is defined below the tank roof, capacity must correspond to that selected height.

Example: empty distance 1500 mm, full distance 300 mm, capacity 3000 L, measured distance 750 mm. The liquid height is 750 mm, fill level 62.5%, remaining volume 1875 L.

Optional setup helper: compute capacity from internal rectangular dimensions using `length_mm × width_mm × height_range_mm / 1,000,000` liters. Keep calibrated capacity as the sole authoritative volume parameter; never maintain conflicting independently editable capacities.

### Calibration

- Guide the user through entering known distances and capacity; no need to empty or fill the tank solely for calibration.
- Offer a read-only live distance test with a quality indicator; use a safe bench setup for initial verification.
- Allow `full_distance_mm >= 0`, require the empty reference to be within the sensor range and at least 20 mm farther than the full reference, and require positive capacity. The sensor range still applies to all readings.
- Show a live preview and a warning if the full reference approaches the blind zone. Do not silently substitute the nominal tank capacity.
- Record calibration/configuration revision in the snapshot and historical samples. Recalculate a recent compatible raw reading after a calibration-only change or invalidate it until a new reading arrives; never blend old/new calibration histories without marking the revision.
- Use a new measurement after sensor configuration changes. Do not display a demo reading as a live reading.

## 7. Configuration and persistence

Suggested configuration schema (example only; do not activate unverified calibration on a fresh install):

```json
{
  "schema_version": 1,
  "tank": {
    "name": "Heating oil",
    "capacity_liters": 3000,
    "empty_distance_mm": 1500,
    "full_distance_mm": 300
  },
  "sensor": {
    "trigger_gpio_bcm": 23,
    "echo_gpio_bcm": 24,
    "min_distance_mm": 250,
    "max_distance_mm": 4500,
    "temperature_c": 20,
    "samples_per_cycle": 7,
    "min_valid_samples": 4,
    "sample_spacing_ms": 100,
    "echo_timeout_ms": 60,
    "boundary_tolerance_mm": 10
  },
  "measurement": {
    "interval_seconds": 300
  },
  "history": {
    "enabled": true,
    "retention_days": 365
  }
}
```

Fresh installations start in `not_configured` mode until tank calibration has been saved. Keep GPIO pin selection fixed in the normal UI; expose it only as an advanced validated installation setting if necessary. Validate types, finite numeric values, safe ranges and cross-field constraints server-side. Reject unknown schema versions and invalid or conflicting settings. Save using a temporary file, fsync and atomic replacement; keep a last-known-good backup. If configuration cannot be read, enter a diagnosable safe state rather than silently reverting to fabricated tank dimensions.

Store configuration and credentials outside the Git checkout, under `/etc/tankwhisperer/` with restricted permissions; data under `/var/lib/tankwhisperer/`. Do not commit credentials or runtime databases. SQLite stores valid measurements, UTC timestamp, distance, height, percentage, liters, sample quality and configuration revision. Log failures separately or store lightweight status transitions. Index by timestamp. Retain one year by default (~105,120 measurement rows at 5-minute intervals), delete expired data in bounded batches, and limit chart queries through aggregation and pagination. Avoid high-frequency disk logging and unnecessary writes to the SD card. Handle full disk, database failure and corrupt configuration explicitly.

## 8. Web UI and UX

A calm, clean embedded-device UI inspired by the reference project's functionality, not its visual assets. Mobile-first; no duplicate headings, explanatory filler, decorative icons or redundant cards. Use one header, short labels, clear spacing, large touch targets, accessible contrast, system fonts, and simple navigation. Desktop content should remain compact rather than stretch across the entire screen.

### Dashboard (`/`)

```text
┌─────────────────────────────────────┐
│ [icon] TankWhisperer            Settings │
│ Heating oil              ● Online   │
│                                     │
│   ┌─────────┐    1,875 L             │
│   │         │    62.5% full          │
│   │~~~~~~~~~│    of 3,000 L          │
│   │█████████│                       │
│   │█████████│    Distance   750 mm   │
│   └─────────┘    Updated    2 min ago│
│                                     │
│ History                    7d  30d  │
│  ─────╲─────╲──────╲────────        │
│                                     │
│ Dashboard  History  Diagnostics     │
└─────────────────────────────────────┘
```

- Prominent liters and percentage, one simple SVG tank visualization reflecting actual volume, total capacity, distance and last update.
- Use real timestamps and show stale/error status distinctly. The visualization must not show zero when data is missing. In demo mode display a persistent `Demo mode` label.
- Poll the snapshot every 15–30 seconds when visible; pause or slow polling when the tab is hidden. Display network errors without discarding the last visible valid data.
- A first-run state links directly to configuration. No fictional live readings before calibration.

### Settings (`/settings`)

- Tank: name, capacity, empty distance, full distance and optional rectangular dimensions helper.
- Sensor: measurement interval, estimated air temperature and collapsible advanced filtering/range settings.
- Calibration: live test distance, current signal quality, illustrated measurement reference points and validation.
- Data: history enable/disable, retention, configuration export/import excluding secrets by default.
- Save changes explicitly, show field-level validation, protect unsaved edits, and report successful persistence only after the backend confirms it.

### History (`/history`)

Show a simple responsive line chart with 24-hour, 7-day, 30-day and 365-day ranges, liters/percent toggle and CSV export. Missing data must appear as gaps rather than zero values. Mark configuration revisions so calibration changes are not mistaken for consumption. No consumption forecast in v1.

### Diagnostics (`/diagnostics`)

Show application version, uptime, last successful attempt, last attempted measurement, raw burst summary, rejected samples and error reason, configured sensor range, GPIO pin mapping, IP address, clock synchronization, available disk space and recent sanitized log messages. Provide a rate-limited manual measurement request that uses the same serialized worker as scheduled measurements.

### Visual acceptance

Test mobile widths of 360 and 390 CSS pixels, tablet width of 768 and desktop width of 1440. No horizontal overflow; keyboard navigation and readable status labels; controls have accessible names and errors are announced. Provide screenshots of both dashboard and settings on mobile and desktop. Keep the application functional without external internet access.

## 9. JSON REST API

Base path: `/api/v1`. All distances use millimeters, volumes liters, and temperatures degrees Celsius. Use JSON numbers (not localized numeric strings), UTC timestamps and consistent field names. Null means unavailable, never zero. All responses containing measurements must indicate validity and age.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/measurement` | Latest snapshot and quality/status |
| GET | `/api/v1/config` | Non-secret configuration (admin only) |
| PUT | `/api/v1/config` | Validate and atomically replace configuration (admin only) |
| POST | `/api/v1/measure` | Queue a measurement; return 202 (admin only, rate-limited) |
| GET | `/api/v1/history?from=...&to=...&limit=...` | Bounded historical records; cursor or aggregation supported |
| GET | `/api/v1/history.csv?from=...&to=...` | Bounded CSV download |
| GET | `/api/v1/health` | Minimal service and sensor health |
| GET | `/api/v1/diagnostics` | Detailed diagnostics (admin only) |

Example successful snapshot:

```json
{
  "tank_name": "Heating oil",
  "distance_mm": 750.0,
  "liquid_height_mm": 750.0,
  "volume_liters": 1875.0,
  "capacity_liters": 3000.0,
  "fill_percent": 62.5,
  "status": "ok",
  "valid": true,
  "stale": false,
  "demo": false,
  "measured_at": "2026-12-17T15:00:00Z",
  "last_attempt_at": "2026-12-17T15:00:00Z",
  "age_seconds": 42,
  "config_revision": 1,
  "quality": {
    "valid_samples": 7,
    "total_samples": 7,
    "clamped": false,
    "reason": null
  }
}
```

Status values: `not_configured`, `initializing`, `ok`, `sensor_timeout`, `out_of_range`, `unstable`, `hardware_error`, `stale`, `demo`. Define how status precedence works. On a failed cycle, `valid=false`, `stale=true` if a previous valid result exists, and retain the prior values and timestamp explicitly as last-known values; with no prior compatible reading, return null measurement fields. On age expiry (proposed threshold twice the configured interval plus a small acquisition grace period), mark values stale even without a new attempt. Use `age_seconds=null` if no valid measurement exists.

Return HTTP 200 for a readable measurement snapshot, including device states that represent failed measurement; 400 for malformed JSON, 401/403 for unauthorized requests, 422 for semantic validation failures, 429 for excessive requests, 503 for unavailable service functionality. Health endpoint should distinguish running from operational and use 503 when readiness requirements are unmet. Provide a stable JSON error envelope and an OpenAPI YAML document with request/response examples.

### Home Assistant REST example

Document the example in `docs/integrations/home-assistant.md`. Replace the host with the Pi address or configured hostname. The optional API token, if enabled, belongs in Home Assistant secrets. The following illustrates a trusted-LAN read endpoint:

```yaml
rest:
  - resource: http://tankwhisperer.local:8080/api/v1/measurement
    scan_interval: 60
    sensor:
      - name: TankWhisperer Volume
        unique_id: tankwhisperer_volume
        unit_of_measurement: L
        device_class: volume
        state_class: measurement
        availability: >-
          {{ value_json.valid and not value_json.stale and not value_json.demo }}
        value_template: "{{ value_json.volume_liters }}"
      - name: TankWhisperer Fill Level
        unique_id: tankwhisperer_fill_level
        unit_of_measurement: "%"
        state_class: measurement
        availability: >-
          {{ value_json.valid and not value_json.stale and not value_json.demo }}
        value_template: "{{ value_json.fill_percent }}"
```

Verify the example on a supported Home Assistant installation before release. Supply an IP-address fallback if mDNS is unavailable.

## 10. Networking, security and deployment

- Serve on a configurable port, proposed 8080, on the local network. Document the Ethernet/Wi-Fi and firewall prerequisites; optional `tankwhisperer.local` via mDNS. Do not configure internet port forwarding or UPnP.
- Require administrator authentication for configuration writes, manual measurements, diagnostics and configuration export. Generate an initial random credential during installation, never a shared default password. Store a salted password hash and session secret separately from exportable configuration; protect browser mutations with CSRF checks and same-origin policy.
- Allow read-only measurement and history API access on a trusted LAN by explicit configuration; prefer an optional separate read-only bearer token, especially on shared networks. Do not expose credentials in URLs or logs. Do not enable wildcard CORS.
- Plain HTTP is acceptable only on a trusted isolated network; document that credentials and tokens are not encrypted over HTTP. Recommend HTTPS via a trusted reverse proxy or VPN for access beyond that network. Do not expose the device publicly.
- Provide an idempotent `scripts/install.sh` that detects unsupported OS/architecture, installs compatible dependencies, creates a service account with appropriate GPIO group/device access, installs application files, creates state directories, and enables the service. Use explicit error handling and no unreviewed remote shell pipelines.
- Provide `deploy/tankwhisperer.service` with `Restart=on-failure`, bounded restart behavior, non-root operation and tested least-privilege restrictions. Do not use hardening options that prevent GPIO access. Keep runtime files separate from the application.
- Document installation, upgrade with backups, uninstall preserving data by default, service status, logs, configuration reset and recovery. No self-update via web UI in v1.
- Example user workflow after repository publication (commands are planned, not currently available):

```bash
git clone https://github.com/philipthamm/TankWhisperer.git
cd TankWhisperer
sudo ./scripts/install.sh
systemctl status tankwhisperer
```

Then open `http://tankwhisperer.local:8080` or `http://<raspberry-pi-ip>:8080`, authenticate, configure and verify the readings. Provide a `--demo` development entry point that does not access GPIO and uses a separate data directory.

## 11. Branding

**Project name:** TankWhisperer
**Repository:** `TankWhisperer`
**Tagline:** Local liquid tank monitoring.

The name combines the measured object with the idea of quietly listening to a tank through ultrasonic sensing, without restricting the application to oil. Use original branding; name availability and trademark clearance are not yet verified.

### Visual identity

- Icon: a minimal rounded rectangular tank outline, a horizontal liquid surface in the lower half and two compact downward sonar arcs above it. Use a single strong silhouette that remains legible at 16 px. No drop shadows, gradients, text within the icon or oil-specific symbols.
- Wordmark: `TankWhisperer` in a clean medium-weight sans-serif; optional small tagline only in README/social artwork, never repeatedly in the UI.
- Light theme: off-white background `#F5F7F9`, white surfaces, slate text `#152638`, muted text `#526579`, restrained borders `#DCE4EA`.
- Primary liquid/brand color: deep teal `#087F83`; use a darker accessible teal for small text when necessary. Status colors: amber for stale/warning and red for errors, accompanied by text. Use system light/dark preference or a simple theme setting; test both themes for contrast.
- Avoid oversized headings, decorative badges, repeated labels and gratuitous iconography. Prefer a clean technical instrument aesthetic.

### Required original assets

| Asset | Path |
| --- | --- |
| Editable master icon | `branding/icon.svg` |
| Horizontal wordmark | `branding/wordmark.svg` |
| Favicon SVG | `tankwhisperer/static/favicon.svg` |
| ICO with 16/32/48 px | `tankwhisperer/static/favicon.ico` |
| Touch icon 180 px | `tankwhisperer/static/apple-touch-icon.png` |
| App icons 192/512 px | `branding/icon-192.png`, `branding/icon-512.png` |
| README banner | `branding/banner.svg` |
| GitHub social preview 1280 × 640 | `branding/social-preview.png` |

All assets must be generated from the same original master artwork. The app icons are optional future manifest assets; v1 need not be a PWA. No external fonts or stock graphics. Include alt text in README.

## 12. Proposed repository structure

```text
TankWhisperer/
├── README.md
├── LICENSE
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SECURITY.md
├── AGENTS.md
├── PROJECT_PLAN.md
├── pyproject.toml
├── .gitignore
├── .github/
│   ├── workflows/ci.yml
│   ├── pull_request_template.md
│   └── dependabot.yml
├── tankwhisperer/
│   ├── __init__.py
│   ├── __main__.py
│   ├── app.py
│   ├── api.py
│   ├── config.py
│   ├── auth.py
│   ├── measurement.py
│   ├── tank_model.py
│   ├── storage.py
│   ├── diagnostics.py
│   ├── sensors/
│   │   ├── base.py
│   │   ├── ultrasonic.py
│   │   └── mock.py
│   ├── templates/
│   │   ├── base.html
│   │   ├── dashboard.html
│   │   ├── settings.html
│   │   ├── history.html
│   │   └── diagnostics.html
│   └── static/
│       ├── css/app.css
│       ├── js/app.js
│       ├── favicon.svg
│       ├── favicon.ico
│       └── apple-touch-icon.png
├── config/example.json
├── deploy/tankwhisperer.service
├── scripts/
│   ├── install.sh
│   ├── update.sh
│   └── uninstall.sh
├── branding/
├── docs/
│   ├── hardware/
│   ├── screenshots/
│   ├── integrations/home-assistant.md
│   ├── installation.md
│   ├── calibration.md
│   ├── troubleshooting.md
│   └── api/openapi.yaml
└── tests/
    ├── unit/
    ├── integration/
    └── browser/
```

## 13. Documentation and screenshots

The README is a user-facing installation guide, not merely a developer description. It must include:

1. Original logo/banner, concise description, license and supported hardware.
2. Feature overview and a short architecture/workflow illustration.
3. Real dashboard screenshots (desktop and mobile) near the top.
4. Complete bill of materials with resistor values, exact verified sensor revision and GPIO compatibility notes.
5. Wiring table, electrical schematic, 26-pin header orientation and actual bench photo if available.
6. Step-by-step Raspberry Pi OS Lite prerequisites, safe bench assembly, installation, network access and systemd service verification.
7. First-run login, calibration and settings walkthrough with screenshots and a worked tank calculation.
8. Sensor blind-zone, mounting limitations and heating oil safety/suitability warning. Link to detailed hardware guide.
9. REST API example using `curl`, sample JSON and Home Assistant configuration.
10. History/export, configuration backups, upgrades, uninstallation and troubleshooting.
11. Development/demo instructions, testing, contributions, license and safety disclaimer.

Create actual browser screenshots from the implemented application using deterministic mock data, and label them as demo screenshots where applicable. Do not use generated mockups in place of real screenshots or claim that a bench photo exists when it does not. Use reproducible Playwright screenshot scripts on a development machine, not on the Pi. Store optimized PNGs in `docs/screenshots/`:

- `dashboard-desktop.png`, `dashboard-mobile.png`
- `settings-desktop.png`, `settings-mobile.png`
- `calibration-mobile.png`, `history-desktop.png`, `diagnostics-desktop.png`
- `first-run.png` and `sensor-error.png`

Use consistent demo values (3000 L capacity, 1875 L volume, 62.5% fill), fixed timestamps and stable chart data. Check all relative README links and embedded assets in CI. Document any unverified hardware steps clearly rather than calling the guide hardware-tested.

## 14. License and contributions

Use the standard unmodified MIT license with copyright `2026 Philip Thamm` if the owner approves. Include the full license text in `LICENSE`, set package metadata to `MIT`, and include applicable third-party license notices. The MIT license permits commercial and non-commercial use; it does not certify hardware safety or tank suitability. Add a separate plain-language limitations/safety section to the README. Do not import assets or code from AI-on-the-edge-device under MIT without appropriate permission.

## 15. Implementation backlog (ordered)

Maintain this checklist as implementation proceeds. Complete each task and its tests before moving on; report significant decisions and blockers to the repository owner.

### Milestone 1 — Foundation and hardware validation

- [x] Initialize repository, project metadata, MIT license, English-only `AGENTS.md`, and README skeleton.
- [x] Implement GitHub Actions CI and its stable required status check; run the initial workflow and configure protected `main`, native auto-merge and squash merging as specified in section 18. Verify configuration on GitHub and test both passing and failing pull requests.
- [ ] Verify actual Pi model, OS release, CPU architecture, Python, available GPIO binding, power stability and network access.
- [ ] Identify actual sensor revision, validate pin labels and signal levels; create original wiring and header diagrams.
- [x] Implement sensor interface, deterministic mock driver and real GPIO driver with bounded edge capture.
- [ ] Bench-test known distances, missed echoes, disconnection, blind zone and concurrent HTTP-load timing; document actual results.

### Milestone 2 — Tank calculation and service

- [x] Implement versioned configuration with validation, safe defaults, atomic persistence and recovery.
- [x] Implement filtering, calibration model, immutable snapshot, timestamps, quality/staleness and worker lifecycle.
- [x] Implement SQLite history, retention, bounded queries and CSV export.
- [x] Add Flask production entry point, versioned REST API, OpenAPI spec and authentication/CSRF controls.
- [x] Add unit and API integration tests including failure and restart scenarios.

### Milestone 3 — Web interface and branding

- [x] Create original master icon and all derived branding files.
- [x] Implement responsive dashboard, first-run flow, stale/error states and polling.
- [x] Implement settings, calibration preview, import/export, history and diagnostics.
- [x] Test mobile/desktop layouts, offline assets, accessibility and demo mode.
- [x] Capture actual deterministic browser screenshots.

### Milestone 4 — Installation and release

- [ ] Implement install/update/uninstall scripts and systemd unit; test on the original Raspberry Pi 1 B.
- [ ] Verify startup, reboot recovery, GPIO permission, network reconnect, disk failure handling and long-running behavior.
- [x] Complete README, wiring illustrations, calibration guide, API guide, Home Assistant example and troubleshooting.
- [ ] Verify the actual installed configuration and sensor readings on a safe test setup; do not claim oil-tank suitability without independent evidence.
- [ ] Run acceptance checks, review licenses and all English-language content, publish v1.0.0 only after required tests pass.
- [ ] Verify CI, branch protection and auto-merge end to end; document repository settings and any permission or plan limitations.

## 16. Test plan and definition of done

### Automated tests

- Calculation: empty, full, midpoint, 62.5% example, different capacities, invalid spans, non-finite numbers, slight tolerated boundary deviations and large rejected deviations.
- Sensor: normal pulses, missing rising/falling edge, stuck high/low, deadline expiry, invalid distance, inadequate valid samples, median and dispersion.
- State: initial unconfigured state, last-known-good snapshot, stale timeout, invalid clock, changed calibration, mock/live isolation, restart and worker shutdown.
- Persistence: atomic config update, corrupt file recovery, concurrent API access, retention, database failure, CSV escaping and history revision metadata.
- API/security: schema validation, status/null semantics, authentication, CSRF, rate limits, bounded history, no secrets exposed.
- Browser: mobile widths, desktop, first-run, dashboard, calibration, settings validation, failed measurements, history gaps and no external network requests.

### Real hardware acceptance (required for release)

- Runs on the original ARMv6 Raspberry Pi 1 Model B and the documented 32-bit Raspberry Pi OS Lite release, not only a newer Pi or desktop.
- Starts automatically at boot and recovers after service restart and Wi-Fi interruption. Repeated GET requests do not cause extra GPIO measurements or concurrent triggers.
- Compare sensor readings against independently measured reference distances at several points across the intended span, record actual error and repeatability; initial engineering target is within ±20 mm on a stable bench target, subject to the actual sensor's verified specifications. Document limits rather than silently passing failed tests.
- Disconnect the sensor and simulate invalid echoes: no hang and no false empty/full value. The dashboard and API correctly indicate stale or invalid data.
- Run a 24-hour soak test with scheduled measurements and representative HTTP traffic; record RSS, CPU, errors, database growth and power/network stability. Proposed targets: application RSS below 80 MiB and average idle CPU below 5% on the target; report actual results and justify deviations.
- Verify the README installation commands on a clean target installation, check all diagrams against actual wiring, and confirm the Home Assistant REST example reports unavailable rather than a false zero during failure.
- All repository text is English, all assets are original or appropriately licensed, all CI tests pass, actual UI screenshots are present, and unresolved limitations are documented.

## 17. Open verification items

- Exact Walfront sensor PCB model/revision, pin order, voltage levels, blind zone and material compatibility.
- Actual OS release and GPIO library support on the user's existing Pi 1 B; do not assume a particular distribution version.
- Tank capacity at the selected full/empty reference planes, sensor mounting geometry and whether a reliable measurement span is possible.
- Heating oil suitability and applicable installation requirements, to be assessed independently before deployment.
- Repository name availability and final license approval; no repository has been created by this planning document.
- GitHub repository visibility, owner/admin access and eligibility for branch protection and native auto-merge; verify before applying settings.



## 18. GitHub Actions CI and automatic merging

### Goals and repository workflow

Configure continuous integration and GitHub-native auto-merge during repository initialization, not as a post-release task. Use short-lived feature branches and pull requests targeting `main`. Every merge must satisfy the required CI checks; auto-merge is not a bypass for failed tests or outstanding review requirements. CI runs on GitHub-hosted Linux runners, not on the Raspberry Pi. Hardware qualification remains a separate release gate.

### CI workflow (`.github/workflows/ci.yml`)

- Trigger on every pull request targeting `main`, every push to `main`, and `workflow_dispatch`. Do not use path filters or commit-message skip conventions that can prevent required checks from reporting. Cancel superseded PR runs using concurrency groups scoped to the PR; do not cancel unrelated runs on `main`.
- Use supported GitHub-hosted Ubuntu runners and a Python version matrix covering the actual target OS Python version and a maintained newer version. Pin third-party actions to verified full commit SHAs; use reproducible dependency constraints and cache downloads only where appropriate. Set explicit timeouts and default workflow permissions to `contents: read`.
- Run all automated checks without physical GPIO using the deterministic mock sensor. Keep target ARMv6 compatibility verification separate; a successful x86_64 CI run does not prove compatibility with the Raspberry Pi 1 B.

| Job | Required checks |
| --- | --- |
| `lint` | Ruff formatting and lint checks, Python compilation, ShellCheck for deployment scripts, actionlint for workflow syntax |
| `test` | pytest unit and integration tests across the Python matrix; collect coverage, enforce an initial 80% application-code coverage threshold and test critical failure paths explicitly |
| `browser` | Playwright Chromium tests with deterministic mock data; mobile and desktop layouts, settings, API failures, accessibility smoke checks and no external runtime network requests |
| `docs` | Validate local Markdown links and referenced assets, JSON examples, OpenAPI syntax, SVG files, README screenshots and license notices |
| `package` | Build and validate the Python distribution; test installation and startup in a clean Linux environment using the mock driver; check dependency compatibility constraints |
| `ci-required` | Stable aggregate status; always execute after all required jobs and fail unless every required job has succeeded (including every matrix variant) |

Use a unique, stable `ci-required` job/check name across workflows. The aggregate job must use an unconditional evaluation after dependencies (`if: always()`), with explicit checks of `needs` results; failures, cancellations and unexpected skips must not be interpreted as success. Do not mark required jobs `continue-on-error`. Configure branch protection against the exact status check name observed on GitHub after the first run. Upload test reports, coverage and browser screenshots/traces on failure (and deterministic documentation screenshot previews when useful), with short retention and no secrets. Do not commit generated screenshots from CI automatically; maintainers review and commit intended documentation updates through normal PRs.

Add `.github/dependabot.yml` for weekly Python and GitHub Actions dependency update proposals (and npm if browser-test tooling uses a lockfile). Dependency PRs follow the same checks and explicit maintainer opt-in; no unrestricted automatic dependency merges. Include a CI status badge in the README once the workflow is available.

### Repository settings and branch protection

After the initial CI workflow has run successfully and its check name is available, a repository administrator must configure and verify the following settings using the GitHub UI, GitHub CLI or authorized API:

| Setting | Required value |
| --- | --- |
| Default branch | `main` |
| Allow auto-merge | Enabled |
| Allow squash merging | Enabled; preferred and sole merge method for v1 |
| Allow merge commits / rebase merging | Disabled |
| Automatically delete head branches | Enabled |
| Require pull request before merging into `main` | Enabled |
| Require status checks to pass | Enabled; require `ci-required` from GitHub Actions |
| Require branches to be up to date before merging | Enabled |
| Required approving reviews | 0 initially for a solo-maintainer repository; increase if independent reviewers become available |
| Require conversation resolution | Enabled |
| Require linear history | Enabled |
| Force pushes / branch deletion on `main` | Disabled |
| Bypass branch protection | Disabled for routine work, including administrators where supported |

Use a single branch ruleset or classic protection rule, avoiding conflicting duplicate requirements. Do not require a merge queue for the personal repository. If a merge queue is adopted later, add `merge_group` to the required CI triggers before enabling it. Enable repository settings with an authenticated maintainer, for example after creation:

```bash
gh repo edit philipthamm/TankWhisperer --enable-auto-merge --enable-squash-merge --enable-merge-commit=false --enable-rebase-merge=false --delete-branch-on-merge
```

This command configures repository merge preferences only; it does not set branch protection. Configure and verify the protection rule separately. Record the procedure in `CONTRIBUTING.md`, including the exact observed required check name and how to inspect repository settings. Native auto-merge and protected branches are available on public GitHub Free repositories and eligible paid plans for private repositories. Confirm actual visibility, plan and permissions; do not change visibility without approval or claim protection is enabled when the API denies access. If native protections are unavailable, report the limitation and use explicit maintainer merges after CI until the owner selects a supported configuration.

### Automatic merge behavior

Use GitHub-native auto-merge rather than a privileged workflow that merges every incoming pull request. The repository owner or an authorized coding agent explicitly opts in for each intended, non-draft PR after checking its scope:

```bash
gh pr create --base main --title "Implement tank calibration" --body "Implement and test linear tank calibration."
gh pr merge --auto --squash
```

When merge requirements are already satisfied, the CLI may merge immediately; otherwise GitHub completes the squash merge once all required checks and other requirements pass. Do not use `--admin` or any protection bypass. If the branch is behind `main`, update it, rerun CI and resolve conflicts before merging. Do not use an elevated `pull_request_target` workflow to execute untrusted PR code. Do not automatically opt in external contributions or draft PRs. CI requires no personal access token or write access. Any future fully unattended auto-merge policy must be separately authorized and constrained to trusted actors and eligible changes.

Add the following development policy to `AGENTS.md`: work on a feature branch, create a PR, inspect CI, fix failures on that branch, request native squash auto-merge when authorized, and verify the final merge state. Do not push implementation changes directly to protected `main`, disable required checks, weaken tests to make CI pass, or report a merge before GitHub confirms it.

### CI and auto-merge acceptance checklist

- [x] Initial CI workflow runs successfully and the README badge points to it.
- [x] Repository merge settings and `main` protection are verified on GitHub; the actual required check name is recorded.
- [x] A test PR with auto-merge enabled and a deliberately failing required check remains unmerged; direct pushes to protected `main` are rejected for normal development identities.
- [x] Fix the failing test; verify CI reruns and the test PR automatically squash-merges after requirements pass, then confirm head-branch cleanup.
- [x] Verify an internal draft without auto-merge opt-in stays open after passing CI, and dependency PRs remain open without opt-in.
- [ ] Exercise the fork PR case with a separate contributor before release.
- [x] Verify canceled, failed and unexpectedly skipped required jobs cannot produce a successful aggregate check.
- [x] Verify a stale PR branch must be updated and checked again before merging.
- [ ] Document any permissions or platform limitations and retain real ARMv6 hardware acceptance as a separate pre-release requirement.

GitHub documentation: [Repository auto-merge settings](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-auto-merge-for-pull-requests-in-your-repository), [Automatically merging a pull request](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/automatically-merging-a-pull-request), [Protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches), [Required status check troubleshooting](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks), [GitHub CLI repo edit](https://cli.github.com/manual/gh_repo_edit), and [GitHub CLI pr merge](https://cli.github.com/manual/gh_pr_merge).
