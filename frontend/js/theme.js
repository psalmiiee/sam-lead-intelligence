/* Theme toggle: light/dark, persisted in localStorage. Default is light. */
(function () {
  var KEY = "leadintel-theme";

  function getStored() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }
  function setStored(v) {
    try { localStorage.setItem(KEY, v); } catch (e) { /* ignore */ }
  }
  function current() {
    var v = getStored();
    return v === "dark" ? "dark" : "light";
  }
  function updateButton(theme) {
    var btn = document.getElementById("themeToggleBtn");
    if (!btn) return;
    // Button shows the theme you will switch to when clicked.
    btn.textContent = theme === "light" ? "Switch to dark theme" : "Switch to light theme";
    if (typeof btn.setAttribute === "function") {
      btn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
    }
    btn.title = btn.textContent;
  }
  function apply(theme) {
    try {
      if (document && document.documentElement && typeof document.documentElement.setAttribute === "function") {
        document.documentElement.setAttribute("data-theme", theme);
      }
    } catch (e) { /* ignore */ }
    try { updateButton(theme); } catch (e) { /* ignore */ }
  }

  function init() {
    try { apply(current()); } catch (e) { /* ignore */ }
    var btn = document.getElementById("themeToggleBtn");
    if (!btn) return;
    try {
      if (!btn.dataset) btn.dataset = {};
      if (!btn.dataset.themeBound && typeof btn.addEventListener === "function") {
        btn.dataset.themeBound = "1";
        btn.addEventListener("click", function (e) {
          if (e && typeof e.preventDefault === "function") e.preventDefault();
          var next = current() === "light" ? "dark" : "light";
          setStored(next);
          apply(next);
        });
      }
    } catch (e) { /* ignore */ }
  }

  window.toggleTheme = function () {
    var next = current() === "light" ? "dark" : "light";
    setStored(next);
    apply(next);
  };

  // Apply immediately (may run before button exists), then bind on ready.
  try { apply(current()); } catch (e) { /* ignore */ }
  if (document && document.readyState === "loading" && typeof document.addEventListener === "function") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    try { init(); } catch (e) { /* ignore */ }
  }
})();
