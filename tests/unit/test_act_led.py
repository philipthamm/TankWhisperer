import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/act-led.sh"


def test_led_switches_between_timer_and_three_pulse_network_warning(tmp_path):
    sysfs = tmp_path / "sys"
    led = sysfs / "class/leds/ACT"
    led.mkdir(parents=True)
    (led / "max_brightness").write_text("1\n")
    (led / "brightness").write_text("0\n")
    for interface, state in (("eth0", "up"), ("wlan0", "up"), ("other0", "down")):
        device = sysfs / "class/net" / interface
        (device / "device").mkdir(parents=True)
        (device / "operstate").write_text(state + "\n")

    script = tmp_path / "led"
    script.write_text(SCRIPT.read_text().replace("sysfs=/sys", f'sysfs="{sysfs}"'))
    (tmp_path / "1").write_text("2: wlan0 inet 192.0.2.10/24 scope global wlan0\n")
    (tmp_path / "2").write_text(
        "2: wlan0 inet6 2001:db8::10/64 scope global tentative\n"
        "3: other0 inet 192.0.2.11/24 scope global other0\n"
        "4: dummy0 inet 192.0.2.12/24 scope global dummy0\n"
    )
    (tmp_path / "3").write_text("5: eth0 inet6 2001:db8::20/64 scope global dynamic\n")
    (tmp_path / "ip").write_text(
        r"""#!/bin/sh
query=$(cat "$LED_TEST_DIR/queries" 2>/dev/null || echo 0)
query=$((query + 1))
echo "$query" > "$LED_TEST_DIR/queries"
cat "$LED_TEST_DIR/$query"
"""
    )
    (tmp_path / "sleep").write_text(
        r"""#!/bin/sh
printf '%s %s %s
' "$1" "$(cat "$LED_TEST_PATH/trigger")"     "$(cat "$LED_TEST_PATH/brightness")" >> "$LED_TEST_DIR/frames"
test "$(wc -l < "$LED_TEST_DIR/frames")" -lt 8
"""
    )
    for program in ("ip", "sleep"):
        (tmp_path / program).chmod(0o755)
    environment = os.environ | {
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "LED_TEST_DIR": str(tmp_path),
        "LED_TEST_PATH": str(led),
    }
    run = subprocess.run(["sh", script], env=environment, timeout=5, check=False)
    assert run.returncode == 1
    assert (tmp_path / "frames").read_text().splitlines() == [
        "2 timer 0",
        "0.1 none 1",
        "0.1 none 0",
        "0.1 none 1",
        "0.1 none 0",
        "0.1 none 1",
        "0.5 none 0",
        "2 timer 0",
    ]
    assert (led / "delay_on").read_text() == (led / "delay_off").read_text() == "500\n"
