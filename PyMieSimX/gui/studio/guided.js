const $ = (selector) => document.querySelector(selector);
const form = $("#guide-inputs");
const model = new URLSearchParams(new FormData(form));
const path = location.pathname;
const message = $("#status");
function exportFile(name, text) {
  const link = document.createElement("a");
  link.download = path.slice(1) + name;
  link.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
function graph(target, figure) {
  const layout = structuredClone(figure.layout);
  const dark = document.body.classList.contains("dark");
  delete layout.width;
  delete layout.height;
  Object.assign(layout, {
    autosize: true,
    paper_bgcolor: "transparent",
    plot_bgcolor: "transparent",
    font: { ...layout.font, color: dark ? "#deebf7" : "#243f5b" },
  });
  for (const key of ["xaxis", "yaxis"])
    layout[key] = {
      ...layout[key],
      automargin: true,
      gridcolor: dark ? "#304862" : "#dce7f3",
    };
  return Plotly.react(target, structuredClone(figure.data), layout, {
    responsive: true,
    displaylogo: false,
  });
}
try {
  const response = await fetch("/studio/api/v1/guided" + path + "?" + model);
  const data = await response.json();
  if (!response.ok) throw Error(data.error);
  $("#output").hidden = false;
  for (const key of ["finding", "explanation", "cue", "code"])
    $("#" + key).textContent = data[key];
  $("#comparison").textContent = data.control
    ? data.labels.join(" / ")
    : data.labels[0];
  $("#advanced").href = data.advanced;
  $("#control-csv").hidden = $("#control-code").hidden = !data.control;
  if (data.control) {
    $("#control-code pre").textContent = data.control.code;
    $("#control-csv").onclick = () =>
      exportFile("-control.csv", data.control.csv);
  }
  $("#csv").onclick = () => exportFile(".csv", data.csv);
  $("#python").onclick = () => exportFile(".py", data.code);
  $("#share").onclick = async () => {
    const url = location.origin + data.share;
    try {
      await navigator.clipboard.writeText(url);
      message.textContent = "Link copied";
    } catch {
      prompt("Copy link", url);
    }
  };
  for (const [key, value] of Object.entries(data.metrics)) {
    const item = document.createElement("div"),
      number = document.createElement("strong");
    number.textContent = value;
    item.append(key, number);
    $("#metrics").append(item);
  }
  $("#explore summary").textContent = data.follow_up;
  $("#explore p").textContent = data.note;
  $("#explore").ontoggle = () => {
    if ($("#explore").open) graph("detail", data.detail);
  };
  const views = data.figures.map((figure, index) => {
    const view = document.createElement("div");
    view.className = "guide-chart";
    $("#plots").append(view);
    return view;
  });
  document.addEventListener("studio-theme", () => {
    views.forEach((view, index) => graph(view, data.figures[index]));
    if ($("#explore").open) graph("detail", data.detail);
  });
  await Promise.all(
    views.map((view, index) => graph(view, data.figures[index])),
  );
  message.textContent = "Completed";
  form.oninput = () => {
    message.textContent = "Edited · Run to update";
  };
} catch (error) {
  message.textContent = error.message;
  message.className = "error";
}
