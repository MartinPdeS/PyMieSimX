const byId = (id) => document.getElementById(id);
const view = byId("view"),
  plot = byId("plot"),
  wave = byId("wave"),
  diameter = byId("diameter"),
  index = byId("index"),
  angle = byId("angle"),
  na = byId("na");
const { sin, cos, PI, asin, acos } = Math;
const degree = PI / 180;
let reference = [],
  samples = [],
  yaw = 0.35,
  pitch = 0.28,
  timer,
  generation = 0;

function context(canvas) {
  const scale = Math.min(devicePixelRatio, 2);
  canvas.width = canvas.clientWidth * scale;
  canvas.height = canvas.clientHeight * scale;
  const ctx = canvas.getContext("2d");
  ctx.scale(scale, scale);
  return ctx;
}

// Integrate the accepted azimuth on each polar ring about the incident axis.
function collection(intensity) {
  const tilt = angle.value * degree,
    edge = cos(asin(+na.value));
  let total = 0,
    accepted = 0;
  for (let i = 0; i < 3600; i++) {
    const theta = ((i + 0.5) * PI) / 3600;
    const bin = Math.floor(i / 10);
    const weight =
      sin(theta) *
      (intensity[bin] +
        ((intensity[bin + 1] - intensity[bin]) * ((i % 10) + 0.5)) / 10);
    const threshold =
      (edge - cos(theta) * cos(tilt)) /
      (sin(theta) * Math.max(1e-14, sin(tilt)));
    accepted += (weight * acos(Math.max(-1, Math.min(1, threshold)))) / PI;
    total += weight;
  }
  return accepted / total;
}

function renderScene(intensity) {
  const ctx = context(view),
    width = view.clientWidth,
    height = view.clientHeight;
  const scale = Math.min(width * 0.37, height * 0.48);
  const project = (x, y, z) => {
    const depth = x * sin(yaw) + z * cos(yaw);
    return [
      width * 0.47 + scale * (x * cos(yaw) - z * sin(yaw)),
      height * 0.54 - scale * (y * cos(pitch) - depth * sin(pitch)),
      depth * cos(pitch) + y * sin(pitch),
    ];
  };
  function path(points) {
    ctx.beginPath();
    for (const point of points) ctx.lineTo(point[0], point[1]);
  }
  const circle = Array.from({ length: 97 }, (_, i) => (i * PI) / 48);
  ctx.strokeStyle = "#93b9df40";
  ctx.lineWidth = 1;
  for (const radius of [0.25, 0.5, 0.75, 1]) {
    path(circle.map((t) => project(radius * cos(t), 0, radius * sin(t))));
    ctx.stroke();
  }
  for (let i = 0; i < 12; i++) {
    const t = (i * PI) / 6;
    path([project(0, 0, 0), project(cos(t), 0, sin(t))]);
    ctx.stroke();
  }
  const vertices = [],
    faces = [];
  for (let i = 0; i <= 180; i++) {
    const radius = intensity[2 * i] ** 0.25;
    const t = i * degree;
    for (let j = 0; j <= 64; j++) {
      const a = (j * PI) / 32,
        n = vertices.length;
      vertices.push(
        project(
          radius * cos(t),
          radius * sin(t) * cos(a),
          radius * sin(t) * sin(a),
        ),
      );
      if (!i || !j) continue;
      const points = [
        vertices[n - 66],
        vertices[n - 65],
        vertices[n],
        vertices[n - 1],
      ];
      const value = Math.max(
        0,
        1 + Math.log10(Math.max(1e-10, intensity[i * 2 - 1])) / 4,
      );
      const light = 0.67 + 0.27 * cos(a - 0.65) + 0.06 * cos(t * 8);
      faces.push({
        points,
        depth: points.reduce((sum, p) => sum + p[2], 0),
        color:
          "hsl(" +
          (244 - 82 * value) +
          " 87% " +
          (29 + 40 * value) * light +
          "%)",
        ring: i % 4 === 0,
        meridian: j % 2 === 0,
      });
    }
  }
  for (const face of faces.sort((a, b) => a.depth - b.depth)) {
    path(face.points);
    ctx.closePath();
    ctx.fillStyle = ctx.strokeStyle = face.color;
    ctx.lineWidth = 1;
    ctx.fill();
    ctx.stroke();
    if (face.ring || face.meridian) {
      path(face.points.slice(face.meridian ? 1 : 2, face.ring ? 4 : 3));
      ctx.lineWidth = 0.55;
      ctx.strokeStyle = "#08235269";
      ctx.stroke();
    }
  }
  const center = project(0, 0, 0);
  ctx.strokeStyle = "#c0ebff";
  ctx.lineWidth = 1.5;
  for (const offset of [-0.055, 0, 0.055]) {
    path([project(-1.06, offset, 0), project(-0.56, offset, 0)]);
    ctx.stroke();
    path([
      project(-0.6, offset + 0.015, 0),
      project(-0.56, offset, 0),
      project(-0.6, offset - 0.015, 0),
    ]);
    ctx.stroke();
  }
  ctx.font = "12px system-ui";
  ctx.fillStyle = "#c8e8ff";
  const label = project(-0.84, 0.13, 0);
  ctx.textAlign = "center";
  ctx.fillText("Incident", label[0], label[1]);
  const tilt = angle.value * degree,
    aperture = asin(+na.value);
  const rim = circle.map((t) =>
    project(
      cos(aperture) * cos(tilt) - sin(aperture) * sin(tilt) * cos(t),
      cos(aperture) * sin(tilt) + sin(aperture) * cos(tilt) * cos(t),
      sin(aperture) * sin(t),
    ),
  );
  ctx.fillStyle = "#ffb74712";
  for (let i = 1; i < rim.length; i++) {
    path([center, rim[i - 1], rim[i]]);
    ctx.fill();
  }
  ctx.strokeStyle = "#ffc366";
  ctx.lineWidth = 2;
  path(rim);
  ctx.fillStyle = "#ffc35e45";
  ctx.fill();
  ctx.stroke();
  // Measure rim angles relative to the projected axis, across the ±π seam.
  const axis = project(cos(tilt), sin(tilt), 0);
  const direction = Math.atan2(axis[1] - center[1], axis[0] - center[0]);
  const ordered = rim
    .map((point) => {
      const delta =
        Math.atan2(point[1] - center[1], point[0] - center[0]) - direction;
      return { point, delta: Math.atan2(sin(delta), cos(delta)) };
    })
    .sort((a, b) => a.delta - b.delta);
  if (ordered.at(-1).delta - ordered[0].delta < PI) {
    path([ordered[0].point, center, ordered.at(-1).point]);
    ctx.lineWidth = 1;
    ctx.stroke();
  }
  ctx.setLineDash([5, 4]);
  path([center, project(cos(tilt), sin(tilt), 0)]);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.beginPath();
  ctx.arc(...center.slice(0, 2), 6, 0, 2 * PI);
  ctx.fillStyle = "white";
  ctx.fill();
}

