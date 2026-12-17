from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class TankReading:
    liquid_height_mm: float
    volume_liters: float
    fill_percent: float
    clamped: bool


def calculate(distance, full, empty, capacity, tolerance=0):
    if not all(map(isfinite, (distance, full, empty, capacity, tolerance))):
        raise ValueError("Use finite values.")
    if not (0 <= full < empty and capacity > 0 and tolerance >= 0):
        raise ValueError("Invalid calibration.")
    if not full - tolerance <= distance <= empty + tolerance:
        raise ValueError("Outside calibrated range.")
    height = empty - min(empty, max(full, distance))
    fraction = height / (empty - full)
    return TankReading(
        height, capacity * fraction, 100 * fraction, not full <= distance <= empty
    )
