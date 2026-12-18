(() => {
    const lessons = {
        rayleigh: {
            title: "Relative error (%)", limit: 25, target: 5, start: 196,
            summary: ([, error, size, mie, rayleigh]) =>
                [error.toFixed(2) + "% error", "x = " + size.toFixed(3),
                 "Mie " + mie.toPrecision(4), "Rayleigh " + rayleigh.toPrecision(4)]
        },
        resonances: {
            title: "Scattering efficiency", limit: 5, target: 1, start: 705,
            summary: ([, efficiency, area, crossSection]) =>
                ["Qsca " + efficiency.toFixed(3), "Area " + area.toPrecision(3) + " µm²",
                 "Cross section " + crossSection.toPrecision(3) + " µm²"]
        },
        collection: {
            title: "Scattered power collected (%)", limit: 100, target: 50, start: 0.5,
            summary: ([, fraction, angle, power]) =>
                [fraction.toFixed(2) + "% collected", "Half-angle " + angle.toFixed(1) + "°",
                 power.toFixed(2) + " µW"]
        }
    };
    for (const panel of document.querySelectorAll(".mie-lesson")) {
        const name = panel.dataset.lesson;
        const lesson = lessons[name];
        const rows = JSON.parse(panel.dataset.samples);
        const horizontal = name === "collection" ? "Detector NA" : "Diameter (nm)";
        const x = index => 44 + 480 * index / (rows.length - 1);
        const y = value => 195 - 166 * value / lesson.limit;
        const points = rows.map((row, i) => x(i) + "," + y(row[1])).join(" ");
        const initial = rows.findIndex(row => row[0] === lesson.start);
        panel.innerHTML = `
            <label for="${name}-range">${horizontal} <strong></strong></label>
            <svg viewBox="0 0 555 228" role="img" aria-label="${lesson.title} versus ${horizontal}">
                <text x="44" y="16">${lesson.title}</text>
                <path d="M44 29V195H524" stroke="currentColor" fill="none" opacity=".55"/>
                <text x="37" y="34" text-anchor="end">${lesson.limit}</text>
                <text x="37" y="200" text-anchor="end">0</text>
                <text x="44" y="218">${rows[0][0]}</text>
                <text x="284" y="218" text-anchor="middle">${horizontal}</text>
                <text x="524" y="218" text-anchor="end">${rows.at(-1)[0]}</text>
                <path d="M44 ${y(lesson.target)}h480" stroke="currentColor" opacity=".6" stroke-dasharray="5 4"/>
                <text x="37" y="${y(lesson.target)+5}" text-anchor="end">${lesson.target}</text>
                <polyline points="${points}" fill="none" stroke="#148b9c" stroke-width="2.8"/>
                <line y2="195" stroke="currentColor" stroke-dasharray="3 3"/>
                <circle r="6" fill="#ec8236" stroke="currentColor"/>
            </svg>
            <input id="${name}-range" type="range" min="0" max="${rows.length - 1}" value="${initial}">
            <output for="${name}-range"></output>`;
        const slider = panel.querySelector("input");
        const marker = panel.querySelector("circle");
        const guide = panel.querySelector("line");
        function update() {
            const index = slider.valueAsNumber;
            const row = rows[index];
            slider.setAttribute("aria-valuetext", row[0] + (name === "collection" ? "" : " nm"));
            panel.querySelector("strong").textContent = row[0];
            marker.setAttribute("cx", x(index));
            marker.setAttribute("cy", y(row[1]));
            guide.setAttribute("x1", x(index));
            guide.setAttribute("x2", x(index));
            guide.setAttribute("y1", y(row[1]));
            panel.querySelector("output").textContent = lesson.summary(row).join("  ·  ");
        }
        slider.addEventListener("input", update);
        update();
    }
})();
