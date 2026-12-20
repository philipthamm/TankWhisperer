"use strict";

const byId = (id) => document.getElementById(id);
const page = document.body.dataset.page;
const csrf = document.querySelector('meta[name="csrf-token"]').content;
const format = new Intl.NumberFormat("en", { maximumFractionDigits: 1 });
const number = (value, unit = "") => value == null ? "—" : format.format(value) + unit;
const date = (value) => value == null ? "—" : value.replace("T", " ").replace("Z", " UTC");
const statuses = {
  ok: "Online", demo: "Demo reading", not_configured: "Not configured",
  initializing: "Waiting for reading", sensor_timeout: "Sensor timeout", out_of_range: "Out of range",
  unstable: "Unstable signal", hardware_error: "Hardware or configuration error", stale: "Stale reading",
};

async function api(path, options = {}) {
  const response = await fetch("/api/v1/" + path, {
    ...options,
    headers: { "X-CSRF-Token": csrf, ...options.headers },
  });
  const result = await response.json();
  if (!response.ok) {
    const failure = new Error(result.error?.message || "The request could not be completed.");
    failure.field = result.error?.field;
    throw failure;
  }
  return result;
}

function notice(message = "") {
  const banner = byId("network");
  banner.hidden = !message;
  banner.textContent = message;
}

function quality(reading) {
  const q = reading.quality;
  return q.total_samples ? `${q.valid_samples} / ${q.total_samples} valid` : "No samples";
}

function dashboard(data) {
  byId("tank-name").textContent = data.tank_name;
  const state = byId("status");
  state.textContent = statuses[data.status] || data.status;
  state.classList.toggle("warning", data.stale || data.status === "not_configured");
  state.classList.toggle("error", ["sensor_timeout", "out_of_range", "unstable", "hardware_error"].includes(data.status) && !data.stale);
  byId("first-run").hidden = data.status !== "not_configured";
  byId("reading").hidden = data.status === "not_configured";
  byId("volume").textContent = number(data.volume_liters);
  byId("distance").textContent = number(data.distance_mm, " mm");
  byId("height").textContent = number(data.liquid_height_mm, " mm");
  byId("updated").textContent = date(data.measured_at);
  byId("fill-summary").textContent = data.fill_percent == null ? "Measurement unavailable" :
    `${number(data.fill_percent, "%")} full · ${number(data.capacity_liters, " L")} capacity`;
  const note = byId("reading-note");
  note.textContent = data.stale ? "Showing the last valid measurement." :
    data.quality.clamped ? "Reading adjusted to the calibrated boundary." : "";
  note.hidden = !note.textContent;
  const height = 143 * (data.fill_percent || 0) / 100;
  const fill = byId("tank-fill");
  const surface = byId("tank-surface");
  fill.setAttribute("y", 166 - height);
  fill.setAttribute("height", height);
  surface.setAttribute("transform", `translate(0 ${166 - height})`);
  surface.setAttribute("visibility", data.fill_percent == null ? "hidden" : "visible");
  byId("tank-title").textContent = data.fill_percent == null ? "Fill level unavailable" :
    `Tank fill ${number(data.fill_percent, "%")}`;
}

function svg(tag, attributes, label, parent = byId("chart")) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (label) node.textContent = label;
  parent.append(node);
}

