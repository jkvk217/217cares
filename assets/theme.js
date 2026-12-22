/* Dark mode for Illinois Help Network.
 *
 * The header has a round button (#theme-toggle) that flips the page between
 * the light look and a dark look. The choice is stored in localStorage under
 * "217cares.theme" so every page opens the same way. Running this script in
 * <head> sets the theme before the first paint, so the page does not flash.
 */
(function () {
  "use strict";

  var KEY = "217cares.theme";
  var root = document.documentElement;

  function stored() {
    try {
      var value = localStorage.getItem(KEY);
      return value === "dark" || value === "light" ? value : null;
    } catch (e) {
      return null;                      /* storage blocked: start in light mode */
    }
  }

  function apply(theme) {
    if (theme === "dark") root.setAttribute("data-theme", "dark");
    else root.removeAttribute("data-theme");
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", theme === "dark" ? "#101613" : "#14503c");
  }

  apply(stored() || "light");

  function label(btn) {
    var es = (root.lang || "en").indexOf("es") === 0;
    var dark = root.getAttribute("data-theme") === "dark";
    var text = es ? "Modo oscuro" : "Dark mode";
    btn.setAttribute("aria-label", text);
    btn.setAttribute("title", text);
    btn.setAttribute("aria-pressed", dark ? "true" : "false");
  }

  function wire() {
    var btn = document.getElementById("theme-toggle");
    if (!btn) return;
    label(btn);
    btn.addEventListener("click", function () {
      var dark = root.getAttribute("data-theme") === "dark";
      var next = dark ? "light" : "dark";
      apply(next);
      try { localStorage.setItem(KEY, next); } catch (e) { /* ignore */ }
      label(btn);
    });
    /* The language pill on the directory switches text without a reload. */
    document.addEventListener("click", function (event) {
      var target = event.target;
      if (target && target.closest && target.closest(".lang-switch")) {
        setTimeout(function () { label(btn); }, 0);
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", wire);
  } else {
    wire();
  }
})();
