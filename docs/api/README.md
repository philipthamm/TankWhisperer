# JSON REST API

The [OpenAPI document](openapi.yaml) describes the version 1 routes. Lengths are in millimeters, volumes in liters and timestamps in UTC. Public health reports whether the process is running and whether a valid current reading exists. Use an administrator session or a read-only bearer token for measurements and history. Explicitly enabling trusted-LAN reads also grants those GET requests. Configuration, diagnostics and manual acquisitions require the administrator session by default. The optional [passwordless LAN settings mode](../installation.md#passwordless-lan-settings) also permits configuration and manual acquisitions on the specified hosts. Mutations always require the matching CSRF header.

Live View requests a single echo at a time through `POST /api/v1/live` with settings access and a CSRF token. Multiple clients share the latest short-lived result. Use the sample ID to discard duplicates. Live samples do not update the current tank measurement or history.

A failed cycle takes precedence over age expiry and preserves the previous compatible sample as last-known data. Age expiry changes a successful state to `stale` after twice the current interval plus 20 seconds. A missing calibration reports `not_configured`, while an unreadable configuration with no usable backup reports `hardware_error`. An accepted settings update invalidates the current snapshot until a fresh cycle completes. `test_distance_mm` can show an uncalibrated but physically valid distance. A failed burst exposes rejected counts and its reason. Successful readings use `ok` or `demo`.

History queries accept Unix-second boundaries and optional row cursors. The default window is seven days. The maximum query span is 366 days. Request `mode=chart` for time-bucketed results. CSV includes up to 10,000 rows per request, and the HTTP `Link` header advertises the next page when more data exists. The history page links to CSV for the selected range. Open the `Link` target with the same credentials to download the next page, or query smaller ranges.

## Tank events

`GET /api/v1/events` uses the same time range and ID cursor as history. Each event includes `id`, `epoch` (UTC Unix seconds), `kind`, `reason`, `before_liters`, `after_liters`, and `config_revision`. The two levels can be null when no reliable reading is available. Event kinds are `leak_suspected`, `refill_suspected`, `refill_confirmed` and `sensor_fault`. Consumers can store the last processed ID and request later events with `after`.
