from itertools import cycle


class MockSensor:
    def __init__(self, distance_mm=750, fail=False):
        self.distances = cycle(
            distance_mm + offset for offset in (-4, 3, 0, 2, -2, 4, -3)
        )
        self.fail = fail

    def pulse_seconds(self, timeout):
        if self.fail:
            raise TimeoutError("No echo.")
        pulse = next(self.distances) * 2 / (343.42 * 1000)
        if pulse >= timeout:
            raise TimeoutError("Echo exceeded deadline.")
        return pulse

    def close(self):
        pass
