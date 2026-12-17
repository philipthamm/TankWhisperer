# Hardware and safe bench setup

The target is the original Raspberry Pi Model B with a 26-pin header. The proposed sensor is a Walfront waterproof 5 V TRIG/ECHO module, possibly from the JSN-SR04T family. The exact PCB revision, signal levels, operating range and material compatibility are pending verification.

1. With power disconnected, identify the PCB revision and the pin labels from manufacturer documentation. Verify the ECHO output, TRIG threshold and pulse mode. Confirm that the module accepts a 3.3 V trigger or use an appropriate unidirectional buffer.
2. Assemble the common ground and the ECHO voltage divider, with R1 (1.0 kΩ, 1%) between ECHO and the GPIO node and R2 (1.5 kΩ, 1%) between that node and ground. Verify nominal 3.0 V at the GPIO node from a 5.0 V ECHO, or 3.15 V from 5.25 V, and verify worst-case levels. Never connect 5 V directly to a GPIO input.
3. Check orientation and continuity. Use a dry, flat bench target at known distances with no obstructions, moving the target from farther away toward the blind zone. Verify the actual range before entering calibration. The defaults are 250–4,500 mm.
4. Point the probe vertically at the surface and avoid braces, sidewalls, fill pipes, splashing, foam and narrow tubes in the beam. The full reference needs practical clearance beyond the actual blind zone.

| Pin | BCM | Connection |
| --- | --- | --- |
| 2 | 5 V | VCC |
| 6 | Ground | Module ground and R2 ground |
| 16 | 23 | TRIG |
| 18 | 24 | Divided ECHO |

- [Wiring SVG](wiring.svg) · [PNG](wiring.png)
- [26-pin header SVG](pi-header.svg) · [PNG](pi-header.png)
- [Conceptual tank cross-section SVG](tank-installation.svg) · [PNG](tank-installation.png)
- [Hardware acceptance record](validation.md)

The drawings are original diagrams. A bench photograph will be added after physical verification.

Heating oil deployment requires independent confirmation of probe material compatibility, vapor exposure and any hazardous-location or tank installation requirements. Consult the manufacturer and a qualified tank professional before installing in an oil tank. Keep electronics outside the tank and preserve ventilation, sealing and all safety equipment. If suitability is unknown, restrict testing to a safe bench or water setup.

References [Raspberry Pi hardware](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html), [original GPIO pinout](https://www.raspberrypi.com/news/pinout-for-gpio-connectors/), [Model B board layout](https://www.raspberrypi.org/app/uploads/2012/04/quick-start-guide-v2.pdf) and [libgpiod v2 Python line requests](https://libgpiod.readthedocs.io/en/v2.3/python_line_request.html).
