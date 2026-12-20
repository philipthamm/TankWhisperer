import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import pytest
from playwright.sync_api import expect, sync_playwright

SCREENSHOTS = Path(os.environ.get("TANK_SCREENSHOTS", "artifacts/screenshots"))


@pytest.fixture
def serve(tmp_path):
    processes = []

    def start(state):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        root = tmp_path / state
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "tankwhisperer",
                "--demo",
                "--demo-state",
                state,
                "--demo-time",
                "1797520000",
                "--port",
                str(port),
                "--config-dir",
                str(root / "config"),
                "--data-dir",
                str(root / "data"),
            ]
        )
        processes.append(proc)
        for _ in range(160):
            try:
                with urlopen(base + "/api/v1/measurement", timeout=0.25) as response:
                    if b'"last_attempt_at":"' in response.read():
                        return base
            except (URLError, TimeoutError):
                if proc.poll() is not None:
                    break
            time.sleep(0.075)
        pytest.fail(f"Demo server did not start ({state}).")

    yield start
    for proc in processes:
        proc.terminate()
        proc.wait(timeout=15)


@pytest.fixture
def browser(request):
    with sync_playwright() as playwright:
        instance = playwright.chromium.launch()
        yield instance
        for index, context in enumerate(instance.contexts):
            if getattr(request.node, "call_failed", False):
                directory = Path("artifacts/browser-failures")
                directory.mkdir(parents=True, exist_ok=True)
                name = f"{request.node.name}-{index}"
                for page in context.pages:
                    page.screenshot(path=directory / f"{name}.png", timeout=2500)
                context.tracing.stop(path=directory / f"{name}.zip")
            else:
                context.tracing.stop()
        instance.close()


def capture(page, name):
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(
        path=SCREENSHOTS / f"{name}.png", full_page=True, animations="disabled"
    )


def open_page(browser, base, width, path="/", scheme="light"):
    context = browser.new_context(
        viewport={"width": width, "height": 900}, color_scheme=scheme
    )
    context.tracing.start(screenshots=True, snapshots=True)
    external = []
    context.route(
        "**/*",
        lambda route: (
            route.continue_()
            if route.request.url.startswith(base + "/")
            else (external.append(route.request.url), route.abort())
        ),
    )
    page = context.new_page()
    page.goto(base + path)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    return page, external


def test_live_view_starts_and_stops_with_navigation(browser, serve):
    base = serve("normal")
    page, external = open_page(browser, base, 320, "/settings")
    page.get_by_role("navigation").get_by_role("link", name="Live View").click()
    expect(page.locator("#live-status")).to_have_text("Receiving echoes")
    expect(page.locator("#live-value")).to_have_text(re.compile(r"7[45][0-9] mm"))
    expect(page.locator("#live-fill")).to_have_text(re.compile(r"62(\.\d)?%"))
    expect(page.locator("#live-volume")).to_have_text(re.compile(r"1,8[6-8][0-9] L"))
    expect(page.locator("#live-dot")).to_be_visible()
    expect(page.locator("#live-trace")).to_have_attribute("d", re.compile(r" L"))
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_role("link", name="Tank calibration").click()
    expect(page).to_have_url(base + "/settings#calibration")
    assert not external

    failure, external = open_page(browser, serve("sensor-error"), 390, "/live", "dark")
    expect(failure.locator("#live-status")).to_have_text("No echo")
    expect(failure.locator("#live-value")).to_have_text("—")
    expect(failure.locator("#live-fill")).to_have_text("—")
    expect(failure.locator("#live-volume")).to_have_text("—")
    expect(failure.locator("#live-dot")).to_be_hidden()
    assert not external


