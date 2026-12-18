(() => {
  "use strict";
  const byId = (id) => document.getElementById(id);
  const undo = [],
    redo = [];
  let historyOwner, focusValue;
  const field =
    ".field-input input[id], input.field-input[id],textarea.field-input[id]";
  const compact = matchMedia("(min-width:1081px)");

  function navigation(collapsed) {
    document.documentElement.classList.toggle("compact-nav", collapsed);
    const toggle = byId("nav-toggle");
    if (toggle) {
      toggle.setAttribute("aria-expanded", String(!collapsed));
      toggle.title =
        (collapsed ? "Expand" : "Collapse") + " navigation (Ctrl or ⌘ + B)";
    }
    sessionStorage.setItem("compact-nav", String(collapsed));
    window.dispatchEvent(new Event("resize"));
  }

  function split(percent) {
    const divider = byId("analysis-divider");
    if (!divider) return;
    const bounded = Math.min(65, Math.max(30, Math.round(percent)));
    divider.setAttribute("aria-valuenow", bounded);
    divider.parentElement.style.setProperty("--setup-width", bounded + "%");
    sessionStorage.setItem("setup-width", String(bounded));
  }

  function syncHistory() {
    if (byId("undo-field") !== historyOwner) {
      historyOwner = byId("undo-field");
      undo.length = redo.length = 0;
    }
    if (!historyOwner) return;
    for (const [stack, button] of [
      [undo, historyOwner],
      [redo, byId("redo-field")],
    ]) {
      while (stack.length && !stack.at(-1).target.isConnected) stack.pop();
      button.disabled = !stack.length;
    }
  }

  function applyEdit(reverse) {
    syncHistory();
    if (!historyOwner) return;
    const [from, to] = reverse ? [undo, redo] : [redo, undo];
    const edit = from.at(-1);
    if (!edit) return;
    const { target, before, after } = edit;
    const id = target.id.startsWith("{") ? JSON.parse(target.id) : target.id;
    const value = reverse ? before : after;
    window.dash_clientside.set_props(id, {
      value:
        target.type === "number"
          ? value === ""
            ? null
            : Number(value)
          : value,
    });
    to.push(from.pop());
    syncHistory();
  }

  document.addEventListener("focusin", ({ target }) => {
    if (target.matches(field)) focusValue = target.value;
  });
  document.addEventListener(
    "change",
    ({ target }) => {
      if (
        !target.matches(field) ||
        !target.closest("#page-content") ||
        target.value === focusValue
      )
        return;
      syncHistory();
      if (!historyOwner) return;
      undo.push({ target, before: focusValue, after: target.value });
      focusValue = target.value;
      if (undo.length > 100) undo.shift();
      redo.length = 0;
      syncHistory();
    },
    true,
  );

  document.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    switch (button?.id) {
      case "nav-toggle":
        navigation(!document.documentElement.classList.contains("compact-nav"));
        break;
      case "undo-field":
        applyEdit(true);
        break;
      case "redo-field":
        applyEdit(false);
        break;
      case "keyboard-help":
        byId("shortcuts").showModal();
        break;
      case "close-shortcuts":
        byId("shortcuts").close();
        break;
    }
    if (
      compact.matches &&
      document.documentElement.classList.contains("compact-nav") &&
      event.target.closest("#calculator-menu summary")
    )
      navigation(false);
  });

  document.addEventListener("keydown", (event) => {
    if (event.defaultPrevented || event.isComposing || byId("shortcuts")?.open)
      return;
    if (
      event.target.id === "analysis-divider" &&
      ["ArrowLeft", "ArrowRight"].includes(event.key)
    ) {
      event.preventDefault();
      split(
        Number(event.target.getAttribute("aria-valuenow")) +
          (event.key === "ArrowRight" ? 2 : -2),
      );
      return;
    }
    if (!(event.metaKey || event.ctrlKey) || event.altKey) return;
    const key = event.key.toLowerCase();
    if (key === "enter") {
      const run = document.querySelector(
        "#page-content .bench-run-controls .toolbar-button-primary",
      );
      if (!run || run.disabled || event.repeat) return;
      event.preventDefault();
      event.target.blur();
      requestAnimationFrame(() => run.click());
    } else if (
      !event.target.closest(
        "input,textarea,select,[contenteditable=true],[role=combobox]",
      )
    ) {
      if (key === "b" && compact.matches) {
        event.preventDefault();
        byId("nav-toggle")?.click();
      } else if ((key === "z" || key === "y") && byId("undo-field")) {
        event.preventDefault();
        applyEdit(key === "z" && !event.shiftKey);
      }
    }
  });

  document.addEventListener("pointerdown", (event) => {
    if (event.target.id === "analysis-divider")
      event.target.setPointerCapture(event.pointerId);
  });
  document.addEventListener("pointermove", (event) => {
    if (
      event.target.id !== "analysis-divider" ||
      !event.target.hasPointerCapture(event.pointerId)
    )
      return;
    const bounds = event.target.parentElement.getBoundingClientRect();
    split((100 * (event.clientX - bounds.left)) / bounds.width);
  });
  document.addEventListener("dblclick", (event) => {
    if (event.target.id === "analysis-divider") split(38);
  });

  // Dash mounts the shell once and replaces page contents during navigation.
  const mounts = new MutationObserver((changes) => {
    for (const change of changes)
      for (const node of change.addedNodes) {
        if (!(node instanceof HTMLElement) || node.closest(".js-plotly-plot"))
          continue;
        if (
          node.id === "dashboard-sidebar" ||
          node.querySelector("#nav-toggle")
        )
          navigation(sessionStorage.getItem("compact-nav") === "true");
        if (
          node.id === "analysis-grid" ||
          node.querySelector("#analysis-divider")
        )
          split(Number(sessionStorage.getItem("setup-width")) || 38);
        if (
          node.matches(".workspace-banner, .field-input") ||
          node.querySelector(".workspace-banner, .field-input")
        )
          syncHistory();
      }
  });
  mounts.observe(document.body, { childList: true, subtree: true });
})();
