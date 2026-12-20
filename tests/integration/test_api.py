import copy
import re
from concurrent.futures import ThreadPoolExecutor

import pytest

from tankwhisperer.app import create_app
from tankwhisperer.auth import credentials, provision
from tankwhisperer.config import DEFAULT, ConfigStore
from tankwhisperer.events import TankEvent
from tankwhisperer.measurement import Monitor
from tankwhisperer.sensors.mock import MockSensor
from tankwhisperer.storage import History, utc

NOW = 1797520000


@pytest.fixture
def fixture(tmp_path):
    path = tmp_path / "credentials.json"
    password = provision(path)
    assert provision(path) is None
    keys = credentials(path)
    monitor = Monitor(
        ConfigStore(tmp_path / "config.json"),
        History(tmp_path / "history.sqlite"),
        MockSensor,
        wall=lambda: NOW,
    )
    app = create_app(monitor, keys)
    return monitor, app, password, keys["read_token"]


def sign_in(client, password):
    response = client.get("/login")
    csrf = re.search(rb'name="csrf" value="([^"]+)', response.data).group(1).decode()
    response = client.post("/login", data={"password": password, "csrf": csrf})
    assert response.status_code == 303
    assert client.get("/").status_code == 200
    with client.session_transaction() as session:
        return {"X-CSRF-Token": session["csrf"]}


def test_read_write_access(fixture):
    monitor, app, password, token = fixture
    client = app.test_client()
    assert client.get("/").status_code == 302
    assert client.get("/live").status_code == 302
    assert (
        client.post(
            "/api/v1/live", headers={"Authorization": "Bearer " + token}
        ).status_code
        == 401
    )
    assert client.get("/api/v1/health").status_code == 503
    assert client.get("/api/v1/measurement").status_code == 401
    assert (
        client.get(
            "/api/v1/measurement", headers={"Authorization": "Bearer " + token}
        ).json["status"]
        == "not_configured"
    )
    assert (
        client.get(
            "/api/v1/config", headers={"Authorization": "Bearer " + token}
        ).status_code
        == 401
    )
    assert client.post("/login", data={"password": password}).status_code == 403
    headers = sign_in(client, password)
    assert client.get("/").status_code == 200
    assert client.get("/settings").status_code == 200
    assert client.get("/history").status_code == 200
    assert client.get("/diagnostics").status_code == 200
    assert client.put("/api/v1/config", json=DEFAULT).status_code == 403
    assert (
        client.put(
            "/api/v1/config",
            json=DEFAULT,
            headers={**headers, "Origin": "https://other.invalid"},
        ).status_code
        == 403
    )
    assert (
        client.put(
            "/api/v1/config", data="{", content_type="application/json", headers=headers
        ).status_code
        == 400
    )
    assert client.put("/api/v1/config", data="{}", headers=headers).status_code == 400
    assert client.put("/api/v1/config", json={}, headers=headers).status_code == 422
    assert (
        client.put(
            "/api/v1/config", json=DEFAULT, headers={**headers, "If-Match": "x"}
        ).status_code
        == 400
    )
    assert (
        client.put(
            "/api/v1/config", json=DEFAULT, headers={**headers, "If-Match": "5"}
        ).status_code
        == 409
    )
    updated = copy.deepcopy(DEFAULT)
    updated["access"]["lan_read"] = True
    assert (
        client.put("/api/v1/config", json=updated, headers=headers).json[
            "config_revision"
        ]
        == 1
    )
    assert "secret" not in str(client.get("/api/v1/config").json)
    assert client.post("/api/v1/measure", headers=headers).status_code == 202
    assert client.post("/api/v1/measure", headers=headers).status_code == 429
    assert "clock_sync" in client.get("/api/v1/diagnostics").json
    assert client.post("/logout").status_code == 403
    assert (
        client.post("/logout", data={"csrf": headers["X-CSRF-Token"]}).status_code
        == 303
    )
    assert client.get("/api/v1/config").status_code == 401
    assert client.get("/api/v1/measurement").status_code == 200
    assert client.get("/api/v1/unknown").json["error"]["code"] == "http_error"


def test_rate_limit(fixture):
    _, app, _, _ = fixture
    client = app.test_client()
    csrf = (
        re.search(rb'name="csrf" value="([^"]+)', client.get("/login").data)
        .group(1)
        .decode()
    )
    for _ in range(8):
        assert (
            client.post("/login", data={"password": "wrong", "csrf": csrf}).status_code
            == 401
        )
    assert (
        client.post("/login", data={"password": "wrong", "csrf": csrf}).status_code
        == 429
    )


