import * as THREE from "./three.module.min.js";

const host = document.querySelector("#optical-view");
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(2, devicePixelRatio));
host.append(renderer.domElement);
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 100);
const bench = new THREE.Group();
// Keep the floor fixed when the source changes or the particle is rebuilt.
const floor = new THREE.GridHelper(6, 12, 0x5388b7, 0x7396b7);
floor.position.y = -1.95;
floor.material.transparent = true;
floor.material.depthWrite = false;
floor.renderOrder = -1;
scene.add(floor);
const key = new THREE.DirectionalLight(0xfffaf0, 3.2);
key.position.set(-4, 4, -2);
scene.add(bench, key, new THREE.HemisphereLight(0xcdeaff, 0x5979cc, 1.8));

const plot = document.querySelector("#plot");
// Keep the grid outside Plotly's data, axis ranges and hover targets.
const backdrop = new THREE.Scene();
backdrop.add(floor.clone());
const analysisFloor = new THREE.WebGLRenderer({
  canvas: document.createElement("canvas"),
  antialias: true,
  alpha: true,
});
analysisFloor.setPixelRatio(renderer.getPixelRatio());
analysisFloor.domElement.className = "analysis-floor";
analysisFloor.domElement.setAttribute("aria-hidden", "true");
plot.before(analysisFloor.domElement);
const views = [[host, renderer, scene], [plot, analysisFloor, backdrop]];
const initialEye = new THREE.Vector3(-1.42, 0.63, 0.59);
const eye = initialEye.clone();
const up = new THREE.Vector3(0, 1, 0);
const center = new THREE.Vector3();
const axes = [host, plot].map((view) => {
  const indicator = document.createElement("canvas");
  indicator.width = indicator.height = 160;
  indicator.className = "orientation";
  indicator.setAttribute("aria-hidden", "true");
  view.parentElement.append(indicator);
  return indicator.getContext("2d");
});

// Both views use PyMieSim's +z beam and x-to-y polarization convention.
// Keep the two framing origins independent so the full beam stays in view.
function draw() {
  // Use one vertical field of view so both grids meet at the same height.
  const reference = host.clientWidth ? host : plot;
  if (!reference.clientWidth || !reference.clientHeight) return;
  const span =
    (Math.max(2.6, 3.05 * reference.clientHeight / reference.clientWidth) *
      eye.length()) / initialEye.length();
  for (const [view, target, content] of views) {
    if (view === plot && !plot.classList.contains("spatial")) continue;
    if (!view.clientWidth || !view.clientHeight) continue;
    const aspect = view.clientWidth / view.clientHeight;
    camera.aspect = aspect;
    camera.position
      .copy(eye)
      .setLength(span / Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)));
    camera.up.copy(up);
    camera.lookAt(0, 0, 0);
    camera.updateProjectionMatrix();
    // Fade the grid as the view passes underneath the optical setup.
    floor.material.opacity =
      0.48 * THREE.MathUtils.smoothstep(camera.position.y, floor.position.y, 0);
    target.render(content, camera);
  }
  const rotation = camera.quaternion.clone().invert();
  for (const ctx of axes) {
    ctx.clearRect(0, 0, 160, 160);
    ctx.font = "600 22px system-ui";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.lineWidth = 4;
    for (const [name, color] of [
      ["x", "#e26655"],
      ["y", "#18aa94"],
      ["z", "#508dec"],
    ]) {
      const direction = new THREE.Vector3();
      direction[name] = 1;
      direction.applyQuaternion(rotation);
      ctx.strokeStyle = ctx.fillStyle = color;
      ctx.beginPath();
      ctx.moveTo(80, 80);
      ctx.lineTo(80 + direction.x * 46, 80 - direction.y * 46);
      ctx.stroke();
      ctx.fillText(name, 80 + direction.x * 62, 80 - direction.y * 62);
    }
  }
}

// Leave room for the coordinate box without changing the shared orbit or zoom.
let framing = 1;
export function sharedCamera(showAxes) {
  if (showAxes !== undefined) framing = showAxes ? 1.55 : 1;
  return {
    eye: { x: eye.x * framing, y: eye.y * framing, z: eye.z * framing },
    up: { x: up.x, y: up.y, z: up.z },
    center: { x: center.x, y: center.y, z: center.z },
    projection: { type: "perspective" },
  };
}

function followPlot(change) {
  const view = change["scene.camera"];
  if (!view?.eye || !view.up || !plot.classList.contains("spatial")) return;
  eye.copy(view.eye).divideScalar(framing);
  up.copy(view.up);
  if (view.center) center.copy(view.center);
  draw();
}

