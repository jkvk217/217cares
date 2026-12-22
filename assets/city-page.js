/* City pantry pages (pantries/<city>.html and es/pantries/<city>.html).
 *
 * Keeps the same controls as the Springfield home page: the city picker, the
 * search box, the service-type chips and the local clock. The listings are in
 * the HTML already, so the page works without this script; the script only
 * fills the rest of the city list and filters the cards. It also records the
 * page's city in localStorage ("217cares.city") so the home, food and
 * resources pages keep the same city as the reader moves through the site.
 */
(function () {
  "use strict";

  var TZ = "America/Chicago";
  var KEY = "217cares.city";
  var IL_CITIES = [
    "Addison", "Algonquin", "Alton", "Arlington Heights", "Aurora", "Bartlett", "Batavia",
    "Belleville", "Belvidere", "Berwyn", "Bloomingdale", "Bloomington", "Blue Island",
    "Bolingbrook", "Buffalo Grove", "Burbank", "Calumet City", "Carbondale", "Carol Stream",
    "Carpentersville", "Champaign", "Chicago", "Chicago Heights", "Cicero", "Collinsville",
    "Crest Hill", "Crystal Lake", "Danville", "Darien", "Decatur", "DeKalb", "Des Plaines",
    "Dolton", "Downers Grove", "East Moline", "East Peoria", "Edwardsville", "Elgin",
    "Elk Grove Village", "Elmhurst", "Elmwood Park", "Evanston", "Frankfort", "Freeport",
    "Galesburg", "Geneva", "Glen Ellyn", "Glendale Heights", "Glenview", "Granite City",
    "Grayslake", "Gurnee", "Hanover Park", "Highland Park", "Hoffman Estates",
    "Homer Glen", "Huntley", "Joliet", "Kankakee", "Lake in the Hills", "Lansing",
    "Libertyville", "Lisle", "Lockport", "Lombard", "Loves Park", "Machesney Park",
    "Maywood", "McHenry", "Melrose Park", "Moline", "Montgomery", "Morton Grove",
    "Mount Prospect", "Mundelein", "Naperville", "New Lenox", "Niles", "Normal",
    "North Chicago", "Northbrook", "O'Fallon", "Oak Forest", "Oak Lawn", "Oak Park",
    "Orland Park", "Oswego", "Palatine", "Park Forest", "Park Ridge", "Pekin", "Peoria",
    "Plainfield", "Quincy", "Rock Island", "Rockford", "Rolling Meadows", "Romeoville",
    "Roselle", "Round Lake Beach", "Schaumburg", "Skokie", "South Elgin", "South Holland",
    "Springfield", "St. Charles", "Streamwood", "Tinley Park", "Urbana", "Vernon Hills",
    "Villa Park", "Waukegan", "West Chicago", "Westmont", "Wheaton", "Wheeling", "Wilmette",
    "Woodridge", "Woodstock", "Yorkville", "Zion"
  ];

  function readStoredCity() {
    try {
      var value = localStorage.getItem(KEY);
      return value && IL_CITIES.indexOf(value) !== -1 ? value : "";
    } catch (e) { return ""; }
  }

  function saveCity(name) {
    try { if (name) localStorage.setItem(KEY, name); } catch (e) { /* ignore */ }
  }

  function citySlug(name) {
    return String(name || "").toLowerCase()
      .replace(/['.]/g, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
  }

  function pad(n) { return n < 10 ? "0" + n : String(n); }

  function renderClock() {
    var node = document.getElementById("city-clock");
    if (!node) return;
    var lang = node.getAttribute("data-lang") === "es" ? "es" : "en";
    var city = node.getAttribute("data-city") || "";
    var now = new Date();
    var dateText = new Intl.DateTimeFormat(lang === "es" ? "es-US" : "en-US", {
      timeZone: TZ, weekday: "short", month: "short", day: "numeric"
    }).format(now);
    var parts = new Intl.DateTimeFormat("en-US", {
      timeZone: TZ, hour: "numeric", minute: "2-digit", hour12: false
    }).formatToParts(now);
    var g = {};
    parts.forEach(function (p) { g[p.type] = p.value; });
    var h = (+g.hour) % 24, m = +g.minute;
    var hh = h % 12 || 12;
    var body = m ? hh + ":" + pad(m) : String(hh);
    var time = lang === "es"
      ? body + (h >= 12 ? " p. m." : " a. m.")
      : body + (h >= 12 ? "pm" : "am");
    var suffix = lang === "es" ? "hora de " + city : city + " time";
    node.textContent = dateText + " \u00b7 " + time + " " + suffix;
  }

  function bindCity() {
    var select = document.getElementById("city-select");
    if (!select) return;
    var current = select.getAttribute("data-city") || "";
    var currentLabel = select.getAttribute("data-current-label") || current;
    var lang = select.getAttribute("data-lang") === "es" ? "es" : "en";
    var home = select.getAttribute("data-home") || "/";
    select.innerHTML = "";
    IL_CITIES.forEach(function (name) {
      var opt = document.createElement("option");
      opt.value = name;
      opt.textContent = name === current ? currentLabel : name;
      if (name === current) opt.selected = true;
      select.appendChild(opt);
    });
    select.value = current;
    if (current && readStoredCity() !== current) saveCity(current);
    select.addEventListener("change", function () {
      var name = select.value;
      if (!name || name === current) return;
      saveCity(name);
      if (name === "Springfield") { window.location.href = home; return; }
      window.location.href = (lang === "es" ? "/es/pantries/" : "/pantries/") + citySlug(name);
    });
  }

  function bindFilters() {
    var main = document.getElementById("main");
    if (!main) return;
    var cards = Array.prototype.slice.call(document.querySelectorAll("#cards .card"));
    var countEl = document.getElementById("city-count");
    var emptyEl = document.getElementById("city-none");
    var search = document.getElementById("city-search");
    var chips = Array.prototype.slice.call(document.querySelectorAll("#city-chips .chip"));
    var total = cards.length;
    var activeType = "";
    var allText = countEl ? (countEl.getAttribute("data-all") || countEl.textContent) : "";
    var someTpl = countEl ? (countEl.getAttribute("data-some") || "") : "";
    var city = main.getAttribute("data-city") || "";

    /* Links from the home page search arrive as ?q=<listing name>. */
    if (search) {
      var preset = "";
      try { preset = new URLSearchParams(window.location.search).get("q") || ""; } catch (e) { preset = ""; }
      if (preset) search.value = preset;
    }

    function apply() {
      var q = search ? search.value.trim().toLowerCase() : "";
      var shown = 0;
      cards.forEach(function (card) {
        var type = card.getAttribute("data-type") || "";
        var hay = card.getAttribute("data-search") || "";
        var ok = (!activeType || type === activeType) &&
          (!q || q.split(/\s+/).every(function (w) { return hay.indexOf(w) !== -1; }));
        card.hidden = !ok;
        if (ok) shown++;
      });
      if (countEl) {
        countEl.textContent = (shown === total) ? allText :
          someTpl.replace("{n}", shown).replace("{total}", total).replace("{city}", city);
      }
      if (emptyEl) emptyEl.hidden = shown > 0;
    }

    if (search) search.addEventListener("input", apply);
    chips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        activeType = chip.getAttribute("data-type") || "";
        chips.forEach(function (c) {
          var on = c === chip;
          c.classList.toggle("is-active", on);
          c.setAttribute("aria-pressed", String(on));
        });
        apply();
      });
    });
    apply();
  }

  function init() {
    renderClock();
    bindCity();
    bindFilters();
    setInterval(renderClock, 30000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