def test_history_and_pagination(fixture):
    monitor, app, _, token = fixture
    sample = {
        "measured_at": utc(NOW),
        "distance_mm": 750,
        "liquid_height_mm": 750,
        "fill_percent": 62.5,
        "volume_liters": 1875,
        "valid_samples": 7,
        "total_samples": 7,
        "clamped": False,
        "config_revision": 5,
        "interval_seconds": 300,
        "dispersion_mm": 8,
    }
    monitor.history.add(NOW - 400 * 86400, sample, 365)
    for count in range(3):
        monitor.history.add(NOW - count * 300, sample, 365)
    assert len(monitor.history.rows(0, NOW, 10)) == 3
    client = app.test_client()
    auth = {"Authorization": f"Bearer {token}"}
    result = client.get("/api/v1/history?limit=1", headers=auth).json
    assert result["samples"][0]["config_revision"] == 5
    after = result["next_after"]
    assert (
        len(client.get(f"/api/v1/history?after={after}", headers=auth).json["samples"])
        == 2
    )
    assert len(client.get("/api/v1/history?mode=chart", headers=auth).json["samples"])
    chart = client.get(
        f"/api/v1/history?mode=chart&from={NOW - 600}&to={NOW}&limit=2", headers=auth
    ).json["samples"]
    assert len(chart) == 2 and chart[-1]["epoch"] == NOW
    assert client.get("/api/v1/history?limit=5000", headers=auth).status_code == 422
    assert client.get("/api/v1/history.csv?from=nan", headers=auth).status_code == 422
    csv = client.get("/api/v1/history.csv", headers=auth)
    assert csv.mimetype == "text/csv" and b"1875.0" in csv.data
    monitor.history.path.unlink()
    monitor.history.path.mkdir()
    assert client.get("/api/v1/history", headers=auth).status_code == 503
    assert client.get("/api/v1/history.csv", headers=auth).status_code == 503


def test_concurrent_reads_do_not_trigger_sensor(fixture):
    monitor, app, _, token = fixture

    def read(_):
        with app.test_client() as client:
            return client.get(
                "/api/v1/measurement", headers={"Authorization": f"Bearer {token}"}
            ).json

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(read, range(50)))
    assert all(result["last_attempt_at"] is None for result in results)
    assert monitor.snapshot.last_attempt_at is None


def test_read_token_requires_bearer_scheme(fixture):
    _, app, _, token = fixture
    client = app.test_client()
    for header in [f"Basic {token}", f"Token {token}"]:
        assert (
            client.get(
                "/api/v1/measurement", headers={"Authorization": header}
            ).status_code
            == 401
        )


def test_passwordless_settings_require_trusted_host_and_csrf(fixture):
    monitor, existing, _, _ = fixture
    keys = {
        "session_secret": existing.config["SECRET_KEY"],
        "password_hash": existing.config["PASSWORD_HASH"],
        "read_token": existing.config["READ_TOKEN"],
    }
    app = create_app(monitor, keys, passwordless_settings_hosts=["localhost"])
    client = app.test_client()
    assert client.get("/settings", headers={"Host": "other.invalid"}).status_code == 400
    page = client.get("/settings")
    assert page.status_code == 200 and b'href="/settings"' in page.data
    assert client.get("/live").status_code == 200
    config_path = "/api/v1/config"
    start = client.get(config_path).json
    updated = start["config"]
    updated["tank"]["name"] = "Workshop tank"
    assert client.put(config_path, json=updated).status_code == 403
    with client.session_transaction() as browser_session:
        assert "admin" not in browser_session
        token = browser_session["csrf"]
    headers = {"X-CSRF-Token": token, "Origin": "http://localhost"}
    assert client.get("/api/v1/measurement").status_code == 401
    assert client.get("/api/v1/measurement", headers=headers).status_code == 200
    assert (
        client.put(
            config_path,
            json=updated,
            headers={**headers, "Origin": "http://other.invalid"},
        ).status_code
        == 403
    )
    saved = client.put(config_path, json=updated, headers=headers)
    assert saved.status_code == 200
    assert saved.json["config"]["tank"]["name"] == "Workshop tank"
    assert client.post("/api/v1/measure").status_code == 403
    assert client.post("/api/v1/measure", headers=headers).status_code == 202
    assert client.post("/api/v1/live").status_code == 403
    assert client.post("/api/v1/live", headers=headers).json == {"reading": None}
    assert client.get("/api/v1/diagnostics").status_code == 401


def test_tank_events_are_protected_and_paginated(fixture):
    monitor, app, _, token = fixture
    client = app.test_client()
    assert client.get("/api/v1/events").status_code == 401
    auth = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/events", headers=auth).json["events"] == []
    monitor.history.add_event(
        NOW - 10, TankEvent("leak_suspected", "sustained_rapid_drop", 3000, 2700), 2
    )
    monitor.history.add_event(NOW, TankEvent("sensor_fault", "sensor_timeout"), 2)
    first = client.get("/api/v1/events?limit=1", headers=auth).json
    assert first["events"][0]["before_liters"] == 3000
    assert first["events"][0]["kind"] == "leak_suspected"
    second = client.get(
        f"/api/v1/events?after={first['next_after']}", headers=auth
    ).json
    assert second["events"][0]["kind"] == "sensor_fault"
    assert second["next_after"] is None
