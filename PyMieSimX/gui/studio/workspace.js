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
  const thickness = values.shell_thickness ?? 0;
  const particle = c["single-scatterer-type"];
  const nearField = c["single-representation"].startsWith("nearfields");
  const valid =
    [diameter, values.wavelength].every((v) => v > 0 && Number.isFinite(v)) &&
    Number.isFinite(thickness) &&
    thickness >= 0 &&
    Number.isFinite(values.polarization);
  if (valid)
    scene?.showSetup({
      nearField,
      particle,
      source: c["single-source-type"],
      diameter,
      thickness,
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
const description = (key) => names[key] ?? "Mie coefficient";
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
      schema.measures[controls["scatterer-type"]][controls["detector-type"]];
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
          controls["single-projection"] = setup.plot_settings.coordinate_system === "polar" ? "polar_1d" : "2d";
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
        ...new Set(fields.map((item) => item.name)),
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
  if (!population) {
    const plot = group("Plot options");
    if (single) {
      const projections = schema.projections[c["single-representation"]];
      if (!projections.some((item) => item.value === c["single-projection"])) {
        c["single-projection"] = c["single-representation"] === "s1s2" && setup.plot_settings.coordinate_system === "polar"
          ? "polar_1d" : projections[0].value;
      }
      bind(plot, "Projection", "single-projection", projections);
    } else {
      bind(plot, "Projection", "plot-experiment-projection", [
        { value: "cartesian", label: "Cartesian" },
        { value: "polar", label: "Polar (angular X only)" },
      ]);
    }
    const prefix = single ? "plot-single-" : "plot-experiment-";
    const spatial = single && ["3d", "3d_radial"].includes(c["single-projection"]);
    const curves = scan || c["single-representation"] === "s1s2";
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
        (next) =>
          edit(() => {
            c[prefix + name] = typeof value === "number" ? Number(next) : next;
          }, false),
      );
      if (typeof value === "number") {
        const font = key === "font_size";
        Object.assign(input, {
          type: "number", required: true,
          min: font ? 8 : 0.5, max: font ? 32 : 8, step: font ? 1 : 0.5,
        });
      }
    }
  }
}
const plotOptions = { responsive: true, displaylogo: false, scrollZoom: true };
async function run() {
  if (busy || !setup || !form.reportValidity()) return;
  const start = revision;
  $("#theme").disabled = true;
  const payload = structuredClone(setup);
  busy = true;
  $("#run").disabled = $("#csv").disabled = true;
  status("Calculating…");
  try {
    let result = await post("run", payload);
    if (scan) {
      job = result.id;
      while (["pending", "running"].includes(result.status)) {
        $("#cancel").hidden = result.status !== "pending";
        status(result.status === "pending" ? "Queued…" : "Running scan…");
        await new Promise((resolve) => setTimeout(resolve, 350));
        result = await post("result", payload, "&id=" + job);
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
      await Plotly.react(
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
        plotOptions,
      );
      await Plotly.react(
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
        plotOptions,
      );
      $("#scale").textContent = approximation;
      const table = document.createElement("table");
      for (const row of [
        ["Property", "Value", "Unit", "Definition"],
        ...results.map((item) => [
          item.parameter,
          item.value == null ? "—" : Number(item.value.toPrecision(6)),
          item.unit,
          item.definition,
        ]),
      ]) {
        const tr = table.insertRow();
        for (const value of row) tr.insertCell().textContent = value;
      }
      $("#results").replaceChildren(table);
    } else {
      const { data, layout } = result.figure;
      if (payload.plot_settings.graph_height) {
        $("#plot").style.height = payload.plot_settings.graph_height + "px";
        if (single) $("#optical-view").style.height = $("#plot").style.height;
      }
      const fixedTheme = payload.plot_settings.template !== "match-theme";
      const spatial = single && data.some((trace) => trace.type === "surface");
      $("#plot").classList.toggle("fixed-theme", fixedTheme);
      delete layout.height;
      delete layout.width;
      Object.assign(layout, {
        autosize: true,
        title: { text: "" },
        margin: { l: 55, r: 30, b: 65, t: 42 },
        paper_bgcolor: fixedTheme && !spatial ? layout.plot_bgcolor : "transparent",
      });
      $("#title").textContent = single
        ? result.summary.Representation
        : payload.controls["measure-select"].join(" · ");
      $("#plot").classList.toggle("spatial", spatial);
      // The floor sits behind Plotly, so paint fixed backgrounds below both layers.
      $("#plot").parentElement.style.setProperty("--scene-paper", spatial && fixedTheme ? layout.plot_bgcolor : "");
      if (spatial && scene) {
        Object.assign(layout.scene, {
          camera: scene.sharedCamera(layout.scene.xaxis.visible),
          bgcolor: "transparent",
          dragmode: "orbit",
        });
        layout.margin = { l: 12, r: 12, t: 12, b: 12 };
        // Keep the color scale separate from the object and the orientation indicator.
        data[0].colorbar = {
          ...data[0].colorbar,
          len: 0.72,
          thickness: 15,
        };
      }
      await Plotly.react("plot", data, layout, plotOptions);
      if (single) scene?.syncPlot(spatial ? layout.scene.xaxis.showgrid : layout.xaxis.showgrid);
    }
    if (revision === start) {
      csv = result.csv;
      $("#csv").disabled = !csv;
      const fallback = scan && payload.controls["plot-experiment-projection"] === "polar"
        && !result.figure.data.some((trace) => trace.type === "scatterpolar");
      const summary = scan ? result.rows.toLocaleString() + " rows · Completed" : "Completed";
      status(fallback ? summary + " · Polar needs an angular X axis. Showing Cartesian." : summary);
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
  for (const node of document.querySelectorAll("article .js-plotly-plot")) {
    if (node.classList.contains("fixed-theme")) continue;
    const ink = style().font.color;
    Plotly.relayout(node, {
      "font.color": ink,
      plot_bgcolor: "transparent",
      "scene.bgcolor": "transparent",
      "xaxis.color": ink,
      "yaxis.color": ink,
    });
  }
};
$("#reset").onclick = () =>
  edit(() => {
    setup = structuredClone(initial);
  });
$("#python").onclick = async () =>
  download("py", (await post("python", setup)).source);
$("#csv").onclick = () => download("csv", csv);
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
const observer = new ResizeObserver((entries) => {
  for (const { target } of entries)
    if (target.clientWidth && target.data) Plotly.Plots.resize(target);
});
observer.observe($("#plot"));
if (population) observer.observe($("#optical-view"));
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
