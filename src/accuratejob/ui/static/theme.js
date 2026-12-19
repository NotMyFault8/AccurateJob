// 外观：跟随系统 / 浅色 / 深色。在 <head> 里同步加载，页面画出来之前就定好颜色，不会闪一下。
// 选择记在 localStorage；“跟随系统”时不设 data-theme，由 CSS 的 prefers-color-scheme 决定。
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
