import * as THREE from "./three.module.min.js";

export class Orbit {
  constructor() {
    this.listeners = new Set();
    this.eye = new THREE.Vector3(-1.42, 0.63, 0.59);
    this.up = new THREE.Vector3(0, 1, 0);
    this.initial = this.eye.clone();
  }
  update() {
    for (const draw of this.listeners) draw();
  }
  reset() {
    this.eye.copy(this.initial);
    this.up.set(0, 1, 0);
    this.update();
  }
  rotate(dx, dy) {
    if (!dx && !dy) return;
    const axis = new THREE.Vector3(-dy, -dx, 0).normalize();
    const basis = new THREE.Matrix4().lookAt(
      this.eye,
      new THREE.Vector3(),
      this.up,
    );
    axis.transformDirection(basis);
    const angle = Math.hypot(dx, dy) * 0.008;
    this.eye.applyAxisAngle(axis, angle);
    this.up.applyAxisAngle(axis, angle);
    this.update();
  }
  zoom(factor) {
    this.eye.setLength(
      THREE.MathUtils.clamp(this.eye.length() * factor, 0.5, 5),
    );
    this.update();
  }
}
function geometry(trace, map) {
  const count = trace.z.length;
  const cols = trace.cols,
    positions = new Float32Array(count * 3),
    rgb = new Float32Array(count * 3);
  const color = new THREE.Color(),
    mesh = new THREE.BufferGeometry(),
    indices = [];
  for (let i = 0; i < count; i++) {
    positions.set([trace.x[i], trace.y[i], trace.z[i]], 3 * i);
    if (map) {
      const offset = map.index(trace.surfacecolor[i]),
        lut = map.lut;
      color
        .setRGB(
          lut[offset] / 255,
          lut[offset + 1] / 255,
          lut[offset + 2] / 255,
          THREE.SRGBColorSpace,
        )
        .toArray(rgb, 3 * i);
    }
    if (i + cols < count && (i + 1) % cols)
      indices.push(i, i + cols, i + 1, i + 1, i + cols, i + cols + 1);
  }
  mesh.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  if (map) mesh.setAttribute("color", new THREE.BufferAttribute(rgb, 3));
  mesh.setIndex(indices);
  mesh.computeVertexNormals();
  return mesh;
}
export class Surface {
  constructor(chart, orbit = new Orbit(), renderer) {
    this.chart = chart;
    this.orbit = orbit;
    const { host, layout, traces, map } = chart;
    this.scene = new THREE.Scene();
    this.camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 100);
    this.renderer =
      renderer ?? new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(2, devicePixelRatio));
    this.canvas = this.renderer.domElement;
    this.canvas.className = "field-surface";
    host.prepend(this.canvas);
    this.model = new THREE.Group();
    this.scene.add(this.model);
    this.ray = new THREE.Raycaster();
    this.mesh = new THREE.Mesh(
      geometry(traces[0], map),
      new THREE.MeshBasicMaterial({
        vertexColors: true,
        side: THREE.DoubleSide,
      }),
    );
    this.model.add(this.mesh);
    for (const trace of traces.slice(1)) {
      if (trace.type === "surface") {
        this.model.add(
          new THREE.Mesh(
            geometry(trace),
            new THREE.MeshBasicMaterial({
              color: trace.colorscale[0][1],
              opacity: trace.opacity,
              transparent: true,
              side: THREE.DoubleSide,
            }),
          ),
        );
      } else if (trace.type === "scatter3d") {
        const points = [];
        for (let i = 1; i < trace.x.length; i++) {
          if (!Number.isFinite(trace.x[i]) || !Number.isFinite(trace.x[i - 1]))
            continue;
          for (const j of [i - 1, i])
            points.push(new THREE.Vector3(trace.x[j], trace.y[j], trace.z[j]));
        }
        if (trace.x.length === 2) {
          const dir = points[1].clone().sub(points[0]);
          this.model.add(
            new THREE.ArrowHelper(
              dir.clone().normalize(),
              points[0],
              dir.length(),
              trace.color,
              0.14,
              0.08,
            ),
          );
        } else
          this.model.add(
            new THREE.LineSegments(
              new THREE.BufferGeometry().setFromPoints(points),
              new THREE.LineBasicMaterial({ color: trace.color }),
            ),
          );
      }
    }
    const bounds = new THREE.Box3().setFromObject(this.model);
    this.model.position.copy(bounds.getCenter(new THREE.Vector3())).negate();
    this.radius = Math.max(
      0.001,
      bounds
        .getSize(new THREE.Vector3())
        .toArray()
        .reduce((a, b) => Math.max(a, b)) / 2,
    );
    this.axes = layout.scene?.xaxis?.visible;
    if (this.axes) {
      const box = new THREE.BoxGeometry(2, 2, 2);
      this.model.add(
        new THREE.LineSegments(
          new THREE.EdgesGeometry(box),
          new THREE.LineBasicMaterial({
            color: 0x7094b6,
            transparent: true,
            opacity: 0.65,
          }),
        ),
      );
      box.dispose();
      this.radius = Math.max(1.55, this.radius);
    }
    this.redraw = () => this.draw(this.right);
    orbit.listeners.add(this.redraw);
  }
  draw(right = 0) {
    this.right = right;
    const { chart, camera, renderer, orbit } = this,
      { w, h } = chart;
    if (!w || !h) return;
    const span = Math.max(1, Math.min(w - right - 24, h - 66)) * 0.41;
    const scale =
      (this.radius * orbit.eye.length()) / orbit.initial.length() / span;
    camera.top = (h / 2 + 10) * scale;
    camera.bottom = camera.top - h * scale;
    camera.left = -(w - right) * 0.5 * scale;
    camera.right = camera.left + w * scale;
    camera.position.copy(orbit.eye).setLength(8);
    camera.up.copy(orbit.up);
    camera.lookAt(0, 0, 0);
    camera.updateProjectionMatrix();
    if (
      this.canvas.width !== Math.floor(w * renderer.getPixelRatio()) ||
      this.canvas.height !== Math.floor(h * renderer.getPixelRatio())
    )
      renderer.setSize(w, h, false);
    renderer.render(this.scene, camera);
    this.canvas.dataset.eye = orbit.eye.toArray().join(",");
    chart.svg.querySelector(".scene-axes")?.remove();
    if (this.axes) {
      const group = document.createElementNS(chart.svg.namespaceURI, "g");
      group.setAttribute("class", "scene-axes");
      chart.svg.append(group);
      for (const key of ["x", "y", "z"]) {
        for (const v of [-1, 0, 1]) {
          const pos = new THREE.Vector3(-1, -1, -1);
          pos[key] = v;
          pos.multiplyScalar(1.065).add(this.model.position).project(camera);
          const text = document.createElementNS(group.namespaceURI, "text");
          text.setAttribute("x", ((pos.x + 1) * w) / 2);
          text.setAttribute("y", ((1 - pos.y) * h) / 2);
          text.setAttribute("text-anchor", "middle");
          text.textContent = v === 0 ? key : v;
          if (v !== -1 || key === "x") group.append(text);
        }
      }
    }
  }
  inspect(x, y) {
    const { chart } = this,
      trace = chart.traces[0];
    this.ray.setFromCamera(
      { x: (x / chart.w) * 2 - 1, y: 1 - (y / chart.h) * 2 },
      this.camera,
    );
    const hit = this.ray.intersectObject(this.mesh)[0];
    if (!hit) return;
    const p = this.mesh.worldToLocal(hit.point.clone()),
      vertices = this.mesh.geometry.attributes.position;
    let best = Infinity,
      index = 0;
    for (const i of [hit.face.a, hit.face.b, hit.face.c]) {
      const distance = new THREE.Vector3()
        .fromBufferAttribute(vertices, i)
        .distanceToSquared(p);
      if (distance < best) {
        best = distance;
        index = i;
      }
    }
    const azimuth = (360 * (index % trace.cols)) / (trace.cols - 1) - 180;
    const elevation =
      (180 * Math.floor(index / trace.cols)) /
        (trace.z.length / trace.cols - 1) -
      90;
    return (
      "Az " +
      azimuth.toFixed(1) +
      "° · El " +
      elevation.toFixed(1) +
      "° · " +
      trace.surfacecolor[index].toPrecision(6) +
      " " +
      (trace.colorbar?.title?.text ?? "")
    );
  }
  snapshot() {
    const ratio = this.renderer.getPixelRatio();
    this.renderer.setPixelRatio(2);
    this.redraw();
    const url = this.canvas.toDataURL();
    this.renderer.setPixelRatio(ratio);
    this.redraw();
    return url;
  }
  dispose(reuse) {
    this.orbit.listeners.delete(this.redraw);
    this.scene.traverse((node) => {
      node.geometry?.dispose();
      node.material?.dispose();
    });
    if (!reuse) {
      this.renderer.dispose();
      this.renderer.forceContextLoss();
    }
    this.canvas.remove();
  }
}
