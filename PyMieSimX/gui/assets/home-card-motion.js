(() => {
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
    const hoverAvailable = matchMedia("(any-hover: hover)");
    const active = new Map();

    function svg(parent, name, attributes) {
        const node = document.createElementNS("http://www.w3.org/2000/svg", name);
        for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
        parent.append(node);
        return node;
    }

    // Sample the rendered paths, including Plotly's line simplification, in plot coordinates.
    function sampleCurve(path) {
        const length = path.getTotalLength();
        const points = Array.from({length: Math.ceil(length) + 1}, (_, i) =>
            path.getPointAtLength(Math.min(i, length)));
        return x => {
            let left = 0, right = points.length - 1;
            while (right - left > 1) {
                const mid = Math.floor((left + right) / 2);
                if (points[mid].x < x) left = mid;
                else right = mid;
            }
            const a = points[left], b = points[right];
            return a.y + (b.y - a.y) * (x - a.x) / (b.x - a.x || 1);
        };
    }

    function start(card) {
        if (active.has(card) || reducedMotion.matches) return;
        const image = card.querySelector("img[data-motion-src]");
        if (image) {
            const poster = image.src;
            image.src = image.dataset.motionSrc;
            active.set(card, () => { image.src = poster; });
            return;
        }

        const plot = card.querySelector(".js-plotly-plot");
        const layer = plot?.querySelector(".scatterlayer");
        const paths = layer?.querySelectorAll(".trace .js-line");
        if (paths?.length !== 2) return;

        const group = svg(layer, "g", {"class": "home-graph-motion", "pointer-events": "none"});
        const curves = Array.from(paths, sampleCurve);
        const first = paths[0].getPointAtLength(0).x;
        const span = paths[0].getPointAtLength(paths[0].getTotalLength()).x - first;
        const edge = svg(group, "line", {"stroke-width": 1.4});
        let draw;
        if (card.id === "home-workflow-experiment") {
            edge.setAttribute("stroke", "#8094a6");
            edge.setAttribute("y1", 0);
            edge.setAttribute("y2", plot._fullLayout.yaxis._length);
            const markers = Array.from(paths, p => svg(group, "circle", {
                r: 4.5, fill: getComputedStyle(p).stroke, stroke: "white", "stroke-width": 1.8
            }));
            draw = progress => {
                const x = first + span * (0.04 + 0.92 * progress);
                edge.setAttribute("x1", x);
                edge.setAttribute("x2", x);
                markers.forEach((marker, i) => {
                    marker.setAttribute("cx", x);
                    marker.setAttribute("cy", curves[i](x));
                });
            };
        } else {
            const yZero = plot._fullLayout.yaxis.l2p(0);
            const startX = first + span * 0.22;
            const shaded = svg(group, "polygon", {fill: "#2d9891", "fill-opacity": 0.45});
            edge.setAttribute("stroke", "#24847e");
            edge.setAttribute("y2", yZero);
            draw = progress => {
                const endX = startX + span * 0.46 * progress;
                const boundary = [];
                for (let x = startX; x < endX; x += 2) {
                    boundary.push([x, Math.max(curves[0](x), curves[1](x))]);
                }
                const y = Math.max(curves[0](endX), curves[1](endX));
                shaded.setAttribute("points", [[startX, yZero], ...boundary, [endX, y], [endX, yZero]].join(" "));
                edge.setAttribute("x1", endX);
                edge.setAttribute("x2", endX);
                edge.setAttribute("y1", y);
            };
        }
        let frame;
        active.set(card, () => { cancelAnimationFrame(frame); group.remove(); });
        const started = performance.now();
        function tick(now) {
            if (!group.isConnected) { stop(card); return; }
            const t = Math.min(1, (now - started) / 1900);
            group.style.opacity = Math.min(1, t * 9, (1 - t) * 9);
            draw(t * t * (3 - 2 * t));
            if (t < 1) frame = requestAnimationFrame(tick);
            else stop(card);
        }
        frame = requestAnimationFrame(tick);
    }

    function stop(card) {
        active.get(card)?.();
        active.delete(card);
    }

    for (const type of ["pointerover", "focusin", "pointerout", "focusout"]) {
        document.addEventListener(type, event => {
            const card = event.target.closest?.(".home-workflow-tile");
            if (!card || card.contains(event.relatedTarget)) return;
            if (type.startsWith("pointer") && (!hoverAvailable.matches || event.pointerType === "touch")) return;
            if (type === "focusin" && !card.matches(":focus-visible")) return;
            if (type === "pointerover" || type === "focusin") start(card);
            else stop(card);
        });
    }
    reducedMotion.addEventListener("change", () => { for (const card of active.keys()) stop(card); });
    window.addEventListener("pagehide", () => { for (const card of active.keys()) stop(card); });
})();
