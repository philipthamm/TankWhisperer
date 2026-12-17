from typing import Protocol


class Sensor(Protocol):
    def pulse_seconds(self, timeout: float) -> float: ...

    def close(self) -> None: ...
