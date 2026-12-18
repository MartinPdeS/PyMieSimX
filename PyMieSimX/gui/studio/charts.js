// SVG coordinates and labels stay resolution independent. Only dense field maps
// use raster pixels, one per solver sample.
const ns = "http://www.w3.org/2000/svg";
const charts = new WeakMap();
let nextId = 0;
const palette = [
  "#377be9",
  "#e37925",
  "#099e91",
  "#aa67cf",
  "#d45274",
  "#998124",
];
export function samples(values) {
  if (!values) return [];
  if (Array.isArray(values)) return values.flat();
  if (ArrayBuffer.isView(values)) return values;
  const bytes = Uint8Array.from(atob(values.bdata), (c) => c.charCodeAt(0));
  const types = {
    f8: Float64Array,
    f4: Float32Array,
    i4: Int32Array,
    u4: Uint32Array,
    i2: Int16Array,
    u2: Uint16Array,
    i1: Int8Array,
    u1: Uint8Array,
  };
  return new types[values.dtype](bytes.buffer);
}
function element(parent, tag, attributes = {}, text) {
  const node = document.createElementNS(ns, tag);
  for (const [key, value] of Object.entries(attributes))
    node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  parent.append(node);
  return node;
}
function label(parent, x, y, text, attrs = {}) {
  return element(
    parent,
    "text",
    { x, y, "text-anchor": "middle", "dominant-baseline": "middle", ...attrs },
    text,
  );
}
function extent(values) {
  let lo = Infinity,
    hi = -Infinity;
  for (const v of values)
    if (Number.isFinite(v)) {
      lo = Math.min(lo, v);
      hi = Math.max(hi, v);
    }
  return hi < lo ? [0, 1] : [lo, hi];
}
const prefixes = "qryzafpnµm kMGTPEZYRQ";
function prefix(exponent) {
  return prefixes[10 + exponent / 3]?.trim();
}
function fmt(v, digits = 4, compact = true) {
  if (typeof v !== "number") return String(v ?? "");
  if (!Number.isFinite(v)) return "—";
  if (!v) return "0";
  const n = Number(v.toPrecision(digits));
  const exponent = 3 * Math.floor(Math.log10(Math.abs(n)) / 3);
  if (
    compact &&
    (Math.abs(n) < 0.01 || Math.abs(n) >= 1000) &&
    prefix(exponent)
  )
    return Number((n / 10 ** exponent).toPrecision(digits)) + prefix(exponent);
  return Math.abs(n) >= 1e5 || Math.abs(n) < 0.001
    ? n.toExponential().replace("e+", "e")
    : String(n);
}

