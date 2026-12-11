document.addEventListener("click", (event) => {
    const menu = document.querySelector(".bench-run-menu[open]");
    if (menu && !menu.contains(event.target)) menu.open = false;
});

document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const menu = document.querySelector(".bench-run-menu[open]");
    if (!menu) return;
    menu.open = false;
    if (menu.contains(event.target)) menu.querySelector("summary").focus();
});
