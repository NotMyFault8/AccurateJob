// Appearance: System / Light / Dark. Loaded synchronously in <head> so colours are set before the first paint and nothing flashes.
// The choice is kept in localStorage; with "System" no data-theme is set and CSS prefers-color-scheme decides.
(function () {
  const KEY = "accuratejob.theme";
  const root = document.documentElement;
  const apply = (t) => { if (t === "light" || t === "dark") root.dataset.theme = t; else delete root.dataset.theme; };
  let theme = localStorage.getItem(KEY) || "system";
  apply(theme);
  window.setTheme = (t) => { theme = t; localStorage.setItem(KEY, t); apply(t); };
  document.addEventListener("DOMContentLoaded", () => {
    const sel = document.getElementById("theme-select");
    if (!sel) return;
    sel.value = theme;
    sel.onchange = () => window.setTheme(sel.value);
  });
})();