function draw() {
  if (!samples.length) return;
  const selected = (wave.value - 400) / 4,
    sample = samples[selected];
  byId("fraction").textContent =
    (100 * collection(sample.intensity)).toFixed(3) + "%";
  byId("selected").textContent =
    sample.wavelength + " nm · " + sample.efficiency.toFixed(3);
  renderScene(sample.intensity);
  const ctx = context(plot),
    width = plot.clientWidth - 56,
    height = plot.clientHeight - 42;
  const max =
    Math.ceil(
      Math.max(...[...samples, ...reference].map((s) => s.efficiency)) * 2,
    ) / 2;
  const x = (i) => 36 + (width * i) / 100,
    y = (value) => 14 + height * (1 - value / max);
  ctx.font = "12px system-ui";
  ctx.fillStyle = document.documentElement.classList.contains("dark")
    ? "#c4d2e5"
    : "#51617a";
  ctx.textAlign = "right";
  for (let i = 0; i <= 4; i++) {
    const value = (max * i) / 4;
    ctx.fillText(+value.toFixed(2), 30, y(value) + 4);
    ctx.fillStyle = document.documentElement.classList.contains("dark")
      ? "#3d5168"
      : "#e4ebf4";
    ctx.fillRect(36, y(value), width, 1);
    ctx.fillStyle = document.documentElement.classList.contains("dark")
      ? "#c4d2e5"
      : "#51617a";
  }
  ctx.textAlign = "center";
  for (let i = 0; i <= 100; i += width < 550 ? 25 : 10)
    ctx.fillText(400 + i * 4, x(i), y(0) + 19);
  ctx.beginPath();
  samples.forEach((s, i) => ctx.lineTo(x(i), y(s.efficiency)));
  ctx.strokeStyle = "#2562f5";
  ctx.lineWidth = 2.4;
  ctx.stroke();
  ctx.lineTo(x(100), y(0));
  ctx.lineTo(x(0), y(0));
  const gradient = ctx.createLinearGradient(0, 0, 0, y(0));
  gradient.addColorStop(0, "#2967ff42");
  gradient.addColorStop(1, "#2967ff03");
  ctx.fillStyle = gradient;
  ctx.fill();
  if (reference.length) {
    ctx.beginPath();
    reference.forEach((s, i) => ctx.lineTo(x(i), y(s.efficiency)));
    ctx.strokeStyle = "#a44eb1";
    ctx.lineWidth = 2;
    ctx.setLineDash([6, 4]);
    ctx.stroke();
    ctx.setLineDash([]);
  }
  ctx.fillStyle = "#2058db";
  ctx.fillRect(x(selected), 10, 1, height + 5);
  ctx.beginPath();
  ctx.arc(x(selected), y(sample.efficiency), 6, 0, 2 * PI);
  ctx.fill();
  ctx.strokeStyle = "white";
  ctx.stroke();
}

