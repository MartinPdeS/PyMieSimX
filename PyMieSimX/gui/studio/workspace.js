import { displayScale, renderChart, refreshCharts, samples } from "./charts.js";
import { attachMaterials } from "./material-panel.js";
const $ = (selector) => document.querySelector(selector);
const page = location.pathname.replace(/^\/studio\//, "/");
const single = page === "/single",
  scan = page === "/experiment",
  population = page === "/population";
document.body.className = page.slice(1);
document.body.classList.toggle("dark", localStorage.studioTheme === "dark");
const status = (text, error = false) => {
  $("#status").textContent = text;
  $("#status").classList.toggle("error", error);
};
const theme = () =>
  document.body.classList.contains("dark") ? "dark" : "light";
const style = () => ({
  autosize: true,
  paper_bgcolor: "transparent",
  plot_bgcolor: "transparent",
  font: { color: getComputedStyle(document.body).getPropertyValue("--ink") },
  margin: { l: 65, t: 40, b: 55, r: 20 },
});
async function request(path, data, method = data ? "POST" : "GET") {
  const response = await fetch("/studio/api/v1/" + path, {
    method,
    headers: data ? { "Content-Type": "application/json" } : {},
    body: data ? JSON.stringify(data) : undefined,
  });
  if (!response.headers.get("content-type")?.includes("application/json"))
    throw Error(`Unexpected server response (HTTP ${response.status}). Please try again.`);
  const result = await response.json();
  if (!response.ok || result.error)
    throw Error(result.error || "Unable to complete the request.");
  return result;
}
const post = (action, setup, extra = "") =>
  request(action + "?theme=" + theme() + extra, setup);
function download(name, text) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  link.download = "pymiesimx_" + page.slice(1) + "." + name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
function field(parent, label, value, options, change) {
  const wrapper = document.createElement("label");
  wrapper.textContent = label;
  const input = document.createElement(options ? "select" : "input");
  if (options) {
    for (const item of options) {
      const option = new Option(item.label ?? item, item.value ?? item);
      option.selected = option.value === value;
      input.add(option);
    }
  } else if (typeof value === "boolean") {
    input.type = "checkbox";
    input.checked = value;
  } else input.value = value ?? "";
  if (change)
    input.onchange = () =>
      change(input.type === "checkbox" ? input.checked : input.value);
  wrapper.append(input);
  parent.append(wrapper);
  return input;
}
let schema,
  setup,
  initial,
  fields = [],
  scene,
  job,
  busy = false,
  csv = "",
  revision = 0;
const past = [],
  future = [];
const form = $("#inputs");
const closed = new Set(["Plot options"]);
function group(name) {
  const details = document.createElement("details");
  const title = document.createElement("summary");
  title.textContent = name;
  details.open = !closed.has(name);
  title.onclick = () => (details.open ? closed.add(name) : closed.delete(name));
  details.append(title);
  form.append(details);
  return details;
}
function edit(mutate, rebuild = true) {
  past.push(structuredClone(setup));
  if (past.length > 60) past.shift();
  future.length = 0;
  mutate(setup.controls);
  changed(rebuild);
}
function changed(rebuild = true) {
  revision++;
  if (rebuild) render();
  else {
    $("#undo").disabled = false;
    $("#redo").disabled = true;
    if (single) refreshPreview();
  }
  $("#csv").disabled = true;
  $("#results").replaceChildren();
  status("Edited · Run to update results");
}
function refreshPreview() {
  const c = setup.controls;
  const values = Object.fromEntries(
    fields.map((spec) => [spec.name, Number(c[spec.key])]),
  );
  const diameter = values.core_diameter ?? values.diameter;
  const innerThickness = values.inner_shell_thickness ?? 0;
  const thickness = values.shell_thickness ?? innerThickness + (values.outer_shell_thickness ?? 0);
  const particle = c["single-scatterer-type"];
  const nearField = c["single-representation"].startsWith("nearfields");
  const valid =
    [diameter, values.wavelength].every((v) => v > 0 && Number.isFinite(v)) &&
    Number.isFinite(thickness) &&
    innerThickness >= 0 && thickness >= innerThickness &&
    Number.isFinite(values.polarization);
  if (valid)
    scene?.showSetup({
      nearField,
      particle,
      source: c["single-source-type"],
      diameter,
      thickness,
      innerThickness,
      wavelength: values.wavelength,
      polarization: (values.polarization * Math.PI) / 180,
    });
  $("#scale").textContent = valid ? "" : "Check optical inputs";
}
const names = {
  Qsca: "Scattering efficiency",
  Qext: "Extinction efficiency",
  Qabs: "Absorption efficiency",
  Qback: "Backscattering efficiency",
  Qforward: "Forward scattering efficiency",
  Qpr: "Radiation pressure efficiency",
  Qratio: "Backscattering ratio",
  Csca: "Scattering cross section",
  Cext: "Extinction cross section",
  Cabs: "Absorption cross section",
  Cback: "Backscattering cross section",
  Cforward: "Forward scattering cross section",
  Cpr: "Radiation pressure cross section",
  Cratio: "Backscattering ratio × area",
  g: "Anisotropy factor",
  coupling: "Collected power",
};
const angular = (key) => schema.angular_measures.includes(key);
const description = (key) => names[key] ?? (angular(key)
  ? key.startsWith("M") ? "Mueller matrix element" : "Scattered Stokes component"
  : "Mie coefficient");
const picker = $("#measure-picker");
const addMeasure = $("#add-measure");
let draft;
if (scan) {
  const search = $("#measure-search");
  const list = $("#measure-list");
  const apply = $("#apply-measures");
  function updateSelection() {
    $("#measure-count").textContent = draft.size
      ? draft.size + " selected"
      : "Select at least one measure";
    apply.disabled = !draft.size;
  }
  addMeasure.onclick = () => {
    const controls = setup.controls;
    const choices =
      schema.measures[controls["scatterer-type"]][controls["detector-type"]]
        .filter((key) => angular(key) === angular(controls["measure-select"][0]));
    draft = new Set(controls["measure-select"]);
    search.value = "";
    list.replaceChildren();
    const groups = new Map();
    for (const key of choices) {
      const category = key.startsWith("Q")
        ? "Efficiencies and ratios"
        : key.startsWith("C")
          ? "Cross sections"
          : /^[ab]\d/.test(key)
            ? "Mie coefficients"
            : "Other measures";
      if (!groups.has(category)) {
        const group = document.createElement("fieldset");
        const legend = document.createElement("legend");
        legend.textContent = category;
        group.append(legend);
        groups.set(category, group);
        list.append(group);
      }
      const row = document.createElement("label");
      const input = document.createElement("input");
      input.type = "checkbox";
      input.value = key;
      input.checked = draft.has(key);
      const symbol = document.createElement("b");
      symbol.textContent = key;
      row.append(input, symbol, description(key));
      groups.get(category).append(row);
    }
    $("#no-measures").hidden = true;
    updateSelection();
    picker.showModal();
    list.scrollTop = 0;
    search.focus();
  };
  search.oninput = () => {
    const term = search.value.trim().toLowerCase();
    for (const row of list.querySelectorAll("label")) {
      row.hidden = !row.textContent.toLowerCase().includes(term);
    }
    for (const group of list.children)
      group.hidden = !group.querySelector("label:not([hidden])");
    $("#no-measures").hidden = !!list.querySelector("label:not([hidden])");
    list.scrollTop = 0;
  };
  list.onchange = ({ target }) => {
    if (target.checked) draft.add(target.value);
    else draft.delete(target.value);
    updateSelection();
  };
  $("#cancel-measures").onclick = () => picker.close();
  apply.onclick = () => {
    const next = [...draft];
    picker.close();
    if (
      next.length &&
      JSON.stringify(next) !== JSON.stringify(setup.controls["measure-select"])
    ) {
      edit((controls) => {
        controls["measure-select"] = next;
      });
    }
  };
}

function render() {
  const c = setup.controls;
  const bind = (parent, label, key, options) =>
    field(parent, label, c[key], options, (value) =>
      edit((controls) => {
        controls[key] = value;
        if (key === "single-representation" && value === "s1s2")
          controls["single-projection"] =
            setup.plot_settings.coordinate_system === "polar"
              ? "polar_1d"
              : "2d";
      }, !!options),
    );
  form.replaceChildren();
  fields = [];
  $("#undo").disabled = !past.length;
  $("#redo").disabled = !future.length;
  $("#theme").textContent = theme() === "dark" ? "Light mode" : "Dark mode";
  const sections = single
    ? ["single-source", "single-scatterer"]
    : scan
      ? ["source", "scatterer", "detector"]
      : ["population"];
  for (const section of sections) {
    const panel = group(
      section.endsWith("source")
        ? "Source"
        : section === "detector"
          ? "Detector"
          : "Particle",
    );
    const models = schema.models[section],
      selector = section + "-type";
    if (population) bind(panel, "Wavelength (nm)", "population-wavelength");
    else
      field(panel, "Model", c[selector], Object.keys(models), (value) =>
        edit((controls) => {
          for (const spec of models[c[selector]]) delete controls[spec.key];
          controls[selector] = value;
          if (scan) controls["x-axis-select"] = null;
        }),
      );
    const specs = models[population ? "Sphere" : c[selector]];
    for (const spec of specs) {
      fields.push(spec);
      c[spec.key] ??= spec.default;
      const input = bind(
        panel,
        spec.label + (spec.unit ? " (" + spec.unit + ")" : ""),
        spec.key,
      );
      input.title = spec.help || spec.label;
      if (spec.kind === "optics") {
        const hint = document.createElement("p");
        hint.textContent = spec.help;
        panel.append(hint);
        input.onchange = () => edit((controls) => {
          controls[spec.key] = input.value;
          controls["x-axis-select"] = null;
        });
      }
      if (schema[spec.kind] instanceof Array) {
        const list = document.createElement("datalist");
        list.id = "list-" + fields.length;
        for (const item of schema[spec.kind])
          list.append(new Option(item.label, item.value));
        panel.append(list);
        input.setAttribute("list", list.id);
      }
    }
  }
  const panel = group(population ? "Distribution" : "Analysis");
  if (single) {
    const names = [
      "S1 / S2",
      "Stokes I",
      "Stokes Q",
      "Stokes U",
      "Stokes V",
      "Phase function",
      "Far-field intensity",
      "Near-field |E|",
      "Near-field Ex",
      "Near-field Ey",
      "Near-field Ez",
    ];
    const reps = [
      "s1s2",
      "stokes",
      "stokes_q",
      "stokes_u",
      "stokes_v",
      "spf",
      "farfields",
      "nearfields",
      "nearfields_ex",
      "nearfields_ey",
      "nearfields_ez",
    ];
    if (c["single-scatterer-type"] !== "InfiniteCylinder") {
      reps.push("mueller", "mueller_stokes");
      names.push("Mueller matrix", "Mueller → Stokes");
    } else if (c["single-representation"].startsWith("mueller")) {
      c["single-representation"] = "s1s2";
    }
    bind(
      panel,
      "Representation",
      "single-representation",
      reps.map((value, i) => ({ value, label: names[i] })),
    );
    bind(panel, "Sampling", "single-sampling");
    if (c["single-representation"].startsWith("nearfields")) {
      for (const [key, label, token] of [
        ["single-nearfield-mode", "Absolute value", "absolute"],
        ["single-include-incident-field", "Incident field", "include"],
      ])
        field(panel, label, c[key].includes(token), null, (value) =>
          edit(() => {
            c[key] = value ? [token] : [];
          }),
        );
    }
    refreshPreview();
  } else if (scan) {
    const choices = schema.measures[c["scatterer-type"]][c["detector-type"]];
    c["measure-select"] = [...new Set(c["measure-select"])].filter((value) =>
      choices.includes(value),
    );
    if (!c["measure-select"].length) c["measure-select"] = [choices[0]];
    const selected = c["measure-select"];
    if (choices.some(angular))
      field(panel, "Response", angular(selected[0]) ? "angular" : "scalar", [
        { label: "Scalar measures", value: "scalar" },
        { label: "Mueller / Stokes", value: "angular" },
      ], (value) => edit((controls) => {
        controls["measure-select"] = value === "angular" ? ["M11", "M12", "M33", "M34"] : ["Qsca"];
        controls["x-axis-select"] = value === "angular" ? "scattering_angle" : null;
      }));
    if (angular(selected[0])) {
      c.scattering_angle ??= "90";
      bind(panel, "Scattering angle (°)", "scattering_angle");
    } else if (c["x-axis-select"] === "scattering_angle") {
      c["x-axis-select"] = null;
    }
    $("#measures").hidden = false;
    $("#selected-measures").replaceChildren(
      ...selected.map((key) => {
        const chip = document.createElement("span");
        const symbol = document.createElement("b");
        symbol.textContent = key;
        chip.append(symbol, description(key));
        if (selected.length > 1) {
          const remove = document.createElement("button");
          remove.textContent = "×";
          remove.setAttribute("aria-label", "Remove " + key);
          remove.onclick = () => {
            edit((controls) => {
              controls["measure-select"] = selected.filter(
                (value) => value !== key,
              );
            });
            addMeasure.focus();
          };
          chip.append(remove);
        }
        return chip;
      }),
    );
    field(
      panel,
      "X axis",
      c["x-axis-select"] || "",
      [
        { label: "Automatic", value: "" },
        ...(angular(selected[0]) ? ["scattering_angle"] : []),
        ...new Set(fields.flatMap((item) => item.kind === "optics"
          ? c[item.key].split("|").flatMap((part, i) => part.trim() ? ["optic_" + (i + 1) + ":angle"] : [])
          : [item.name])),
      ],
      (value) =>
        edit(() => {
          c["x-axis-select"] = value || null;
        }),
    );
    const hint = document.createElement("p");
    hint.textContent = "Sweep with start:end:count or comma-separated values.";
    panel.append(hint);
  } else {
    const type = c["population-distribution"];
    field(
      panel,
      "Distribution",
      type,
      ["monodisperse", "lognormal", "gaussian", "uniform"],
      (value) =>
        edit(() => {
          c["population-distribution"] = value;
          c["population-width"] = value === "gaussian" ? "50" : "1.2";
        }),
    );
    if (type !== "uniform")
      bind(
        panel,
        type === "lognormal" ? "Median (nm)" : "Diameter (nm)",
        "population-diameter",
      );
    if (type === "gaussian" || type === "lognormal")
      bind(
        panel,
        type === "gaussian" ? "Std. dev. (nm)" : "Geometric SD",
        "population-width",
      );
    if (type === "gaussian" || type === "uniform") {
      bind(panel, "Minimum (nm)", "population-minimum");
      bind(panel, "Maximum (nm)", "population-maximum");
    }
    if (type !== "monodisperse") bind(panel, "Sampling", "population-sampling");
    const concentration = group("Concentration");
    field(
      concentration,
      "Basis",
      c["population-concentration-basis"],
      ["number", "volume"],
      (value) =>
        edit(() => {
          c["population-concentration-basis"] = value;
          c["population-concentration"] = value === "volume" ? "0.001" : "1e9";
        }),
    );
    bind(
      concentration,
      c["population-concentration-basis"] === "volume"
        ? "Volume fraction"
        : "Particles/mL",
      "population-concentration",
    );
  }
  if ((single && c["single-representation"].startsWith("mueller")) ||
      (scan && c["measure-select"].some(angular))) {
    c.normalization ??= "mie";
    bind(panel, "Normalization", "normalization", schema.normalizations);
    if (single ? c["single-representation"] === "mueller_stokes" :
        c["measure-select"].some((key) => key.length === 1 && angular(key))) {
      c.stokes ??= "1,0,0,0";
      bind(panel, "Incident Stokes (I, Q, U, V)", "stokes");
    }
  }
  if (!population) {
    const plot = group("Plot options");
    if (single) {
      const projections = schema.projections[c["single-representation"]];
      if (!projections.some((item) => item.value === c["single-projection"])) {
        c["single-projection"] =
          c["single-representation"] === "s1s2" &&
          setup.plot_settings.coordinate_system === "polar"
            ? "polar_1d"
            : projections[0].value;
      }
      bind(plot, "Projection", "single-projection", projections);
    } else {
      bind(plot, "Projection", "plot-experiment-projection", [
        { value: "cartesian", label: "Cartesian" },
        { value: "polar", label: "Polar (angular X only)" },
      ]);
    }
    const prefix = single ? "plot-single-" : "plot-experiment-";
    const spatial =
      single && ["3d", "3d_radial"].includes(c["single-projection"]);
    const curves = scan || ["s1s2", "mueller", "mueller_stokes"].includes(c["single-representation"]);
    for (const [name, label, key] of [
      ["font-size", "Font size", "font_size"],
      ["line-width", "Line width", "line_width"],
      ["grid", "Grid", "show_grid"],
      ["legend", curves ? "Legend" : "Color scale", "show_legend"],
      ...(single
        ? [
            ["axes", "Axes", "show_axes"],
            ["source", "Source overlay", "show_source"],
          ]
        : [
            ["x-scale", "X scale", "x_scale"],
            ["y-scale", "Log Y", "log_y"],
          ]),
    ]) {
      if (!curves && name === "line-width") continue;
      if (!spatial && (name === "axes" || name === "source")) continue;
      if (!curves && !spatial && name === "grid") continue;
      const value =
        c[prefix + name] ??
        setup.plot_settings[key] ??
        schema.plot[key] ??
        false;
      const input = field(
        plot,
        label,
        value,
        key === "x_scale" ? ["linear", "log"] : null,
        async (next) => {
          if (!input.reportValidity()) return;
          const ready = lastFigure && !$("#csv").disabled;
          edit(() => {
            c[prefix + name] = typeof value === "number" ? Number(next) : next;
          }, false);
          if (ready) {
            const start = revision;
            await displayFigure(lastFigure, setup);
            if (start === revision && !busy) {
              $("#csv").disabled = false;
              status("Plot updated");
            }
          }
        },
      );
      if (typeof value === "number") {
        const font = key === "font_size";
        Object.assign(input, {
          type: "number",
          required: true,
          min: font ? 8 : 0.5,
          max: font ? 32 : 8,
          step: font ? 1 : 0.5,
        });
      }
    }
  }
}
let lastFigure;
async function displayFigure(figure, payload) {
  const { controls: c, plot_settings: settings } = payload;
  const prefix = single ? "plot-single-" : "plot-experiment-";
  const grid = c[prefix + "grid"] ?? settings.show_grid;
  const legend = c[prefix + "legend"] ?? settings.show_legend;
  const width = c[prefix + "line-width"] ?? settings.line_width;
  const logY = c[prefix + "y-scale"] ?? settings.log_y;
  const first = figure.data[0],
    spatial = first.type === "surface";
  if (spatial && !scene)
    throw Error("WebGL unavailable. Choose a 2D projection.");
  const data = figure.data
    .filter((t) => t.meta !== "source-schematic" || c["plot-single-source"])
    .map((t) => {
      if (t.meta === "source-schematic") return t;
      return { ...t, showscale: legend, line: { ...t.line, width } };
    });
  const layout = structuredClone(figure.layout);
  layout.font = { size: c[prefix + "font-size"] ?? settings.font_size };
  layout.showlegend = legend;
  layout.scene = { xaxis: { visible: c["plot-single-axes"] } };
  const panels = new Set(
    data
      .filter((t) => !t.meta)
      .map((t) => t.subplot ?? t.yaxis ?? (t.r ? "polar" : "y")),
  );
  for (const key of panels) {
    if (key.startsWith("polar")) {
      layout[key] = {
        angularaxis: { showgrid: grid },
        radialaxis: { showgrid: grid, type: logY ? "log" : "linear" },
      };
      continue;
    }
    const suffix = key.slice(1),
      linear = first.type === "heatmap";
    const x = (layout["xaxis" + suffix] ??= {}),
      y = (layout["yaxis" + suffix] ??= {});
    Object.assign(x, {
      showgrid: grid,
      type: linear ? "linear" : (c[prefix + "x-scale"] ?? settings.x_scale),
    });
    Object.assign(y, {
      showgrid: grid,
      type: !linear && logY ? "log" : "linear",
    });
  }
  const height = Math.max(settings.graph_height, panels.size * 245);
  $("#plot").style.height = height + "px";
  if (single) $("#optical-view").style.height = height + "px";
  $("#plot").classList.toggle("spatial", spatial);
  const fixed = settings.template !== "match-theme",
    dark = settings.template === "plotly_dark";
  const paper = fixed ? (dark ? "#20252b" : "white") : "";
  $("#plot").parentElement.style.setProperty(
    "--scene-paper",
    spatial ? paper : "",
  );
  $("#results").replaceChildren();
  await renderChart("plot", data, layout, {
    profile:
      layout.yaxis?.scaleanchor === "x"
        ? (trace, i, j) => {
            const target = $("#results");
            if (!trace) {
              target.replaceChildren();
              return;
            }
            if (!target.firstChild)
              target.append(document.createElement("article"));
            const n = trace.x.length;
            const lines = [
              {
                name:
                  "Along u · v = " + Number(trace.y[j].toPrecision(5)) + " nm",
                x: trace.x,
                y: trace.z.slice(j * n, (j + 1) * n),
              },
              {
                name:
                  "Along v · u = " + Number(trace.x[i].toPrecision(5)) + " nm",
                x: trace.y,
                y: Array.from(trace.y, (_, k) => trace.z[k * n + i]),
              },
            ];
            return renderChart(
              target.firstChild,
              lines,
              {
                xaxis: { title: { text: "Position (nm)" } },
                yaxis: { title: { text: "Field (V/m)" } },
              },
              { title: "Near-field profiles" },
            );
          }
        : null,
    title: $("#title").textContent,
    ink: fixed ? (dark ? "#e3eefc" : "#172e47") : "",
    background: spatial ? "" : paper,
    orbit: scene?.orbit,
  });
  if (single) scene?.syncPlot(grid);
}
async function run() {
  if (busy || !setup || !form.reportValidity()) return;
  const start = revision;
  $("#theme").disabled = true;
  const payload = structuredClone(setup);
  busy = true;
  $("#run").disabled = $("#csv").disabled = true;
  status("Calculating…");
  try {
    let result = await post("run", payload, single ? "&format=samples" : "");
    const grid = result.csv === null ? result.figure.data[0] : null;
    if (scan) {
      job = result.id;
      let delay = 50;
      while (["pending", "running"].includes(result.status)) {
        $("#cancel").hidden = result.status !== "pending";
        status(result.status === "pending" ? "Queued…" : "Running scan…");
        await new Promise((resolve) => setTimeout(resolve, delay));
        delay = Math.min(350, delay * 2);
        result = await post("result", payload, "&format=samples&id=" + job);
      }
      if (result.status !== "succeeded") throw Error(result.status);
    }
    if (revision !== start) {
      status("Edited · Run to update results");
      return;
    }
    if (population) {
      const { distribution: d, results, approximation } = result.population;
      const x = d.diameters_nm;
      const total = d.scattering_nm2.map((v, i) => v + d.absorption_nm2[i]);
      const bounds = [];
      for (const series of [total, d.number_fractions]) {
        const sum = series.reduce((a, b) => a + b, 0);
        let cumulative = 0;
        for (let i = 0; i < x.length; i++) {
          if (
            cumulative < 0.9995 * sum &&
            (cumulative += series[i]) >= 0.0005 * sum
          )
            bounds.push(x[i]);
        }
      }
      const lo = Math.min(...bounds),
        hi = Math.max(...bounds),
        pad = Math.max(0.1 * (hi - lo), 0.06 * lo);
      const width = x.map(
        (v, i) =>
          (0.8 * ((x[i + 1] ?? v) - (x[i - 1] ?? v))) /
            (i && i < x.length - 1 ? 2 : 1) || v * 0.08,
      );
      const layout = {
        ...style(),
        xaxis: {
          title: { text: "Diameter (nm)" },
          range: [Math.max(0, lo - pad), hi + pad],
        },
      };
      $("#setup-title").textContent = "Number fraction";
      $("#title").textContent = "Optical contributions by size";
      await renderChart(
        "optical-view",
        [
          {
            type: "bar",
            x,
            width,
            y: d.number_fractions,
            marker: { color: "#4786db" },
          },
        ],
        structuredClone(layout),
      );
      await renderChart(
        "plot",
        ["Scattering", "Absorption"].map((name, i) => ({
          name,
          type: "bar",
          x,
          width,
          y: i ? d.absorption_nm2 : d.scattering_nm2,
          marker: { color: i ? "#dd943f" : "#11998e" },
        })),
        {
          ...layout,
          barmode: "stack",
          legend: { orientation: "h", y: 1.15 },
          yaxis: { title: { text: "Contribution (nm²)" } },
        },
      );
      $("#scale").textContent = approximation;
      const table = document.createElement("table");
      for (const row of [
        ["Property", "Value", "Unit", "Definition"],
        ...results.map((item) => {
          const scale = displayScale(item.unit, Math.abs(item.value));
          return [
            item.parameter,
            item.value == null ? "—" : scale.tick(item.value, 6),
            scale.label,
            item.definition,
          ];
        }),
      ]) {
        const tr = table.insertRow();
        for (const value of row) tr.insertCell().textContent = value;
      }
      $("#results").replaceChildren(table);
    } else {
      $("#title").textContent = single
        ? result.summary.Representation
        : payload.controls["measure-select"].join(" · ");
      await displayFigure(result.figure, payload);
      lastFigure = result.figure;
    }
    if (revision === start) {
      csv = grid ?? result.csv;
      $("#csv").disabled = !csv;
      const fallback =
        scan &&
        payload.controls["plot-experiment-projection"] === "polar" &&
        !result.figure.data.some((trace) => trace.type === "scatterpolar");
      const summary = scan
        ? result.rows.toLocaleString() + " rows · Completed"
        : "Completed";
      status(
        fallback
          ? summary + " · Polar needs an angular X axis. Showing Cartesian."
          : summary,
      );
    }
  } catch (error) {
    status(error.message, true);
  } finally {
    $("#theme").disabled = false;
    busy = false;
    job = null;
    $("#cancel").hidden = true;
    $("#run").disabled = false;
  }
}
function load(data) {
  setup = structuredClone(initial);
  Object.assign(setup.controls, data?.controls);
  Object.assign(setup.plot_settings, data?.plot_settings);
  past.length = future.length = 0;
  revision++;
  render();
  run();
}
function historyMove(from, to) {
  if (!from.length) return;
  to.push(setup);
  setup = from.pop();
  changed();
}
window.addEventListener("unhandledrejection", (event) =>
  status(event.reason.message, true),
);
$("#run").onclick = run;
$("#cancel").onclick = async () => {
  if (job) await request("jobs/" + job, null, "DELETE");
};
$("#undo").onclick = () => historyMove(past, future);
$("#redo").onclick = () => historyMove(future, past);
$("#toggle").onclick = () => {
  $("aside").hidden = !$("aside").hidden;
};
$("#expand").onclick = () => {
  $("#expand").textContent = $("#charts").classList.toggle("full")
    ? "Restore"
    : "Expand";
};
$("#theme").onclick = () => {
  if (busy) return;
  document.body.classList.toggle("dark");
  localStorage.studioTheme = theme();
  render();
  refreshCharts();
};
$("#reset").onclick = () =>
  edit(() => {
    setup = structuredClone(initial);
  });
$("#python").onclick = async () =>
  download("py", (await post("python", setup)).source);
$("#csv").onclick = () => {
  if (typeof csv === "string") return download("csv", csv);
  const x = samples(csv.x),
    y = samples(csv.y),
    z = samples(csv.z);
  const surface = csv.type === "surface";
  const values = surface ? samples(csv.surfacecolor) : z;
  const rows = [surface ? "series,x,y,z,value" : "series,x,y,value"];
  for (let i = 0; i < values.length; i++) {
    const row = surface
      ? [x[i], y[i], z[i], values[i]]
      : [x[i % x.length], y[Math.floor(i / x.length)], values[i]];
    rows.push(
      "value," + row.map((v) => (Number.isFinite(v) ? v : "")).join(","),
    );
  }
  download("csv", rows.join("\n") + "\n");
};
$("#save").onclick = async () => {
  await post("validate", setup);
  const json = JSON.stringify(setup, null, 2);
  download(
    "json",
    new Blob([json]).size > 32000 ? JSON.stringify(setup) : json,
  );
};
$("#open").onclick = () => $("#file").click();
$("#file").onchange = async (event) => {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file) return;
  try {
    if (busy) throw Error("Wait for the current run to finish.");
    if (file.size > 32000) throw Error("File exceeds the setup size limit.");
    const data = JSON.parse(await file.text());
    if (data.page !== page)
      throw Error("Open this file in its original workspace.");
    await post("validate", data);
    load(data);
  } catch (error) {
    status(error.message, true);
  }
};
$("#link").onclick = async () => {
  const { token } = await post("share", setup);
  const url = location.origin + location.pathname + "?simulation=" + token;
  try {
    await navigator.clipboard.writeText(url);
    status("Link copied");
  } catch {
    prompt("Copy simulation link", url);
  }
};
form.onsubmit = (event) => event.preventDefault();
document.onkeydown = (event) => {
  if (!(event.ctrlKey || event.metaKey) || $("dialog[open]")) return;
  if (event.key === "Enter") {
    event.preventDefault();
    document.activeElement.blur();
    run();
  }
  if (event.key === "b") {
    event.preventDefault();
    $("#toggle").click();
  }
  if (event.key.toLowerCase() === "z" && !event.target.matches("input")) {
    event.preventDefault();
    $(event.shiftKey ? "#redo" : "#undo").click();
  }
};
try {
  schema = await request("schema");
  const defaults = single
    ? schema.defaults.particle_explorer
    : schema.defaults.parameter_sweep;
  const controls = single
    ? {
        "plot-single-source": false,
        "plot-single-axes": false,
        "single-source-type": defaults.source_type,
        "single-scatterer-type": defaults.scatterer_type,
        "single-representation": defaults.representation,
        "single-projection": defaults.projection,
        "single-sampling": String(defaults.sampling),
        "single-nearfield-mode": ["absolute"],
        "single-include-incident-field": ["include"],
      }
    : scan
      ? {
          "source-type": defaults.source_type,
          "scatterer-type": defaults.scatterer_type,
          "detector-type": defaults.detector_type,
          "measure-select": ["Qsca"],
          "plot-experiment-projection": "cartesian",
        }
      : {
          "population-wavelength": "650",
          "population-distribution": "lognormal",
          "population-diameter": "500",
          "population-width": "1.2",
          "population-minimum": "100",
          "population-maximum": "1000",
          "population-sampling": "128",
          "population-concentration-basis": "number",
          "population-concentration": "1e9",
        };
  const preferences = JSON.parse(
    localStorage.getItem("studio.plot." + page) || "{}",
  );
  if (scan && preferences.coordinate_system)
    controls["plot-experiment-projection"] = preferences.coordinate_system;

  initial = {
    v: 1,
    page,
    controls,
    plot_settings: population
      ? {}
      : { ...schema.plot, font_size: 14, ...preferences },
  };
  if (single) {
    try {
      scene = await import("./optics.js");
    } catch {
      $("#optical-view").textContent =
        "WebGL is unavailable. Use a 2D projection for analysis.";
    }
  }
  attachMaterials({
    schema,
    field,
    request,
    style,
    apply: (key, value) =>
      edit((c) => {
        c[key] = value;
      }),
    targets: () =>
      fields.filter((spec) => ["material", "medium"].includes(spec.kind)),
  });
  const params = new URLSearchParams(location.search);
  if (params.has("simulation")) {
    params.set("page", page);
    try {
      load((await request("setup?" + params)).setup);
    } catch (error) {
      setup = structuredClone(initial);
      render();
      $("#run").disabled = false;
      status(error.message, true);
    }
  } else load();
} catch (error) {
  status(error.message, true);
}
