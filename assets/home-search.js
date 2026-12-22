/* Search every listing from the home page.
 *
 * The search box on the home page looks through data/search-index.json, which
 * tools/build_search_index.py builds from the same files the food and
 * resources pages use: Springfield's live pantry directory, the 211 Illinois
 * pantry listings for 121 cities, Springfield & Sangamon community resources,
 * and the community resources on the 120 city resources pages.
 *
 * The index is fetched only when the reader starts a search. Results link
 * straight to the listing: /food#<id>, /pantries/<city>?q=<name>,
 * /resources#resource-<id> or /resources/<city>#resource-<id>. On the Spanish
 * home page the links go to /es/pantries/<city> or add ?lang=es.
 */
(function () {
  "use strict";

  var script = document.currentScript;
  var base = "/";
  if (script && script.src) {
    base = script.src.replace(/assets\/home-search\.js(?:\?.*)?$/, "");
  }
  var indexUrl = base + "data/search-index.json";
  var lang = document.documentElement.lang === "es" ? "es" : "en";
  var LIMIT = 12;

  var T = {
    en: {
      loading: "Searching…",
      one: "1 result for \u201c{q}\u201d.",
      many: "{n} results for \u201c{q}\u201d.",
      more: "Showing the top {shown} of {total} results for \u201c{q}\u201d. Add a word or a city to narrow the list.",
      none: "No results for \u201c{q}\u201d. Try fewer words or a city name, or call 211 for help.",
      error: "Search is not available right now. Open Community Resources or Food Resources, or try again.",
      food: "Food",
      support: "Support",
      statewide: "Statewide",
      nationwide: "Nationwide"
    },
    es: {
      loading: "Buscando…",
      one: "1 resultado para \u201c{q}\u201d.",
      many: "{n} resultados para \u201c{q}\u201d.",
      more: "Se muestran {shown} de {total} resultados para \u201c{q}\u201d. Agrega una palabra o una ciudad para reducir la lista.",
      none: "No hay resultados para \u201c{q}\u201d. Prueba con menos palabras o el nombre de una ciudad, o llama al 211.",
      error: "La búsqueda no está disponible ahora. Abre Recursos comunitarios o Recursos de comida, o inténtalo de nuevo.",
      food: "Comida",
      support: "Apoyo",
      statewide: "Todo el estado",
      nationwide: "Todo el pa\u00eds"
    }
  }[lang];

  function norm(value) {
    var text = String(value || "").toLowerCase();
    try {
      text = text.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    } catch (e) { /* older browsers */ }
    return text.replace(/[^a-z0-9]+/g, " ").replace(/^\s+|\s+$/g, "");
  }

  function stem(word) {
    return (word.length > 4 && /ies$/.test(word)) ? word.slice(0, -3) + "y" : word;
  }

  /* Normalize the same way tools/build_search_index.py does for the index. */
  function prep(value) {
    return norm(value).split(" ").map(stem).join(" ");
  }

  function citySlug(name) {
    return String(name || "").toLowerCase()
      .replace(/['.]/g, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
  }

  function storedCitySlug() {
    try {
      return citySlug(localStorage.getItem("217cares.city") || "");
    } catch (e) {
      return "";
    }
  }

  var form = document.getElementById("home-search-form");
  var input = document.getElementById("home-search-input");
  var list = document.getElementById("home-search-results");
  var status = document.getElementById("home-search-status");
  if (!form || !input || !list || !status) return;

  var index = null;
  var loading = null;
  var timer = null;

  function load() {
    if (index) return Promise.resolve(index);
    if (!loading) {
      loading = fetch(indexUrl, { cache: "no-store" }).then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      }).then(function (data) {
        data.items.forEach(function (it) {
          var places = "";
          if (it.c && it.c.length) {
            places = it.c.map(function (s) { return (data.places && data.places[s]) || s; }).join(" ");
          }
          it._n = prep(it.n);
          it._pl = prep(it.p || "");
          it._wh = " " + (it.d || "") + " " + it._pl + " " + prep(places) + " ";
          it._wn = " " + it._n + " ";
          it._wp = " " + it._pl + " ";
        });
        index = data;
        return data;
      });
      loading.catch(function () { loading = null; });
    }
    return loading;
  }

  function targetSlug(it) {
    var chosen = storedCitySlug();
    if (it.c && it.c.indexOf(chosen) !== -1) return chosen;
    return (it.c && it.c[0]) || "";
  }

  function placeFor(it) {
    var p = it.p || "";
    if (!it.u && it.c && it.c.length) {
      if (it.s === "statewide") p = T.statewide;
      else if (it.s === "national") p = T.nationwide;
      else p = (index && index.places && index.places[targetSlug(it)]) || "";
    }
    if (lang === "es") {
      if (p === "Statewide") p = T.statewide;
      else if (p === "Nationwide") p = T.nationwide;
    }
    return p;
  }

  function hrefFor(it) {
    var u = it.u;
    if (!u && it.c && it.c.length) {
      u = "resources/" + targetSlug(it) + "#resource-" + encodeURIComponent(it.i || "");
    }
    if (!u) return base;
    if (lang === "es") {
      if (u.indexOf("pantries/") === 0) {
        u = "es/" + u;
      } else {
        var hashAt = u.indexOf("#");
        var path = hashAt === -1 ? u : u.slice(0, hashAt);
        var hash = hashAt === -1 ? "" : u.slice(hashAt);
        u = path + (path.indexOf("?") === -1 ? "?" : "&") + "lang=es" + hash;
      }
    }
    return base + u;
  }

  function search(q) {
    var tokens = prep(q).split(" ").filter(Boolean);
    if (!tokens.length) return [];
    var qn = tokens.join(" ");
    var found = [];
    index.items.forEach(function (it) {
      var hay = it._wh;
      for (var i = 0; i < tokens.length; i++) {
        /* Word-start match: "rent" finds "rent" and "rental", not "parent". */
        if (hay.indexOf(" " + tokens[i]) === -1) return;
      }
      var score = 0;
      if (it._n === qn) score += 100;
      else if (it._wn.indexOf(" " + qn) !== -1) score += 50;
      var inName = 0;
      tokens.forEach(function (tok) { if (it._wn.indexOf(" " + tok) !== -1) inName++; });
      score += inName * 12;
      if (inName === tokens.length) score += 15;
      tokens.forEach(function (tok) {
        if (it._wp.indexOf(" " + tok) !== -1) score += 6;
        else if (it._wh.indexOf(" " + tok) !== -1) score += 1;
      });
      found.push({ it: it, score: score });
    });
    found.sort(function (a, b) {
      return b.score - a.score || a.it.n.localeCompare(b.it.n);
    });
    return found.map(function (x) { return x.it; });
  }

  function clearResults() {
    list.innerHTML = "";
    list.hidden = true;
    status.textContent = "";
  }

  function render(matches, q) {
    list.innerHTML = "";
    if (!matches.length) {
      list.hidden = true;
      status.textContent = T.none.replace("{q}", q);
      return;
    }
    var shown = matches.slice(0, LIMIT);
    shown.forEach(function (it) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.className = "home-result";
      a.href = hrefFor(it);

      var name = document.createElement("span");
      name.className = "home-result-name";
      name.textContent = it.n;

      var meta = document.createElement("span");
      meta.className = "home-result-meta";
      meta.textContent = [T[it.k] || "", placeFor(it)].filter(Boolean).join(" · ");

      a.appendChild(name);
      a.appendChild(meta);
      li.appendChild(a);
      list.appendChild(li);
    });
    list.hidden = false;
    if (matches.length > shown.length) {
      status.textContent = T.more
        .replace("{shown}", shown.length)
        .replace("{total}", matches.length)
        .replace("{q}", q);
    } else {
      status.textContent = (matches.length === 1 ? T.one : T.many)
        .replace("{n}", matches.length)
        .replace("{q}", q);
    }
  }

  function run() {
    var raw = input.value.trim();
    var q = raw.replace(/\s+/g, " ");
    if (norm(q).length < 2) {
      clearResults();
      return;
    }
    if (index) {
      render(search(q), q);
      return;
    }
    status.textContent = T.loading;
    load().then(function () {
      var now = input.value.trim().replace(/\s+/g, " ");
      if (norm(now).length < 2) {
        clearResults();
        return;
      }
      render(search(now), now);
    }).catch(function () {
      list.innerHTML = "";
      list.hidden = true;
      status.textContent = T.error;
    });
  }

  input.addEventListener("input", function () {
    clearTimeout(timer);
    timer = setTimeout(run, 120);
  });
  input.addEventListener("focus", function () {
    /* Start fetching the index while the reader types the first word. */
    load().catch(function () { /* run() shows the message if they search */ });
  });
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    clearTimeout(timer);
    run();
  });
})();
