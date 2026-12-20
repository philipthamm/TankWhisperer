import argparse
import copy
import os
import signal
import time
from pathlib import Path

from waitress import create_server

from .app import create_app
from .auth import credentials, provision
from .config import DEFAULT, ConfigStore
from .measurement import Monitor
from .sensors.mock import MockSensor
from .sensors.ultrasonic import UltrasonicSensor
from .storage import History, utc


def seed_example(history, now):
    if history.rows(0, int(now), 1):
        return
    for step in range(168):
        epoch = now - (168 - step) * 3600
        if step in range(77, 82):
            continue
        volume = 2350 - step * 2.85 + (step % 19) * 1.7
        history.add(
            epoch,
            {
                "measured_at": utc(epoch),
                "distance_mm": round(1500 - volume * 0.4, 2),
                "liquid_height_mm": round(volume * 0.4, 2),
                "volume_liters": round(volume, 2),
                "fill_percent": round(volume / 30, 2),
                "valid_samples": 7,
                "total_samples": 7,
                "clamped": False,
                "config_revision": 1 if step < 55 else 2,
                "interval_seconds": 3600,
                "dispersion_mm": 8,
            },
            365,
        )


def arguments():
    parser = argparse.ArgumentParser(description="Run TankWhisperer.")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument(
        "--demo-state",
        choices=("normal", "first-run", "sensor-error"),
        default="normal",
    )
    parser.add_argument(
        "--demo-time", type=int, help="Fixed Unix timestamp for demo captures."
    )
    parser.add_argument("--config-dir", type=Path)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--bind")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--gpio-chip", default="/dev/gpiochip0")
    parser.add_argument("--secure-cookie", action="store_true")
    parser.add_argument("--trusted-proxy", help="Address of a trusted reverse proxy.")
    parser.add_argument("--init-credentials", action="store_true")
    args = parser.parse_args()
    args.bind = args.bind or ("127.0.0.1" if args.demo else "0.0.0.0")
    if args.demo and args.bind not in ("127.0.0.1", "::1"):
        parser.error("Demo mode requires a loopback address.")
    if not args.demo and (args.demo_time is not None or args.demo_state != "normal"):
        parser.error("Demo options require --demo.")
    if args.trusted_proxy == "*":
        parser.error("Provide a specific trusted proxy address.")
    return args


def main():
    args = arguments()
    os.umask(0o077)
    config_dir = args.config_dir or Path(
        f".demo/{args.demo_state}/config" if args.demo else "/etc/tankwhisperer"
    )
    data_dir = args.data_dir or Path(
        f".demo/{args.demo_state}/data" if args.demo else "/var/lib/tankwhisperer"
    )
    if args.demo:
        # Keep files separate even when a caller supplies live installation directories.
        config_dir = config_dir / "demo"
        data_dir = data_dir / "demo"
    credential_path = config_dir / "credentials.json"
    if args.init_credentials or args.demo:
        password = provision(credential_path)
        if args.init_credentials:
            print(
                f"Initial administrator password: {password}"
                if password
                else "Credentials already exist."
            )
            return
    keys = credentials(credential_path)
    store = ConfigStore(config_dir / "configuration.json")
    data_dir.mkdir(parents=True, exist_ok=True)
    history = History(data_dir / "history.sqlite")
    wall = time.time if args.demo_time is None else lambda: args.demo_time
    if args.demo and args.demo_state != "first-run" and not store.path.exists():
        config = copy.deepcopy(DEFAULT)
        config["tank"].update(
            name="Workshop tank",
            capacity_liters=3000,
            empty_distance_mm=1500,
            full_distance_mm=300,
        )
        store.save(config, 2)
        seed_example(history, wall())

    def sensor_factory():
        if args.demo:
            return MockSensor(fail=args.demo_state == "sensor-error")
        return UltrasonicSensor(args.gpio_chip)

    monitor = Monitor(
        store,
        history,
        sensor_factory,
        demo=args.demo,
        wall=wall,
        events_enabled=os.environ.get("TANK_MONITOR_EVENTS") == "1",
    )
    settings_hosts = [
        host.strip()
        for host in os.environ.get("TANK_PASSWORDLESS_SETTINGS_HOSTS", "").split(",")
        if host.strip()
    ]
    app = create_app(
        monitor,
        keys,
        args.gpio_chip,
        args.secure_cookie,
        passwordless_settings_hosts=settings_hosts,
    )
    proxy = {}
    if args.trusted_proxy:
        proxy = {
            "trusted_proxy": args.trusted_proxy,
            "trusted_proxy_headers": "x-forwarded-proto x-forwarded-host",
        }
    server = create_server(app, host=args.bind, port=args.port, threads=4, **proxy)

    def shutdown(_signum, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, shutdown)
    monitor.start()
    try:
        server.run()
    except KeyboardInterrupt:
        pass
    finally:
        monitor.close()
        server.close()


if __name__ == "__main__":
    main()
