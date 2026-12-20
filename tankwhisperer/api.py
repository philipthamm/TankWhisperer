import sqlite3

from flask import Blueprint, current_app, request
from werkzeug.exceptions import BadRequest

from .auth import allowed_read, allowed_settings, csrf, error, protected
from .config import ConfigError

api = Blueprint("api", __name__, url_prefix="/api/v1")


def monitor():
    return current_app.extensions["monitor"]


@api.get("/measurement")
@protected(lambda: allowed_read() or (allowed_settings() and csrf()))
def measurement():
    return monitor().report()


@api.get("/health")
def health():
    status = monitor().report()["status"]
    ready = status in ("ok", "demo")
    return {"running": True, "operational": ready}, 200 if ready else 503


@api.route("/config", methods=["GET", "PUT"])
@protected(allowed_settings)
def config():
    if request.method == "GET":
        values, revision = monitor().settings()
        return {"config": values, "config_revision": revision}
    if not request.is_json:
        return error(400, "invalid_json", "Send an application/json body.")
    try:
        values = request.get_json()
    except BadRequest:
        return error(400, "invalid_json", "Malformed JSON.")
    expected = request.headers.get("If-Match")
    if expected is not None and (
        not expected.isascii() or not expected.isdecimal() or len(expected) > 18
    ):
        return error(
            400, "invalid_revision", "If-Match must contain a configuration revision."
        )
    try:
        revision = monitor().change(
            values, int(expected) if expected is not None else None
        )
    except ConfigError as exc:
        return error(422, "validation", str(exc), exc.field)
    except OSError:
        return error(
            503, "configuration_unavailable", "Could not persist configuration."
        )
    if revision is None:
        return error(
            409, "revision_conflict", "Settings changed. Reload before saving."
        )
    return {"config": values, "config_revision": revision}


@api.post("/measure")
@protected(allowed_settings)
def measure():
    if not monitor().queue():
        body, status = error(429, "rate_limit", "Wait ten seconds between requests.")
        return body, status, {"Retry-After": "10"}
    return {"queued": True}, 202


@api.post("/live")
@protected(allowed_settings)
def live():
    return {"reading": monitor().request_live_reading()}


def history_bounds():
    end_default = int(monitor().wall())
    days = int(request.args.get("days", 7))
    start = int(request.args.get("from", end_default - days * 86400))
    end = int(request.args.get("to", end_default))
    after = int(request.args.get("after", 0))
    if not (
        0 <= start <= end <= 4_102_444_800
        and end - start <= 366 * 86400
        and 0 <= after < 2**63
    ):
        raise ValueError
    return start, end, after


@api.get("/events")
@protected(allowed_read)
def events():
    try:
        start, end, after = history_bounds()
        limit = int(request.args.get("limit", 100))
        if not 1 <= limit <= 1000:
            raise ValueError
    except ValueError:
        return error(
            422, "event_bounds", "Use a range of up to 366 days and a limit of 1–1000."
        )
    try:
        rows = monitor().history.events(start, end, after, limit + 1)
    except (OSError, sqlite3.Error):
        return error(503, "events_unavailable", "Tank event storage is unavailable.")
    return {
        "events": rows[:limit],
        "next_after": rows[limit - 1]["id"] if len(rows) > limit else None,
    }


@api.get("/history")
@protected(allowed_read)
def history():
    service = monitor()
    try:
        start, end, after = history_bounds()
        limit = int(request.args.get("limit", 300))
        mode = request.args.get("mode", "rows")
        if not 1 <= limit <= 1000 or mode not in ("rows", "chart"):
            raise ValueError
    except ValueError:
        return error(
            422,
            "history_bounds",
            "Use a range of up to 366 days and a limit of 1–1000.",
        )
    try:
        if mode == "chart":
            samples = service.history.chart(start, end, limit)
            for item in samples:
                del item["rank"]
            return {
                "samples": samples,
                "from": start,
                "to": end,
                "next_after": None,
            }
        samples = service.history.rows(start, end, limit + 1, after)
    except (OSError, sqlite3.Error):
        return error(503, "history_unavailable", "History storage is unavailable.")
    return {
        "samples": samples[:limit],
        "from": start,
        "to": end,
        "next_after": samples[limit - 1]["id"] if len(samples) > limit else None,
    }


@api.get("/history.csv")
@protected(allowed_read)
def csv_export():
    try:
        start, end, after = history_bounds()
    except ValueError:
        return error(422, "history_bounds", "Use a range of up to 366 days.")
    try:
        body, cursor = monitor().history.csv(start, end, after)
    except (OSError, sqlite3.Error):
        return error(503, "history_unavailable", "History storage is unavailable.")
    headers = {
        "Content-Type": "text/csv; charset=utf-8",
        "Content-Disposition": 'attachment; filename="tankwhisperer.csv"',
    }
    if cursor is not None:
        args = f"from={start}&to={end}&after={cursor}"
        headers["Link"] = f'</api/v1/history.csv?{args}>; rel="next"'
    return body, 200, headers


@api.get("/diagnostics")
@protected()
def diagnostics():
    from .diagnostics import details

    return details(monitor(), current_app.config["GPIO_CHIP"])
