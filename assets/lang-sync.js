/* Carry the chosen language across pages.
 *
 * The directory remembers English or Spanish in localStorage under
 * "217cares.lang" (LANG_KEY in app.js). The About and Privacy pages exist as
 * separate English and Spanish documents, so without this a reader who picked
 * Spanish would land back in English the moment they tapped "Acerca de".
 *
 * On load: if a language has been chosen and this page is the other one, go to
 * the matching page instead. Choosing a language with the pill on a text page
 * records it, so the next page keeps the same language. The home page has an
 * English and a Spanish copy (/ and /es/).
 *
 * City pantry pages (/pantries/<city> and /es/pantries/<city>) use the same
 * pair rule. Share pages (p/*.html) and the poster have no Spanish version, so
 * they are left alone; this script simply does nothing there.
 */
(function () {
  "use strict";

  var KEY = "217cares.lang";
  var PAIRS = {
    "/": "/es/",
    "/es": "/",
    "/about": "/es/about",
    "/es/about": "/about",
    "/privacy": "/es/privacy",
    "/es/privacy": "/privacy"
  };

  function chosen() {
    try {
      var value = localStorage.getItem(KEY);
      return value === "es" || value === "en" ? value : null;
    } catch (e) {
      return null;                      /* storage blocked: leave the page be */
    }
  }

  function pathKey() {
    var path = location.pathname.replace(/index\.html$/, "").replace(/\.html$/, "");
    if (path.length > 1) path = path.replace(/\/+$/, "");
    return path || "/";
  }

  var here = document.documentElement.lang === "es" ? "es" : "en";
  var preference = chosen();

  if (preference && preference !== here) {
    var key = pathKey();
    var target = PAIRS[key];
    if (!target) {
      var city = /^\/(?:es\/)?pantries\/([a-z0-9-]+)$/.exec(key);
      if (city) {
        target = (preference === "es" ? "/es/pantries/" : "/pantries/") + city[1];
        if (target === key) target = null;
      }
    }
    if (target) {
      location.replace(target + location.search + location.hash);
      return;
    }
  }

  function recordLanguage() {
    var links = document.querySelectorAll(".lang-switch a");
    Array.prototype.forEach.call(links, function (link) {
      link.addEventListener("click", function () {
        var lang = link.getAttribute("hreflang") || here;
        try { localStorage.setItem(KEY, lang === "es" ? "es" : "en"); } catch (e) { /* ignore */ }
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", recordLanguage);
  } else {
    recordLanguage();
  }
})();