let days = 7;
let chartRequest = 0;
async function chart() {
  const request = ++chartRequest;
  const note = byId("chart-note");
  try {
    const data = await api(`history?days=${days}&mode=chart&limit=360`);
    if (request !== chartRequest) return;
    const field = byId("chart-unit")?.value || "volume_liters";
    const unit = field === "volume_liters" ? " L" : "%";
    const plot = byId("chart");
    plot.replaceChildren();
    const points = data.samples;
    note.textContent = points.length ? "" : "No readings in this range.";
    note.hidden = points.length > 0;
    plot.hidden = !points.length;
    const revisionNote = byId("chart-revision");
    if (revisionNote) revisionNote.hidden = true;
    if (!points.length) return;
    const minValue = Math.min(...points.map((point) => point[field]));
    const maxValue = Math.max(...points.map((point) => point[field]));
    const step = Math.max(1, Math.ceil((maxValue - minValue) / 3));
    const top = field === "fill_percent" ? Math.min(100, Math.ceil(maxValue / step) * step) :
      Math.ceil(maxValue / step) * step;
    const bottom = Math.max(0, Math.min(Math.floor(minValue / step) * step, top - step * 3));
    const x = (time) => 70 + 549 * (time - data.from) / Math.max(1, data.to - data.from);
    const y = (value) => 176 - 155 * (value - bottom) / Math.max(1, top - bottom);
    for (let index = 0; index < 4; index++) {
      const value = bottom + index * (top - bottom) / 3;
      svg("line", { x1: 70, x2: 619, y1: y(value), y2: y(value), class: "chart-grid" });
      svg("text", { x: 65, y: y(value) + 5, "text-anchor": "end", class: "chart-label" }, number(value, unit));
    }
    const labelFormat = new Intl.DateTimeFormat("en", {
      timeZone: "UTC", month: "short", day: "numeric", ...(days === 1 ? { hour: "numeric" } : {}),
    });
    for (const fraction of [0, .5, 1]) {
      const time = data.from + (data.to - data.from) * fraction;
      svg("text", { x: x(time), y: 207, "text-anchor": ["start", "middle", "end"][fraction * 2],
        class: "chart-label" }, labelFormat.format(new Date(time * 1000)));
    }
    let previous;
    let path = "";
    for (const point of points) {
      const revised = previous && previous.config_revision !== point.config_revision;
      const gap = previous && point.epoch - previous.epoch >
        Math.max(previous.interval_seconds * 1.8, (data.to - data.from) / 360 * 1.5);
      const px = x(point.epoch);
      const py = y(point[field]);
      if (revised) {
        svg("line", { x1: px, x2: px, y1: 21, y2: 176, class: "chart-revision" });
        if (revisionNote) revisionNote.hidden = false;
      }
      path += `${!previous || revised || gap ? "M" : "L"}${px} ${py} `;
      if (!previous || revised || gap || point === points.at(-1)) {
        svg("circle", { cx: px, cy: py, r: 2.8, class: "chart-dot" });
      }
      previous = point;
    }
    svg("path", { d: path, class: "chart-line" });
    if (byId("csv")) byId("csv").href = `/api/v1/history.csv?from=${data.from}&to=${data.to}`;
  } catch (failure) {
    if (request !== chartRequest) return;
    note.hidden = false;
    note.textContent = failure.message;
  }
}

const form = byId("settings-form");
let revision;
let saved;
let latest;
let dirty = false;
function fields() {
  return [...form.elements].filter((input) => input.name.includes("."));
}

function formValue() {
  const result = { schema_version: 1 };
  for (const input of fields()) {
    const [section, key] = input.name.split(".");
    const value = input.type === "checkbox" ? input.checked :
      input.type === "number" ? input.value === "" ? null : input.valueAsNumber : input.value;
    (result[section] ||= {})[key] = value;
  }
  return result;
}

function setFields(values) {
  for (const input of fields()) {
    const [section, key] = input.name.split(".");
    if (input.type === "checkbox") input.checked = values[section][key];
    else input.value = values[section][key] ?? "";
  }
}

const references = ["full", "empty"];
const probeFaceY = 92;
const scaleBottomY = 308;

function distanceForDiagram(value) {
  return Number.isFinite(value) && value >= 0 && value <= 8000 ? value : null;
}

function calibrationDiagram(tank, sensor) {
  const full = distanceForDiagram(tank.full_distance_mm);
  const empty = distanceForDiagram(tank.empty_distance_mm);
  const blind = distanceForDiagram(sensor.min_distance_mm);
  const echo = distanceForDiagram(latest?.test_distance_mm);
  const span = byId("calibration-span");
  span.hidden = full == null || empty == null || empty <= full;
  span.textContent = span.hidden ? "" : `Reference span: ${number(empty - full, " mm")}`;

  const deepest = Math.max(500, full, empty, blind, echo,
    distanceForDiagram(saved?.tank.empty_distance_mm));
  const magnitude = 10 ** Math.floor(Math.log10(deepest / 4));
  const step = [1, 2, 2.5, 5, 10].find((factor) => factor * magnitude >= deepest / 4) * magnitude;
  const scale = Math.ceil(deepest / step) * step;
  const position = (distance) => probeFaceY + (scaleBottomY - probeFaceY) * distance / scale;
  const ruler = byId("calibration-ruler");
  if (ruler.dataset.scale !== String(scale) || ruler.dataset.step !== String(step)) {
    ruler.dataset.scale = scale;
    ruler.dataset.step = step;
    ruler.replaceChildren();
    for (let distance = 0; distance <= scale; distance += step) {
      const y = position(distance);
      svg("path", { d: `M45 ${y}h9` }, "", ruler);
      svg("text", { x: 41, y: y + 4 }, String(distance), ruler);
    }
  }

  const blindZone = byId("calibration-blind-zone");
  blindZone.toggleAttribute("hidden", blind == null);
  blindZone.setAttribute("height", position(blind) - probeFaceY);
  const blindDistance = byId("calibration-blind-distance");
  blindDistance.hidden = blind == null;
  blindDistance.textContent = blind == null ? "" : `Blind zone: 0–${number(blind, " mm")}`;

  for (const [reference, x, distance] of [["full", 320, full], ["empty", 369, empty]]) {
    const marker = byId(`calibration-${reference}`);
    const dimension = byId(`calibration-${reference}-dimension`);
    const y = position(distance);
    marker.toggleAttribute("hidden", distance == null);
    dimension.toggleAttribute("hidden", distance == null);
    marker.setAttribute("transform", `translate(0 ${y})`);
    marker.querySelector(".reference-ticks").setAttribute("d", `M287 0H${x}`);
    dimension.setAttribute("d", `M${x - 5} ${probeFaceY}h10 M${x} ${probeFaceY}V${y}`);
    const draft = form.querySelector(`.reference-field[data-reference="${reference}"] .reference-draft`);
    draft.hidden = !saved || tank[`${reference}_distance_mm`] === saved.tank[`${reference}_distance_mm`];
  }

  const point = byId("calibration-echo");
  point.toggleAttribute("hidden", echo == null);
  point.setAttribute("transform", `translate(0 ${position(echo)})`);
  byId("calibration-description").textContent =
    `Distances from the probe face. Full: ${number(full, " mm")}. Empty: ${number(empty, " mm")}. ` +
    `Blind zone: ${number(blind, " mm")}. Latest echo: ${number(echo, " mm")}.`;
}

