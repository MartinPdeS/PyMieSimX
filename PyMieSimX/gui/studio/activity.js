const $ = (selector) => document.querySelector(selector);
let paused = false,
  rows = [],
  offset = 0,
  sort = "visited_at",
  order = -1,
  generation = 0;
function table() {
  const columns = {
    visited_at: "Time (UTC)",
    location: "Location",
    path: "Page",
  };
  if ($("#addresses").checked) columns.ip_address = "IP address";
  const term = $("#search").value.trim().toLowerCase();
  const matches = rows.filter((row) =>
    [
      row.location,
      row.path,
      row.organization,
      ...($("#addresses").checked ? [row.ip_address] : []),
    ].some((value) => value.toLowerCase().includes(term)),
  );
  matches.sort((a, b) => order * a[sort].localeCompare(b[sort]));
  if (offset >= matches.length) offset = 0;
  $("#columns").replaceChildren();
  $("tbody").replaceChildren();
  for (const [key, name] of Object.entries(columns)) {
    const cell = document.createElement("th"),
      button = document.createElement("button");
    button.textContent =
      name + (key === sort ? (order === 1 ? " ↑" : " ↓") : "");
    button.onclick = () => {
      order = sort === key ? -order : 1;
      sort = key;
      offset = 0;
      table();
    };
    cell.append(button);
    $("#columns").append(cell);
  }
  $("#columns").append(document.createElement("th"));
  for (const row of matches.slice(offset, offset + 10)) {
    const tr = $("tbody").insertRow();
    for (const key of Object.keys(columns))
      tr.insertCell().textContent = row[key];
    const button = document.createElement("button");
    button.textContent = "View details";
    button.onclick = () => {
      const list = $("dialog dl");
      list.replaceChildren();
      for (const [key, label] of Object.entries({
        ...columns,
        ip_address: "IP address",
        organization: "Organization",
        user_agent: "User agent",
      })) {
        const dt = document.createElement("dt"),
          dd = document.createElement("dd");
        dt.textContent = label;
        dd.textContent = row[key];
        list.append(dt, dd);
      }
      $("dialog").showModal();
    };
    tr.insertCell().append(button);
  }
  $("#count").textContent = matches.length
    ? offset +
      1 +
      "–" +
      Math.min(matches.length, offset + 10) +
      " of " +
      matches.length
    : "No matching visits";
  $("#previous").disabled = !offset;
  $("#next").disabled = offset + 10 >= matches.length;
}
async function refresh(checkOnly = false) {
  const current = ++generation;
  try {
    const params = new URLSearchParams({
      period: $("#period").value,
      theme: localStorage.studioTheme,
      paused: String(checkOnly),
    });
    const response = await fetch("/studio/api/v1/activity?" + params, {
      cache: "no-store",
    });
    if (response.status === 401) {
      location.replace("/admin/login");
      return;
    }
    if (response.status === 204) return;
    const data = await response.json();
    if (current !== generation) return;
    rows = data.rows;
    $("#updated").textContent = data.totals[3];
    $("#scope").textContent = data.plots[0].layout.meta.scope;
    for (const [selector, values] of [
      [".total", data.totals],
      [".count", data.counts],
    ])
      document
        .querySelectorAll(selector)
        .forEach((el, i) => (el.textContent = values[i]));
    table();
    for (const [i, id] of ["traffic", "pages"].entries()) {
      const figure = data.plots[i];
      Plotly.react(id, figure.data, figure.layout, {
        responsive: true,
        displayModeBar: false,
      });
    }
  } catch {
    $("#updated").textContent = "Refresh failed. Try again.";
  }
}
$("#period").onchange = () => {
  offset = 0;
  refresh();
};
$("#pause").onclick = () => {
  paused = !paused;
  $("#pause").textContent = paused ? "Resume updates" : "Pause updates";
  if (!paused) refresh();
};
$("#refresh").onclick = () => refresh();
$("#search").oninput = () => {
  offset = 0;
  table();
};
$("#addresses").onchange = table;
$("#clear").onclick = () => {
  $("#search").value = "";
  offset = 0;
  table();
};
$("#previous").onclick = () => {
  offset -= 10;
  table();
};
$("#next").onclick = () => {
  offset += 10;
  table();
};
document.addEventListener("studio-theme", () => refresh());
window.addEventListener("pageshow", (event) => {
  if (event.persisted) refresh();
});
setInterval(() => refresh(paused), 30000);
refresh();
