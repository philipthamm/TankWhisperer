import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/wifi-recover.sh"


@pytest.fixture
def recovery(tmp_path):
    sysfs = tmp_path / "sys"
    driver = sysfs / "bus/usb/drivers/rtl8192cu"
    adapter = sysfs / "bus/usb/devices/1-1.2"
    interface = adapter.with_name("1-1.2:1.0")
    runtime = tmp_path / "run"
    for folder in (driver, adapter, interface, runtime):
        folder.mkdir(parents=True)
    (interface / "driver").symlink_to(driver)
    (adapter / "idVendor").write_text("0bda\n")
    (adapter / "idProduct").write_text("8178\n")
    for action in ("bind", "unbind"):
        (driver / action).touch()

    uptime = tmp_path / "uptime"
    uptime.write_text("800.75 100.3\n")
    script = tmp_path / "recover"
    script.write_text(
        SCRIPT.read_text()
        .replace("sysfs=/sys", f'sysfs="{sysfs}"')
        .replace("uptime_path=/proc/uptime", f'uptime_path="{uptime}"')
    )
    nmcli = tmp_path / "nmcli"
    nmcli.write_text(
        r"""#!/bin/sh
case "$*" in
    *"radio wifi"*) printf '%s\n' "$TEST_RADIO" ;;
    *"device show"*) printf '%s\n' "$TEST_STATE" ;;
    *"connection up"*) printf '%s\n' "$*" >> "$TEST_ATTEMPTS"; exit 1 ;;
esac
"""
    )
    sleep = tmp_path / "sleep"
    sleep.write_text("#!/bin/sh\nexit 0\n")
    for command in (nmcli, sleep):
        command.chmod(0o755)
    attempts = tmp_path / "attempts"

    def run(state, radio="enabled"):
        env = os.environ | {
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "WIFI_INTERFACE": "wlan0",
            "WIFI_PROFILE": "profile-for-testing",
            "USB_INTERFACE": interface.name,
            "USB_VENDOR": "0bda",
            "USB_PRODUCT": "8178",
            "RUNTIME_DIRECTORY": str(runtime),
            "TEST_STATE": state,
            "TEST_RADIO": radio,
            "TEST_ATTEMPTS": str(attempts),
        }
        return subprocess.check_output(["sh", script], env=env, text=True, timeout=10)

    return run, runtime, driver, adapter, attempts


def test_retries_disconnected_profile_without_disturbing_healthy_wifi(recovery):
    run, runtime, driver, _, attempts = recovery
    assert run("100 (connected)") == ""
    assert not attempts.exists()
    assert "WLAN is offline" in run("30 (disconnected)")
    assert "connection up uuid profile-for-testing ifname wlan0" in attempts.read_text()
    assert (driver / "unbind").read_text() == ""
    assert "WLAN connection recovered" in run("100 (connected)")
    assert not (runtime / "down_since").exists()


def test_resets_only_the_configured_adapter_with_a_cooldown(recovery):
    run, runtime, driver, adapter, _ = recovery
    (runtime / "down_since").write_text("670\n")
    assert "Resetting" in run("30 (disconnected)")
    for action in ("unbind", "bind"):
        assert (driver / action).read_text() == "1-1.2:1.0"
    assert "Resetting" not in run("30 (disconnected)")
    (runtime / "last_reset").write_text("450\n")
    (adapter / "idProduct").write_text("0000\n")
    assert "unavailable for reset" in run("30 (disconnected)")


def test_disabling_the_radio_clears_the_recovery_state(recovery):
    run, runtime, driver, _, attempts = recovery
    (runtime / "down_since").write_text("670\n")
    (runtime / "last_reset").write_text("450\n")
    assert run("30 (disconnected)", "disabled") == ""
    assert not attempts.exists()
    assert (driver / "unbind").read_text() == ""
    assert not list(runtime.iterdir())