export function syncPlot(showGrid) {
  floor.visible = showGrid;
  analysisFloor.domElement.hidden = !showGrid;
  draw();
  if (!plot.classList.contains("spatial")) return;
  for (const event of ["plotly_relayouting", "plotly_relayout"]) {
    plot.removeListener(event, followPlot);
    plot.on(event, followPlot);
  }
}

let frame;
function updateViews() {
  draw();
  if (frame || !plot.classList.contains("spatial")) return;
  frame = requestAnimationFrame(() => {
    frame = null;
    if (plot.classList.contains("spatial"))
      Plotly.relayout(plot, { "scene.camera": sharedCamera() });
  });
}

document.querySelector("#camera").onclick = () => {
  eye.copy(initialEye);
  up.set(0, 1, 0);
  center.set(0, 0, 0);
  updateViews();
};
for (const [view, target] of views) {
  new ResizeObserver(() => {
    if (!view.clientWidth || !view.clientHeight) return;
    target.setSize(view.clientWidth, view.clientHeight);
    draw();
  }).observe(view);
}
const canvas = renderer.domElement;
canvas.onpointerdown = (event) => canvas.setPointerCapture(event.pointerId);
canvas.onpointermove = (event) => {
  if (!canvas.hasPointerCapture(event.pointerId)) return;
  // Rotate both vectors around the screen-space drag axis, including at the poles.
  const axis = new THREE.Vector3(-event.movementY, -event.movementX, 0);
  const angle = axis.length() * 0.008;
  if (!angle) return;
  axis.normalize().applyQuaternion(camera.quaternion);
  eye.applyAxisAngle(axis, angle);
  up.applyAxisAngle(axis, angle);
  updateViews();
};
function zoom(event) {
  if (event.currentTarget === plot && !plot.classList.contains("spatial"))
    return;
  event.preventDefault();
  event.stopPropagation();
  const delta = event.deltaY * (event.deltaMode === 1 ? 16 : 1);
  eye.setLength(
    THREE.MathUtils.clamp(eye.length() * Math.exp(delta * 0.001), 0.5, 5),
  );
  updateViews();
}
canvas.addEventListener("wheel", zoom, { passive: false });
plot.addEventListener("wheel", zoom, { passive: false, capture: true });
canvas.ondblclick = () => document.querySelector("#camera").click();

