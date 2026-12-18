export function attachMaterials({
  schema,
  field,
  request,
  apply,
  targets,
  style,
}) {
  const dialog = document.querySelector("dialog");
  const selectors = document.querySelector("#selectors");
  const target = document.querySelector("#target");
  const first = field(
    selectors,
    "Material",
    schema.material[0]?.value,
    schema.material,
  );
  const second = field(selectors, "Compare", "", [
    { value: "", label: "None" },
    ...schema.material,
  ]);
  const lower = field(selectors, "From (nm)", 400);
  const upper = field(selectors, "To (nm)", 1000);
  const probe = field(selectors, "Probe (nm)", 632.8);
  let revision = 0;
  async function compare() {
    const current = ++revision;
    const previous = target.value;
    const medium = schema.medium.some((item) => item.value === first.value);
    target.replaceChildren(
      ...targets()
        .filter((item) => medium || item.kind !== "medium")
        .map((item) => new Option(item.label, item.key)),
    );
    if ([...target.options].some((option) => option.value === previous))
      target.value = previous;
    const traces = [],
      labels = [];
    for (const [index, select] of [first, second].entries()) {
      if (!select.value) continue;
      const name = select.selectedOptions[0].text;
      try {
        const data = await request(
          "material?" +
            new URLSearchParams({
              id: select.value,
              lower_nm: lower.value,
              upper_nm: upper.value,
              wavelength_nm: probe.value,
            }),
        );
        const values = data.probe
          ? "n = " +
            data.probe[0].toPrecision(6) +
            " · k = " +
            data.probe[1].toPrecision(6)
          : "Probe outside range";
        labels.push(
          name +
            " · " +
            data.bounds.map(Math.round).join("–") +
            " nm · " +
            values,
        );
        for (const component of ["n", "k"]) {
          const suffix = component === "n" ? "" : "2";
          traces.push({
            name,
            x: data.nm,
            y: data[component],
            xaxis: "x" + suffix,
            yaxis: "y" + suffix,
            mode: "lines",
            line: { color: ["#438de2", "#17ab94"][index] },
            showlegend: !suffix,
          });
        }
      } catch (error) {
        labels.push(error.message);
      }
    }
    if (current !== revision) return;
    document.querySelector("#probe").textContent = labels.join("  /  ");
    Plotly.react(
      "spectrum",
      traces,
      {
        ...style(),
        grid: { rows: 1, columns: 2, pattern: "independent" },
        legend: { orientation: "h", y: 1.2 },
        xaxis: { title: { text: "Wavelength (nm)" } },
        xaxis2: { title: { text: "Wavelength (nm)" } },
        yaxis: { title: { text: "Index n" } },
        yaxis2: { title: { text: "Extinction k" } },
      },
      { responsive: true, displaylogo: false },
    );
  }
  selectors.onchange = compare;
  document.querySelector("#materials").disabled = !schema.material.length;
  document.querySelector("#materials").onclick = () => {
    dialog.showModal();
    compare();
  };
  document.querySelector("#apply").onclick = () => {
    if (target.value) {
      apply(target.value, first.value);
      dialog.close();
    }
  };
  document.querySelector("#close").onclick = () => dialog.close();
}
