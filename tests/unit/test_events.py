from tankwhisperer.events import EventDetector


def scan(sequence):
    detector = EventDetector(5200)
    events = []
    baseline = [(3025, 15, "ok"), (3035, 20, "ok"), (3020, 15, "ok")]
    for index, (volume, spread, status) in enumerate(baseline + sequence):
        event = detector.observe(index * 10, volume, spread, status)
        if event:
            events.append(event)
    return events


def readings(*levels):
    return [(level, 15, "ok") for level in levels]


def test_normal_noise_and_single_jump():
    assert scan(readings(3075, 2975, 3050, 3010)) == []
    events = scan(readings(2750, 3020, 3025))
    assert [(event.kind, event.reason) for event in events] == [
        ("sensor_fault", "brief_jump")
    ]


def test_sustained_drop_and_unexplained_rise():
    assert [event.kind for event in scan(readings(2840, 2720, 2660))] == [
        "leak_suspected"
    ]
    assert [event.kind for event in scan(readings(3500, 3495, 3505))] == [
        "sensor_fault"
    ]


def test_refill_requires_turbulence_and_a_settled_rise():
    waves = [(3350, 140, "ok"), (3600, 170, "ok"), (2720, 250, "ok")]
    assert [event.kind for event in scan(waves)] == ["refill_suspected"]
    events = scan(waves + readings(3740, 3745, 3750, 3745, 3751, 3740, 3745))
    assert [event.kind for event in events] == ["refill_suspected", "refill_confirmed"]
    assert events[-1].before_liters == 3025
    assert events[-1].after_liters == 3745


def test_missing_echo_is_deduplicated_until_recovery():
    missing = [(None, 0, "sensor_timeout")] * 5
    assert scan(missing[:1]) == []
    events = scan(missing + readings(3025, 3026, 3025) + missing)
    assert [event.reason for event in events] == ["sensor_timeout", "sensor_timeout"]
