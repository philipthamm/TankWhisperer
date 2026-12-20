from collections import deque
from dataclasses import dataclass
from statistics import median

EVENT_INTERVAL = 10
BASELINE_SECONDS = 120
FAULT_REARM = 3


@dataclass(frozen=True)
class TankEvent:
    kind: str
    reason: str
    before_liters: float | None = None
    after_liters: float | None = None


class EventDetector:
    def __init__(self, capacity):
        self.threshold = max(capacity * 0.03, min(150, capacity * 0.10))
        self.noise = self.threshold / 2
        self.baseline = deque()
        self.quiet = deque()
        self.reference = None
        self.last_high = None
        self.high_count = 0
        self.turbulent = False
        self.suspected_refill = False
        self.bad_count = 0
        self.healthy_count = 0
        self.fault_active = False
        self.episode_started = None

    def _reset_episode(self):
        self.reference = self.episode_started = self.last_high = None
        self.high_count = 0
        self.turbulent = self.suspected_refill = False
        self.quiet.clear()

    def _fault(self, reason, before=None, after=None):
        self.healthy_count = 0
        if not self.fault_active:
            self.fault_active = True
            return TankEvent("sensor_fault", reason, before, after)
        return None

    def _add_baseline(self, at, volume):
        if self.fault_active:
            self.healthy_count += 1
            if self.healthy_count >= FAULT_REARM:
                self.fault_active = False
        self.baseline.append((at, volume))

    def observe(self, at, volume, spread=0, status="ok"):
        # Keep a rolling reference so normal consumption is not treated as a leak.
        while self.baseline and self.baseline[0][0] < at - BASELINE_SECONDS:
            self.baseline.popleft()
        if volume is None:
            self.bad_count += 1
            self.healthy_count = 0
            self.quiet.clear()
            if self.bad_count >= 2:
                return self._fault(status, self.reference)
            return None

        noisy = spread >= self.noise
        self.bad_count = self.bad_count + 1 if noisy else 0
        if self.reference is None:
            if len(self.baseline) < 3:
                if noisy:
                    return self._fault("unstable_echo") if self.bad_count >= 2 else None
                self._add_baseline(at, volume)
                return None
            before = median(point[1] for point in list(self.baseline)[:3])
            if abs(volume - before) < self.threshold:
                if noisy:
                    return (
                        self._fault("unstable_echo", before, volume)
                        if self.bad_count >= 2
                        else None
                    )
                self._add_baseline(at, volume)
                return None
            self.reference = before
            self.episode_started = at

        before = self.reference
        delta = volume - before
        if abs(delta) <= self.noise and not noisy:
            event = self._fault("brief_jump", before, volume)
            self._reset_episode()
            self._add_baseline(at, volume)
            return event

        if delta >= self.threshold:
            self.high_count += 1
            self.turbulent |= noisy or (
                self.last_high is not None
                and abs(volume - self.last_high) >= self.noise
            )
            self.last_high = volume
        if noisy or abs(delta) < self.threshold:
            self.quiet.clear()
        else:
            if self.quiet:
                values = [point[1] for point in self.quiet]
                opposite_direction = (values[-1] > before) != (delta > 0)
                spread_too_large = (
                    max(*values, volume) - min(*values, volume) > self.noise
                )
                # A continuing rapid drop can be coherent even before it settles.
                if opposite_direction or (delta > 0 and spread_too_large):
                    self.quiet.clear()
            self.quiet.append((at, volume))

        if self.turbulent and self.high_count >= 2 and not self.suspected_refill:
            self.suspected_refill = True
            return TankEvent(
                "refill_suspected", "rising_turbulent_level", before, volume
            )

        if len(self.quiet) >= 3:
            duration = at - self.quiet[0][0]
            if (
                delta < 0
                and not self.suspected_refill
                and duration >= 2 * EVENT_INTERVAL
            ):
                return self._finish(
                    at, volume, "leak_suspected", "sustained_rapid_drop"
                )
            if delta > 0 and self.suspected_refill and duration >= 60:
                return self._finish(
                    at, volume, "refill_confirmed", "settled_higher_level"
                )
            if (
                delta > 0
                and not self.suspected_refill
                and duration >= 2 * EVENT_INTERVAL
            ):
                return self._finish(at, volume, "sensor_fault", "unexplained_rise")

        if self.suspected_refill and at - self.episode_started >= 3600:
            return self._finish(at, volume, "sensor_fault", "level_did_not_settle")
        if (
            not self.suspected_refill
            and at - self.episode_started >= 3 * BASELINE_SECONDS
        ):
            return self._finish(at, volume, "sensor_fault", "level_did_not_settle")
        if not self.suspected_refill and self.bad_count >= 2:
            return self._fault("unstable_echo", before, volume)
        return None

    def _finish(self, at, volume, kind, reason):
        before = self.reference
        self._reset_episode()
        self.baseline.clear()
        self.baseline.append((at, volume))
        if kind == "sensor_fault":
            return self._fault(reason, before, volume)
        return TankEvent(kind, reason, before, volume)
