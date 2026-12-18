if (document.body.classList.contains("resource")) {
  const button = document.querySelector("#theme");
  function theme(dark) {
    document.body.classList.toggle("dark", dark);
    button.textContent = dark ? "Light mode" : "Dark mode";
    localStorage.studioTheme = dark ? "dark" : "light";
    document.dispatchEvent(new Event("studio-theme"));
  }
  theme(localStorage.studioTheme === "dark");
  button.onclick = () => theme(!document.body.classList.contains("dark"));
}
const currentTopic = document.querySelector('.topics [aria-current="page"]');
if (currentTopic) {
  const strip = currentTopic.parentElement;
  strip.scrollLeft = currentTopic.offsetLeft - strip.clientWidth / 2 + currentTopic.offsetWidth / 2;
}
