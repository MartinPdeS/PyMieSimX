(() => {
    const canRotate = matchMedia("(hover: hover) and (prefers-reduced-motion: no-preference)");
    let active;

    let meshPromise;

    const surfaceColors = Array.from({ length: 256 }, (_, index) => {
        const light = index / 255;
        return `rgb(${Math.round(4 + light * 7)}, ${Math.round(34 + light * 126)}, ${Math.round(100 + light * 112)})`;
    });

    function buildMesh(radii) {
        const vertices = [];
        const faces = [];
        const columns = radii[0].length;
        for (const [row, values] of radii.entries()) {
            const elevation = Math.PI * (row / (radii.length - 1) - 0.5);
            for (const [column, radius] of values.entries()) {
                const azimuth = 2 * Math.PI * column / (columns - 1);
                const ring = radius * Math.cos(elevation);
                vertices.push([radius * Math.sin(elevation), ring * Math.cos(azimuth), ring * Math.sin(azimuth)]);
                if (row && column) {
                    const last = row * columns + column;
                    faces.push({ a: last - columns - 1, b: last - columns, c: last, d: last - 1, depth: 0 });
                }
            }
        }
        return { vertices, faces, projected: vertices.map(() => [0, 0, 0]) };
    }

    function drawSurface(state) {
        const { canvas, mesh, context, yaw, pitch } = state;
        const width = canvas.clientWidth;
        const height = canvas.clientHeight;
        if (!width || !height) return;
        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        if (canvas.width !== Math.round(width * dpr) || canvas.height !== Math.round(height * dpr)) {
            canvas.width = Math.round(width * dpr);
            canvas.height = Math.round(height * dpr);
        }
        context.setTransform(dpr, 0, 0, dpr, 0, 0);
        context.fillStyle = "#041223";
        context.fillRect(0, 0, width, height);

        context.strokeStyle = "#12315a";
        context.lineWidth = 0.65;
        context.beginPath();
        for (let x = 0; x < width; x += 38) {
            context.moveTo(x, 0);
            context.lineTo(x, height);
        }
        for (let y = 16; y < height; y += 38) {
            context.moveTo(0, y);
            context.lineTo(width, y);
        }
        context.stroke();

        const centerX = width * 0.38;
        const centerY = height * 0.56;
        const scale = Math.min(width * 0.52, height * 0.92);
        const ay = yaw - 0.32;
        const ax = pitch + 0.13;
        const tilt = -0.21;
        const cy = Math.cos(ay), sy = Math.sin(ay);
        const cx = Math.cos(ax), sx = Math.sin(ax);
        const ct = Math.cos(tilt), st = Math.sin(tilt);
        const { vertices, faces, projected } = mesh;
        for (let index = 0; index < vertices.length; index++) {
            const [x, y, z] = vertices[index];
            const turnedX = cy * x + sy * z;
            const turnedZ = -sy * x + cy * z;
            const liftedY = cx * y - sx * turnedZ;
            const depth = sx * y + cx * turnedZ;
            const perspective = 3.8 / (3.8 - depth);
            const point = projected[index];
            point[0] = centerX + scale * perspective * (ct * turnedX - st * liftedY);
            point[1] = centerY + scale * perspective * (st * turnedX + ct * liftedY);
            point[2] = depth;
        }

        for (const face of faces) {
            face.depth = (projected[face.a][2] + projected[face.b][2] + projected[face.c][2] + projected[face.d][2]) / 4;
        }
        faces.sort((left, right) => left.depth - right.depth);

        context.lineWidth = 0.6;
        context.strokeStyle = "rgba(80, 203, 255, .60)";
        for (const face of faces) {
            const a = projected[face.a], b = projected[face.b], c = projected[face.c], d = projected[face.d];
            const ux = b[0] - a[0], uy = b[1] - a[1], uz = (b[2] - a[2]) * scale;
            const vx = d[0] - a[0], vy = d[1] - a[1], vz = (d[2] - a[2]) * scale;
            const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
            const norm = Math.hypot(nx, ny, nz) || 1;
            const light = Math.abs((-0.15 * nx - 0.6 * ny + 0.75 * nz) / norm);
            context.fillStyle = surfaceColors[Math.min(255, Math.round(light * 255))];
            context.beginPath();
            context.moveTo(a[0], a[1]);
            context.lineTo(b[0], b[1]);
            context.lineTo(c[0], c[1]);
            context.lineTo(d[0], d[1]);
            context.closePath();
            context.fill();
            context.stroke();
        }
    }

    function animate(state) {
        if (state.frame) return;

        let previousTime;
        function tick(time) {
            state.frame = 0;
            if (!state.canvas.isConnected) return;

            const elapsed = previousTime === undefined ? 16 : time - previousTime;
            previousTime = time;
            const easing = 1 - Math.exp(-elapsed / (state.returning ? 145 : 80));
            state.yaw += (state.targetYaw - state.yaw) * easing;
            state.pitch += (state.targetPitch - state.pitch) * easing;
            const distance = Math.hypot(state.targetYaw - state.yaw, state.targetPitch - state.pitch);
            if (distance < 0.0007) {
                state.yaw = state.targetYaw;
                state.pitch = state.targetPitch;
            } else {
                state.frame = requestAnimationFrame(tick);
            }
            drawSurface(state);
        }
        state.frame = requestAnimationFrame(tick);
    }

    function attach(canvas) {
        if (active?.canvas === canvas) return;
        active?.resize.disconnect();
        const context = canvas.getContext("2d");
        if (!context) return;
        const state = {
            canvas, context, yaw: 0, pitch: 0, targetYaw: 0, targetPitch: 0, frame: 0,
            returning: false,
            resize: new ResizeObserver(() => { if (state.mesh) drawSurface(state); }),
        };
        active = state;
        meshPromise ??= fetch(canvas.dataset.mesh).then(response => {
            if (!response.ok) throw new Error("Scattering surface unavailable");
            return response.json();
        }).then(buildMesh);
        meshPromise.then(mesh => {
            if (active !== state || !canvas.isConnected) return;
            state.mesh = mesh;
            canvas.classList.add("is-ready");
            state.resize.observe(canvas);
            drawSurface(state);
        }).catch(() => {
            meshPromise = undefined;
        });
    }

    const app = document.getElementById("react-entry-point") || document.body;
    function discover() {
        const canvas = app.querySelector(".home-hero-surface");
        if (canvas) attach(canvas);
        else if (active) {
            active.resize.disconnect();
            active = undefined;
        }
    }
    new MutationObserver(discover).observe(app, { childList: true, subtree: true });
    discover();

    document.addEventListener("pointermove", event => {
        if (!canRotate.matches || event.pointerType !== "mouse" || !active?.mesh) return;
        const banner = event.target.closest?.(".home-hero-main");
        if (!banner) return;
        const bounds = banner.getBoundingClientRect();
        active.returning = false;
        active.targetYaw = ((event.clientX - bounds.left) / bounds.width - 0.5) * 0.18;
        active.targetPitch = ((event.clientY - bounds.top) / bounds.height - 0.5) * 0.12;
        animate(active);
    }, { passive: true });

    function resetRotation() {
        if (!active?.mesh) return;
        active.returning = true;
        active.targetYaw = 0;
        active.targetPitch = 0;
        if (canRotate.matches) animate(active);
        else {
            active.yaw = 0;
            active.pitch = 0;
            drawSurface(active);
        }
    }

    document.addEventListener("pointerout", event => {
        const banner = event.target.closest?.(".home-hero-main");
        if (banner && !banner.contains(event.relatedTarget)) resetRotation();
    });
    canRotate.addEventListener("change", resetRotation);
})();