function markReference(input) {
  const active = input.closest(".reference-field")?.dataset.reference;
  for (const reference of references) {
    for (const marker of byId("calibration").querySelectorAll(`[data-reference="${reference}"]`)) {
      marker.classList.toggle("is-editing", reference === active);
    }
  }
}

function preview() {
  const { tank, sensor } = formValue();
  const full = distanceForDiagram(tank.full_distance_mm);
  const empty = distanceForDiagram(tank.empty_distance_mm);
  const minimum = distanceForDiagram(sensor.min_distance_mm);
  calibrationDiagram(tank, sensor);
  let message = "";
  if (full != null && minimum != null && full < minimum) {
    message = "Full reference is inside the sensor blind zone. You can save it, but the sensor cannot measure the full level. ";
  } else if (full != null && minimum != null && full - minimum < 50) {
    message = "Full reference is close to the sensor blind zone. Verify the margin on the bench. ";
  }
  if (full != null && empty != null && empty <= full) {
    message += "The empty reference must be farther from the probe than the full reference.";
  } else if (tank.capacity_liters > 0 && full != null && empty != null && latest?.test_distance_mm != null) {
    const fraction = (empty - latest.test_distance_mm) / (empty - full);
    message += fraction >= 0 && fraction <= 1 ?
      `Preview at current distance: ${number(tank.capacity_liters * fraction, " L")} · ${number(100 * fraction, "%")} full.` :
      "Current test distance is outside these references.";
  }
  byId("preview").textContent = message;
}

function settingsReading(data) {
  latest = data;
  byId("live-distance").textContent = data.test_distance_mm != null ?
    `Latest echo: ${number(data.test_distance_mm, " mm")} · ${quality(data)}` :
    data.last_attempt_at ? `No valid echo · ${quality(data)}` : "Waiting for a test reading.";
  preview();
}

