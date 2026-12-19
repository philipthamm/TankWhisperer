"use strict";

const plot = byId("live-chart");
const grid = byId("live-grid");
const trace = byId("live-trace");
const dot = byId("live-dot");
const readout = byId("live-value");
const fill = byId("live-fill");
const volume = byId("live-volume");
const levelNote = byId("live-level-note");
const indicator = byId("live-status");
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
const windowMs = 20000;
const staleMs = 2000;
const samples = [];
let lastReading;
let lastSampleAt = -Infinity;
let lastDrawAt = -Infinity;
let gridKey;
let frame;
let run;

function draw(now) {
  while (samples.length && samples[0].at < now - windowMs) samples.shift();
  const values = samples.flatMap(({ distance }) => distance == null ? [] : [distance]);
  const min = values.length ? Math.min(...values) : 0;
  const max = values.length ? Math.max(...values) : 0;
  const lower = Math.max(0, Math.floor((min - 35) / 25) * 25);
  const step = Math.max(25, Math.ceil((max + 35 - lower) / 100) * 25);
  const width = plot.clientWidth;
  const height = plot.clientHeight;
  const left = 56;
  const right = width - 12;
  const bottom = height - 23;
  const x = (at) => right - (now - at) * (right - left) / windowMs;
  const y = (distance) => bottom - (distance - lower) * (bottom - 14) / (4 * step);
  const key = [width, height, lower, step].join(",");
  if (key !== gridKey) {
    gridKey = key;
    grid.replaceChildren();
    for (let index = 0; index <= 4; index++) {
      const value = lower + index * step;
      const row = y(value);
      const column = left + index * (right - left) / 4;
      svg("line", { x1: left, y1: row, x2: right, y2: row, class: "chart-grid" }, null, grid);
      svg("line", { x1: column, y1: 14, x2: column, y2: bottom, class: "chart-grid" }, null, grid);
      svg("text", { x: left - 6, y: row + 4, "text-anchor": "end", class: "chart-label" }, number(value), grid);
      svg("text", { x: column, y: height - 5, "text-anchor": ["start", "middle", "middle", "middle", "end"][index], class: "chart-label" },
        index === 4 ? "Now" : `−${20 - index * 5} s`, grid);
    }
    svg("text", { x: left - 6, y: height - 5, "text-anchor": "end", class: "chart-label" }, "mm", grid);
  }
  let connected = false;
  let path = "";
  for (const sample of samples) {
    if (sample.distance == null) {
      connected = false;
      continue;
    }
    const position = `${x(sample.at).toFixed(1)} ${y(sample.distance).toFixed(1)}`;
    path += connected ? ` L${position}` : ` M${position} h0`;
    connected = true;
  }
  trace.setAttribute("d", path);
  const current = samples.at(-1);
  dot.toggleAttribute("hidden", !connected);
  if (connected) {
    dot.setAttribute("cx", x(current.at));
    dot.setAttribute("cy", y(current.distance));
  }
}

function animate(now) {
  if (now - lastDrawAt >= 32) {
    lastDrawAt = now;
    draw(now);
  }
  frame = requestAnimationFrame(animate);
}

function showReading(status, reading) {
  const label = {
    ok: "Receiving echoes",
    sensor_timeout: "No echo",
    out_of_range: "Echo outside sensor range",
    hardware_error: "Sensor unavailable",
    waiting: "Waiting for echo",
    disconnected: "Reconnecting",
    paused: "Paused",
  }[status] || "Sensor unavailable";
  if (indicator.textContent !== label) {
    indicator.textContent = label;
    indicator.classList.toggle("warning", status !== "ok");
  }
  readout.textContent = number(reading?.distance_mm, " mm");
  fill.textContent = number(reading?.fill_percent, "%");
  volume.textContent = number(reading?.volume_liters, " L");
  const reason = {
    not_configured: "Save a tank calibration to see the fill level.",
    out_of_range: "Echo outside the calibrated range.",
  }[reading?.level_status] || "";
  levelNote.hidden = !reason;
  levelNote.textContent = reason;
}

function gap(now) {
  if (samples.at(-1)?.distance != null) samples.push({ at: now, distance: null });
}

async function sample(session) {
  let delay = 250;
  try {
    const { reading } = await api("live", {
      method: "POST",
      signal: AbortSignal.any([session.controller.signal, AbortSignal.timeout(3500)]),
    });
    if (run !== session) return;
    const now = performance.now();
    if (reading && reading.sample_id !== lastReading) {
      if (now - lastSampleAt >= staleMs) gap(now);
      lastReading = reading.sample_id;
      lastSampleAt = now;
      samples.push({ at: now, distance: reading.distance_mm });
      showReading(reading.status, reading);
    } else if (now - lastSampleAt >= staleMs) {
      gap(now);
      showReading("waiting");
    }
  } catch {
    if (run !== session) return;
    gap(performance.now());
    showReading("disconnected");
    delay = 1000;
  }
  if (reducedMotion.matches) draw(performance.now());
  session.timer = setTimeout(() => sample(session), delay);
}

function pause() {
  if (!run) return;
  run.controller.abort();
  clearTimeout(run.timer);
  cancelAnimationFrame(frame);
  run = null;
  gap(performance.now());
  showReading("paused");
}

function resume() {
  if (run || document.hidden) return;
  showReading("waiting");
  run = { controller: new AbortController() };
  sample(run);
  if (!reducedMotion.matches) frame = requestAnimationFrame(animate);
}

new ResizeObserver(() => draw(performance.now())).observe(plot);
reducedMotion.addEventListener("change", () => {
  cancelAnimationFrame(frame);
  if (run && !reducedMotion.matches) frame = requestAnimationFrame(animate);
});
document.addEventListener("visibilitychange", () => document.hidden ? pause() : resume());
window.addEventListener("pagehide", pause);
window.addEventListener("pageshow", resume);
resume();
