import shutil
import socket
import subprocess
import time
from pathlib import Path

from . import __version__


def clock_sync(demo):
    if demo:
        return "demo"
    try:
        result = subprocess.run(
            ["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
            capture_output=True,
            text=True,
            timeout=1,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return {"yes": "synchronized", "no": "unsynchronized"}.get(
        result.stdout.strip(), "unknown"
    )


def addresses():
    try:
        return sorted(
            {
                entry[4][0]
                for entry in socket.getaddrinfo(socket.gethostname(), None)
                if not entry[4][0].startswith(("127.", "::1"))
            }
        )
    except OSError:
        return []


def details(monitor, chip):
    with monitor.condition:
        config, _ = monitor.settings()
        report = monitor.report()
        messages = list(monitor.messages)
        config_error = monitor.config_error
        storage_error = monitor.storage_error
    try:
        free = shutil.disk_usage(Path(monitor.history.path).parent).free
    except OSError:
        free = None
    return dict(
        report,
        version=__version__,
        uptime_seconds=int(time.monotonic() - monitor.started),
        sensor=config["sensor"],
        trigger_gpio_bcm=23,
        echo_gpio_bcm=24,
        gpio_chip=chip,
        ip_addresses=addresses(),
        clock_sync=clock_sync(monitor.demo),
        available_disk_bytes=free,
        recent_logs=messages,
        config_error=config_error,
        storage_error=storage_error,
    )