// Select one unit for the entire axis. A prefix on m² is squared too.
export function displayScale(unit, magnitude) {
  const symbol = unit
    .replace(/micrometer|micrometre|μm/g, "µm")
    .replace(/nanometer|nanometre/g, "nm")
    .replace(/millimeter|millimetre/g, "mm")
    .replace(/meter|metre/g, "m")
    .replace(/watt/g, "W")
    .replace(/volt/g, "V")
    .replace(/\s*(?:\*\*|\^)\s*2\b/g, "²")
    .replace(/\s*\/\s*/g, "/")
    .replace(/^degree$/, "°")
    .replace(/^radian$/, "rad");
  const match = symbol.match(
    /^([qryzafpnµmkMGTPEZYRQ]?)(m²?|W|V²\/m²|V\/m|V|Hz)$/,
  );
  let label = match || ["°", "rad"].includes(symbol) ? symbol : unit,
    factor = 1;
  if (match && magnitude > 0 && Number.isFinite(magnitude)) {
    const power = match[2].includes("²") ? 2 : 1;
    const base = (prefixes.indexOf(match[1] || " ") - 10) * 3;
    // Prefer 0.02 µm² over 20000 nm² on narrow axes.
    const step =
      3 *
      Math.floor((Math.log10(magnitude) + (power === 2 ? 2 : 0)) / (3 * power));
    const next = prefix(base + step);
    if (next !== undefined) {
      label = next + match[2];
      factor = 10 ** (step * power);
    }
  }
  const compact = !unit || unit === "dimensionless";
  const tick = (v, digits) =>
    fmt(typeof v === "number" ? v / factor : v, digits, compact);
  return {
    label,
    tick,
    read: (v, digits) =>
      tick(v, digits) + (compact || typeof v !== "number" ? "" : " " + label),
  };
}
function ticks(low, high, count) {
  const step = (high - low) / Math.max(1, count),
    magnitude = 10 ** Math.floor(Math.log10(step));
  const delta =
    [1, 2, 2.5, 5, 10].find((v) => v * magnitude >= step) * magnitude;
  const start = Math.ceil(low / delta - 1e-10);
  return Array.from(
    {
      length: Math.min(
        100,
        Math.max(0, Math.floor(high / delta + 1e-10) - start + 1),
      ),
    },
    (_, i) => (start + i) * delta,
  );
}
function colors(trace, values) {
  const range = extent(values);
  const lo = trace.zmin ?? trace.cmin ?? range[0],
    hi = trace.zmax ?? trace.cmax ?? range[1];
  const canvas = document.createElement("canvas");
  canvas.width = 1024;
  canvas.height = 1;
  const ctx = canvas.getContext("2d"),
    gradient = ctx.createLinearGradient(0, 0, 1024, 0);
  const stops = trace.colorscale;
  for (const [p, color] of stops) gradient.addColorStop(p, color);
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, 1024, 1);
  const lut = ctx.getImageData(0, 0, 1024, 1).data;
  return {
    lo,
    hi,
    stops,
    lut,
    index: (v) =>
      4 *
      Math.max(
        0,
        Math.min(
          1023,
          Math.round((hi === lo ? 0.5 : (v - lo) / (hi - lo)) * 1023),
        ),
      ),
  };
}
function scaleBar(chart, trace, map) {
  chart.colorScale = displayScale(
    trace.colorbar?.title?.text ?? "",
    Math.max(Math.abs(map.lo), Math.abs(map.hi)),
  );
  if (trace.showscale === false) return 0;
  const { svg, w, h, font } = chart;
  const compact = w < 480,
    size = Math.min(font, compact ? 11 : 22);
  const right = compact ? 78 : Math.max(102, size * 6.6);
  const x = w - right + 6,
    y = h * 0.2,
    length = h * 0.61;
  const id = "scale" + nextId++;
  const gradient = element(svg, "linearGradient", {
    id,
    x1: 0,
    y1: 1,
    x2: 0,
    y2: 0,
  });
  for (const [offset, color] of map.stops)
    element(gradient, "stop", { offset, "stop-color": color });
  const group = element(svg, "g", { class: "color-scale", "font-size": size });
  element(group, "rect", {
    x,
    y,
    width: compact ? 8 : 13,
    height: length,
    fill: "url(#" + id + ")",
  });
  label(group, w - 6, y - 16, chart.colorScale.label, {
    "text-anchor": "end",
    "font-size": Math.min(size, compact ? 9 : 13),
  });
  for (let i = 0; i <= 4; i++)
    label(
      group,
      x + (compact ? 11 : 18),
      y + length * (1 - i / 4),
      chart.colorScale.tick(map.lo + ((map.hi - map.lo) * i) / 4, 3),
      { "text-anchor": "start" },
    );
  return right;
}
function button(parent, text, title, action) {
  const b = document.createElement("button");
  b.type = "button";
  b.title = title;
  b.setAttribute("aria-label", title);
  b.textContent = text;
  b.onclick = action;
  parent.append(b);
  return b;
}
class Chart {
  constructor(host) {
    this.host = host;
    host.classList.add("native-chart");
    this.resize = new ResizeObserver(() => this.draw());
    this.resize.observe(host);
  }
  async set(data, layout, options) {
    const reuse = data[0]?.type === "surface" ? this.surface?.renderer : null;
    this.surface?.dispose(Boolean(reuse));
    this.surface = null;
    this.layout = layout;
    this.font = layout.font?.size ?? 13;
    this.traces = data.map((raw, i) => {
      const trace = { ...raw };
      for (const { name, value, unit } of raw.parameters ?? []) {
        const scale = displayScale(unit || "", Math.abs(value));
        trace.name += " · " + name + " = " + scale.read(value, 7);
      }
      if (raw.type === "surface")
        trace.cols = raw.z.shape
          ? Number(raw.z.shape.split(",")[1])
          : raw.z[0].length;
      for (const key of [
        "x",
        "y",
        "z",
        "surfacecolor",
        "theta",
        "r",
        "customdata",
        "width",
      ])
        if (typeof raw[key] === "object") trace[key] = samples(raw[key]);
      trace.color =
        trace.line?.color ??
        (typeof trace.marker?.color === "string" ? trace.marker.color : null) ??
        layout.colorway?.[i] ??
        palette[i % palette.length];
      trace.key = trace.legendgroup || trace.name || String(i);
      return trace;
    });
    this.hidden = new Set();
    this.ranges = new Map();
    const first = this.traces[0],
      spatial = first?.type === "surface";
    this.host.replaceChildren();
    this.host.dataset.kind = first?.type ?? "scatter";
    this.host.style.background = options.background || "";
    this.host.style.color = options.ink || "";
    this.svg = element(this.host, "svg", {
      role: "img",
      "aria-label": options.title || first?.name || "Scientific plot",
    });
    this.toolbar = document.createElement("div");
    this.toolbar.className = "chart-tools";
    this.host.append(this.toolbar);
    button(this.toolbar, "+", "Zoom in", () => this.zoom(0.8));
    button(this.toolbar, "−", "Zoom out", () => this.zoom(1.25));
    button(this.toolbar, "↺", "Reset plot", () => this.reset());
    for (const format of ["SVG", "PNG"])
      button(this.toolbar, format, "Download " + format, () =>
        this.save(format),
      );
    this.cut = null;
    if (options.profile) {
      this.cut = button(
        this.toolbar,
        "Profile",
        "Inspect near-field cross-sections",
        () => {
          const active = this.cut.getAttribute("aria-pressed") !== "true";
          this.cut.setAttribute("aria-pressed", String(active));
          if (active)
            this.panels[0].select(
              this.w / 2 - (this.right || 0) / 2,
              this.h / 2,
            );
          else {
            this.svg.querySelector(".crosshair")?.remove();
            options.profile(null);
          }
        },
      );
      this.cut.setAttribute("aria-pressed", "false");
    }
    this.profile = options.profile;
    this.tip = document.createElement("output");
    this.tip.className = "plot-readout";
    this.tip.hidden = true;
    this.host.append(this.tip);
    this.legend = document.createElement("div");
    this.legend.className = "chart-legend";
    this.host.append(this.legend);
    const names = new Set();
    if (layout.showlegend !== false)
      for (const trace of this.traces) {
        if (
          !trace.name ||
          trace.showlegend === false ||
          trace.meta === "source-schematic" ||
          names.has(trace.key)
        )
          continue;
        names.add(trace.key);
        const b = button(
          this.legend,
          trace.name,
          "Toggle " + trace.name,
          () => {
            if (this.hidden.has(trace.key)) this.hidden.delete(trace.key);
            else this.hidden.add(trace.key);
            b.setAttribute("aria-pressed", String(!this.hidden.has(trace.key)));
            this.draw();
          },
        );
        b.style.setProperty("--series", trace.color);
        b.setAttribute("aria-pressed", "true");
      }
    if (!names.size) this.legend.hidden = true;
    this.legend.style.fontSize =
      Math.min(17, layout.legend?.font?.size ?? this.font) + "px";
    this.map = null;
    this.bitmap = null;
    if (spatial || first?.type === "heatmap")
      this.map = colors(first, first.surfacecolor ?? first.z);
    if (spatial) {
      const { Surface } = await import("./surface.js");
      this.surface = new Surface(this, options.orbit, reuse);
    }
    this.interact();
    this.draw();
  }
  reset() {
    this.ranges.clear();
    this.surface?.orbit.reset();
    this.draw();
  }
  zoom(factor, point) {
    if (this.surface) {
      this.surface.orbit.zoom(factor);
      return;
    }
    for (const panel of this.panels) {
      if (point && !panel.contains(...point)) continue;
      if (panel.polar) {
        panel.change(factor);
        continue;
      }
      const axes = panel.axes;
      for (const [i, axis] of axes.entries()) {
        if (axis.category) continue;
        const center = point
          ? axis.invert(point[i])
          : (axis.min + axis.max) / 2;
        this.ranges.set(axis.key, [
          center + (axis.min - center) * factor,
          center + (axis.max - center) * factor,
        ]);
      }
    }
    this.draw();
  }
  interact() {
    const node = this.svg;
    let drag;
    const position = (e) => {
      const box = node.getBoundingClientRect();
      return [e.clientX - box.left, e.clientY - box.top];
    };
    node.onwheel = (e) => {
      e.preventDefault();
      this.zoom(e.deltaY > 0 ? 1.12 : 1 / 1.12, position(e));
    };
    node.ondblclick = () => this.reset();
    node.onpointerdown = (e) => {
      const start = position(e),
        panel = this.panels.find((p) => p.contains(...start));
      if (!this.surface && (!panel || panel.polar)) return;
      if (this.cut?.getAttribute("aria-pressed") === "true") {
        panel.select(...start);
        return;
      }
      node.setPointerCapture(e.pointerId);
      drag = { start, panel };
      this.tip.hidden = true;
    };
    node.onpointerup = node.onpointercancel = () => {
      drag = null;
    };
    node.onpointerleave = () => (this.tip.hidden = true);
    node.onpointermove = (e) => {
      const point = position(e),
        [x, y] = point;
      if (drag) {
        if (this.surface) {
          this.surface.orbit.rotate(x - drag.start[0], y - drag.start[1]);
          drag.start = point;
        } else {
          drag.panel.axes.forEach((a, i) => {
            if (a.category) return;
            const delta = a.invert(drag.start[i]) - a.invert(point[i]);
            this.ranges.set(a.key, [a.min + delta, a.max + delta]);
          });
          this.draw();
        }
        return;
      }
      const text = this.surface
        ? this.surface.inspect(x, y)
        : this.panels.find((p) => p.contains(x, y))?.inspect(x, y);
      this.tip.hidden = !text;
      if (text) {
        this.tip.textContent = text;
        this.tip.style.left =
          Math.max(0, Math.min(x + 12, this.w - this.tip.offsetWidth - 5)) +
          "px";
        this.tip.style.top = Math.max(0, y - this.tip.offsetHeight - 10) + "px";
      }
    };
  }
  draw() {
    const { host, svg, traces, layout } = this;
    if (!host.clientWidth || !host.clientHeight || !svg) return;
    const w = (this.w = host.clientWidth),
      h = (this.h = host.clientHeight);
    svg.replaceChildren();
    svg.setAttribute("viewBox", "0 0 " + w + " " + h);
    this.ink = getComputedStyle(host).color;
    svg.setAttribute("fill", this.ink);
    svg.setAttribute("font-family", "system-ui, sans-serif");
    svg.setAttribute("font-size", this.font);
    this.panels = [];
    const first = traces[0];
    const right = (this.right = this.map ? scaleBar(this, first, this.map) : 0);
    if (first?.type === "surface") {
      this.surface?.draw(right);
      return;
    }
    if (!traces.length || traces.every((t) => !t.x?.length && !t.r?.length)) {
      label(svg, w / 2, h / 2, layout.annotations?.[0]?.text ?? "No data");
      return;
    }
    const panels = new Map();
    for (const t of traces) {
      const key = t.subplot ?? t.yaxis ?? (t.r ? "polar" : "y");
      if (!panels.has(key)) panels.set(key, []);
      panels.get(key).push(t);
    }
    const side = layout.grid?.columns === 2 && w > 535;
    const top = 30,
      bottom = this.legend.offsetHeight + 5;
    const width = side ? w / panels.size : w;
    const height = (h - top - bottom) / (side ? 1 : panels.size);
    let i = 0;
    for (const [key, series] of panels) {
      const box = {
        left: side ? i * width : 0,
        top: top + (side ? 0 : i * height),
        width: width - right,
        height,
      };
      if (key.startsWith("polar")) polar(this, key, series, box);
      else cartesian(this, key, series, box);
      i++;
    }
  }
  async save(format) {
    const svg = this.svg.cloneNode(true),
      w = this.w;
    const background =
      this.host.style.background ||
      getComputedStyle(this.host).getPropertyValue("--scene-paper").trim() ||
      getComputedStyle(this.host).getPropertyValue("--paper").trim();
    const rect = element(svg, "rect", {
      width: "100%",
      height: "100%",
      fill: background,
    });
    svg.prepend(rect);
    if (this.surface) {
      const bitmap = element(svg, "image", {
        width: w,
        height: this.h,
        href: this.surface.snapshot(),
      });
      rect.after(bitmap);
    }
    let y = this.h;
    for (const b of this.legend.children) {
      if (b.getAttribute("aria-pressed") === "false") continue;
      label(svg, 16, y, b.textContent, {
        fill: b.style.getPropertyValue("--series"),
        "text-anchor": "start",
      });
      y += this.font + 7;
    }
    svg.setAttribute("width", w);
    svg.setAttribute("height", y);
    svg.setAttribute("viewBox", "0 0 " + w + " " + y);
    const url = URL.createObjectURL(
      new Blob([new XMLSerializer().serializeToString(svg)], {
        type: "image/svg+xml",
      }),
    );
    const a = document.createElement("a");
    a.download =
      "PyMieSimX-" + (this.host.id || "plot") + "." + format.toLowerCase();
    a.href = url;
    if (format === "PNG") {
      const image = new Image();
      image.src = url;
      await image.decode();
      const canvas = document.createElement("canvas");
      canvas.width = w * 2;
      canvas.height = y * 2;
      canvas
        .getContext("2d")
        .drawImage(image, 0, 0, canvas.width, canvas.height);
      a.href = canvas.toDataURL();
    }
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
export async function renderChart(target, data, layout = {}, options = {}) {
  const host =
    typeof target === "string" ? document.getElementById(target) : target;
  if (!charts.has(host)) charts.set(host, new Chart(host));
  await charts.get(host).set(data, layout, options);
}
export function refreshCharts() {
  for (const el of document.querySelectorAll(".native-chart"))
    charts.get(el)?.draw();
}
function axis(chart, key, config, values, p0, p1, includeZero, bar) {
  const log = config.type === "log";
  const category =
    config.type === "category" ||
    values.some((v) => typeof v === "string" && !Number.isFinite(+v));
  const names = category ? [...new Set(values)] : [];
  const positions = new Map(names.map((name, i) => [name, i]));
  const to = (v) =>
    category
      ? positions.get(v)
      : v == null
        ? NaN
        : log
          ? v > 0
            ? Math.log10(v)
            : NaN
          : +v;
  let [min, max] = extent(values.map(to));
  if (includeZero && !log) {
    min = Math.min(0, min);
    max = Math.max(0, max);
  }
  if (category) {
    min = -0.5;
    max = names.length - 0.5;
  } else if (min === max) {
    const pad = Math.abs(min) * 0.1 || 1;
    min -= pad;
    max += pad;
  } else if (bar) {
    const pad = ((max - min) / Math.max(1, new Set(values).size - 1)) * 0.52;
    min -= pad;
    max += pad;
  } else if (!chart.map) {
    const pad = (max - min) * 0.045;
    if (!includeZero || min !== 0) min -= pad;
    if (max !== 0 || !includeZero) max += pad;
  }
  [min, max] = chart.ranges.get(key) ?? config.range ?? [min, max];
  const pixel = (v) => p0 + ((v - min) * (p1 - p0)) / (max - min);
  const pos = (v) => pixel(to(v));
  const invert = (p) => min + ((p - p0) * (max - min)) / (p1 - p0);
  const count = Math.max(
    2,
    Math.floor(
      Math.abs(p1 - p0) /
        (key.startsWith("x") ? Math.max(64, chart.font * 5) : chart.font * 2.7),
    ),
  );
  const marks = category
    ? names
        .map((_, i) => i)
        .filter((i) => i % Math.ceil(names.length / count) === 0)
    : log && max - min >= 2
      ? ticks(min, max, Math.min(count, Math.floor(max - min)))
      : ticks(min, max, count);
  const value = (v) => (category ? names[Math.round(v)] : log ? 10 ** v : v);
  const title = config.title?.text ?? "";
  const unit = title.match(/(?:\[([^\]]+)\]|\(([^()]+)\))$/);
  const original = unit?.[1] ?? unit?.[2] ?? "";
  const scale = displayScale(
    original,
    Math.max(Math.abs(value(min)), Math.abs(value(max))),
  );
  const caption = unit
    ? title.slice(0, unit.index) + unit[0].replace(original, scale.label)
    : title;
  return {
    min,
    max,
    key,
    category,
    pixel,
    pos,
    invert,
    marks,
    value,
    config,
    scale,
    caption,
  };
}
function cartesian(chart, key, series, box) {
  const { svg, layout, ink, font } = chart;
  const t = series[0],
    xKey = "x" + key.slice(1),
    yKey = key;
  const xc = layout["xaxis" + key.slice(1)] ?? {},
    yc = layout["yaxis" + key.slice(1)] ?? {};
  const horizontal = t.orientation === "h",
    bar = t.type === "bar",
    stack = layout.barmode === "stack";
  const small = box.width < 440,
    fs = Math.min(font, small ? 11 : font);
  const active = series.filter((s) => !chart.hidden.has(s.key));
  const sums = [];
  const data = series.map((s) => {
    const xv = Array.from(s.x ?? []),
      yv = Array.from(s.y ?? []);
    const base = [];
    if (stack && !chart.hidden.has(s.key)) {
      const values = horizontal ? xv : yv;
      values.forEach((v, i) => {
        base[i] = sums[i] ?? 0;
        sums[i] = values[i] = base[i] + v;
      });
    }
    return { s, xv, yv, base };
  });
  const leftPad = horizontal
    ? Math.min(
        box.width * 0.44,
        Math.max(66, ...t.y.map((v) => String(v).length * fs * 0.55 + 12)),
      )
    : Math.max(52, fs * 4.9);
  let l = box.left + leftPad,
    r = box.left + box.width - (horizontal ? 36 : small ? 11 : 22);
  let top = box.top + 9,
    b =
      box.top +
      box.height -
      (xc.title?.text ? fs * 2 + 19 : xc.visible === false ? 8 : fs + 13);
  if (yc.scaleanchor === "x") {
    const ratio = Math.abs((t.x.at(-1) - t.x[0]) / (t.y.at(-1) - t.y[0]));
    const width = Math.min(r - l, (b - top) * ratio),
      height = width / ratio;
    l += (r - l - width) / 2;
    r = l + width;
    top += (b - top - height) / 2;
    b = top + height;
  }
  if (r <= l || b <= top) return;
  const x = axis(
    chart,
    xKey,
    xc,
    data.flatMap((d) => d.xv),
    l,
    r,
    horizontal,
    bar && !horizontal,
  );
  const y = axis(
    chart,
    yKey,
    yc,
    data.flatMap((d) => d.yv),
    b,
    top,
    (bar && !horizontal) || yc.rangemode === "tozero",
    horizontal,
  );
  const g = element(svg, "g", {
    "font-size": fs,
    "data-panel": key,
    "data-x-scale": xc.type ?? "linear",
    "data-y-scale": yc.type ?? "linear",
  });
  const id = "clip" + nextId++;
  element(element(g, "clipPath", { id }), "rect", {
    x: l,
    y: top,
    width: r - l,
    height: b - top,
  });
  const clipped = element(g, "g", { "clip-path": "url(#" + id + ")" });
  if (chart.map) heatmap(chart, clipped, t, x, y);
  for (const a of [x, y]) {
    if (a.config.visible === false) continue;
    const isX = a === x;
    const marks = horizontal && !isX ? Array.from(t.y, (_, i) => i) : a.marks;
    for (const n of marks) {
      const p = a.pixel(n);
      if (!chart.map && a.config.showgrid !== false)
        element(g, "line", {
          class: "chart-grid",
          x1: isX ? p : l,
          x2: isX ? p : r,
          y1: isX ? top : p,
          y2: isX ? b : p,
          stroke: ink,
          opacity: 0.14,
        });
      const text = a.scale.tick(a.value(n), 5);
      label(g, isX ? p : l - 8, isX ? b + fs + 3 : p, text, {
        "text-anchor": isX ? "middle" : "end",
        ...(isX && text.length * fs * 0.58 > (r - l) / marks.length
          ? {
              textLength: ((r - l) / marks.length) * 0.88,
              lengthAdjust: "spacingAndGlyphs",
            }
          : {}),
      });
    }
    const title = a.caption;
    if (title) {
      const cx = isX ? (l + r) / 2 : box.left + fs * 0.75,
        cy = isX ? b + fs * 2 + 11 : (top + b) / 2;
      const available = (isX ? r - l : b - top) - 4;
      label(g, cx, cy, title, {
        ...(title.length * fs * 0.58 > available
          ? { textLength: available, lengthAdjust: "spacingAndGlyphs" }
          : {}),
        transform: isX ? "" : "rotate(-90 " + cx + " " + cy + ")",
      });
    }
  }
  element(g, "path", {
    d: "M" + l + " " + top + "V" + b + "H" + r,
    stroke: ink,
    opacity: 0.48,
    fill: "none",
  });
  const points = [];
  for (const { s, xv, yv, base } of data) {
    if (chart.hidden.has(s.key) || s.type === "heatmap") continue;
    const isBar = s.type === "bar";
    let path = "",
      connected = false;
    const count = xv.length;
    const line = s.line ?? {};
    for (let i = 0; i < count; i++) {
      const px = x.pos(xv[i]),
        py = y.pos(yv[i]);
      if (!Number.isFinite(px + py)) {
        connected = false;
        continue;
      }
      const extra = s.customdata?.[i];
      const info = () =>
        [
          s.name,
          x.scale.read(s.x[i], 7) + " · " + y.scale.read(s.y[i], 7),
          extra == null ? "" : "Error " + fmt(extra) + "%",
        ]
          .filter(Boolean)
          .join("  ");
      if (isBar) {
        const group = layout.barmode === "group" ? active.length : 1;
        const axis = horizontal ? y : x;
        const center = horizontal ? py : px;
        const width = s.width?.[i] ?? s.width;
        const v = horizontal ? yv[i] : xv[i];
        const span = width
          ? Math.abs(
              axis.pos(v + width / 2) -
                axis.pos(
                  axis.config.type === "log"
                    ? Math.max(v - width / 2, axis.value(axis.min))
                    : v - width / 2,
                ),
            )
          : Math.abs(axis.pixel(1) - axis.pixel(0)) *
            (axis.category ? 1 - (layout.bargap ?? 0.25) : 0.8);
        const size = Math.max(0.6, span / group);
        const middle =
          center +
          (group > 1 ? (active.indexOf(s) - (group - 1) / 2) * size : 0);
        const start = horizontal ? x.pos(base[i] ?? 0) : y.pos(base[i] ?? 0);
        const end = horizontal ? px : py,
          zero = Number.isFinite(start) ? start : horizontal ? l : b;
        const rect = horizontal
          ? {
              x: Math.min(zero, end),
              y: middle - size / 2,
              width: Math.abs(end - zero),
              height: size,
            }
          : {
              x: middle - size / 2,
              y: Math.min(zero, end),
              height: Math.abs(end - zero),
              width: size,
            };
        if (!Number.isFinite(size)) continue;
        element(clipped, "rect", {
          ...rect,
          fill: Array.isArray(s.marker?.color) ? s.marker.color[i] : s.color,
          opacity: s.opacity ?? 0.92,
        });
        if (horizontal && s.text)
          label(g, px + 5, py, s.text[i], { "text-anchor": "start" });
        points.push({
          px: horizontal ? (zero + end) / 2 : middle,
          py: horizontal ? middle : (zero + end) / 2,
          info,
          rect,
        });
      } else {
        path +=
          (!connected ? "M" : line.shape === "hv" ? "H" : "L") +
          px +
          (connected && line.shape === "hv" ? "V" : " ") +
          py;
        connected = true;
        points.push({ px, py, info });
        if (count === 1 || s.mode?.includes("markers"))
          element(clipped, "circle", { cx: px, cy: py, r: 3, fill: s.color });
      }
    }
    if (path) {
      if (s.fill === "tozeroy")
        element(clipped, "path", {
          d: path + "L" + x.pos(xv.at(-1)) + " " + b + "H" + x.pos(xv[0]) + "Z",
          fill: s.color,
          opacity: 0.13,
        });
      if (s.fill === "tonexty" && active.length > 1) {
        const prev = active[active.indexOf(s) - 1];
        if (prev)
          element(clipped, "path", {
            d:
              path +
              Array.from(
                prev.x,
                (v, i) => "L" + x.pos(v) + " " + y.pos(prev.y[i]),
              )
                .reverse()
                .join("") +
              "Z",
            fill: s.fillcolor || s.color,
          });
      }
      stroke(clipped, path, s);
    }
  }
  for (const shape of layout.shapes ?? []) {
    const attrs = {
      stroke: shape.line?.color ?? ink,
      "stroke-width": shape.line?.width ?? 1.5,
      "stroke-dasharray":
        shape.line?.dash === "dash"
          ? "5 3"
          : shape.line?.dash === "dot"
            ? "2 3"
            : "none",
      fill: "none",
    };
    if (shape.type === "circle")
      element(clipped, "ellipse", {
        ...attrs,
        cx: (x.pos(shape.x1) + x.pos(shape.x0)) / 2,
        cy: (y.pos(shape.y1) + y.pos(shape.y0)) / 2,
        rx: Math.abs(x.pos(shape.x1) - x.pos(shape.x0)) / 2,
        ry: Math.abs(y.pos(shape.y1) - y.pos(shape.y0)) / 2,
      });
    if (shape.type === "line")
      element(clipped, "line", {
        ...attrs,
        x1: shape.xref?.includes("domain") ? l : x.pos(shape.x0),
        x2: shape.xref?.includes("domain") ? r : x.pos(shape.x1),
        y1: shape.yref?.includes("domain") ? top : y.pos(shape.y0),
        y2: shape.yref?.includes("domain") ? b : y.pos(shape.y1),
      });
    if (shape.type === "path")
      element(clipped, "path", {
        ...attrs,
        d: shape.path.replace(
          /([-+.0-9eE]+)[, ]+([-+.0-9eE]+)/g,
          (_, u, v) => x.pos(+u) + " " + y.pos(+v),
        ),
      });
  }
  function cell(px, py) {
    const index = (axis, values, p) =>
      Math.round(
        ((axis.value(axis.invert(p)) - values[0]) /
          (values.at(-1) - values[0])) *
          (values.length - 1),
      );
    return [index(x, t.x, px), index(y, t.y, py)];
  }
  function mark(i, j) {
    g.querySelector(".crosshair")?.remove();
    const cx = x.pos(t.x[i]),
      cy = y.pos(t.y[j]);
    element(clipped, "path", {
      class: "crosshair",
      d: "M" + cx + " " + top + "V" + b + "M" + l + " " + cy + "H" + r,
      stroke: "#68eaff",
      "stroke-dasharray": "4 3",
      fill: "none",
    });
  }
  if (chart.cut?.getAttribute("aria-pressed") === "true" && chart.selection)
    mark(...chart.selection);
  chart.panels.push({
    axes: [x, y],
    select: (px, py) => {
      const [i, j] = cell(px, py);
      if (i < 0 || j < 0 || i >= t.x.length || j >= t.y.length) return;
      chart.selection = [i, j];
      mark(i, j);
      chart.profile(t, i, j);
    },
    contains: (px, py) => px >= l && px <= r && py >= top && py <= b,
    inspect: (px, py) => {
      if (!chart.map) return nearest(points, px, py);
      const [i, j] = cell(px, py);
      if (i < 0 || j < 0 || i >= t.x.length || j >= t.y.length) return;
      return (
        x.scale.read(t.x[i]) +
        " · " +
        y.scale.read(t.y[j]) +
        "  →  " +
        chart.colorScale.read(t.z[j * t.x.length + i], 7)
      );
    },
  });
}
function nearest(points, x, y) {
  let best = Infinity,
    match;
  for (const p of points) {
    const r = p.rect;
    if (r && x >= r.x && x <= r.x + r.width && y >= r.y && y <= r.y + r.height)
      return p.info();
    const d = (p.px - x) ** 2 + (p.py - y) ** 2;
    if (d < best) {
      best = d;
      match = p;
    }
  }
  return match?.info();
}
function stroke(node, path, trace) {
  const dash = {
    dash: "8 4",
    dot: "2 3",
    dashdot: "7 3 2 3",
    longdash: "14 5",
    longdashdot: "14 4 2 4",
  };
  element(node, "path", {
    class: "series-line",
    d: path,
    stroke: trace.color,
    "stroke-width": trace.line?.width ?? 2,
    "stroke-dasharray": dash[trace.line?.dash] ?? "none",
    "stroke-linejoin": "round",
    fill: "none",
  });
}
function heatmap(chart, group, t, x, y) {
  const nx = t.x.length,
    ny = t.y.length;
  if (!chart.bitmap) {
    const canvas = document.createElement("canvas");
    canvas.width = nx;
    canvas.height = ny;
    const ctx = canvas.getContext("2d"),
      image = ctx.createImageData(nx, ny);
    const { index, lut } = chart.map;
    for (let j = 0; j < ny; j++)
      for (let i = 0; i < nx; i++) {
        const value = t.z[j * nx + i];
        if (!Number.isFinite(value)) continue;
        const k = index(value);
        image.data.set(lut.subarray(k, k + 4), ((ny - 1 - j) * nx + i) * 4);
      }
    ctx.putImageData(image, 0, 0);
    chart.bitmap = canvas.toDataURL();
  }
  const dx = (t.x[1] - t.x[0]) / 2,
    dy = (t.y[1] - t.y[0]) / 2;
  const x0 = x.pos(t.x[0] - dx),
    x1 = x.pos(t.x.at(-1) + dx);
  const y0 = y.pos(t.y.at(-1) + dy),
    y1 = y.pos(t.y[0] - dy);
  element(group, "image", {
    x: x0,
    y: y0,
    width: x1 - x0,
    height: y1 - y0,
    preserveAspectRatio: "none",
    href: chart.bitmap,
  });
}
function polar(chart, key, series, box) {
  const { svg, ink, font } = chart,
    config = chart.layout[key] ?? {};
  const cx = box.left + box.width / 2,
    cy = box.top + box.height / 2;
  const radius = Math.min(box.width, box.height) / 2 - 2 * font;
  const log = config.radialaxis?.type === "log";
  const transform = (v) => (log ? (v > 0 ? Math.log10(v) : NaN) : v);
  let [lo, hi] = extent(series.flatMap((t) => Array.from(t.r, transform)));
  if (!log) lo = Math.min(0, lo);
  if (lo === hi) lo = hi - 1;
  const zoom = chart.ranges.get(key) ?? 1;
  const radial = (v) => (radius * zoom * (transform(v) - lo)) / (hi - lo);
  const id = "polar" + nextId++;
  element(element(svg, "clipPath", { id }), "circle", { cx, cy, r: radius });
  const draw = element(svg, "g", { "clip-path": "url(#" + id + ")" });
  const points = [];
  for (let i = 0; i < 8; i++) {
    const angle = (Math.PI * i) / 4,
      dx = -Math.sin(angle),
      dy = -Math.cos(angle);
    if (config.angularaxis?.showgrid !== false)
      element(draw, "line", {
        class: "chart-grid",
        x1: cx,
        y1: cy,
        x2: cx + dx * radius,
        y2: cy + dy * radius,
        stroke: ink,
        opacity: 0.2,
      });
    label(
      svg,
      cx + dx * (radius + font * 1.35),
      cy + dy * (radius + font * 1.35),
      i * 45 + "°",
    );
  }
  for (let i = 1; i <= 4; i++) {
    const r = (radius * i) / 4,
      v = lo + ((hi - lo) * i) / (4 * zoom);
    if (i === 4 || config.radialaxis?.showgrid !== false)
      element(draw, "circle", {
        cx,
        cy,
        r,
        stroke: ink,
        opacity: 0.24,
        fill: "none",
      });
    label(svg, cx + r * 0.9239, cy + r * 0.3827, fmt(log ? 10 ** v : v, 3), {
      "font-size": font * 0.8,
    });
  }
  for (const trace of series) {
    if (chart.hidden.has(trace.key)) continue;
    let d = "",
      pen = false;
    for (let i = 0; i < trace.r.length; i++) {
      const theta = trace.theta[i],
        v = trace.r[i],
        r = radial(v),
        angle = (theta * Math.PI) / 180;
      if (!Number.isFinite(r)) {
        pen = false;
        continue;
      }
      const px = cx - r * Math.sin(angle),
        py = cy - r * Math.cos(angle);
      d += (pen ? "L" : "M") + px + " " + py;
      pen = true;
      points.push({
        px,
        py,
        info: () =>
          trace.name + " · " + fmt(theta, 4, false) + "° · " + fmt(v, 7),
      });
    }
    stroke(draw, d, trace);
  }
  chart.panels.push({
    polar: true,
    contains: (x, y) => Math.hypot(x - cx, y - cy) <= radius,
    change: (f) => chart.ranges.set(key, Math.min(50, Math.max(0.1, zoom / f))),
    inspect: (x, y) => nearest(points, x, y),
  });
}
