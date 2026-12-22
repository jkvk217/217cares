/* Dark mode for Illinois Help Network.
 *
 * Every .theme-toggle button flips the page between the light look and a dark
 * look. Phones use the round button in the header. On desktop that button is
 * replaced by a pill above the English / Español switch, styled like it. The
 * choice is stored in localStorage under "217cares.theme" so every page opens
 * the same way. Running this script in <head> sets the theme before the first
 * paint, so the page does not flash.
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

  function buttons() {
    return document.querySelectorAll(".theme-toggle");
  }

  function label() {
    var es = (root.lang || "en").indexOf("es") === 0;
    var dark = root.getAttribute("data-theme") === "dark";
    var text = dark ? (es ? "Modo claro" : "Light mode") : (es ? "Modo oscuro" : "Dark mode");
    Array.prototype.forEach.call(buttons(), function (btn) {
      btn.setAttribute("aria-label", text);
      btn.setAttribute("title", text);
      btn.setAttribute("aria-pressed", dark ? "true" : "false");
      var visible = btn.querySelector(".theme-toggle-label");
      if (visible) visible.textContent = text;
    });
  }

  function wire() {
    var all = buttons();
    if (!all.length) return;
    label();
    Array.prototype.forEach.call(all, function (btn) {
      btn.addEventListener("click", function () {
        var dark = root.getAttribute("data-theme") === "dark";
        var next = dark ? "light" : "dark";
        apply(next);
        try { localStorage.setItem(KEY, next); } catch (e) { /* ignore */ }
        label();
      });
    });
    /* The language pill on the food and resources pages switches text without
     * a reload, so the button label follows the page language. */
    if (typeof MutationObserver !== "undefined") {
      new MutationObserver(label).observe(root, { attributes: true, attributeFilter: ["lang"] });
    }
    document.addEventListener("click", function (event) {
      var target = event.target;
      if (target && target.closest && target.closest(".lang-switch")) {
        setTimeout(label, 0);
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", wire);
  } else {
    wire();
  }
})();
