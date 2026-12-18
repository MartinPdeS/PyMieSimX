const form = document.querySelector("#preferences");
const panels = form.querySelectorAll("[data-route]");
const status = form.querySelector("[role=status]");
for (const panel of panels) {
  const stored = JSON.parse(
    localStorage.getItem("studio.plot." + panel.dataset.route) || "{}",
  );
  for (const field of panel.querySelectorAll("[name]")) {
    if (field.name in stored)
      field[field.type === "checkbox" ? "checked" : "value"] =
        stored[field.name];
  }
}
form.onsubmit = (event) => {
  event.preventDefault();
  for (const panel of panels) {
    const settings = {};
    for (const field of panel.querySelectorAll("[name]")) {
      settings[field.name] =
        field.type === "checkbox"
          ? field.checked
          : field.type === "number"
            ? field.valueAsNumber
            : field.value;
    }
    localStorage.setItem(
      "studio.plot." + panel.dataset.route,
      JSON.stringify(settings),
    );
  }
  status.textContent = "Saved in this browser";
};
form.onreset = () => {
  for (const panel of panels)
    localStorage.removeItem("studio.plot." + panel.dataset.route);
  status.textContent = "Defaults restored";
};
