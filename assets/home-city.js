/* Home page city picker and local links.
 *
 * The home page has the same "Choose your city" band as the food and resources
 * pages. Picking a city here does not open a new page: it remembers the city in
 * localStorage ("217cares.city") and points every home link (nav, cards and
 * need buttons) at that city's pages. The food, resources and city pages read
 * the same key, so the chosen city stays in place as you move through the site.
 */
(function () {
  "use strict";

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
  var SPRINGFIELD = "Springfield";
  var lang = document.documentElement.lang === "es" ? "es" : "en";

  function citySlug(name) {
    return String(name || "").toLowerCase()
      .replace(/['.]/g, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
  }

  function readStoredCity() {
    try {
      var value = localStorage.getItem(KEY);
      return value && IL_CITIES.indexOf(value) !== -1 ? value : "";
    } catch (e) {
      return "";
    }
  }

  function saveCity(name) {
    try {
      if (name) localStorage.setItem(KEY, name);
      else localStorage.removeItem(KEY);
    } catch (e) { /* storage can be blocked */ }
  }

  function init() {
    var select = document.getElementById("city-select");
    if (!select) return;
    var status = document.querySelector("[data-city-status]");
    var es = lang === "es";

    select.innerHTML = "";
    var first = document.createElement("option");
    first.value = "";
    first.textContent = es ? "Elige tu ciudad…" : "Select your city…";
    select.appendChild(first);
    IL_CITIES.forEach(function (name) {
      var opt = document.createElement("option");
      opt.value = name;
      opt.textContent = name;
      select.appendChild(opt);
    });
    select.value = readStoredCity();

    function currentCity() { return select.value || ""; }

    function linkFor(kind, cat) {
      var city = currentCity();
      var local = city && city !== SPRINGFIELD;
      var slug = local ? citySlug(city) : "";
      if (kind === "food") {
        if (local) return (es ? "/es/pantries/" : "/pantries/") + slug;
        return es ? "/food?lang=es" : "/food";
      }
      if (kind === "resources") {
        if (local) return "/resources/" + slug + (es ? "?lang=es" : "");
        return es ? "/resources?lang=es" : "/resources";
      }
      var base = local ? "/resources/" + slug : "/resources";
      var query = [];
      if (cat) query.push("cat=" + encodeURIComponent(cat));
      if (es) query.push("lang=es");
      return base + (query.length ? "?" + query.join("&") : "");
    }

    function update() {
      Array.prototype.forEach.call(document.querySelectorAll("[data-city-target]"), function (a) {
        a.setAttribute("href", linkFor(a.getAttribute("data-city-target"), a.getAttribute("data-cat") || ""));
      });
      var city = currentCity();
      if (status) {
        status.hidden = !city;
        status.textContent = city
          ? (es ? "Mostrando páginas locales para " + city + "." : "Showing local pages for " + city + ".")
          : "";
      }
    }

    select.addEventListener("change", function () {
      saveCity(select.value);
      update();
    });
    update();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
