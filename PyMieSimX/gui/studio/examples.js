const filters = document.querySelector("#filters");
const buttons = [...filters.querySelectorAll("button")];
const cards = [...document.querySelectorAll(".example-grid article")].map(
  (card) => ({
    card,
    text: [
      card.dataset.topic,
      card.querySelector("h2").textContent,
      ...[...card.querySelectorAll("dd")].map((field) => field.textContent),
    ]
      .join(" ")
      .toLowerCase(),
  }),
);
const search = filters.elements.q;
const topic = filters.elements.topic;
const url = new URL(location.href);
let workspace =
  buttons.find(
    (button) => button.dataset.page === url.searchParams.get("workspace"),
  )?.dataset.page || "";
search.value = url.searchParams.get("q") || "";
topic.value = url.searchParams.get("topic") || "";
if (topic.selectedIndex < 0) topic.selectedIndex = 0;

function update() {
  const words = search.value.toLowerCase().trim().split(/\s+/);
  for (const button of buttons) {
    button.setAttribute(
      "aria-pressed",
      String(workspace === button.dataset.page),
    );
  }
  let visible = 0;
  for (const { card, text } of cards) {
    card.hidden =
      (workspace && card.dataset.page !== workspace) ||
      (topic.value && card.dataset.topic !== topic.value) ||
      !words.every((word) => text.includes(word));
    if (!card.hidden) visible++;
  }
  document.querySelector("#count").textContent =
    visible + " of " + cards.length + " examples";
  document.querySelector("#no-results").hidden = visible !== 0;
  for (const [key, value] of Object.entries({
    workspace,
    topic: topic.value,
    q: search.value,
  })) {
    if (value) url.searchParams.set(key, value);
    else url.searchParams.delete(key);
  }
  history.replaceState(null, "", url);
}

for (const button of buttons) {
  button.onclick = () => {
    workspace = button.dataset.page;
    update();
  };
}
filters.oninput = update;
filters.onsubmit = (event) => event.preventDefault();
filters.onreset = () => {
  workspace = "";
  requestAnimationFrame(update);
};
filters.hidden = false;
update();
