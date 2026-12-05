(function () {
  "use strict";

  const storageKey = "raigulus-theme";
  const themes = ["", "ice", "toxic", "void", "light"];
  const names = { "": "Division", ice: "Ice", toxic: "Toxin", void: "Void", light: "Light" };
  const root = document.documentElement;
  let activeTheme = "";
  let control;

  function readTheme() {
    try {
      return window.localStorage.getItem(storageKey);
    } catch {
      return activeTheme;
    }
  }

  function applyTheme(selection) {
    activeTheme = themes.includes(selection) ? selection : "";
    if (activeTheme) {
      root.setAttribute("data-theme", activeTheme);
    } else {
      root.removeAttribute("data-theme");
    }

    if (control) {
      control.textContent = "Theme: " + names[activeTheme];
    }
  }

  function updateBrowserColor() {
    const meta = document.querySelector('meta[name="theme-color"]');
    if (!meta) return;

    const color = window.getComputedStyle(root).getPropertyValue("--page-bg").trim();
    if (color) meta.setAttribute("content", color);
  }

  function restoreTheme() {
    applyTheme(readTheme());
    updateBrowserColor();
  }

  function mountThemeControl() {
    let footer = document.querySelector(".footer-right") || document.querySelector("[data-theme-host]");
    if (!footer) {
      const shell = document.querySelector(".site-footer");
      if (!shell) return;
      footer = document.createElement("div");
      footer.className = "footer-right footer-right-fallback";
      shell.appendChild(footer);
    }

    control = document.createElement("button");
    control.type = "button";
    control.className = "theme-cycle";
    control.setAttribute("data-theme-cycle", "");
    control.textContent = "Theme: " + names[activeTheme];
    control.addEventListener("click", function () {
      const next = themes[(themes.indexOf(activeTheme) + 1) % themes.length];
      applyTheme(next);
      try {
        window.localStorage.setItem(storageKey, next);
      } catch {
        // If storage is unavailable, the selection still works on this page.
      }
      updateBrowserColor();
    });
    footer.appendChild(control);
  }

  // This script runs before the first stylesheet so navigation starts in the selected theme.
  applyTheme(readTheme());
  function initialize() {
    updateBrowserColor();
    mountThemeControl();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initialize, { once: true });
  } else {
    initialize();
  }

  window.addEventListener("pageshow", restoreTheme);
  window.addEventListener("storage", function (event) {
    if (event.key === storageKey || event.key === null) restoreTheme();
  });
}());