async function setupSettings() {
  const error = byId("field-error");
  try {
    const response = await api("config");
    revision = response.config_revision;
    saved = response.config;
    setFields(saved);
    preview();
    byId("save-settings").disabled = false;
  } catch (failure) {
    error.textContent = failure.message;
    return;
  }
  form.addEventListener("input", () => { dirty = true; preview(); });
  form.addEventListener("focusin", (event) => markReference(event.target));
  form.addEventListener("focusout", (event) => markReference(event.relatedTarget || form));
  window.addEventListener("beforeunload", (event) => {
    if (dirty) { event.preventDefault(); event.returnValue = true; }
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    for (const input of fields()) input.removeAttribute("aria-invalid");
    error.textContent = "";
    byId("save-settings").disabled = true;
    try {
      const response = await api("config", {
        method: "PUT", headers: { "Content-Type": "application/json", "If-Match": String(revision) },
        body: JSON.stringify(formValue()),
      });
      revision = response.config_revision;
      saved = response.config;
      const current = formValue();
      dirty = fields().some((input) => {
        const [section, key] = input.name.split(".");
        return current[section][key] !== saved[section][key];
      });
      error.textContent = "Settings saved.";
      preview();
      await poll();
    } catch (failure) {
      const input = form.elements.namedItem(failure.field);
      if (input) {
        if (input.closest("details")) input.closest("details").open = true;
        input.setAttribute("aria-invalid", "true");
        input.focus();
      }
      error.textContent = failure.message;
    } finally {
      byId("save-settings").disabled = false;
    }
  });
  byId("export-config").addEventListener("click", () => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([JSON.stringify(saved, null, 2)], { type: "application/json" }));
    link.download = "tankwhisperer-config.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  });
  byId("import-button").addEventListener("click", () => byId("import-config").click());
  byId("import-config").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    try {
      if (file.size > 32768) throw new Error();
      const values = JSON.parse(await file.text());
      if (values.schema_version !== 1 || Object.keys(saved).length !== Object.keys(values).length) throw new Error();
      for (const key of ["tank", "sensor", "measurement", "history", "access"]) {
        if (Object.keys(values[key]).sort().join() !== Object.keys(saved[key]).sort().join()) throw new Error();
        for (const name of Object.keys(saved[key])) {
          const value = values[key][name];
          const input = form.elements.namedItem(`${key}.${name}`);
          if (input.type === "checkbox" && typeof value !== "boolean") throw new Error();
          if (input.type === "number" && !(Number.isFinite(value) || (key === "tank" && value === null))) throw new Error();
          if (name === "name" && typeof value !== "string") throw new Error();
        }
      }
      setFields(values);
      dirty = true;
      preview();
      error.textContent = "Review the imported settings and save to apply them.";
    } catch {
      error.textContent = "The file does not match configuration schema version 1.";
    }
    event.target.value = "";
  });
}

function diagnostics(data) {
  const rows = {
    Version: data.version, Status: statuses[data.status], Uptime: number(data.uptime_seconds, " s"),
    "Last successful measurement": date(data.measured_at), "Last attempt": date(data.last_attempt_at),
    "Test distance": number(data.test_distance_mm, " mm"), "Sample quality": quality(data),
    "Burst dispersion": number(data.quality.dispersion_mm, " mm"),
    "Rejected samples": Object.entries(data.quality.rejected).map(([name, count]) => `${statuses[name]} (${count})`).join(", ") || "—",
    "Error reason": statuses[data.quality.reason] || data.quality.reason || "—",
    "Sensor range": `${data.sensor.min_distance_mm}–${data.sensor.max_distance_mm} mm`,
    "GPIO": `TRIG BCM${data.trigger_gpio_bcm} · ECHO BCM${data.echo_gpio_bcm} · ${data.gpio_chip}`,
    "IP addresses": data.ip_addresses.join(", ") || location.hostname,
    "Clock synchronization": data.clock_sync,
    "Available disk": number(data.available_disk_bytes == null ? null : data.available_disk_bytes / 1048576, " MiB"),
    Configuration: data.config_error || "Readable", Storage: data.storage_error || "Available",
  };
  byId("diagnostic-values").replaceChildren(...Object.entries(rows).map(([term, value]) => {
    const row = document.createElement("div");
    const dt = document.createElement("dt");
    const dd = document.createElement("dd");
    dt.textContent = term;
    dd.textContent = value;
    row.append(dt, dd);
    return row;
  }));
  byId("logs").replaceChildren(...data.recent_logs.map((entry) => {
    const item = document.createElement("li");
    item.textContent = `${date(entry.time)} · ${entry.message}`;
    return item;
  }));
}

let polling = false;
async function poll() {
  if (document.hidden || polling) return;
  polling = true;
  try {
    if (page === "dashboard") dashboard(await api("measurement"));
    if (page === "settings") settingsReading(await api("measurement"));
    if (page === "diagnostics") diagnostics(await api("diagnostics"));
    notice();
  } catch {
    notice("Device data unavailable. Reconnecting…");
  } finally {
    polling = false;
  }
}

for (const button of document.querySelectorAll(".measure")) {
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      await api("measure", { method: "POST" });
      button.textContent = "Reading queued";
      setTimeout(poll, 1200);
    } catch (failure) {
      button.textContent = failure.message;
    } finally {
      setTimeout(() => { button.disabled = false; button.textContent = "Request reading"; }, 4000);
    }
  });
}
if (byId("chart")) {
  for (const button of document.querySelectorAll("[data-days]")) {
    button.addEventListener("click", () => {
      days = Number(button.dataset.days);
      document.querySelectorAll("[data-days]").forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
      chart();
    });
  }
  byId("chart-unit")?.addEventListener("change", chart);
  chart();
  setInterval(() => { if (!document.hidden) chart(); }, 60000);
}
if (form) setupSettings();
if (["dashboard", "settings", "diagnostics"].includes(page)) {
  poll();
  setInterval(poll, 20000);
  document.addEventListener("visibilitychange", poll);
}