def test_screenshots_and_offline(browser, serve):
    base = serve("normal")
    for width, label in [(360, None), (390, "mobile"), (768, None), (1440, "desktop")]:
        page, external = open_page(browser, base, width)
        expect(page.locator("#volume")).to_have_text("1,875")
        expect(page.locator("#fill-summary")).to_contain_text("62.5%")
        expect(page.locator("#chart path")).to_have_count(1)
        assert page.locator("#chart path").get_attribute("d").count("M") >= 3
        page.keyboard.press("Tab")
        expect(page.get_by_text("Skip to content")).to_be_focused()
        page.evaluate("document.activeElement.blur()")
        if label:
            capture(page, f"dashboard-{label}")
        page.get_by_role("link", name="Settings").click()
        expect(page.get_by_label("Capacity")).to_have_value("3000")
        expect(page.locator("#live-distance")).to_contain_text("750 mm")
        expect(page.locator("#calibration-echo")).to_be_visible()
        expect(page.locator("#calibration-blind-distance")).to_have_text(
            "Blind zone: 0–250 mm"
        )
        expect(page.locator("#calibration-span")).to_have_text(
            "Reference span: 1,200 mm"
        )
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        markers = [
            page.locator(f"#calibration-{name}").get_attribute("transform")
            for name in ("full", "echo", "empty")
        ]
        heights = [float(transform.split()[-1].rstrip(")")) for transform in markers]
        full_y, echo_y, empty_y = heights
        assert (echo_y - full_y) / (empty_y - full_y) == pytest.approx(
            (750 - 300) / (1500 - 300)
        )
        if label:
            capture(page, f"settings-{label}")
        if width == 390:
            page.get_by_label("Full reference").focus()
            expect(page.locator("#calibration-full")).to_have_class(
                re.compile(r"\bis-editing\b")
            )
            page.locator("#calibration").scroll_into_view_if_needed()
            page.locator("#calibration").screenshot(
                path=SCREENSHOTS / "calibration-mobile.png"
            )
        assert not external
    page, external = open_page(browser, base, 1440, "/history")
    expect(page.locator("#chart path")).to_have_count(1)
    page.get_by_label("Units").select_option("fill_percent")
    expect(page.locator("#chart")).to_contain_text("%")
    page.get_by_label("Units").select_option("volume_liters")
    expect(page.locator("#chart")).to_contain_text(" L")
    capture(page, "history-desktop")
    page.goto(base + "/diagnostics")
    expect(page.get_by_text("Clock synchronization")).to_be_visible()
    capture(page, "diagnostics-desktop")
    assert not external


def test_states_and_validation(browser, serve):
    for state, target in [
        ("first-run", "Calibrate your tank"),
        ("sensor-error", "Sensor timeout"),
    ]:
        base = serve(state)
        page, external = open_page(browser, base, 390)
        expect(page.get_by_text(target)).to_be_visible()
        expect(page.locator("#volume")).to_have_text("—")
        capture(page, state)
        page.goto(base + "/settings")
        expect(page.get_by_role("button", name="Save settings")).to_be_enabled()
        if state == "first-run":
            expect(page.locator("#calibration-full")).to_be_hidden()
            expect(page.locator("#calibration-empty")).to_be_hidden()
            expect(page.locator("#calibration-echo")).to_be_visible()
        else:
            expect(page.locator("#live-distance")).to_contain_text("No valid echo")
            expect(page.locator("#calibration-echo")).to_be_hidden()
        assert not external
    base = serve("normal")
    page, _ = open_page(browser, base, 360, "/settings", "dark")
    full_input = page.get_by_label("Full reference")
    full_marker = page.locator("#calibration-full")
    empty_marker = page.locator("#calibration-empty")
    expect(full_input).to_have_value("300")
    full_transform = full_marker.get_attribute("transform")
    full_input.fill("400")
    expect(full_marker).to_have_class(re.compile(r"\bis-editing\b"))
    expect(full_marker).not_to_have_attribute("transform", full_transform)
    expect(page.locator("#calibration-span")).to_have_text("Reference span: 1,100 mm")
    expect(
        page.locator(".reference-field[data-reference=full] .reference-draft")
    ).to_be_visible()
    page.get_by_label("Empty reference").focus()
    expect(empty_marker).to_have_class(re.compile(r"\bis-editing\b"))
    expect(full_marker).not_to_have_class(re.compile(r"\bis-editing\b"))
    expect(
        page.locator(".reference-field[data-reference=full] .reference-draft")
    ).to_be_visible()
    full_input.fill("")
    expect(full_marker).to_be_hidden()
    full_input.fill("6000")
    page.get_by_role("button", name="Save settings").click()
    expect(page.get_by_role("alert")).to_contain_text("maximum sensor distance")
    expect(full_input).to_have_attribute("aria-invalid", "true")
    full_input.fill("0")
    expect(full_marker).to_be_visible()
    expect(page.locator("#preview")).to_contain_text("inside the sensor blind zone")
    page.get_by_role("button", name="Save settings").click()
    expect(page.get_by_role("alert")).to_have_text("Settings saved.")
    expect(
        page.locator(".reference-field[data-reference=full] .reference-draft")
    ).to_be_hidden()
    page.reload()
    expect(full_input).to_have_value("0")
    expect(page.locator("#preview")).to_contain_text("inside the sensor blind zone")
    page.get_by_role("button", name="Request reading").click()
    expect(page.locator("#preview")).to_contain_text("1,500 L · 50% full.")
    page.route("**/api/v1/measurement", lambda route: route.abort())
    page.goto(base)
    expect(
        page.get_by_role("status").filter(has_text="Device data unavailable")
    ).to_be_visible()
