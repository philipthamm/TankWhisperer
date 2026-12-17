import time
from datetime import timedelta

TRIGGER = 23
ECHO = 24


def capture(request, value, rising_type, timeout):
    if request.get_value(ECHO) == value.ACTIVE:
        raise TimeoutError("ECHO stuck high.")
    # Drain a single bounded batch. Older events are ignored by timestamp.
    if request.wait_edge_events(timedelta(0)):
        request.read_edge_events(max_events=64)
    started = time.monotonic_ns()
    deadline = started + int(timeout * 1_000_000_000)
    request.set_value(TRIGGER, value.ACTIVE)
    try:
        time.sleep(0.000020)
    finally:
        request.set_value(TRIGGER, value.INACTIVE)
    rising = None
    while (remaining := deadline - time.monotonic_ns()) > 0:
        if not request.wait_edge_events(timedelta(seconds=remaining / 1e9)):
            break
        for event in request.read_edge_events(max_events=64):
            stamp = event.timestamp_ns
            if not started <= stamp <= deadline:
                continue
            if event.event_type == rising_type:
                rising = stamp
            elif rising is not None and stamp > rising:
                return (stamp - rising) / 1e9
    raise TimeoutError("No complete ECHO pulse before deadline.")


class UltrasonicSensor:
    def __init__(self, chip):
        try:
            from gpiod import EdgeEvent, LineSettings, request_lines
            from gpiod.line import Direction, Edge, Value
        except ImportError as error:
            raise OSError("Install the libgpiod v2 Python bindings.") from error
        self.value = Value
        self.rising = EdgeEvent.Type.RISING_EDGE
        self.request = request_lines(
            chip,
            consumer="TankWhisperer",
            config={
                TRIGGER: LineSettings(
                    direction=Direction.OUTPUT, output_value=Value.INACTIVE
                ),
                ECHO: LineSettings(direction=Direction.INPUT, edge_detection=Edge.BOTH),
            },
        )

    def pulse_seconds(self, timeout):
        return capture(self.request, self.value, self.rising, timeout)

    def close(self):
        self.request.release()
