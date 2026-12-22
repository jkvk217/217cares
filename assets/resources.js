/* Illinois Help Network — Community Resources & Support page.
 *
 * Reads data/resources.json (built by tools/build_resources.py) and draws the
 * emergency lines, filters, search, and resource cards. No API calls and no
 * third-party scripts. The only network request is the static data file and,
 * when the visitor sends a report, the same report endpoint the directory uses.
 */
(function () {
  "use strict";

  var LANG_KEY = "217cares.lang";
  var CITY_KEY = "217cares.city";
  var EMAIL = "217cares@gmail.com";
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
  var currentCity = "Springfield";

  var T = {
    en: {
      "skip": "Skip to the resources",
      "nav.label": "Site",
      "nav.directory": "Food Resources",
      "nav.resources": "Community Resources",
      "nav.resourcesShort": "Resources",
      "nav.about": "About",
      "nav.privacy": "Privacy",
      "social.label": "Follow Illinois Help Network",
      "social.follow": "Follow us",
      "social.facebook": "Follow Illinois Help Network on Facebook",
      "social.youtube": "Follow Illinois Help Network on YouTube",
      "lang.label": "Language",
      "footer.top": "Back to top",
      "res.eyebrow": "Springfield & Sangamon County, Illinois",
      "res.title": "Community <em>resources</em> &amp; support",
      "res.pageTitle": "Community Resources & Support — Illinois Help Network, Springfield IL",
      "res.message": "Whatever you're going through, you don't have to navigate it alone. Illinois Help Network is here to help you find resources, direction, and hope.",
      "res.lede": "Practical help for hard moments — housing, recovery, health, legal aid, veterans, seniors, youth, and more. Search in your own words, filter by what you need, or call one of the emergency numbers below.",
      "res.disclaimer": "Illinois Help Network is an independent informational resource directory. It is not an emergency service, healthcare provider, or legal advisor. A listing is not an endorsement and does not mean an organization is affiliated with Illinois Help Network.",
      "res.foodLink": "Looking for food? Open Food Resources",
      "city.label": "Choose your city in Illinois (cities with 20,000+ residents)",
      "city.hint": "Illinois Help Network lists community resources for Springfield on this page. Pick another city to open its resources page.",
      "city.current": "{city} — community resources listed below",
      "res.safetyNote": "If you are in immediate danger, call 911. If someone checks your phone or computer, use a safer device when you can. Quick exit leaves this site at once, but it does not erase your browsing history. Close this tab and clear your history if you need to.",
      "res.searchLabel": "Search community resources",
      "res.searchPlaceholder": "Try “I need rehab” or “help with rent”…",
      "res.reset": "Reset filters",
      "res.categoryLabel": "Category",
      "res.allCategories": "All categories",
      "res.areaLabel": "ZIP code or area",
      "res.areaPlaceholder": "62701 or Springfield",
      "res.quickFilters": "Quick filters",
      "res.filterLabel": "Filter the resources",
      "res.cardsLabel": "Community resources",
      "res.hint": "You can search in your own words: “I'm homeless”, “I need rehab”, “I can't pay rent”, “I need someone to talk to”.",
      "res.howTitle": "How these listings are checked",
      "res.verifyNote": "Each listing shows the date it was last checked against its source. Visitor reports go to 217cares@gmail.com and are reviewed by a volunteer before anything is published.",
      "res.suggest": "Know a resource we should add? Tell us.",
      "res.extraTitle": "Learn & stories",
      "res.footerNote": "Hours and rules may change without notice — check with the organization before you go.",
      "res.footerDisclaimer": "This page is unofficial and not run by any of the organizations listed.",
      "res.countOne": "Showing 1 resource",
      "res.countMany": "Showing {n} resources",
      "res.empty": "No resources match those filters. Try fewer filters, or call 211 for help finding local services.",
      "res.loadError": "The resource list could not load. Check your connection and try again, or call 211.",
      "res.areaOutside": "That ZIP code is outside Sangamon County, so local listings are hidden. Statewide and national resources are shown. Call 211 for help in your area.",
      "res.areaOutsideIL": "That ZIP code is outside Illinois, so only national resources are shown.",
      "em.title": "Need help right now?",
      "em.sub": "Call or tap a number. These lines are free and confidential.",
      "em.quickExit": "Quick exit",
      "em.call": "Call {name} at {number}",
      "chip.emergency": "Emergency help",
      "chip.affordable": "Free or low-cost",
      "chip.local": "Local",
      "chip.regional": "Regional",
      "chip.statewide": "Statewide",
      "chip.national": "Nationwide",
      "chip.in-person": "In person",
      "chip.phone": "By phone",
      "chip.online": "Online",
      "card.phone": "Phone",
      "card.email": "Email",
      "card.website": "Website",
      "card.address": "Address",
      "card.area": "Area served",
      "card.hours": "Hours",
      "card.eligibility": "Eligibility",
      "card.cost": "Cost",
      "card.methods": "Ways to get help",
      "card.access": "Walk-in or appointment",
      "card.accessibility": "Accessibility",
      "card.verified": "Last verified {date}",
      "card.sourceDate": "Source checked {date}",
      "scope.local": "Local",
      "scope.regional": "Regional",
      "scope.statewide": "Statewide",
      "scope.national": "Nationwide",
      "card.source": "Source",
      "card.report": "Report incorrect information",
      "card.emergency": "Emergency help",
      "card.visit": "Visit website ↗",
      "card.quickExit": "Quick exit",
      "card.unknown": "Contact provider for details",
      "cost.free": "Free",
      "cost.low-cost": "Low cost",
      "method.in-person": "In person",
      "method.phone": "By phone",
      "method.online": "Online",
      "extra.articles": "Articles",
      "extra.stories": "Stories",
      "extra.videos": "Videos",
      "report.title": "Report incorrect information",
      "report.sub": "{name} · Community resource",
      "report.label": "Tell us what is wrong with this listing",
      "report.hint": "Add the detail we need — wrong phone number, new address, changed hours, or a service that ended. Please do not include personal health or case details.",
      "report.emailLabel": "Your email — optional, only if you want a reply",
      "report.subject": "Illinois Help Network resource report: {name}",
      "report.copy": "Copy details",
      "report.copied": "Copied",
      "report.copiedNote": "Paste it into an email to 217cares@gmail.com if sending does not work.",
      "report.send": "Send",
      "report.sending": "Sending…",
      "report.sent": "Sent — thank you. A volunteer will check this listing.",
      "report.failed": "Couldn't send just now. Copy the details, or email 217cares@gmail.com.",
      "report.notConfigured": "Sending isn't switched on yet. Copy the details, or email 217cares@gmail.com.",
      "report.fallback": "Open it in your mail app instead",
      "report.close": "Close the report form",
      "suggest.title": "Suggest a resource",
      "suggest.sub": "Send us a note — every message reaches Illinois Help Network.",
      "suggest.label": "What should we add or change?",
      "suggest.hint": "Include the organization name, phone, address, website, and what it helps with. A volunteer checks every suggestion before it is published.",
      "suggest.subject": "Resource suggestion for Illinois Help Network"
    },
    es: {
      "skip": "Ir a los recursos",
      "nav.label": "Sitio",
      "nav.directory": "Recursos de comida",
      "nav.resources": "Recursos comunitarios",
      "nav.resourcesShort": "Recursos",
      "nav.about": "Acerca de",
      "nav.privacy": "Privacidad",
      "social.label": "Sigue a Illinois Help Network",
      "social.follow": "Síguenos",
      "social.facebook": "Sigue a Illinois Help Network en Facebook",
      "social.youtube": "Sigue a Illinois Help Network en YouTube",
      "lang.label": "Idioma",
      "footer.top": "Volver arriba",
      "res.eyebrow": "Springfield y el condado de Sangamon, Illinois",
      "res.title": "Recursos <em>comunitarios</em> y apoyo",
      "res.pageTitle": "Recursos y apoyo comunitario — Illinois Help Network, Springfield IL",
      "res.message": "Pase lo que pase, no tienes que enfrentarlo solo. Illinois Help Network está aquí para ayudarte a encontrar recursos, dirección y esperanza.",
      "res.lede": "Ayuda práctica para momentos difíciles: vivienda, recuperación, salud, ayuda legal, veteranos, personas mayores, jóvenes y más. Busca con tus propias palabras, filtra según lo que necesitas o llama a uno de los números de emergencia.",
      "res.disclaimer": "Illinois Help Network es un directorio informativo independiente de recursos. No es un servicio de emergencia, un proveedor de salud ni un asesor legal. Incluir una organización no es un respaldo ni significa que esté afiliada a Illinois Help Network.",
      "res.foodLink": "¿Buscas comida? Abre Recursos de comida",
      "city.label": "Elige tu ciudad en Illinois (ciudades con 20,000+ residentes)",
      "city.hint": "Illinois Help Network incluye recursos comunitarios para Springfield en esta página. Elige otra ciudad para abrir su página de recursos.",
      "city.current": "{city} — recursos comunitarios abajo",
      "res.safetyNote": "Si estás en peligro inmediato, llama al 911. Si alguien revisa tu teléfono o computadora, usa un dispositivo más seguro cuando puedas. La salida rápida abandona este sitio de inmediato, pero no borra tu historial de navegación. Cierra esta pestaña y borra tu historial si es necesario.",
      "res.searchLabel": "Buscar recursos comunitarios",
      "res.searchPlaceholder": "Prueba “necesito rehabilitación” o “ayuda con la renta”…",
      "res.reset": "Borrar filtros",
      "res.categoryLabel": "Categoría",
      "res.allCategories": "Todas las categorías",
      "res.areaLabel": "Código postal o área",
      "res.areaPlaceholder": "62701 o Springfield",
      "res.quickFilters": "Filtros rápidos",
      "res.filterLabel": "Filtrar los recursos",
      "res.cardsLabel": "Recursos comunitarios",
      "res.hint": "Puedes buscar con tus propias palabras: “no tengo casa”, “necesito rehabilitación”, “no puedo pagar la renta”, “necesito hablar con alguien”.",
      "res.howTitle": "Cómo se revisan estas entradas",
      "res.verifyNote": "Cada entrada muestra la fecha en que se revisó por última vez con su fuente. Los reportes de visitantes llegan a 217cares@gmail.com y un voluntario los revisa antes de publicar cualquier cambio.",
      "res.suggest": "¿Conoces un recurso que deberíamos agregar? Cuéntanos.",
      "res.extraTitle": "Aprender e historias",
      "res.footerNote": "Los horarios y las reglas pueden cambiar sin aviso — confirma con la organización antes de ir.",
      "res.footerDisclaimer": "Esta página no es oficial y no es operada por las organizaciones listadas.",
      "res.countOne": "Mostrando 1 recurso",
      "res.countMany": "Mostrando {n} recursos",
      "res.empty": "Ningún recurso coincide con esos filtros. Prueba con menos filtros o llama al 211 para encontrar servicios locales.",
      "res.loadError": "No se pudo cargar la lista de recursos. Revisa tu conexión e inténtalo de nuevo, o llama al 211.",
      "res.areaOutside": "Ese código postal está fuera del condado de Sangamon, así que se ocultan las entradas locales. Se muestran recursos estatales y nacionales. Llama al 211 para ayuda en tu área.",
      "res.areaOutsideIL": "Ese código postal está fuera de Illinois, así que solo se muestran recursos nacionales.",
      "em.title": "¿Necesitas ayuda ahora?",
      "em.sub": "Llama o toca un número. Estas líneas son gratuitas y confidenciales.",
      "em.quickExit": "Salida rápida",
      "em.call": "Llama a {name} al {number}",
      "chip.emergency": "Ayuda de emergencia",
      "chip.affordable": "Gratis o bajo costo",
      "chip.local": "Local",
      "chip.regional": "Regional",
      "chip.statewide": "Estatal",
      "chip.national": "Nacional",
      "chip.in-person": "En persona",
      "chip.phone": "Por teléfono",
      "chip.online": "En línea",
      "card.phone": "Teléfono",
      "card.email": "Correo electrónico",
      "card.website": "Sitio web",
      "card.address": "Dirección",
      "card.area": "Área de servicio",
      "card.hours": "Horario",
      "card.eligibility": "Elegibilidad",
      "card.cost": "Costo",
      "card.methods": "Formas de recibir ayuda",
      "card.access": "Sin cita o con cita",
      "card.accessibility": "Accesibilidad",
      "card.verified": "Última verificación: {date}",
      "card.sourceDate": "Fuente consultada {date}",
      "scope.local": "Local",
      "scope.regional": "Regional",
      "scope.statewide": "Estatal",
      "scope.national": "Nacional",
      "card.source": "Fuente",
      "card.report": "Reportar información incorrecta",
      "card.emergency": "Ayuda de emergencia",
      "card.visit": "Visitar el sitio web ↗",
      "card.quickExit": "Salida rápida",
      "card.unknown": "Comuníquese con el proveedor para más detalles",
      "cost.free": "Gratis",
      "cost.low-cost": "Bajo costo",
      "method.in-person": "En persona",
      "method.phone": "Por teléfono",
      "method.online": "En línea",
      "extra.articles": "Artículos",
      "extra.stories": "Historias",
      "extra.videos": "Videos",
      "report.title": "Reportar información incorrecta",
      "report.sub": "{name} · Recurso comunitario",
      "report.label": "Dinos qué está mal en esta entrada",
      "report.hint": "Agrega el detalle que necesitamos: número equivocado, dirección nueva, horario cambiado o un servicio que terminó. No incluyas datos personales de salud ni de casos.",
      "report.emailLabel": "Tu correo — opcional, solo si quieres respuesta",
      "report.subject": "Reporte de recurso de Illinois Help Network: {name}",
      "report.copy": "Copiar detalles",
      "report.copied": "Copiado",
      "report.copiedNote": "Pégalo en un correo a 217cares@gmail.com si el envío no funciona.",
      "report.send": "Enviar",
      "report.sending": "Enviando…",
      "report.sent": "Enviado — gracias. Un voluntario revisará esta entrada.",
      "report.failed": "No se pudo enviar ahora. Copia los detalles o escribe a 217cares@gmail.com.",
      "report.notConfigured": "El envío aún no está activado. Copia los detalles o escribe a 217cares@gmail.com.",
      "report.fallback": "Abrirlo en tu app de correo",
      "report.close": "Cerrar el formulario de reporte",
      "suggest.title": "Sugerir un recurso",
      "suggest.sub": "Escríbenos — cada mensaje llega a Illinois Help Network.",
      "suggest.label": "¿Qué deberíamos agregar o cambiar?",
      "suggest.hint": "Incluye el nombre de la organización, teléfono, dirección, sitio web y en qué ayuda. Un voluntario revisa cada sugerencia antes de publicarla.",
      "suggest.subject": "Sugerencia de recurso para Illinois Help Network"
    }
  };

  var state = {
    q: "", category: "all", area: "",
    emergency: false, affordable: false,
    scopes: [], methods: []
  };
  var DATA = null;
  var lang = "en";
  var els = {};
  var dialogEls = null;
  var dialogMode = "report";
  var dialogResource = null;
  var dialogOpenedAt = 0;
  var lastOpener = null;

  function t(key, vars) {
    var custom = DATA && DATA.strings && DATA.strings[lang] && DATA.strings[lang][key];
    var s = custom != null ? custom : ((T[lang] && T[lang][key]) || T.en[key] || key);
    if (vars) {
      Object.keys(vars).forEach(function (k) {
        s = s.replace(new RegExp("\\{" + k + "\\}", "g"), vars[k]);
      });
    }
    return s;
  }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }

  function unknownText() {
    if (DATA && DATA.meta) {
      var u = lang === "es" ? DATA.meta.unknownEs : DATA.meta.unknown;
      if (u) return u;
    }
    return t("card.unknown");
  }

  /* ---------------- city picker ---------------- */

  function readStoredCity() {
    try {
      var value = localStorage.getItem(CITY_KEY);
      return value && IL_CITIES.indexOf(value) !== -1 ? value : "";
    } catch (e) { return ""; }
  }

  function saveCity(name) {
    try { localStorage.setItem(CITY_KEY, name); } catch (e) { /* ignore */ }
  }

  function currentPageCity(mainEl) {
    var select = document.getElementById("city-select");
    mainEl = mainEl || document.getElementById("main");
    return (select && select.getAttribute("data-city")) || (mainEl && mainEl.getAttribute("data-city")) || "Springfield";
  }

  function citySlug(name) {
    return String(name || "").toLowerCase()
      .replace(/['.]/g, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
  }

  function resourcesPageUrl(name) {
    var slug = citySlug(name || "Springfield");
    return slug === "springfield" ? "/resources" : "/resources/" + slug;
  }

  function foodPageUrl(name) {
    return (lang === "es" ? "/es/pantries/" : "/pantries/") + citySlug(name || "Springfield");
  }

  function labelCityOption() {
    var select = document.getElementById("city-select");
    if (!select || select.selectedIndex < 0) return;
    select.options[select.selectedIndex].textContent = t("city.current", { city: currentCity });
  }

  function bindCity() {
    var select = document.getElementById("city-select");
    if (!select) return;
    currentCity = currentPageCity();
    var names = IL_CITIES.slice();
    if (names.indexOf(currentCity) === -1) names.unshift(currentCity);
    select.innerHTML = "";
    names.forEach(function (name) {
      var opt = document.createElement("option");
      opt.value = name;
      opt.textContent = name === currentCity ? t("city.current", { city: name }) : name;
      if (name === currentCity) opt.selected = true;
      select.appendChild(opt);
    });
    select.value = currentCity;
    if (readStoredCity() !== currentCity) saveCity(currentCity);
    select.addEventListener("change", function () {
      var name = select.value;
      if (!name || name === currentCity) return;
      saveCity(name);
      window.location.href = resourcesPageUrl(name);
    });
  }

  function updateFoodLinks() {
    if (!DATA || !DATA.city) return;
    var href = foodPageUrl(DATA.city.name);
    Array.prototype.forEach.call(document.querySelectorAll("[data-food-link]"), function (a) {
      a.setAttribute("href", href);
    });
  }

  function nrm(s) {
    return String(s || "").toLowerCase()
      .normalize ? String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "")
        .replace(/[\u2019\u2018]/g, "'").replace(/[^a-z0-9' ]+/g, " ").replace(/\s+/g, " ").trim()
        : String(s || "").toLowerCase().replace(/[\u2019\u2018]/g, "'")
          .replace(/[^a-z0-9' ]+/g, " ").replace(/\s+/g, " ").trim();
  }

  function compact(s) { return nrm(s).replace(/'/g, ""); }

  function readLang() {
    try {
      var asked = new URLSearchParams(location.search).get("lang");
      if (asked === "es" || asked === "en") { saveLang(asked); return asked; }
    } catch (e) { /* ignore */ }
    try {
      var stored = localStorage.getItem(LANG_KEY);
      if (stored === "es" || stored === "en") return stored;
    } catch (e) { /* storage can be blocked */ }
    return "en";
  }

  function saveLang(value) {
    try { localStorage.setItem(LANG_KEY, value); } catch (e) { /* ignore */ }
  }

  function catById(id) {
    if (!DATA) return null;
    for (var i = 0; i < DATA.categories.length; i++) {
      if (DATA.categories[i].id === id) return DATA.categories[i];
    }
    return null;
  }

  function catName(id) {
    var c = catById(id);
    return c ? (lang === "es" ? c.es : c.en) : id;
  }

  function costText(r) {
    if (r.cost === "free" || r.cost === "low-cost") {
      var base = t("cost." + r.cost);
      return r.costNote ? base + " — " + r.costNote : base;
    }
    if (r.costNote) return r.costNote;
    return unknownText();
  }

  function telHref(phone) {
    return "tel:" + String(phone).replace(/[^0-9+]/g, "");
  }

  function applyStatic() {
    document.documentElement.lang = lang;
    labelCityOption();
    updateFoodLinks();
    document.title = t("res.pageTitle");
    Array.prototype.forEach.call(document.querySelectorAll("[data-i18n]"), function (node) {
      var value = t(node.getAttribute("data-i18n"));
      if (node.hasAttribute("data-i18n-html")) node.innerHTML = value;
      else node.textContent = value;
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-i18n-aria]"), function (node) {
      node.setAttribute("aria-label", t(node.getAttribute("data-i18n-aria")));
    });
    if (els.search) els.search.setAttribute("placeholder", t("res.searchPlaceholder"));
    if (els.area) els.area.setAttribute("placeholder", t("res.areaPlaceholder"));
    if (els.category && els.category.options.length) {
      els.category.options[0].textContent = t("res.allCategories");
    }
    var close = document.getElementById("report-close");
    if (close) close.setAttribute("aria-label", t("report.close"));
    Array.prototype.forEach.call(document.querySelectorAll(".lang-switch button"), function (b) {
      var active = b.getAttribute("data-lang") === lang;
      b.classList.toggle("is-active", active);
      b.setAttribute("aria-pressed", String(active));
    });
  }

  function setLang(next) {
    lang = next === "es" ? "es" : "en";
    saveLang(lang);
    applyStatic();
    if (DATA) {
      renderEmergency();
      fillCategories();
      renderChips();
      renderAll();
    }
  }

  function renderEmergency() {
    var host = els.emergencyList;
    host.innerHTML = "";
    DATA.emergency.forEach(function (item) {
      var li = el("li", "emergency-item");
      var name = lang === "es" ? item.nameEs : item.name;
      var desc = lang === "es" ? item.descEs : item.desc;
      var a = el("a", "emergency-phone", item.label);
      a.href = "tel:" + item.tel;
      a.setAttribute("aria-label", t("em.call", { name: name, number: item.label }));
      li.appendChild(a);
      li.appendChild(el("span", "emergency-name", name));
      li.appendChild(el("p", "emergency-desc", desc));
      host.appendChild(li);
    });
  }

  function quickExit() {
    try { window.location.replace("https://www.google.com/"); }
    catch (e) { window.location.href = "https://www.google.com/"; }
  }

  /* ---------------- search and filters ---------------- */

  var STOP = {
    i: 1, im: 1, am: 1, a: 1, an: 1, the: 1, to: 1, need: 1, needs: 1, my: 1, me: 1,
    for: 1, and: 1, or: 1, of: 1, in: 1, on: 1, is: 1, it: 1, can: 1, cant: 1, help: 1,
    with: 1, some: 1, someone: 1, get: 1, how: 1, do: 1, you: 1, your: 1, are: 1, at: 1,
    please: 1, "i'm": 1
  };

  var CHIPS = [
    { id: "emergency", key: "chip.emergency" },
    { id: "affordable", key: "chip.affordable" },
    { id: "local", key: "chip.local", group: "scopes", value: "local" },
    { id: "regional", key: "chip.regional", group: "scopes", value: "regional" },
    { id: "statewide", key: "chip.statewide", group: "scopes", value: "statewide" },
    { id: "national", key: "chip.national", group: "scopes", value: "national" },
    { id: "in-person", key: "chip.in-person", group: "methods", value: "in-person" },
    { id: "phone", key: "chip.phone", group: "methods", value: "phone" },
    { id: "online", key: "chip.online", group: "methods", value: "online" }
  ];

  function chipActive(c) {
    if (c.id === "emergency") return state.emergency;
    if (c.id === "affordable") return state.affordable;
    if (c.group === "scopes") return state.scopes.indexOf(c.value) !== -1;
    return state.methods.indexOf(c.value) !== -1;
  }

  function toggleChip(c) {
    if (c.id === "emergency") {
      state.emergency = !state.emergency;
    } else if (c.id === "affordable") {
      state.affordable = !state.affordable;
    } else {
      var list = c.group === "scopes" ? state.scopes : state.methods;
      var i = list.indexOf(c.value);
      if (i === -1) list.push(c.value);
      else list.splice(i, 1);
    }
    renderChips();
    renderAll();
  }

  function renderChips() {
    var host = els.chips;
    host.innerHTML = "";
    CHIPS.forEach(function (c) {
      var active = chipActive(c);
      var b = el("button", "chip" + (active ? " is-active" : ""), t(c.key));
      b.type = "button";
      b.setAttribute("aria-pressed", String(active));
      b.addEventListener("click", function () { toggleChip(c); });
      host.appendChild(b);
    });
  }

  function fillCategories() {
    var sel = els.category;
    var current = state.category;
    while (sel.options.length > 1) sel.remove(1);
    DATA.categories.forEach(function (c) {
      var o = document.createElement("option");
      o.value = c.id;
      o.textContent = lang === "es" ? c.es : c.en;
      sel.appendChild(o);
    });
    sel.options[0].textContent = t("res.allCategories");
    sel.value = current;
  }

  function catNames(r, which) {
    return r.categories.map(function (id) {
      var c = catById(id);
      return c ? c[which] : id;
    }).join(" ");
  }

  function phraseMatch(query) {
    var nq = " " + nrm(query) + " ";
    var cq = " " + compact(query) + " ";
    var out = { hit: false, ids: {}, cats: {}, directory: false };
    DATA.phrases.forEach(function (p) {
      var matched = p.phrases.some(function (ph) {
        var np = nrm(ph), cp = compact(ph);
        return (np && nq.indexOf(" " + np + " ") !== -1) ||
          (cp && cq.indexOf(" " + cp + " ") !== -1);
      });
      if (!matched) return;
      out.hit = true;
      if (p.directory) out.directory = true;
      (p.ids || []).forEach(function (id) { out.ids[id] = true; });
      (p.categories || []).forEach(function (c) { out.cats[c] = true; });
    });
    return out;
  }

  function matchSearch(r, pm, tk) {
    if (!state.q) return true;
    if (pm.hit) {
      if (pm.ids[r.id]) return true;
      return r.categories.some(function (c) { return pm.cats[c]; });
    }
    if (!tk.length) return true;
    return tk.every(function (w) { return r._hay.indexOf(w) !== -1; });
  }

  function parseArea(value) {
    var z = String(value || "").trim();
    if (!z) return { kind: "" };
    if (DATA && DATA.city) return { kind: "text", text: nrm(z) };
    if (/^\d{5}$/.test(z)) return { kind: "zip", zip: z };
    return { kind: "text", text: nrm(z) };
  }

  function matchArea(r, ai) {
    if (!ai.kind) return true;
    if (DATA && DATA.city) {
      return ai.text ? r._hay.indexOf(ai.text) !== -1 : true;
    }
    if (ai.kind === "zip") {
      var list = DATA.areas[r.zipsKey] || [];
      if (list.indexOf("US") !== -1) return true;
      if (list.indexOf("IL") !== -1) return ai.zip.charAt(0) === "6";
      return list.indexOf(ai.zip) !== -1;
    }
    var hay = nrm([r.name, r.area, r.address].join(" "));
    if (hay.indexOf(ai.text) !== -1) return true;
    var broad = { springfield: 1, sangamon: 1, illinois: 1, state: 1, county: 1 };
    return Boolean(broad[ai.text]);
  }

  function renderAreaNote(ai) {
    var note = els.areaNote;
    if (!note) return;
    if ((DATA && DATA.city) || ai.kind !== "zip") { note.hidden = true; return; }
    var inSangamon = (DATA.areas.sangamon || []).indexOf(ai.zip) !== -1;
    var inIL = ai.zip.charAt(0) === "6";
    if (inSangamon) { note.hidden = true; return; }
    note.textContent = t(inIL ? "res.areaOutside" : "res.areaOutsideIL");
    note.hidden = false;
  }

  function visible(ai) {
    return DATA.resources.filter(function (r) {
      if (!matchSearch(r, state._pm, state._tokens)) return false;
      if (state.category !== "all" && r.categories.indexOf(state.category) === -1) return false;
      if (state.emergency && !r.emergency) return false;
      if (state.affordable && !(r.cost === "free" || r.cost === "low-cost")) return false;
      if (state.scopes.length && state.scopes.indexOf(r.scope) === -1) return false;
      if (state.methods.length && !r.methods.some(function (m) {
        return state.methods.indexOf(m) !== -1;
      })) return false;
      if (!matchArea(r, ai)) return false;
      return true;
    });
  }

  function renderAll() {
    if (!DATA) return;
    state._pm = phraseMatch(state.q);
    state._tokens = nrm(state.q).split(" ").filter(function (w) {
      return w.length > 1 && !STOP[w];
    });
    var ai = parseArea(state.area);
    renderAreaNote(ai);
    var list = visible(ai);
    els.count.textContent = list.length === 1
      ? t("res.countOne")
      : t("res.countMany", { n: list.length });
    renderCards(list);
    els.empty.hidden = list.length !== 0;
    if (!list.length) els.empty.textContent = t("res.empty");
  }

  /* ---------------- cards ---------------- */

  function extLink(url, text, cls) {
    var a = el("a", cls || null, text);
    a.href = url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    return a;
  }

  function factRow(dl, labelKey, build) {
    var row = el("div");
    row.appendChild(el("dt", null, t(labelKey)));
    var dd = el("dd");
    build(dd);
    row.appendChild(dd);
    dl.appendChild(row);
  }

  function plainFact(dl, labelKey, value) {
    factRow(dl, labelKey, function (dd) {
      if (value) {
        dd.textContent = value;
      } else {
        dd.textContent = unknownText();
        dd.className = "is-unknown";
      }
    });
  }

  function renderCards(list) {
    els.cards.innerHTML = "";
    list.forEach(renderCard);
  }

  function renderCard(r) {
    var card = el("article", "card res-card");
    card.id = "resource-" + r.id;
    card.setAttribute("data-resource", r.id);

    var head = el("div", "card-head");
    head.appendChild(el("h3", null, r.name));
    if (r.emergency) head.appendChild(el("span", "badge-emergency", t("card.emergency")));
    card.appendChild(head);

    var tags = el("div", "tags res-tags");
    var scopeLabel = t("scope." + r.scope);
    if (scopeLabel && scopeLabel !== "scope." + r.scope) {
      tags.appendChild(el("span", "tag tag--scope", scopeLabel));
    }
    r.categories.forEach(function (id) {
      var b = el("button", "tag tag--cat", catName(id));
      b.type = "button";
      b.addEventListener("click", function () {
        state.category = id;
        els.category.value = id;
        renderAll();
        if (els.category.focus) els.category.focus({ preventScroll: true });
      });
      tags.appendChild(b);
    });
    card.appendChild(tags);

    card.appendChild(el("p", "res-desc", lang === "es" ? (r.descriptionEs || r.description) : r.description));

    var dl = el("dl", "res-facts");
    factRow(dl, "card.phone", function (dd) {
      if (r.phone) {
        var a = el("a", "res-tel", r.phone);
        a.href = telHref(r.phone);
        dd.appendChild(a);
        if (r.phoneNote) dd.appendChild(el("span", "res-phone-note", " · " + r.phoneNote));
      } else {
        dd.textContent = unknownText();
        dd.className = "is-unknown";
      }
    });
    factRow(dl, "card.email", function (dd) {
      if (r.email) {
        var a = el("a", null, r.email);
        a.href = "mailto:" + r.email;
        dd.appendChild(a);
      } else {
        dd.textContent = unknownText();
        dd.className = "is-unknown";
      }
    });
    factRow(dl, "card.website", function (dd) {
      if (r.website) {
        dd.appendChild(extLink(r.website, t("card.visit")));
      } else {
        dd.textContent = unknownText();
        dd.className = "is-unknown";
      }
    });
    plainFact(dl, "card.address", r.address);
    plainFact(dl, "card.area", r.area);
    plainFact(dl, "card.hours", r.hours);
    plainFact(dl, "card.eligibility", r.eligibility);
    plainFact(dl, "card.cost", costText(r));
    plainFact(dl, "card.methods", r.methods.map(function (m) { return t("method." + m); }).join(" · "));
    plainFact(dl, "card.access", r.access);
    plainFact(dl, "card.accessibility", r.accessibility);
    card.appendChild(dl);

    var meta = el("div", "card-meta");
    var dateText = r.verified ? t("card.verified", { date: r.verified })
      : (r.sourceChecked ? t("card.sourceDate", { date: r.sourceChecked }) : "");
    if (dateText) meta.appendChild(el("span", "checked", dateText));
    var actions = el("span", "res-meta-actions");
    if (r.sourceUrl) actions.appendChild(extLink(r.sourceUrl, t("card.source"), "res-source"));
    var rep = el("button", "report-link", t("card.report"));
    rep.type = "button";
    rep.addEventListener("click", function () { openDialog("report", r, rep); });
    actions.appendChild(rep);
    if (r.sensitive) {
      var qe = el("button", "quick-exit--card", t("card.quickExit"));
      qe.type = "button";
      qe.addEventListener("click", quickExit);
      actions.appendChild(qe);
    }
    meta.appendChild(actions);
    card.appendChild(meta);
    els.cards.appendChild(card);
  }

  /* ---------------- report / suggest dialog ---------------- */

  function bindDialog() {
    var d = document.getElementById("report-dialog");
    if (!d) return;
    var q = function (sel) { return d.querySelector(sel); };
    dialogEls = {
      dialog: d,
      title: q("#report-title"),
      sub: q("#report-sub"),
      close: q("#report-close"),
      label: q("#report-label"),
      hint: q("#report-hint"),
      text: q("#report-text"),
      email: q("#report-email"),
      emailLabel: q("#report-email-label"),
      trap: q("#report-website"),
      note: q("#report-note"),
      copy: q("#report-copy"),
      send: q("#report-send"),
      fallback: q("#report-fallback"),
      mailto: q("#report-mailto")
    };
    dialogEls.close.addEventListener("click", function () { dialogEls.dialog.close(); });
    dialogEls.copy.addEventListener("click", copyDialog);
    dialogEls.send.addEventListener("click", sendDialog);
    dialogEls.dialog.addEventListener("close", function () {
      document.body.classList.remove("has-dialog");
      if (lastOpener && document.contains(lastOpener) && lastOpener.focus) lastOpener.focus();
      lastOpener = null;
    });
    dialogEls.dialog.addEventListener("click", function (e) {
      if (e.target === dialogEls.dialog) dialogEls.dialog.close();
    });
  }

  function openDialog(mode, resource, opener) {
    if (!dialogEls) bindDialog();
    if (!dialogEls) return;
    lastOpener = opener || document.activeElement;
    dialogMode = mode;
    dialogResource = resource || null;
    dialogEls.note.textContent = "";
    dialogEls.email.value = "";
    dialogEls.fallback.hidden = true;
    dialogEls.send.disabled = false;
    if (mode === "report" && resource) {
      dialogEls.title.textContent = t("report.title");
      dialogEls.sub.textContent = t("report.sub", { name: resource.name });
      dialogEls.label.textContent = t("report.label");
      dialogEls.hint.textContent = t("report.hint");
      dialogEls.text.value = "Resource: " + resource.name + " (resources#" + resource.id + ")\nWhat is wrong:\n";
    } else {
      dialogEls.title.textContent = t("suggest.title");
      dialogEls.sub.textContent = t("suggest.sub");
      dialogEls.label.textContent = t("suggest.label");
      dialogEls.hint.textContent = t("suggest.hint");
      dialogEls.text.value = t("suggest.label") + "\n\n";
    }
    dialogEls.emailLabel.textContent = t("report.emailLabel");
    dialogEls.copy.textContent = t("report.copy");
    dialogEls.send.textContent = t("report.send");
    dialogEls.mailto.textContent = t("report.fallback");
    dialogOpenedAt = Date.now();
    document.body.classList.add("has-dialog");
    if (!dialogEls.dialog.open) dialogEls.dialog.showModal();
    dialogEls.text.focus();
  }

  function copyDialog() {
    var text = dialogEls.text.value;
    function done() {
      dialogEls.copy.textContent = t("report.copied");
      dialogEls.note.textContent = t("report.copiedNote");
      setTimeout(function () {
        if (dialogEls) dialogEls.copy.textContent = t("report.copy");
      }, 2500);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () {
        dialogEls.text.focus();
        dialogEls.text.select();
      });
    } else {
      dialogEls.text.focus();
      dialogEls.text.select();
      try { document.execCommand("copy"); done(); } catch (e) { /* copy by hand */ }
    }
  }

  function dialogSubject() {
    if (dialogMode === "report" && dialogResource) {
      return t("report.subject", { name: dialogResource.name });
    }
    return t("suggest.subject");
  }

  function sendFailed(notConfigured) {
    dialogEls.note.textContent = notConfigured ? t("report.notConfigured") : t("report.failed");
    dialogEls.fallback.hidden = false;
    dialogEls.mailto.href = "mailto:" + EMAIL +
      "?subject=" + encodeURIComponent(dialogSubject()) +
      "&body=" + encodeURIComponent(dialogEls.text.value);
  }

  function sendDialog() {
    var text = dialogEls.text.value.trim();
    if (text.length < 5) {
      dialogEls.text.focus();
      return;
    }
    dialogEls.send.disabled = true;
    dialogEls.send.textContent = t("report.sending");
    dialogEls.note.textContent = "";
    dialogEls.fallback.hidden = true;
    if (!window.reportSend) {
      sendFailed(true);
      dialogEls.send.disabled = false;
      dialogEls.send.textContent = t("report.send");
      return;
    }
    window.reportSend({
      message: text,
      email: dialogEls.email.value.trim(),
      subject: dialogSubject(),
      elapsed: Date.now() - dialogOpenedAt,
      website: dialogEls.trap.value
    }).then(function (result) {
      if (result.ok) {
        dialogEls.note.textContent = t("report.sent");
        dialogEls.email.value = "";
      } else {
        sendFailed(result.notConfigured);
      }
    }).catch(function () {
      sendFailed(false);
    }).then(function () {
      dialogEls.send.disabled = false;
      dialogEls.send.textContent = t("report.send");
    });
  }

  /* ---------------- future content: articles, stories, videos ---------------- */

  function loadExtra() {
    fetch("/data/content.json", { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    }).then(function (content) {
      var groups = [
        ["articles", "extra.articles"],
        ["stories", "extra.stories"],
        ["videos", "extra.videos"]
      ];
      var body = document.getElementById("res-extra-body");
      var host = document.getElementById("res-extra");
      if (!body || !host) return;
      var any = false;
      body.innerHTML = "";
      groups.forEach(function (g) {
        var items = content[g[0]];
        if (!Array.isArray(items) || !items.length) return;
        any = true;
        body.appendChild(el("h3", null, t(g[1])));
        var ul = el("ul", "res-extra-list");
        items.forEach(function (item) {
          var li = el("li");
          var title = item.title || "";
          if (item.url) li.appendChild(extLink(item.url, title));
          else li.appendChild(el("strong", null, title));
          var note = item.summary || item.description || "";
          if (note) li.appendChild(el("span", "res-extra-note", " — " + note));
          ul.appendChild(li);
        });
        body.appendChild(ul);
      });
      host.hidden = !any;
    }).catch(function () { /* optional content */ });
  }

  /* ---------------- boot ---------------- */

  function resetFilters() {
    state.q = "";
    state.category = "all";
    state.area = "";
    state.emergency = false;
    state.affordable = false;
    state.scopes = [];
    state.methods = [];
    els.search.value = "";
    els.area.value = "";
    els.category.value = "all";
    renderChips();
    renderAll();
    try { history.replaceState(null, "", location.pathname); } catch (e) { /* ignore */ }
  }

  function highlightHash() {
    var id = decodeURIComponent((location.hash || "").replace("#", ""));
    if (!id) return;
    Array.prototype.forEach.call(document.querySelectorAll(".res-card.is-target"), function (c) {
      c.classList.remove("is-target");
    });
    /* Accept #resource-<id> (links from the food page and home search) as well
     * as the bare #<id>. */
    var key = id.replace(/[^a-z0-9-]/g, "");
    var card = document.getElementById(key) || document.getElementById("resource-" + key);
    if (!card) return;
    card.classList.add("is-target");
    if (card.scrollIntoView) card.scrollIntoView({ block: "center" });
  }

  function readQuery() {
    var params = null;
    try { params = new URLSearchParams(location.search); } catch (e) { params = null; }
    var q = params ? params.get("q") || "" : "";
    if (q) {
      state.q = q;
      els.search.value = q;
    }
    var cat = params ? params.get("cat") || "" : "";
    if (cat && DATA && DATA.categories.some(function (c) { return c.id === cat; })) {
      state.category = cat;
    }
  }

  function bind() {
    bindCity();
    Array.prototype.forEach.call(document.querySelectorAll(".lang-switch button"), function (b) {
      b.addEventListener("click", function () { setLang(b.getAttribute("data-lang")); });
    });
    var qe = document.getElementById("quick-exit");
    if (qe) qe.addEventListener("click", quickExit);
    els.search.addEventListener("input", function () {
      state.q = els.search.value;
      renderAll();
    });
    els.category.addEventListener("change", function () {
      state.category = els.category.value;
      renderAll();
    });
    els.area.addEventListener("input", function () {
      state.area = els.area.value;
      renderAll();
    });
    els.reset.addEventListener("click", resetFilters);
    var suggest = document.getElementById("suggest-resource");
    if (suggest) suggest.addEventListener("click", function () { openDialog("suggest", null, suggest); });
    window.addEventListener("hashchange", highlightHash);
  }

  function boot() {
    els = {
      search: document.getElementById("res-search"),
      category: document.getElementById("res-category"),
      area: document.getElementById("res-area"),
      reset: document.getElementById("res-reset"),
      chips: document.getElementById("res-chips"),
      cards: document.getElementById("res-cards"),
      count: document.getElementById("res-count"),
      empty: document.getElementById("res-empty"),
      areaNote: document.getElementById("res-area-note"),
      emergencyList: document.getElementById("emergency-list")
    };
    if (!els.search || !els.cards) return;
    lang = readLang();
    document.documentElement.lang = lang;
    var mainEl = document.getElementById("main");
    // The chosen city follows the reader from page to page. On the Springfield
    // resources page, open the chosen city's page instead (keep the search
    // query; links with a resource anchor stay here).
    var pageCity = currentPageCity(mainEl);
    var storedCity = readStoredCity();
    if (pageCity === "Springfield" && storedCity && storedCity !== "Springfield" && !location.hash) {
      window.location.replace(resourcesPageUrl(storedCity) + location.search);
      return;
    }
    if (pageCity === "Springfield" && storedCity !== "Springfield") saveCity("Springfield");
    bindDialog();
    bind();
    applyStatic();
    var dataUrl = (mainEl && mainEl.getAttribute("data-resources-src")) || "data/resources.json";
    fetch(dataUrl, { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    }).then(function (data) {
      DATA = data;
      DATA.resources.forEach(function (r) {
        r._hay = nrm([
          r.name, r.description, r.descriptionEs || "", r.area, r.address,
          r.phone || "", costText(r), catNames(r, "en"), catNames(r, "es")
        ].join(" "));
      });
      readQuery();
      renderEmergency();
      fillCategories();
      renderChips();
      applyStatic();
      renderAll();
      highlightHash();
      loadExtra();
    }).catch(function () {
      els.count.textContent = t("res.loadError");
      els.empty.hidden = false;
      els.empty.textContent = t("res.loadError");
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
