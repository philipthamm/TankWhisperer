# Calibration

Use the [probe and tank diagram](hardware/tank-installation.svg) to locate the reference planes. From **Settings → Tank calibration**:

1. Request a measurement on a safe bench target. Check the observed distance and valid sample count. Increase the sample spacing if tests show interference between bursts.
2. Enter the probe-face distance to the chosen empty and full reference planes. You can measure the physical geometry without cycling the tank through empty or full.
3. Set the calibrated capacity in liters. For a rectangular tank with flat vertical walls, multiply its internal length, internal width and the vertical difference between the two planes in millimeters, and divide by 1,000,000.
4. Review the preview. If the full reference falls inside the blind zone, you can still save the actual distance. Valid readings are limited to the configured sensor range, so they will cover only part of the calibrated fill range. Set the estimated air temperature and interval, then save. A new measurement is required after a saved change.

Open **Live View** to position the probe or check the signal. The rolling 20-second graph shows the distance from the probe face for each valid echo, with gaps for missing or out-of-range echoes. The live fill level and volume use the saved tank calibration and update with each echo within the calibrated range, including the configured boundary tolerance. It starts when you open the page and pauses when you leave it or switch tabs. Live echoes are separate from the filtered measurements saved to history.

The settings diagram uses a shared millimeter scale from the probe face. The hatched area shows the configured blind zone, the colored lines show the draft full and empty references, and the dot marks the latest valid echo. Selecting a reference field emphasizes its line. Unsaved reference edits update the diagram immediately. The tank outline shows the sensor arrangement schematically.

For a 1,500 mm empty reference, 300 mm full reference and 3,000 L capacity, a 750 mm distance corresponds to a 750 mm depth, 62.5% fill and 1,875 L. Volume represents the usable amount above the chosen empty plane. The sound-speed calculation approximates air. Vapor composition, temperature gradients, foam and obstructions can affect the result.

![Desktop settings with live distance](screenshots/settings-desktop.png)

<img src="screenshots/settings-mobile.png" width="300" alt="Settings shown on a mobile browser in demo mode">