const form = byId("parameters");
form.onsubmit = (event) => event.preventDefault();
const preset = byId("preset");
byId("pin").onclick = () => {
  reference = reference.length ? [] : samples;
  byId("pin").textContent = reference.length ? "Clear comparison" : "Compare";
  byId("reference").textContent = reference.length
    ? " ┄ " + diameter.value + " nm · n = " + index.value
    : "";
  draw();
};
preset.onchange = () => {
  diameter.value = preset.value;
  index.value = "1.59";
  compute();
};
function compute() {
  const current = ++generation;
  clearTimeout(timer);
  samples = [];
  context(view);
  context(plot);
  byId("selected").textContent = byId("fraction").textContent = "—";
  byId("export").disabled = true;
  byId("pin").disabled = true;
  if (!form.checkValidity()) {
    byId("status").textContent = "Check highlighted fields";
    return;
  }
  byId("status").textContent = "Computing…";
  timer = setTimeout(async () => {
    try {
      const response = await fetch(
        "/studio/spectrum?diameter=" + diameter.value + "&index=" + index.value,
      );
      if (!response.ok) throw Error();
      const data = await response.json();
      if (current !== generation) return;
      samples = data.samples;
      draw();
      byId("status").textContent = "● Live";
      byId("export").disabled = false;
      byId("pin").disabled = false;
    } catch (error) {
      if (current === generation)
        byId("status").textContent = "Failed · Reset to retry";
      console.error(error);
    }
  }, 150);
}
form.oninput = (event) => {
  if ([diameter, index].includes(event.target)) {
    preset.value = "custom";
    compute();
  } else if (!form.checkValidity() || !samples.length) compute();
  else draw();
};
form.onchange = () => form.reportValidity();
byId("reset").onclick = () => {
  form.reset();
  if (reference.length) {
    reference = [];
    byId("pin").textContent = "Compare";
    byId("reference").textContent = "";
  }
  yaw = 0.35;
  pitch = 0.28;
  compute();
};
byId("camera").onclick = () => {
  yaw = 0.35;
  pitch = 0.28;
  draw();
};
view.onpointerdown = (e) => view.setPointerCapture(e.pointerId);
view.onpointermove = (e) => {
  if (!view.hasPointerCapture(e.pointerId) || !samples.length) return;
  yaw += e.movementX * 0.01;
  pitch += e.movementY * 0.01;
  renderScene(samples[(wave.value - 400) / 4].intensity);
};
plot.onpointerdown = plot.onpointermove = (e) => {
  if (e.type === "pointerdown") plot.setPointerCapture(e.pointerId);
  if (!plot.hasPointerCapture(e.pointerId)) return;
  if (!samples.length) return;
  const position =
    (e.clientX - plot.getBoundingClientRect().left - 36) /
    (plot.clientWidth - 56);
  wave.value = 400 + 4 * Math.max(0, Math.min(100, Math.round(100 * position)));
  draw();
};
byId("export").onclick = () => {
  const rows = samples.map((s) =>
    [
      diameter.value,
      index.value,
      angle.value,
      na.value,
      s.wavelength,
      s.efficiency,
      collection(s.intensity),
    ].join(","),
  );
  const link = document.createElement("a");
  link.download = "sphere-sweep.csv";
  link.href = URL.createObjectURL(
    new Blob(
      [
        [
          "diameter_nm,index,angle_deg,NA,wavelength_nm,Qsca,collected_fraction",
          ...rows,
        ].join("\n"),
      ],
      { type: "text/csv" },
    ),
  );
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
const theme = window.parent.document.getElementById("theme-link");
if (theme) {
  const updateTheme = () => {
    document.documentElement.classList.toggle(
      "dark",
      theme.href.includes("slate"),
    );
    draw();
  };
  new MutationObserver(updateTheme).observe(theme, {
    attributes: true,
    attributeFilter: ["href"],
  });
  updateTheme();
}
new ResizeObserver(draw).observe(view);
compute();
if (!theme && window.parent !== window) {
  const parentBody = window.parent.document.body;
  if (parentBody.classList.contains("teaching")) {
    document.body.classList.replace("teaching", "embedded");
  }
  const syncTheme = () => {
    document.documentElement.classList.toggle("dark", parentBody.classList.contains("dark"));
    draw();
  };
  new MutationObserver(syncTheme).observe(parentBody, {attributeFilter:["class"]});
  syncTheme();
}