export function showSetup({
  nearField,
  particle,
  source,
  diameter,
  thickness,
  wavelength,
  polarization,
}) {
  for (const mesh of [...bench.children]) {
    mesh.geometry.dispose();
    mesh.material.dispose();
    bench.remove(mesh);
  }
  const core = particle === "CoreShell";
  const radius = Math.max(
    0.35,
    Math.min(
      nearField ? 0.74 : 1.05,
      Math.sqrt((diameter + (core ? 2 * thickness : 0)) / wavelength),
    ),
  );
  const shape =
    particle === "InfiniteCylinder"
      ? new THREE.CylinderGeometry(radius, radius, 3.8, 64)
      : new THREE.SphereGeometry(
          core ? (radius * diameter) / (diameter + 2 * thickness) : radius,
          64,
          48,
        );
  bench.add(
    new THREE.Mesh(
      shape,
      new THREE.MeshPhysicalMaterial({
        color: 0x1d9e9a,
        roughness: 0.43,
        clearcoat: 0.25,
      }),
    ),
  );
  if (core)
    bench.add(
      new THREE.Mesh(
        new THREE.SphereGeometry(radius, 64, 48),
        new THREE.MeshPhongMaterial({
          color: 0x96edff,
          transparent: true,
          opacity: 0.36,
        }),
      ),
    );
  // Match PyMieSim's plot_system in schematic units, with the particle at z = 0.
  const focused = source === "Gaussian";
  const scale = focused ? 3.2 : 3.9;
  const origin = -0.9 * scale;
  const length = Math.min(0.78 * scale, -origin - radius - 0.06);
  const color = 0x207d91;
  bench.position.z = focused ? 0.85 : 1.35;
  canvas.setAttribute("role", "img");
  canvas.setAttribute(
    "aria-label",
    (focused
      ? "Gaussian envelope focused at the particle"
      : "Three parallel plane wavefronts") +
      ". Red shows propagation along +z. Blue shows electric field polarization." +
      (nearField ? " Amber near-field slice through the particle at z = 0 (u = +y, v = −x)." : ""),
  );

  if (nearField) {
    // NearFields.compute samples ±2.5 outer radii about the local origin.
    const half = 2.5 * radius;
    const plane = new THREE.PlaneGeometry(2 * half, 2 * half);
    const slice = new THREE.Mesh(
      plane,
      new THREE.MeshBasicMaterial({
        color: 0xffb12b,
        side: THREE.DoubleSide,
        transparent: true,
        opacity: 0.24,
        depthWrite: false,
      }),
    );
    const border = new THREE.LineSegments(
      new THREE.EdgesGeometry(plane),
      new THREE.LineBasicMaterial({ color: 0xdf870e }),
    );
    bench.add(slice, border);

    // Trace the section through the opaque particle, including the hidden half.
    const cylinder = particle === "InfiniteCylinder";
    const radii = [radius];
    if (core && thickness > 0) radii.push(shape.parameters.radius);
    for (const r of radii) {
      const points = cylinder
        ? [-r, r].flatMap((x) => [
            new THREE.Vector3(x, -half, 0),
            new THREE.Vector3(x, half, 0),
          ])
        : new THREE.EllipseCurve(0, 0, r, r).getPoints(96);
      const Outline = cylinder ? THREE.LineSegments : THREE.Line;
      const outline = new Outline(
        new THREE.BufferGeometry().setFromPoints(points),
        new THREE.LineBasicMaterial({
          color: 0xffc247,
          transparent: true,
          depthTest: false,
          depthWrite: false,
        }),
      );
      outline.renderOrder = 2;
      bench.add(outline);
    }
  }

  if (focused) {
    // The normalized waist is at 70% of the envelope, independent of the camera.
    const extent = -origin / 0.7;
    const profile = Array.from({ length: 41 }, (_, i) => {
      const axial = i / 40;
      return new THREE.Vector2(
        extent * 0.14 * Math.hypot(1, (axial - 0.7) / 0.23),
        origin + extent * axial,
      );
    });
    const envelope = new THREE.Mesh(
      new THREE.LatheGeometry(profile, 96),
      new THREE.MeshPhongMaterial({
        color,
        opacity: 0.25,
        transparent: true,
        side: THREE.DoubleSide,
        depthWrite: false,
        shininess: 30,
      }),
    );
    envelope.rotation.x = Math.PI / 2;
    bench.add(envelope);
    for (const rim of [profile[0], profile.at(-1)]) {
      const edge = new THREE.Mesh(
        new THREE.TorusGeometry(rim.x, 0.009, 6, 96),
        new THREE.MeshBasicMaterial({
          color,
          transparent: true,
          opacity: 0.65,
        }),
      );
      edge.position.z = rim.y;
      bench.add(edge);
    }
  } else {
    const half = 0.4 * length;
    const lines = [];
    for (const fraction of [0.12, 0.5, 0.88]) {
      const z = origin + fraction * length;
      const front = new THREE.Mesh(
        new THREE.PlaneGeometry(2 * half, 2 * half),
        new THREE.MeshBasicMaterial({
          color,
          side: THREE.DoubleSide,
          transparent: true,
          opacity: 0.15,
          depthWrite: false,
        }),
      );
      front.position.z = z;
      bench.add(front);
      for (let i = -2; i <= 2; i++) {
        const offset = (i * half) / 2;
        lines.push(
          -half,
          offset,
          z,
          half,
          offset,
          z,
          offset,
          -half,
          z,
          offset,
          half,
          z,
        );
      }
    }
    const grid = new THREE.BufferGeometry();
    grid.setAttribute("position", new THREE.Float32BufferAttribute(lines, 3));
    bench.add(
      new THREE.LineSegments(grid, new THREE.LineBasicMaterial({ color })),
    );
  }

  for (const [direction, size, tint] of [
    [new THREE.Vector3(0, 0, 1), length, 0xbf403c],
    [
      new THREE.Vector3(Math.cos(polarization), Math.sin(polarization), 0),
      0.44 * scale,
      0x365fb0,
    ],
  ]) {
    const head = 0.28;
    const shaft = size - head;
    for (const [geometry, offset] of [
      [new THREE.CylinderGeometry(0.026, 0.026, shaft, 16), shaft / 2],
      [new THREE.ConeGeometry(0.095, head, 24), shaft + head / 2],
    ]) {
      const part = new THREE.Mesh(
        geometry,
        new THREE.MeshBasicMaterial({ color: tint }),
      );
      part.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction);
      part.position.set(0, 0, origin).addScaledVector(direction, offset);
      bench.add(part);
    }
  }
  draw();
}
