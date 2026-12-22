/* Food Pantries of Springfield, IL — schedule engine + UI (English / Spanish) */
(function () {
  "use strict";

  var TZ = "America/Chicago";
  var LOOKAHEAD_DAYS = 21;
  var LANG_KEY = "217cares.lang";

  var DAY_SHORT = [];
  var DAY_FULL = [];
  var DAY_SHORT_EN = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  var DAY_FULL_EN = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
  var DAY_SHORT_ES = ["Dom", "Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"];
  var DAY_FULL_ES = ["Domingo", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"];
  var ORD_EN = { 1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th" };
  var ORD_ES = { 1: "1.º", 2: "2.º", 3: "3.º", 4: "4.º", 5: "5.º" };

  var lang = "en";
  var data = null;
  var state = { q: "", day: "all", chip: "all", view: "cards", sort: "schedule", city: "Springfield" };
  var CACHE_KEY = "217cares.data";
  var VISIT_KEY = "217cares.visits";
  var geo = null;

  var IL_CITIES = [
    "Addison", "Algonquin", "Alton", "Arlington Heights", "Aurora", "Bartlett", "Batavia",
    "Belleville", "Belvidere", "Berwyn", "Bloomingdale", "Bloomington", "Blue Island",
    "Bolingbrook", "Buffalo Grove", "Burbank", "Calumet City", "Carbondale", "Carol Stream",
    "Carpentersville", "Champaign", "Chicago", "Chicago Heights", "Cicero", "Collinsville",
    "Crest Hill", "Crystal Lake", "Danville", "Darien", "DeKalb", "Decatur", "Des Plaines",
    "Dolton", "Downers Grove", "East Moline", "East Peoria", "Edwardsville", "Elgin",
    "Elk Grove Village", "Elmhurst", "Elmwood Park", "Evanston", "Frankfort", "Freeport",
    "Galesburg", "Geneva", "Glen Ellyn", "Glendale Heights", "Glenview", "Granite City",
    "Grayslake", "Gurnee", "Hanover Park", "Harvey", "Highland Park", "Hoffman Estates",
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

  var CHIPS = [
    { id: "all", key: "chip.all" },
    { id: "open", key: "chip.open" },
    { id: "meal", key: "chip.meal" },
    { id: "pantry", key: "chip.pantry" },
    { id: "extras", key: "chip.extras" },
    { id: "drive", key: "chip.drive" },
    { id: "noid", key: "chip.noid" },
    { id: "nolimit", key: "chip.nolimit" }
  ];

  var STR = {
    en: {
      "skip": "Skip to the listings",
      "nav.label": "Site",
      "nav.directory": "Food Resources",
      "nav.about": "About",
      "nav.privacy": "Privacy",
      "nav.resources": "Community Resources",
      "nav.resourcesShort": "Resources",
      "social.label": "Follow 217 Cares",
      "social.follow": "Follow us",
      "social.facebook": "Follow 217 Cares on Facebook",
      "social.youtube": "Follow 217 Cares on YouTube",
      "hero.title": "Food pantries <em>&amp;</em> free meals",
      "hero.lede": "Every pantry, hot meal, and food giveaway in Springfield — one page sorted by what's open right now, when the next one opens, which is closest to you, and how to get there. Search by street, pick a day, or scan the whole week.",
      "lang.label": "Language",
      "live.checking": "Checking hours…",
      "live.one": "1 place is open right now",
      "live.many": "{n} places are open right now",
      "live.nothing": "Nothing is open this minute",
      "live.next": "Next up: {name} — {when}.",
      "live.none": "No upcoming hours are listed.",
      "clock.suffix": "Springfield time",
      "live.contactAsk": "Know of additional resources?",
      "live.contactLink": "Contact us",
      "cal.title": "Calendar updates",
      "cal.synced": "Calendar last checked {date}.",
      "cal.source": "Source",
      "cal.closure": "Closure",
      "cal.recall": "Recall",
      "cal.event": "Event",
      "cal.alert": "Alert",
      "cal.notice": "Notice",
      "stat.pantries": "pantries listed",
      "stat.open": "open right now",
      "stat.windows": "service windows this week",
      "stat.days": "days a week covered",
      "chip.all": "Everything",
      "chip.open": "Open now",
      "chip.meal": "Hot meals",
      "chip.pantry": "Groceries",
      "chip.extras": "Clothing & household",
      "chip.drive": "Drive-thru",
      "chip.noid": "No ID",
      "chip.nolimit": "No limit listed",
      "day.all": "Every day",
      "day.allSub": "Full week",
      "day.today": "Today",
      "day.placesOne": "1 place",
      "day.places": "{n} places",
      "today": "Today",
      "tomorrow": "Tomorrow",
      "view.list": "List",
      "view.week": "Week",
      "search.placeholder": "Search a pantry, street or neighborhood…",
      "search.open": "Search pantries",
      "search.close": "Close search",
      "city.label": "Choose your city in Illinois (cities with 20,000+ residents)",
      "city.springfield": "Springfield — food pantries listed below",
      "city.hint": "217 Cares lists food pantries in Springfield only right now. Pick another city for free statewide food help.",
      "city.resultTitle": "Food help in {city}",
      "city.resultBody": "217 Cares does not list food pantries in {city} yet. These free statewide options can help you find food near you:",
      "city.call211": "Call 211",
      "city.call211Desc": "Free, confidential referral line, 24/7. Call 211 or text your ZIP code to 898211.",
      "city.foodLink": "Search Community Resources for food help",
      "city.suggest": "Know a pantry in {city}? Tell us",
      "city.back": "Show Springfield pantries",
      "count.showing": "Showing {n} pantries",
      "count.open": " — {n} open right now",
      "count.week": "Showing {n} pantries over the next seven days",
      "count.weekOne": "Showing 1 pantry over the next seven days",
      "count.weekOpen": " — only ones open right now",
      "count.none": "No pantries match those filters.",
      "count.one": "Showing 1 pantry",
      "res.heading": "Community resources & support",
      "res.sub": "These organizations may help with what you searched for.",
      "res.more": "See matching resources on the Community Resources page",
      "res.food": "Looking for food? The pantry list above shows what is open now.",
      "status.open": "Open now · until {time}",
      "status.today": "Today at {time}",
      "status.tomorrow": "Tomorrow at {time}",
      "status.day": "{day} at {time}",
      "status.closed": "Closed today",
      "status.none": "No upcoming hours",
      "kind.meal": "Meal",
      "kind.pantry": "Food",
      "flag.today": "Today",
      "card.directions": "Directions ↗",
      "card.phone": "Call {phone}",
      "id.no": "No ID needed",
      "id.yes": "ID required",
      "id.maybe": "ID may be required",
      "install.label": "Install app",
      "install.ios": "Tap Share, then “Add to Home Screen”.",
      "install.hint": "Open the browser menu and pick “Install app” or “Add to Home screen”.",
      "map.loading": "Loading the map…",
      "footer.poster": "Print a poster",
      "footer.top": "Back to top",
      "card.next": "Next {when} · {time}",
      "card.nextAt": "Next at {time}",
      "card.tomorrow": "tomorrow",
      "card.checked": "Hours checked {date}",
      "card.report": "Report a problem",
      "card.noHours": "No hours listed",
      "card.closedToday": "Closed today · ",
      "card.closed": "Closed · ",
      "card.services": "Services",
      "card.mapAria": "Open a map for {name}, {address}",
      "card.map": "Map",
      "sched.everyday": "Every day",
      "sched.last": "Last",
      "join.and": " & ",
      "map.note": "Drag and zoom to explore the neighborhood. Directions open in Google Maps.",
      "map.locate": "Use my location",
      "map.locating": "Locating…",
      "map.found": "Location found",
      "map.directions": "Directions ↗",
      "map.you": "You are here",
      "map.noCoords": "This pantry has no map coordinates yet.",
      "map.libFail": "The map library could not load. You can still get directions below.",
      "map.openGoogle": "Open in Google Maps ↗",
      "map.declined": "Location permission was declined. Directions still open in Google Maps, which can start from your current location.",
      "map.error": "Couldn't read your location just now. Directions still open in Google Maps from your current location.",
      "map.ready": "Directions will start from your location. Pick the Directions button for turn-by-turn.",
      "map.noGeo": "This browser can't share a location. Directions still open in Google Maps, which starts from where you are.",
      "report.title": "Report a problem",
      "report.label": "Tell us what is wrong with this listing",
      "report.hint": "Add the detail we need — closed, different hours, wrong address, new ID rules — then send or copy it.",
      "report.copy": "Copy details",
      "report.copied": "Copied",
      "report.send": "Send",
      "report.emailLabel": "Your email — optional, only if you want a reply",
      "report.sending": "Sending…",
      "report.sent": "Sent — thank you. 217 Cares will check it.",
      "report.failed": "Couldn't send just now. Copy the details, or email {email}.",
      "report.notConfigured": "Sending isn't switched on yet. Copy the details, or email {email}.",
      "report.fallbackLink": "Open it in your mail app instead",
      "report.copiedNote": "Paste it wherever the pantry team will see it.",
      "contact.title": "How can we help?",
      "contact.sub": "Send us a note — every message reaches 217 Cares.",
      "contact.label": "Your message",
      "contact.hint": "Know a pantry we're missing? Include the name, address and hours. Spot a wrong time? Tell us what changed.",
      "contact.prompt": "What can we help with?",
      "contact.subject": "Message from the 217 Cares site",
      "contact.cityLine": "I know a food pantry in {city}:",
      "report.pantry": "Pantry: {name}",
      "report.address": "Address: {address}",
      "report.hours": "Listed hours: {title} — {schedule} · {time}",
      "report.checked": "Hours last checked: {date}",
      "report.question": "What needs changing? (closed? different hours? wrong address? different ID rules?)",
      "footer.note": "Hours and rules may change without notice — check with the pantry before you make the trip.",
      "footer.disclaimer": "This page is unofficial and not run by any of the organizations listed.",
      "noscript": "This page needs JavaScript to sort hours by day and by what's open now.",
      "offline.showing": "You're offline — showing the hours saved on this device from {date}.",
      "offline.retry": "Retry",
      "offline.failed": "Can't reach the pantry list. Check your connection and try again.",
      "offline.off": "You're offline. The hours below are the last ones saved on this device.",
      "geo.ask": "Show how far each pantry is from you?",
      "geo.allow": "Show distances",
      "geo.dismiss": "Not now",
      "geo.locating": "Finding your location…",
      "geo.denied": "Location is off, so the list stays in schedule order.",
      "geo.error": "Couldn't read your location, so the list stays in schedule order.",
      "geo.unsupported": "This browser can't share a location, so the list stays in schedule order.",
      "near.label": "Near me",
      "near.active": "Nearest first",
      "near.locating": "Locating…",
      "near.denied": "Location permission was declined — the list stays in schedule order.",
      "near.error": "Couldn't read your location just now.",
      "near.noGeo": "This browser can't share a location.",
      "near.suffix": " Sorted by distance from you.",
      "map.opener": "Map",
      "map.allTitle": "All pantries",
      "map.allSub": "{n} places · {open} open now",
      "map.allNote": "Green pins are open right now. Tap one for hours.",
      "map.showMe": "Show my location",
      "map.openNow": "Open now",
      "map.closedNow": "Closed right now",
      "card.calendar": "Calendar",
      "card.calendarAria": "Add {name} — {service} to your calendar",
      "card.share": "Share",
      "card.shared": "Link copied",
      "card.shareFail": "Copy this page's address to share it.",
      "visit.title": "Visits",
      "visit.mark": "I went here today",
      "visit.marked": "Saved.",
      "visit.last": "Last visit: {days} days ago.",
      "visit.today": "Last visit: today.",
      "visit.limit": "This pantry allows visits {limit}, and your last one was {days} days ago.",
      "visit.limitToday": "This pantry allows visits {limit}, and you came here today.",
      "visit.onceMonth": "once a month",
      "visit.onceWeek": "once a week",
      "visit.none": "No visit saved yet.",
      "visit.device": "Saved on this device only.",
      "boot.error": "The pantry file (data/pantries.json) did not load: {error}. Serve the folder over HTTP rather than opening index.html directly."
    },
    es: {
      "skip": "Ir a la lista",
      "nav.label": "Sitio",
      "nav.directory": "Recursos de comida",
      "nav.about": "Acerca de",
      "nav.privacy": "Privacidad",
      "nav.resources": "Recursos comunitarios",
      "nav.resourcesShort": "Recursos",
      "social.label": "Sigue a 217 Cares",
      "social.follow": "Síguenos",
      "social.facebook": "Sigue a 217 Cares en Facebook",
      "social.youtube": "Sigue a 217 Cares en YouTube",
      "hero.title": "Despensas de comida <em>y</em> comidas gratis",
      "hero.lede": "Cada despensa, comida caliente y entrega de alimentos en Springfield — en una sola página, ordenada por lo que está abierto ahora mismo, cuándo abre la próxima, cuál te queda más cerca y cómo llegar. Busca una calle, elige un día o revisa la semana entera.",
      "lang.label": "Idioma",
      "live.checking": "Consultando horarios…",
      "live.one": "1 lugar está abierto ahora mismo",
      "live.many": "{n} lugares están abiertos ahora mismo",
      "live.nothing": "No hay nada abierto en este momento",
      "live.next": "Próximo: {name} — {when}.",
      "live.none": "No hay horarios próximos.",
      "clock.suffix": "hora de Springfield",
      "live.contactAsk": "¿Conoces otros recursos?",
      "live.contactLink": "Contáctanos",
      "cal.title": "Avisos del calendario",
      "cal.synced": "Calendario revisado por última vez: {date}.",
      "cal.source": "Fuente",
      "cal.closure": "Cierre",
      "cal.recall": "Retiro",
      "cal.event": "Evento",
      "cal.alert": "Alerta",
      "cal.notice": "Aviso",
      "stat.pantries": "despensas en la lista",
      "stat.open": "abiertas ahora",
      "stat.windows": "horarios esta semana",
      "stat.days": "días de la semana cubiertos",
      "chip.all": "Todo",
      "chip.open": "Abierto ahora",
      "chip.meal": "Comidas calientes",
      "chip.pantry": "Despensa",
      "chip.extras": "Ropa y hogar",
      "chip.drive": "Auto-servicio",
      "chip.noid": "Sin identificación",
      "chip.nolimit": "Sin límite indicado",
      "day.all": "Todos los días",
      "day.allSub": "Semana completa",
      "day.today": "Hoy",
      "day.placesOne": "1 lugar",
      "day.places": "{n} lugares",
      "today": "Hoy",
      "tomorrow": "Mañana",
      "view.list": "Lista",
      "view.week": "Semana",
      "search.placeholder": "Busca una despensa, calle o colonia…",
      "search.open": "Buscar despensas",
      "search.close": "Cerrar búsqueda",
      "city.label": "Elige tu ciudad en Illinois (ciudades con 20,000+ residentes)",
      "city.springfield": "Springfield — despensas de comida abajo",
      "city.hint": "Por ahora, 217 Cares solo incluye despensas de comida en Springfield. Elige otra ciudad para ver ayuda con comida gratis en todo el estado.",
      "city.resultTitle": "Ayuda con comida en {city}",
      "city.resultBody": "217 Cares todavía no incluye despensas de comida en {city}. Estas opciones gratuitas de todo el estado pueden ayudarte a encontrar comida cerca de ti:",
      "city.call211": "Llama al 211",
      "city.call211Desc": "Línea de referencias gratuita y confidencial, las 24 horas. Llama al 211 o envía tu código postal por texto al 898211.",
      "city.foodLink": "Buscar ayuda con comida en Recursos comunitarios",
      "city.suggest": "¿Conoces una despensa en {city}? Cuéntanos",
      "city.back": "Ver despensas de Springfield",
      "count.showing": "Mostrando {n} despensas",
      "count.open": " — {n} abiertas ahora",
      "count.week": "Mostrando {n} despensas en los próximos siete días",
      "count.weekOne": "Mostrando 1 despensa en los próximos siete días",
      "count.weekOpen": " — solo las abiertas ahora",
      "count.none": "Ninguna despensa coincide con esos filtros.",
      "count.one": "Mostrando 1 despensa",
      "res.heading": "Recursos y apoyo comunitario",
      "res.sub": "Estas organizaciones pueden ayudar con lo que buscaste.",
      "res.more": "Ver recursos que coinciden en la página de Recursos comunitarios",
      "res.food": "¿Buscas comida? La lista de despensas arriba muestra qué está abierto ahora.",
      "status.open": "Abierto ahora · hasta {time}",
      "status.today": "Hoy a las {time}",
      "status.tomorrow": "Mañana a las {time}",
      "status.day": "{day} a las {time}",
      "status.closed": "Cerrado hoy",
      "status.none": "Sin horarios próximos",
      "kind.meal": "Comida",
      "kind.pantry": "Alimentos",
      "flag.today": "Hoy",
      "card.directions": "Cómo llegar ↗",
      "card.phone": "Llamar al {phone}",
      "id.no": "No se pide identificación",
      "id.yes": "Se pide identificación",
      "id.maybe": "Pueden pedir identificación",
      "install.label": "Instalar app",
      "install.ios": "Toca Compartir y luego “Agregar a inicio”.",
      "install.hint": "Abre el menú del navegador y elige “Instalar app” o “Agregar a inicio”.",
      "map.loading": "Cargando el mapa…",
      "footer.poster": "Imprimir un cartel",
      "footer.top": "Volver arriba",
      "card.next": "Próximo {when} · {time}",
      "card.nextAt": "Próximo a las {time}",
      "card.tomorrow": "mañana",
      "card.checked": "Horarios verificados el {date}",
      "card.report": "Reportar un problema",
      "card.noHours": "Sin horario",
      "card.closedToday": "Cerrado hoy · ",
      "card.closed": "Cerrado · ",
      "card.services": "Servicios",
      "card.mapAria": "Abrir un mapa de {name}, {address}",
      "card.map": "Mapa",
      "sched.everyday": "Todos los días",
      "sched.last": "Último",
      "join.and": " y ",
      "map.note": "Arrastra y amplía para explorar el vecindario. Las indicaciones se abren en Google Maps.",
      "map.locate": "Usar mi ubicación",
      "map.locating": "Ubicando…",
      "map.found": "Ubicación encontrada",
      "map.directions": "Cómo llegar ↗",
      "map.you": "Estás aquí",
      "map.noCoords": "Esta despensa aún no tiene coordenadas en el mapa.",
      "map.libFail": "No se pudo cargar el mapa. Aún puedes obtener indicaciones abajo.",
      "map.openGoogle": "Abrir en Google Maps ↗",
      "map.declined": "Se rechazó el permiso de ubicación. Las indicaciones igual abren Google Maps, que puede partir de tu ubicación actual.",
      "map.error": "No pudimos leer tu ubicación ahora. Las indicaciones igual abren Google Maps desde tu ubicación actual.",
      "map.ready": "Las indicaciones partirán de tu ubicación. Usa el botón Cómo llegar para la ruta paso a paso.",
      "map.noGeo": "Este navegador no puede compartir la ubicación. Las indicaciones igual abren Google Maps desde donde estás.",
      "report.title": "Reportar un problema",
      "report.label": "Cuéntanos qué está mal en esta lista",
      "report.hint": "Agrega el detalle que necesitamos — cerrado, horario diferente, dirección incorrecta, nuevas reglas de identificación — y envíalo o cópialo.",
      "report.copy": "Copiar detalles",
      "report.copied": "Copiado",
      "report.send": "Enviar",
      "report.emailLabel": "Tu correo — opcional, solo si quieres respuesta",
      "report.sending": "Enviando…",
      "report.sent": "Enviado — gracias. 217 Cares lo revisará.",
      "report.failed": "No se pudo enviar ahora. Copia los detalles o escribe a {email}.",
      "report.notConfigured": "El envío aún no está activado. Copia los detalles o escribe a {email}.",
      "report.fallbackLink": "Abrirlo en tu app de correo",
      "report.copiedNote": "Pégalo donde el equipo de la despensa lo vea.",
      "contact.title": "¿Cómo podemos ayudarte?",
      "contact.sub": "Escríbenos — cada mensaje llega a 217 Cares.",
      "contact.label": "Tu mensaje",
      "contact.hint": "¿Conoces una despensa que falta? Incluye el nombre, la dirección y el horario. ¿Un horario está mal? Dinos qué cambió.",
      "contact.prompt": "¿En qué podemos ayudarte?",
      "contact.subject": "Mensaje desde el sitio de 217 Cares",
      "contact.cityLine": "Conozco una despensa de comida en {city}:",
      "report.pantry": "Despensa: {name}",
      "report.address": "Dirección: {address}",
      "report.hours": "Horario listado: {title} — {schedule} · {time}",
      "report.checked": "Última verificación de horarios: {date}",
      "report.question": "¿Qué hay que cambiar? (¿está cerrado? ¿horario diferente? ¿dirección incorrecta? ¿otras reglas de identificación?)",
      "footer.note": "Los horarios y las reglas pueden cambiar sin aviso — confirma con la despensa antes de ir.",
      "footer.disclaimer": "Esta página no es oficial y no es operada por las organizaciones listadas.",
      "noscript": "Esta página necesita JavaScript para ordenar los horarios por día y por lo que está abierto ahora.",
      "offline.showing": "Estás sin conexión — mostrando los horarios guardados en este dispositivo el {date}.",
      "offline.retry": "Reintentar",
      "offline.failed": "No se puede acceder a la lista de despensas. Revisa tu conexión e inténtalo de nuevo.",
      "offline.off": "Estás sin conexión. Los horarios de abajo son los últimos guardados en este dispositivo.",
      "geo.ask": "¿Quieres ver qué tan lejos está cada despensa de ti?",
      "geo.allow": "Mostrar distancias",
      "geo.dismiss": "Ahora no",
      "geo.locating": "Buscando tu ubicación…",
      "geo.denied": "La ubicación está desactivada, así que la lista sigue en orden de horario.",
      "geo.error": "No pudimos leer tu ubicación, así que la lista sigue en orden de horario.",
      "geo.unsupported": "Este navegador no puede compartir la ubicación, así que la lista sigue en orden de horario.",
      "near.label": "Cerca de mí",
      "near.active": "Más cercanas",
      "near.locating": "Ubicando…",
      "near.denied": "Se rechazó el permiso de ubicación — la lista sigue en orden de horario.",
      "near.error": "No pudimos leer tu ubicación ahora.",
      "near.noGeo": "Este navegador no puede compartir la ubicación.",
      "near.suffix": " Ordenadas por distancia a ti.",
      "map.opener": "Mapa",
      "map.allTitle": "Todas las despensas",
      "map.allSub": "{n} lugares · {open} abiertos ahora",
      "map.allNote": "Los pines verdes están abiertos ahora. Toca uno para ver el horario.",
      "map.showMe": "Mostrar mi ubicación",
      "map.openNow": "Abierto ahora",
      "map.closedNow": "Cerrado ahora",
      "card.calendar": "Calendario",
      "card.calendarAria": "Agregar {name} — {service} a tu calendario",
      "card.share": "Compartir",
      "card.shared": "Enlace copiado",
      "card.shareFail": "Copia la dirección de esta página para compartirla.",
      "visit.title": "Visitas",
      "visit.mark": "Fui hoy",
      "visit.marked": "Guardado.",
      "visit.last": "Última visita: hace {days} días.",
      "visit.today": "Última visita: hoy.",
      "visit.limit": "Esta despensa permite visitas {limit}, y la última fue hace {days} días.",
      "visit.limitToday": "Esta despensa permite visitas {limit}, y viniste hoy.",
      "visit.onceMonth": "una vez al mes",
      "visit.onceWeek": "una vez por semana",
      "visit.none": "Aún no hay visitas guardadas.",
      "visit.device": "Guardado solo en este dispositivo.",
      "boot.error": "No se pudo cargar el archivo de despensas (data/pantries.json): {error}. Abre la carpeta por HTTP en lugar de abrir index.html directamente."
    }
  };

  var TITLE_ES = {
    "Breakfast": "Desayuno",
    "Lunch": "Almuerzo",
    "Pantry": "Despensa",
    "Evening pantry": "Despensa nocturna",
    "Hot meal": "Comida caliente",
    "Backpack pick-up": "Recogida de mochilas",
    "Meal & produce": "Comida y productos frescos",
    "Produce": "Productos frescos"
  };

  var EXTRA_ES = {
    "Clothing": "Ropa",
    "Household items": "Artículos del hogar",
    "Detergent": "Detergente",
    "Toilet paper": "Papel higiénico",
    "Drive-thru": "Auto-servicio"
  };

  function t(key) {
    var pack = STR[lang] || STR.en;
    if (pack[key] != null) return pack[key];
    return STR.en[key] != null ? STR.en[key] : key;
  }

  function tf(key, vars) {
    var s = t(key);
    Object.keys(vars || {}).forEach(function (k) {
      s = s.split("{" + k + "}").join(String(vars[k]));
    });
    return s;
  }

  function setDayNames() {
    DAY_SHORT = lang === "es" ? DAY_SHORT_ES.slice() : DAY_SHORT_EN.slice();
    DAY_FULL = lang === "es" ? DAY_FULL_ES.slice() : DAY_FULL_EN.slice();
  }

  function locale() {
    return lang === "es" ? "es-US" : "en-US";
  }

  function serviceTitle(service) {
    if (lang === "es" && TITLE_ES[service.title]) return TITLE_ES[service.title];
    return service.title;
  }

  function tagLabel(tag) {
    if (lang === "es" && EXTRA_ES[tag]) return EXTRA_ES[tag];
    return tag;
  }

  /* ---------------- time helpers (all math on Chicago wall-clock) ---------------- */

  var clockFmt = new Intl.DateTimeFormat("en-US", {
    timeZone: TZ, hour12: false, hourCycle: "h23",
    year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit"
  });

  function chicagoNow() {
    var parts = clockFmt.formatToParts(new Date());
    var g = {};
    parts.forEach(function (p) { g[p.type] = p.value; });
    var y = +g.year, m = +g.month, d = +g.day;
    var h = +g.hour % 24, mi = +g.minute;
    return { date: new Date(Date.UTC(y, m - 1, d)), minutes: h * 60 + mi, hour: h, minute: mi };
  }

  function addDays(date, n) {
    return new Date(date.getTime() + n * 86400000);
  }

  function toMin(tm) {
    var a = tm.split(":");
    return (+a[0]) * 60 + (+a[1]);
  }

  function fmtTime(tm) {
    var a = tm.split(":");
    var h = +a[0], m = +a[1];
    var hh = h % 12 || 12;
    var body = m ? hh + ":" + (m < 10 ? "0" + m : m) : String(hh);
    if (lang === "es") return body + (h >= 12 ? " p. m." : " a. m.");
    return body + (h >= 12 ? "pm" : "am");
  }

  function fmtRange(s) {
    if (!s.end) return fmtTime(s.start);
    return fmtTime(s.start) + "\u2013" + fmtTime(s.end);
  }

  function fmtMinutes(min) {
    var h = Math.floor(min / 60), m = min % 60;
    return fmtTime((h < 10 ? "0" + h : h) + ":" + (m < 10 ? "0" + m : m));
  }

  function dateLabel(date) {
    return new Intl.DateTimeFormat(locale(), { timeZone: "UTC", month: "short", day: "numeric" }).format(date);
  }

  /* ---------------- schedule rules ---------------- */

  function weekdayDatesInMonth(date, weekday) {
    var y = date.getUTCFullYear(), m = date.getUTCMonth();
    var total = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
    var out = [];
    for (var d = 1; d <= total; d++) {
      if (new Date(Date.UTC(y, m, d)).getUTCDay() === weekday) out.push(d);
    }
    return out;
  }

  function occursOn(service, date) {
    var wd = date.getUTCDay();
    if (service.daily) return true;
    if (service.weekly) return service.weekly.indexOf(wd) !== -1;
    if (service.monthly) {
      var rule = service.monthly;
      if (rule.weekday !== wd) return false;
      var days = weekdayDatesInMonth(date, rule.weekday);
      var idx = days.indexOf(date.getUTCDate());
      if (idx === -1) return false;
      var nth = rule.nth || [];
      if (nth.indexOf(idx + 1) !== -1) return true;
      if (nth.indexOf(-1) !== -1 && idx === days.length - 1) return true;
      return false;
    }
    return false;
  }

  function weekdayMatches(service, wd) {
    if (service.daily) return true;
    if (service.weekly) return service.weekly.indexOf(wd) !== -1;
    if (service.monthly) return service.monthly.weekday === wd;
    return false;
  }

  function rangeLabel(days) {
    var uniq = days.slice().sort(function (a, b) { return a - b; });
    var runs = [];
    uniq.forEach(function (d) {
      var last = runs[runs.length - 1];
      if (last && d === last[1] + 1) last[1] = d;
      else runs.push([d, d]);
    });
    var parts = runs.map(function (r) {
      return r[0] === r[1]
        ? DAY_SHORT[r[0]]
        : DAY_SHORT[r[0]] + "\u2013" + DAY_SHORT[r[1]];
    });
    if (parts.length === 1) return parts[0];
    return parts.slice(0, -1).join(", ") + t("join.and") + parts[parts.length - 1];
  }

  function shortDay(wd, heading) {
    var name = DAY_SHORT[wd];
    if (lang === "es" && !heading) return name.toLowerCase();
    return name;
  }

  /** Weekday name; Spanish months-style lowercase when used mid-sentence. */
  function dayName(wd, heading) {
    var name = DAY_FULL[wd];
    if (lang === "es" && !heading) return name.toLowerCase();
    return name;
  }

  function nthLabel(nth) {
    var ord = lang === "es" ? ORD_ES : ORD_EN;
    if (nth.indexOf(-1) !== -1) return t("sched.last");
    var names = nth.slice().sort(function (a, b) { return a - b; }).map(function (n) {
      return ord[n] || n;
    });
    if (names.length === 1) return names[0];
    return names.slice(0, -1).join(", ") + t("join.and") + names[names.length - 1];
  }

  function scheduleLabel(service) {
    if (service.daily) return t("sched.everyday");
    if (service.weekly) return rangeLabel(service.weekly);
    if (service.monthly) return nthLabel(service.monthly.nth) + " " + dayName(service.monthly.weekday, false);
    return "";
  }

  /* ---------------- provenance + holiday closures ---------------- */

  function isoDate(date) {
    return date.toISOString().slice(0, 10);
  }

  /** True when the pantry has posted a closure for that date. */
  function closureOn(pantry, date) {
    if (!pantry.closures || !pantry.closures.length) return false;
    return pantry.closures.indexOf(isoDate(date)) !== -1;
  }

  function checkedLabel() {
    var iso = (data.source && (data.source.checked || data.source.extracted)) || "";
    var parts = iso.split("-");
    if (parts.length !== 3) return "";
    var d = new Date(Date.UTC(+parts[0], +parts[1] - 1, +parts[2]));
    return new Intl.DateTimeFormat(locale(), {
      timeZone: "UTC", month: "short", day: "numeric", year: "numeric"
    }).format(d);
  }

  /* ---------------- state of a pantry right now ---------------- */

  function currentlyOpen(pantry, now) {
    var hits = [];
    if (closureOn(pantry, now.date)) return hits;
    pantry.services.forEach(function (s) {
      if (!occursOn(s, now.date)) return;
      // Services listed with a start time only can't be reported as open.
      if (!s.end) return;
      if (now.minutes >= toMin(s.start) && now.minutes < toMin(s.end)) {
        hits.push({ service: s, endsIn: toMin(s.end) - now.minutes });
      }
    });
    hits.sort(function (a, b) { return a.endsIn - b.endsIn; });
    return hits;
  }

  function nextOpening(pantry, now) {
    for (var i = 0; i < LOOKAHEAD_DAYS; i++) {
      var day = addDays(now.date, i);
      if (closureOn(pantry, day)) continue;
      var best = null;
      pantry.services.forEach(function (s) {
        if (!occursOn(s, day)) return;
        var start = toMin(s.start);
        if (i === 0 && start <= now.minutes) return;
        if (!best || start < best.startMin) best = { service: s, startMin: start, date: day, offset: i };
      });
      if (best) return best;
    }
    return null;
  }

  function statusOf(pantry, now) {
    if (closureOn(pantry, now.date)) {
      return { type: "closed", text: t("status.closed"), sort: 5000 };
    }
    var open = currentlyOpen(pantry, now);
    if (open.length) {
      return {
        type: "open",
        text: tf("status.open", { time: fmtTime(open[0].service.end) }),
        sort: 0
      };
    }
    var next = nextOpening(pantry, now);
    if (!next) return { type: "later", text: t("status.none"), sort: 1e9 };
    if (next.offset === 0) {
      return { type: "today", text: tf("status.today", { time: fmtTime(next.service.start) }), sort: 1 + next.startMin };
    }
    if (next.offset === 1) {
      return { type: "today", text: tf("status.tomorrow", { time: fmtTime(next.service.start) }), sort: 2000 + next.startMin };
    }
    return {
      type: "later",
      text: tf("status.day", { day: shortDay(next.date.getUTCDay(), false), time: fmtTime(next.service.start) }),
      sort: 1000 + next.offset * 1440 + next.startMin
    };
  }

  /* ---------------- filtering ---------------- */

  function matchesQuery(pantry, q) {
    if (!q) return true;
    var hay = [pantry.name, pantry.address, pantry.notes.join(" "), (pantry.notesEs || []).join(" ")]
      .concat(pantry.services.map(function (s) { return s.title + " " + (TITLE_ES[s.title] || ""); }))
      .join(" ")
      .toLowerCase();
    return q.toLowerCase().split(/\s+/).every(function (word) { return hay.indexOf(word) !== -1; });
  }

  function matchesDay(pantry, day) {
    if (day === "all") return true;
    return pantry.services.some(function (s) { return weekdayMatches(s, day); });
  }

  function matchesChip(pantry, chip, now) {
    switch (chip) {
      case "open": return currentlyOpen(pantry, now).length > 0;
      case "meal": return pantry.offers.indexOf("meal") !== -1;
      case "pantry": return pantry.offers.indexOf("pantry") !== -1;
      case "extras": return pantry.extras.length > 0;
      case "drive": return pantry.access.indexOf("Drive-thru") !== -1;
      case "noid": return pantry.idRequired === "no";
      case "nolimit": return !pantry.limitDays;
      default: return true;
    }
  }

  function visiblePantries(now) {
    return data.pantries.filter(function (p) {
      return matchesQuery(p, state.q) && matchesDay(p, state.day) && matchesChip(p, state.chip, now);
    });
  }

  /* ---------------- markup helpers ---------------- */

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }

  var pinIcon = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s7-5.4 7-11a7 7 0 1 0-14 0c0 5.6 7 11 7 11z"/><circle cx="12" cy="10" r="2.6"/></svg>';

  function isIOS() {
    return /iPad|iPhone|iPod/.test(navigator.userAgent) ||
      (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  }

  /** Hand directions to the map app the visitor already has. */
  function directionsUrl(address, geo, mode) {
    var travel = mode || "driving";
    if (isIOS()) {
      var flag = travel === "transit" ? "r" : travel === "walking" ? "w" : "d";
      var q = "daddr=" + encodeURIComponent(address) + "&dirflg=" + flag;
      if (geo) q = "saddr=" + geo.lat.toFixed(6) + "," + geo.lng.toFixed(6) + "&" + q;
      return "https://maps.apple.com/?" + q;
    }
    var url = "https://www.google.com/maps/dir/?api=1&travelmode=" + travel +
      "&destination=" + encodeURIComponent(address);
    if (geo) url += "&origin=" + geo.lat.toFixed(6) + "," + geo.lng.toFixed(6);
    return url;
  }

  /* ---------------- map dialog ---------------- */

  var mapEls = null;
  var activePantry = null;
  var overviewMode = false;
  var leaflet = null;
  var userLayer = null;

  var LEAFLET_BASE = "assets/vendor/";
  var leafletLoading = null;

  /** Pull in the map library the first time somebody actually opens a map. */
  function loadLeaflet() {
    if (window.L) return Promise.resolve();
    if (leafletLoading) return leafletLoading;
    leafletLoading = new Promise(function (resolve, reject) {
      var css = document.createElement("link");
      css.rel = "stylesheet";
      css.href = LEAFLET_BASE + "leaflet.css";
      document.head.appendChild(css);
      var script = document.createElement("script");
      script.src = LEAFLET_BASE + "leaflet.js";
      script.async = true;
      script.onload = function () {
        if (window.L) resolve();
        else reject(new Error("leaflet"));
      };
      script.onerror = function () { reject(new Error("leaflet")); };
      document.head.appendChild(script);
    });
    leafletLoading.catch(function () { leafletLoading = null; });
    return leafletLoading;
  }

  function mapFallback(pantry, message) {
    if (!mapEls || !mapEls.frame) return;
    mapEls.frame.innerHTML = "";
    var fallback = el("div", "map-fallback");
    fallback.appendChild(el("p", null, message));
    if (pantry) {
      var link = document.createElement("a");
      link.className = "btn btn-ghost";
      link.href = directionsUrl(pantry.address, null);
      link.target = "_blank";
      link.rel = "noopener";
      link.textContent = t("map.openGoogle");
      fallback.appendChild(link);
    }
    mapEls.frame.appendChild(fallback);
  }

  function bindMapDialog() {
    mapEls = {
      dialog: document.getElementById("map-dialog"),
      frame: document.getElementById("map-frame"),
      title: document.getElementById("map-title"),
      addr: document.getElementById("map-addr"),
      note: document.getElementById("map-note"),
      directions: document.getElementById("map-directions"),
      locate: document.getElementById("map-locate"),
      close: document.getElementById("map-close")
    };
    if (!mapEls.dialog) return;

    mapEls.close.addEventListener("click", function () { mapEls.dialog.close(); });
    mapEls.locate.addEventListener("click", locateUser);
    mapEls.dialog.addEventListener("click", function (e) {
      if (e.target === mapEls.dialog) mapEls.dialog.close();
    });
    mapEls.dialog.addEventListener("close", function () {
      document.body.classList.remove("has-dialog");
      restoreFocus();
      overviewMode = false;
      activePantry = null;
      teardownMap();
      mapEls.frame.innerHTML = "";
    });
  }

  function teardownMap() {
    if (leaflet) {
      leaflet.remove();
      leaflet = null;
    }
    userLayer = null;
  }

  function openMap(pantry) {
    if (!mapEls || !mapEls.dialog) return;
    rememberOpener();
    activePantry = pantry;
    overviewMode = false;
    mapEls.directions.hidden = false;
    mapEls.title.textContent = pantry.name;
    mapEls.addr.textContent = pantry.address;
    mapEls.note.textContent = t("map.note");
    mapEls.locate.disabled = false;
    mapEls.locate.textContent = t("map.locate");
    mapEls.directions.textContent = t("map.directions");
    mapEls.directions.href = directionsUrl(pantry.address, null);

    teardownMap();
    mapEls.frame.innerHTML = "";
    var canvas = document.createElement("div");
    canvas.className = "map-canvas";
    canvas.setAttribute("role", "application");
    canvas.setAttribute("aria-label", pantry.name);
    var loading = el("p", "map-loading", t("map.loading"));
    canvas.appendChild(loading);
    mapEls.frame.appendChild(canvas);

    document.body.classList.add("has-dialog");
    if (!mapEls.dialog.open) mapEls.dialog.showModal();

    // The dialog has to be visible before Leaflet can measure the container.
    setTimeout(function () {
      loadLeaflet().then(function () {
        if (loading.parentNode) loading.remove();
        if (mapEls.dialog.open) initMap(canvas, pantry);
      }).catch(function () { mapFallback(pantry, t("map.libFail")); });
    }, 20);
  }

  function initMap(canvas, pantry) {
    if (!window.L || typeof pantry.lat !== "number" || typeof pantry.lng !== "number") {
      canvas.remove();
      mapFallback(pantry, window.L ? t("map.noCoords") : t("map.libFail"));
      return;
    }

    leaflet = L.map(canvas, { scrollWheelZoom: false, zoomControl: true }).setView([pantry.lat, pantry.lng], 15);

    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    }).addTo(leaflet);

    var pin = L.divIcon({
      className: "map-pin",
      html: '<span class="map-pin__dot"></span>',
      iconSize: [18, 18],
      iconAnchor: [9, 9],
      popupAnchor: [0, -12]
    });

    L.marker([pantry.lat, pantry.lng], { icon: pin, title: pantry.name })
      .addTo(leaflet)
      .bindPopup("<strong>" + escapeHtml(pantry.name) + "</strong><br>" + escapeHtml(pantry.address))
      .openPopup();

    setTimeout(function () { if (leaflet) leaflet.invalidateSize(); }, 60);
  }

  function openOverview() {
    if (!mapEls || !mapEls.dialog) return;
    rememberOpener();
    var now = chicagoNow();
    var pool = visiblePantries(now);
    var openCount = pool.filter(function (p) { return currentlyOpen(p, now).length > 0; }).length;

    overviewMode = true;
    activePantry = null;
    mapEls.title.textContent = t("map.allTitle");
    mapEls.addr.textContent = tf("map.allSub", { n: pool.length, open: openCount });
    mapEls.note.textContent = t("map.allNote");
    mapEls.locate.disabled = false;
    mapEls.locate.textContent = t("map.showMe");
    mapEls.directions.hidden = true;

    teardownMap();
    mapEls.frame.innerHTML = "";
    var canvas = document.createElement("div");
    canvas.className = "map-canvas";
    var loading = el("p", "map-loading", t("map.loading"));
    canvas.appendChild(loading);
    mapEls.frame.appendChild(canvas);

    document.body.classList.add("has-dialog");
    if (!mapEls.dialog.open) mapEls.dialog.showModal();
    setTimeout(function () {
      loadLeaflet().then(function () {
        if (loading.parentNode) loading.remove();
        if (mapEls.dialog.open) initOverviewMap(canvas, pool, now);
      }).catch(function () { mapFallback(null, t("map.libFail")); });
    }, 20);
  }

  function initOverviewMap(canvas, pool, now) {
    var placed = pool.filter(function (p) {
      return typeof p.lat === "number" && typeof p.lng === "number";
    });

    if (!window.L || !placed.length) {
      canvas.remove();
      mapFallback(null, window.L ? t("map.noCoords") : t("map.libFail"));
      return;
    }

    leaflet = L.map(canvas, { scrollWheelZoom: false, zoomControl: true });

    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    }).addTo(leaflet);

    var bounds = [];
    placed.forEach(function (p) {
      var isOpen = currentlyOpen(p, now).length > 0;
      var icon = L.divIcon({
        className: "map-pin " + (isOpen ? "map-pin--open" : "map-pin--closed"),
        html: '<span class="map-pin__dot"></span>',
        iconSize: [16, 16],
        iconAnchor: [8, 8],
        popupAnchor: [0, -10]
      });
      var status = isOpen ? t("map.openNow") : t("map.closedNow");
      L.marker([p.lat, p.lng], { icon: icon, title: p.name })
        .addTo(leaflet)
        .bindPopup("<strong>" + escapeHtml(p.name) + "</strong><br>" +
          escapeHtml(p.address) + "<br><em>" + escapeHtml(status) + "</em>");
      bounds.push([p.lat, p.lng]);
    });

    leaflet.fitBounds(bounds, { padding: [30, 30], maxZoom: 14 });
    setTimeout(function () { if (leaflet) leaflet.invalidateSize(); }, 60);
  }

  function locateUser() {
    if (!activePantry && !overviewMode) return;
    var directions = mapEls.directions;

    if (!navigator.geolocation) {
      mapEls.note.textContent = t("map.noGeo");
      return;
    }

    mapEls.locate.disabled = true;
    mapEls.locate.textContent = t("map.locating");

    navigator.geolocation.getCurrentPosition(function (pos) {
      var here = { lat: pos.coords.latitude, lng: pos.coords.longitude };
      mapEls.locate.textContent = t("map.found");
      if (overviewMode) {
        mapEls.note.textContent = t("map.allNote");
        showUserAlone(here);
        return;
      }
      directions.href = directionsUrl(activePantry.address, here);
      mapEls.note.textContent = t("map.ready");
      showUserOnMap(here, activePantry);
    }, function (err) {
      mapEls.locate.disabled = false;
      mapEls.locate.textContent = t("map.locate");
      mapEls.note.textContent = err && err.code === 1 ? t("map.declined") : t("map.error");
    }, { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 });
  }

  function showUserAlone(here) {
    if (!leaflet) return;
    if (userLayer) {
      leaflet.removeLayer(userLayer);
      userLayer = null;
    }
    userLayer = L.layerGroup([
      L.circle([here.lat, here.lng], {
        radius: 320, color: "#a2631a", weight: 1, fillColor: "#a2631a", fillOpacity: .12
      }),
      L.circleMarker([here.lat, here.lng], {
        radius: 6, color: "#fff", weight: 2, fillColor: "#a2631a", fillOpacity: 1
      }).bindPopup(t("map.you"))
    ]).addTo(leaflet);
    leaflet.setView([here.lat, here.lng], 13);
  }

  function showUserOnMap(here, pantry) {
    if (!leaflet) return;
    if (userLayer) {
      leaflet.removeLayer(userLayer);
      userLayer = null;
    }
    userLayer = L.layerGroup([
      L.circle([here.lat, here.lng], {
        radius: 120, color: "#a2631a", weight: 1, fillColor: "#a2631a", fillOpacity: .12
      }),
      L.circleMarker([here.lat, here.lng], {
        radius: 6, color: "#fff", weight: 2, fillColor: "#a2631a", fillOpacity: 1
      }).bindPopup(t("map.you"))
    ]).addTo(leaflet);

    leaflet.fitBounds(L.latLngBounds([[here.lat, here.lng], [pantry.lat, pantry.lng]]), {
      padding: [46, 46], maxZoom: 15
    });
  }

  /* ---------------- report-a-problem dialog ---------------- */

  var reportEls = null;
  var reportPantry = null;
  var reportMode = "pantry";
  var reportOpenedAt = 0;

  function bindReportDialog() {
    reportEls = {
      dialog: document.getElementById("report-dialog"),
      title: document.getElementById("report-title"),
      sub: document.getElementById("report-sub"),
      text: document.getElementById("report-text"),
      note: document.getElementById("report-note"),
      send: document.getElementById("report-send"),
      email: document.getElementById("report-email"),
      trap: document.getElementById("report-website"),
      fallback: document.getElementById("report-fallback"),
      mailto: document.getElementById("report-mailto"),
      copy: document.getElementById("report-copy"),
      close: document.getElementById("report-close"),
      label: document.getElementById("report-label"),
      hint: document.getElementById("report-hint")
    };
    if (!reportEls.dialog) return;

    reportEls.close.addEventListener("click", function () { reportEls.dialog.close(); });
    reportEls.dialog.addEventListener("click", function (e) {
      if (e.target === reportEls.dialog) reportEls.dialog.close();
    });
    reportEls.dialog.addEventListener("close", function () {
      document.body.classList.remove("has-dialog");
      reportMode = "pantry";
      reportPantry = null;
      restoreFocus();
    });
    reportEls.copy.addEventListener("click", copyReport);
    reportEls.send.addEventListener("click", sendReport);

    var contactLink = document.getElementById("contact-link");
    if (contactLink) contactLink.addEventListener("click", openContact);
  }

  function reportBody(pantry) {
    var lines = [];
    lines.push(tf("report.pantry", { name: pantry.name }));
    lines.push(tf("report.address", { address: pantry.address }));
    pantry.services.forEach(function (s) {
      lines.push(tf("report.hours", {
        title: serviceTitle(s), schedule: scheduleLabel(s), time: fmtRange(s)
      }));
    });
    lines.push(tf("report.checked", { date: checkedLabel() }));
    lines.push("");
    lines.push(t("report.question"));
    lines.push("");
    return lines.join("\n");
  }

  function mailtoHref() {
    var email = data && data.source && data.source.reportEmail;
    if (!email) return "#";
    var subject;
    if (reportMode === "contact") subject = t("contact.subject");
    else if (reportPantry) subject = (lang === "es" ? "Corrección de horario: " : "Hours correction: ") + reportPantry.name;
    else return "#";
    return "mailto:" + email +
      "?subject=" + encodeURIComponent(subject) +
      "&body=" + encodeURIComponent(reportEls.text.value);
  }

  var reportConfigured = null;

  /** Once per load: if the Worker has no email key yet, say so instead of letting Send fail. */
  function checkReportEndpoint() {
    if (reportConfigured !== null) {
      if (!reportConfigured) reportFailed("report.notConfigured");
      return;
    }
    // A host without the server function (GitHub Pages) sends straight to EmailJS
    // from the browser, so a missing endpoint is not a failure there.
    var useBrowser = !!(window.EMAILJS_SITE && window.EMAILJS_SITE.publicKey);
    fetch("/api/report").then(function (res) {
      if (res.status === 404 || res.status === 405) return null;
      return res.json();
    }).then(function (body) {
      reportConfigured = body ? !!(body && body.configured) : useBrowser;
      if (!reportConfigured) reportFailed("report.notConfigured");
    }).catch(function () {
      reportConfigured = useBrowser;
      if (!reportConfigured) reportFailed("report.notConfigured");
    });
  }

  function reportEmailAddress() {
    return (data && data.source && data.source.reportEmail) || "";
  }

  function reportFailed(key) {
    var email = reportEmailAddress();
    reportEls.note.textContent = tf(key, { email: email });
    reportEls.fallback.hidden = !email;
    if (email) reportEls.mailto.href = mailtoHref();
  }

  /** Sends the dialog contents to the Worker, which emails 217 Cares. */
  function sendReport() {
    if (!reportEls) return;
    var text = reportEls.text.value.trim();
    if (text.length < 5) {
      reportEls.text.focus();
      return;
    }
    if (!window.reportSend) {
      reportFailed("report.notConfigured");
      return;
    }

    var subject = reportMode === "contact"
      ? t("contact.subject")
      : (lang === "es" ? "Corrección de horario: " : "Hours correction: ") +
        (reportPantry ? reportPantry.name : "");

    reportEls.send.disabled = true;
    reportEls.send.textContent = t("report.sending");
    reportEls.note.textContent = "";
    reportEls.fallback.hidden = true;

    window.reportSend({
      message: text,
      email: reportEls.email.value.trim(),
      subject: subject,
      elapsed: Date.now() - reportOpenedAt,
      website: reportEls.trap.value
    }).then(function (result) {
      if (result.ok) {
        reportEls.note.textContent = t("report.sent");
        reportEls.email.value = "";
        return;
      }
      reportFailed(result.notConfigured ? "report.notConfigured" : "report.failed");
    }).catch(function () {
      reportFailed("report.failed");
    }).then(function () {
      reportEls.send.disabled = false;
      reportEls.send.textContent = t("report.send");
    });
  }

  function contactBody() {
    return t("contact.prompt") + "\n\n";
  }

  /** Same dialog as "Report a problem", worded for suggesting a new resource. */
  function openContact(city) {
    if (!reportEls || !reportEls.dialog) return;
    rememberOpener();
    reportMode = "contact";
    reportPantry = null;
    reportEls.title.textContent = t("contact.title");
    reportEls.label.textContent = t("contact.label");
    reportEls.hint.textContent = t("contact.hint");
    reportEls.sub.textContent = t("contact.sub");
    reportEls.text.value = contactBody() + (city ? tf("contact.cityLine", { city: city }) + "\n\n" : "");
    reportEls.note.textContent = "";
    reportEls.copy.textContent = t("report.copy");
    reportEls.email.value = "";
    reportEls.send.disabled = false;
    reportEls.send.textContent = t("report.send");
    reportEls.fallback.hidden = true;
    reportOpenedAt = Date.now();
    checkReportEndpoint();
    document.body.classList.add("has-dialog");
    if (!reportEls.dialog.open) reportEls.dialog.showModal();
  }

  function openReport(pantry) {
    if (!reportEls || !reportEls.dialog) return;
    rememberOpener();
    reportMode = "pantry";
    reportPantry = pantry;
    reportEls.title.textContent = t("report.title");
    reportEls.label.textContent = t("report.label");
    reportEls.hint.textContent = t("report.hint");
    reportEls.sub.textContent = pantry.name + " · " + pantry.address;
    reportEls.text.value = reportBody(pantry);
    reportEls.note.textContent = "";
    reportEls.copy.textContent = t("report.copy");
    reportEls.email.value = "";
    reportEls.send.disabled = false;
    reportEls.send.textContent = t("report.send");
    reportEls.fallback.hidden = true;
    reportOpenedAt = Date.now();
    checkReportEndpoint();
    document.body.classList.add("has-dialog");
    if (!reportEls.dialog.open) reportEls.dialog.showModal();
  }

  function copyReport() {
    var text = reportEls.text.value;
    function done() {
      reportEls.copy.textContent = t("report.copied");
      reportEls.note.textContent = t("report.copiedNote");
      setTimeout(function () {
        if (reportEls) reportEls.copy.textContent = t("report.copy");
      }, 2500);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () {
        reportEls.text.focus();
        reportEls.text.select();
      });
    } else {
      reportEls.text.focus();
      reportEls.text.select();
      try { document.execCommand("copy"); done(); } catch (err) { /* user can copy manually */ }
    }
  }

  /* ---------------- offline: cached copy + retry ---------------- */

  function saveCache(json) {
    try { localStorage.setItem(CACHE_KEY, JSON.stringify({ at: Date.now(), json: json })); } catch (e) { /* storage blocked or full */ }
  }

  function readCache() {
    try {
      var parsed = JSON.parse(localStorage.getItem(CACHE_KEY) || "null");
      return parsed && parsed.json && parsed.json.pantries ? parsed : null;
    } catch (e) { return null; }
  }

  function stampLabel(ms) {
    return new Intl.DateTimeFormat(locale(), {
      month: "short", day: "numeric", hour: "numeric", minute: "2-digit"
    }).format(new Date(ms));
  }

  function showOffline(message) {
    var bar = document.getElementById("offline-bar");
    var text = document.getElementById("offline-text");
    if (!bar || !text) return;
    text.textContent = message;
    bar.hidden = false;
  }

  function hideOffline() {
    var bar = document.getElementById("offline-bar");
    if (bar) bar.hidden = true;
  }

  /* ---------------- install to the home screen ---------------- */

  var installEvent = null;
  var dialogOpener = null;

  function rememberOpener() {
    dialogOpener = document.activeElement;
  }

  function restoreFocus() {
    if (dialogOpener && document.contains(dialogOpener) && dialogOpener.focus) dialogOpener.focus();
    dialogOpener = null;
  }

  function bindInstall() {
    var btn = document.getElementById("install-btn");
    if (!btn) return;
    var standalone = (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) ||
      navigator.standalone === true;

    window.addEventListener("beforeinstallprompt", function (e) {
      e.preventDefault();
      installEvent = e;
      btn.hidden = false;
    });
    window.addEventListener("appinstalled", function () {
      installEvent = null;
      btn.hidden = true;
    });

    // Always offer the button except when there is nothing to install: it opens the
    // real prompt when the browser has one and explains the menu when it does not.
    var inWebView = /; wv\)|FBAN\/|FBAV\/|Instagram/i.test(navigator.userAgent);
    if (!standalone && !inWebView) {
      btn.hidden = false;
      if (isIOS()) btn.classList.add("is-ios");
    }

    btn.addEventListener("click", function () {
      if (installEvent) {
        installEvent.prompt();
        installEvent.userChoice.then(function () {
          installEvent = null;
          btn.hidden = true;
        }, function () { /* dismissed */ });
        return;
      }
      var label = document.getElementById("install-label");
      if (!label) return;
      var prev = label.textContent;
      label.textContent = isIOS() ? t("install.ios") : t("install.hint");
      btn.classList.add("is-hint");
      setTimeout(function () {
        label.textContent = prev;
        btn.classList.remove("is-hint");
      }, 7000);
    });
  }

  function registerServiceWorker() {
    if (!("serviceWorker" in navigator) || location.protocol === "file:") return;
    var register = function () {
      navigator.serviceWorker.register("service-worker.js").catch(function () { /* page still works */ });
    };
    // boot() can run after the load event, so only wait when there is still a load to come.
    if (document.readyState === "complete") register();
    else window.addEventListener("load", register);
  }

  /* ---------------- distance + "near me" ---------------- */

  function distanceMiles(from, to) {
    var R = 3958.8, rad = Math.PI / 180;
    var dLat = (to.lat - from.lat) * rad;
    var dLng = (to.lng - from.lng) * rad;
    var a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(from.lat * rad) * Math.cos(to.lat * rad) * Math.sin(dLng / 2) * Math.sin(dLng / 2);
    return 2 * R * Math.asin(Math.min(1, Math.sqrt(a)));
  }

  function distanceTo(pantry) {
    if (!geo || typeof pantry.lat !== "number" || typeof pantry.lng !== "number") return null;
    return distanceMiles(geo, { lat: pantry.lat, lng: pantry.lng });
  }

  function fmtDistance(mi) {
    if (mi == null) return "";
    if (mi < 0.15) return "< 0.1 mi";
    if (mi < 10) return mi.toFixed(1) + " mi";
    return Math.round(mi) + " mi";
  }

  function setNearNote(text) {
    var note = document.getElementById("near-note");
    if (!note) return;
    note.textContent = text || "";
    note.hidden = !text;
  }

  function requestLocation() {
    if (!navigator.geolocation) { setNearNote(t("near.noGeo")); return; }
    var btn = document.getElementById("near-btn");
    if (btn) btn.disabled = true;
    setNearNote(t("near.locating"));
    navigator.geolocation.getCurrentPosition(function (pos) {
      geo = { lat: pos.coords.latitude, lng: pos.coords.longitude };
      saveGeoPref("granted");
      state.sort = "near";
      if (btn) btn.disabled = false;
      setNearNote("");
      render();
    }, function (err) {
      if (btn) btn.disabled = false;
      setNearNote(err && err.code === 1 ? t("near.denied") : t("near.error"));
    }, { enableHighAccuracy: true, timeout: 9000, maximumAge: 120000 });
  }

  /* ---------------- distance on arrival (offered once) ---------------- */

  var GEO_KEY = "217cares.geo";
  var geoState = null; // "ask" while offering, then "locating" / "denied" / "error" / "unsupported"
  var geoHideTimer = null;
  var geoWatchdog = null;
  var geoOffered = false;

  function readGeoPref() {
    try { return localStorage.getItem(GEO_KEY); } catch (e) { return null; }
  }

  function saveGeoPref(value) {
    try { localStorage.setItem(GEO_KEY, value); } catch (e) { /* storage blocked */ }
  }

  /** One strip, four states: the offer carries buttons, the rest are short-lived notes. */
  function showGeoBar(state) {
    var bar = document.getElementById("geo-bar");
    var text = document.getElementById("geo-text");
    var allow = document.getElementById("geo-allow");
    var dismiss = document.getElementById("geo-dismiss");
    if (!bar || !text) return;

    if (geoHideTimer) { clearTimeout(geoHideTimer); geoHideTimer = null; }
    geoState = state;
    text.textContent = t("geo." + state);
    var asking = state === "ask";
    if (allow) allow.hidden = !asking;
    if (dismiss) dismiss.hidden = !asking;
    bar.hidden = false;
  }

  function hideGeoBar() {
    var bar = document.getElementById("geo-bar");
    if (geoHideTimer) { clearTimeout(geoHideTimer); geoHideTimer = null; }
    geoState = null;
    if (bar) bar.hidden = true;
  }

  function flashGeoNote(state) {
    showGeoBar(state);
    geoHideTimer = setTimeout(hideGeoBar, 7000);
  }

  /** Keep the fix, show mileage everywhere, and leave the list in schedule order. */
  function useQuietLocation(pos) {
    if (geoWatchdog) { clearTimeout(geoWatchdog); geoWatchdog = null; }
    geo = { lat: pos.coords.latitude, lng: pos.coords.longitude };
    saveGeoPref("granted");
    hideGeoBar();
    render();
  }

  function locateQuietly() {
    navigator.geolocation.getCurrentPosition(useQuietLocation, function () { /* stay quiet */ },
      { timeout: 8000, maximumAge: 600000 });
  }

  function askForQuietLocation() {
    if (!navigator.geolocation) { flashGeoNote("unsupported"); return; }
    showGeoBar("locating");

    // Some browsers answer slowly or never. Either way, stop waiting and stop asking.
    geoWatchdog = setTimeout(function () {
      if (geoState !== "locating") return;
      saveGeoPref("dismissed");
      flashGeoNote("error");
    }, 12000);

    navigator.geolocation.getCurrentPosition(useQuietLocation, function (err) {
      if (geoWatchdog) { clearTimeout(geoWatchdog); geoWatchdog = null; }
      // A refusal or a dead fix is still an answer: never ask this device again.
      saveGeoPref("dismissed");
      flashGeoNote(err && err.code === 1 ? "denied" : "error");
    }, { enableHighAccuracy: true, timeout: 9000, maximumAge: 300000 });
  }

  /**
   * Runs once per page load. Anyone who already allowed location gets mileage with no
   * strip at all; a declined device is never asked again; everyone else is asked once,
   * in one line, with buttons to take it or leave it.
   */
  function startQuietLocation() {
    if (geoOffered || !navigator.geolocation) return;
    geoOffered = true;
    var pref = readGeoPref();
    if (pref === "dismissed") return;
    if (pref === "granted") { locateQuietly(); return; }
    showGeoBar("ask");
  }

  function bindGeoBar() {
    var allow = document.getElementById("geo-allow");
    var dismiss = document.getElementById("geo-dismiss");
    if (allow) allow.addEventListener("click", askForQuietLocation);
    if (dismiss) dismiss.addEventListener("click", function () {
      saveGeoPref("dismissed");
      hideGeoBar();
    });
  }

  /* ---------------- visit tracker (this device only) ---------------- */

  function readVisits() {
    try { return JSON.parse(localStorage.getItem(VISIT_KEY) || "{}") || {}; } catch (e) { return {}; }
  }

  function saveVisit(id, iso) {
    var all = readVisits();
    all[id] = iso;
    try { localStorage.setItem(VISIT_KEY, JSON.stringify(all)); } catch (e) { /* ignore */ }
  }

  function daysSince(iso, now) {
    var parts = iso.split("-");
    var then = Date.UTC(+parts[0], +parts[1] - 1, +parts[2]);
    return Math.round((now.date.getTime() - then) / 86400000);
  }

  function limitLabel(pantry) {
    if (pantry.limitDays >= 30) return t("visit.onceMonth");
    if (pantry.limitDays >= 7) return t("visit.onceWeek");
    return null;
  }

  function buildVisitBlock(pantry, now) {
    var wrap = el("div", "visit");
    var last = readVisits()[pantry.id];
    var limit = limitLabel(pantry);
    var days = last ? daysSince(last, now) : null;
    var message;
    var warn = Boolean(last && limit && days < pantry.limitDays);

    if (days == null) message = t("visit.none");
    else if (days === 0) message = limit ? tf("visit.limitToday", { limit: limit }) : t("visit.today");
    else if (warn) message = tf("visit.limit", { limit: limit, days: days });
    else message = tf("visit.last", { days: days });

    wrap.appendChild(el("p", "visit-msg" + (warn ? " is-warn" : ""), message));

    var btn = el("button", "visit-btn", t("visit.mark"));
    btn.type = "button";
    btn.addEventListener("click", function () {
      saveVisit(pantry.id, isoDate(now.date));
      render();
    });
    wrap.appendChild(btn);
    wrap.appendChild(el("span", "visit-hint", t("visit.device")));
    return wrap;
  }

  /* ---------------- calendar + share links ---------------- */

  function calendarHref(pantry, index) {
    return "cal/" + pantry.id + "-" + index + ".ics";
  }

  function shareUrl(pantry) {
    return location.origin + location.pathname + "#" + pantry.id;
  }

  function sharePantry(pantry, button) {
    var url = shareUrl(pantry);
    var flash = function (label) {
      if (!button) return;
      var prev = button.textContent;
      button.textContent = label;
      setTimeout(function () { if (button) button.textContent = prev; }, 2200);
    };

    if (navigator.share) {
      navigator.share({ title: pantry.name, text: pantry.name + " · " + pantry.address, url: url })
        .catch(function () { /* cancelled */ });
      return;
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(
        function () { flash(t("card.shared")); },
        function () { flash(t("card.shareFail")); }
      );
      return;
    }
    flash(t("card.shareFail"));
  }

  function highlightTarget() {
    var id = decodeURIComponent((location.hash || "").replace("#", ""));
    Array.prototype.forEach.call(document.querySelectorAll(".card.is-target"), function (c) {
      c.classList.remove("is-target");
    });
    if (!id) return;
    var card = document.querySelector('.card[data-pantry="' + id.replace(/["\\]/g, "") + '"]');
    if (!card) return;
    card.classList.add("is-target");
    if (card.scrollIntoView) card.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  /* ---------------- render: live bar ---------------- */

  function renderLive(now) {
    var list = document.getElementById("live-list");
    var label = document.getElementById("live-label");
    var pulse = document.getElementById("pulse");
    list.innerHTML = "";

    var openNow = [];
    data.pantries.forEach(function (p) {
      var hits = currentlyOpen(p, now);
      if (hits.length) openNow.push({ pantry: p, hit: hits[0] });
    });
    openNow.sort(function (a, b) { return a.hit.endsIn - b.hit.endsIn; });

    if (openNow.length) {
      label.textContent = openNow.length === 1
        ? t("live.one")
        : tf("live.many", { n: openNow.length });
      pulse.style.background = "#7fe0a8";
      openNow.forEach(function (o) {
        var li = el("li", "live-item");
        li.appendChild(el("span", "live-name", o.pantry.name));
        li.appendChild(el("span", "live-hours",
          serviceTitle(o.hit.service) + " · " + fmtTime(o.hit.service.end)));
        list.appendChild(li);
      });
      return;
    }

    pulse.style.background = "#c8933f";
    label.textContent = t("live.nothing");
    var soonest = null;
    data.pantries.forEach(function (p) {
      var next = nextOpening(p, now);
      if (!next) return;
      var stamp = next.offset * 1440 + next.startMin;
      if (!soonest || stamp < soonest.stamp) soonest = { pantry: p, next: next, stamp: stamp };
    });
    var li = el("li", "live-none");
    if (soonest) {
      var when = soonest.next.offset === 0
        ? t("today") + " · " + fmtTime(soonest.next.service.start)
        : soonest.next.offset === 1
          ? t("tomorrow") + " · " + fmtTime(soonest.next.service.start)
          : dayName(soonest.next.date.getUTCDay(), false) + " · " + fmtTime(soonest.next.service.start);
      li.innerHTML = tf("live.next", {
        name: "<strong>" + escapeHtml(soonest.pantry.name) + "</strong>",
        when: escapeHtml(when)
      });
    } else {
      li.textContent = t("live.none");
    }
    list.appendChild(li);
  }

  function renderClock(now) {
    var clock = document.getElementById("clock");
    var d = new Intl.DateTimeFormat(locale(), {
      timeZone: TZ, weekday: "short", month: "short", day: "numeric"
    }).format(new Date());
    clock.textContent = d + " · " + fmtMinutes(now.minutes) + " " + t("clock.suffix");
  }

  /* ---------------- render: stats ---------------- */

  function renderStats(now) {
    var week = 0;
    for (var i = 0; i < 7; i++) {
      var day = addDays(now.date, i);
      data.pantries.forEach(function (p) {
        if (closureOn(p, day)) return;
        p.services.forEach(function (s) { if (occursOn(s, day)) week++; });
      });
    }
    var openCount = data.pantries.filter(function (p) { return currentlyOpen(p, now).length > 0; }).length;

    var boxes = [
      { n: data.pantries.length, key: "stat.pantries" },
      { n: openCount, key: "stat.open" },
      { n: week, key: "stat.windows" },
      { n: "7", key: "stat.days" }
    ];
    var host = document.getElementById("stats");
    host.innerHTML = "";
    boxes.forEach(function (b) {
      var d = el("div", "stat");
      d.appendChild(el("b", null, String(b.n)));
      d.appendChild(el("span", null, t(b.key)));
      host.appendChild(d);
    });
  }

  /* ---------------- render: day strip ---------------- */

  function renderDays(now) {
    var host = document.getElementById("days");
    host.innerHTML = "";
    var todayWd = now.date.getUTCDay();

    var all = document.createElement("button");
    all.type = "button";
    all.className = "day" + (state.day === "all" ? " is-active" : "");
    all.setAttribute("aria-pressed", String(state.day === "all"));
    all.innerHTML = '<span class="d-name">' + escapeHtml(t("day.all")) +
      '</span><span class="d-sub">' + escapeHtml(t("day.allSub")) + '</span>';
    all.addEventListener("click", function () { state.day = "all"; render(); });
    host.appendChild(all);

    for (var wd = 0; wd < 7; wd++) {
      (function (wd) {
        var count = data.pantries.filter(function (p) {
          return p.services.some(function (s) { return weekdayMatches(s, wd); });
        }).length;
        var b = document.createElement("button");
        b.type = "button";
        b.className = "day" + (state.day === wd ? " is-active" : "") + (wd === todayWd ? " is-today" : "");
        b.setAttribute("aria-pressed", String(state.day === wd));
        var sub = (wd === todayWd ? t("day.today") + " · " : "") +
          (count === 1 ? t("day.placesOne") : tf("day.places", { n: count }));
        b.innerHTML = '<span class="d-name">' + DAY_SHORT[wd] + '</span><span class="d-sub">' +
          escapeHtml(sub) + '</span>';
        b.addEventListener("click", function () { state.day = wd; render(); });
        host.appendChild(b);
      })(wd);
    }
  }

  function renderChips() {
    var host = document.getElementById("chips");
    host.innerHTML = "";
    CHIPS.forEach(function (c) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "chip" + (state.chip === c.id ? " is-active" : "");
      b.textContent = t(c.key);
      b.setAttribute("aria-pressed", String(state.chip === c.id));
      b.addEventListener("click", function () { state.chip = c.id; render(); });
      host.appendChild(b);
    });
  }

  /* ---------------- render: cards ---------------- */

  function renderCards(now) {
    var host = document.getElementById("cards");
    host.innerHTML = "";
    var items = visiblePantries(now).map(function (p) {
      return { pantry: p, status: statusOf(p, now), dist: distanceTo(p) };
    });
    if (state.sort === "near" && geo) {
      // Open first, then nearest: the question is "what can I reach right now".
      items.sort(function (a, b) {
        var openA = a.status.type === "open" ? 0 : 1;
        var openB = b.status.type === "open" ? 0 : 1;
        if (openA !== openB) return openA - openB;
        if (a.dist == null) return 1;
        if (b.dist == null) return -1;
        return a.dist - b.dist;
      });
    } else {
      items.sort(function (a, b) {
        if (a.status.sort !== b.status.sort) return a.status.sort - b.status.sort;
        return a.pantry.name.localeCompare(b.pantry.name);
      });
    }

    items.forEach(function (item) {
      host.appendChild(buildCard(item.pantry, item.status, now, item.dist));
    });

    var empty = document.getElementById("empty");
    empty.textContent = t("count.none");
    empty.hidden = items.length > 0;
  }

  function buildCard(pantry, status, now, dist) {
    var card = el("article", "card" + (status.type === "open" ? " is-open" : ""));
    card.setAttribute("data-pantry", pantry.id);

    var head = el("div", "card-head");
    head.appendChild(el("h3", null, pantry.name));
    head.appendChild(el("span", "status status--" + status.type, status.text));
    card.appendChild(head);

    var addr = document.createElement("button");
    addr.type = "button";
    addr.className = "addr";
    addr.setAttribute("aria-haspopup", "dialog");
    addr.setAttribute("aria-label", tf("card.mapAria", { name: pantry.name, address: pantry.address }));
    addr.innerHTML = pinIcon + '<span class="addr-text">' + escapeHtml(pantry.address) +
      '</span><span class="addr-map" aria-hidden="true">' + escapeHtml(t("card.map")) + '</span>';
    addr.addEventListener("click", function () { openMap(pantry); });
    card.appendChild(addr);

    var list = el("ul", "services");
    pantry.services.forEach(function (s, serviceIndex) {
      var isToday = occursOn(s, now.date);
      var row = el("li", "service" + (isToday ? " is-today" : ""));
      row.appendChild(el("span", "kind kind--" + s.kind, s.kind === "meal" ? t("kind.meal") : t("kind.pantry")));
      var mid = el("div");
      mid.appendChild(el("span", "service-title", serviceTitle(s)));
      mid.appendChild(el("span", "service-when", scheduleLabel(s) + " · " + fmtRange(s)));
      row.appendChild(mid);
      row.appendChild(el("span", "today-flag", isToday ? t("flag.today") : ""));

      var cal = document.createElement("a");
      cal.className = "cal-link";
      cal.href = calendarHref(pantry, serviceIndex);
      cal.setAttribute("download", "");
      cal.textContent = t("card.calendar");
      cal.setAttribute("aria-label", tf("card.calendarAria", { name: pantry.name, service: serviceTitle(s) }));
      mid.appendChild(cal);

      list.appendChild(row);
    });
    card.appendChild(list);

    var tagWrap = el("div", "tags");
    if (pantry.idRequired) {
      tagWrap.appendChild(el("span", "tag tag--id" + (pantry.idRequired === "no" ? " tag--ok" : ""),
        t("id." + pantry.idRequired)));
    }
    pantry.extras.forEach(function (x) { tagWrap.appendChild(el("span", "tag", tagLabel(x))); });
    pantry.access.forEach(function (x) { tagWrap.appendChild(el("span", "tag", tagLabel(x))); });
    if (tagWrap.childNodes.length) card.appendChild(tagWrap);

    var notes = lang === "es" && pantry.notesEs ? pantry.notesEs : pantry.notes;
    if (notes.length) {
      var noteList = el("ul", "notes");
      notes.forEach(function (n) { noteList.appendChild(el("li", null, n)); });
      card.appendChild(noteList);
    }

    if (pantry.limitDays) card.appendChild(buildVisitBlock(pantry, now));

    var meta = el("div", "card-meta");
    meta.appendChild(el("span", "checked", tf("card.checked", { date: checkedLabel() })));
    var report = el("button", "report-link", t("card.report"));
    report.type = "button";
    report.setAttribute("aria-haspopup", "dialog");
    report.addEventListener("click", function () { openReport(pantry); });
    meta.appendChild(report);
    card.appendChild(meta);

    var foot = el("div", "card-foot");
    var link = document.createElement("a");
    link.className = "maps";
    link.href = directionsUrl(pantry.address, null);
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = t("card.directions");
    foot.appendChild(link);

    if (pantry.phone) {
      var call = document.createElement("a");
      call.className = "maps call-link";
      call.href = "tel:" + pantry.phone.replace(/[^0-9+]/g, "");
      call.textContent = tf("card.phone", { phone: pantry.phone });
      foot.appendChild(call);
    }

    if (dist != null) foot.appendChild(el("span", "dist", fmtDistance(dist)));

    var share = el("button", "share-link", t("card.share"));
    share.type = "button";
    share.addEventListener("click", function () { sharePantry(pantry, share); });
    foot.appendChild(share);

    var next = nextOpening(pantry, now);
    if (next && status.type !== "open") {
      if (next.offset === 0) {
        foot.appendChild(el("span", "next-in", tf("card.nextAt", { time: fmtTime(next.service.start) })));
      } else {
        var when = next.offset === 1 ? t("card.tomorrow") : dayName(next.date.getUTCDay(), false);
        foot.appendChild(el("span", "next-in", tf("card.next", { when: when, time: fmtTime(next.service.start) })));
      }
    }
    card.appendChild(foot);

    return card;
  }

  /* ---------------- render: week grid ---------------- */

  function renderWeek(now) {
    var host = document.getElementById("week");
    host.innerHTML = "";
    var pool = visiblePantries(now);

    for (var i = 0; i < 7; i++) {
      var date = addDays(now.date, i);
      var wd = date.getUTCDay();
      var entries = [];
      pool.forEach(function (p) {
        if (closureOn(p, date)) return;
        p.services.forEach(function (s) {
          if (occursOn(s, date)) entries.push({ pantry: p, service: s, start: toMin(s.start) });
        });
      });
      entries.sort(function (a, b) { return a.start - b.start; });

      var col = el("div", "wday" + (i === 0 ? " is-today" : ""));
      var h = el("h3");
      h.innerHTML = "<span>" + escapeHtml(i === 0 ? t("today") : DAY_FULL[wd]) +
        "</span><b>" + escapeHtml(dateLabel(date)) + "</b>";
      col.appendChild(h);

      if (!entries.length) {
        col.appendChild(el("p", "wempty", t("card.noHours")));
      } else {
        var ul = el("ul", "wlist");
        entries.forEach(function (e) {
          var isOpen = i === 0 && now.minutes >= toMin(e.service.start) &&
            (e.service.end ? now.minutes < toMin(e.service.end) : false);
          var li = el("li", "witem" + (isOpen ? " is-open" : ""));
          li.appendChild(el("span", "wtime", fmtRange(e.service)));
          li.appendChild(el("span", "wname", e.pantry.name));
          li.appendChild(el("span", "wsvc", serviceTitle(e.service)));
          ul.appendChild(li);
        });
        col.appendChild(ul);
      }
      var closedToday = pool.filter(function (p) { return closureOn(p, date); });
      if (closedToday.length) {
        col.appendChild(el("p", "wclosed",
          (i === 0 ? t("card.closedToday") : t("card.closed")) +
          closedToday.map(function (p) { return p.name; }).join(", ")));
      }
      host.appendChild(col);
    }
  }

  /* ---------------- render: count ---------------- */

  function renderCount(now) {
    var pool = visiblePantries(now);
    var shown = pool.length;
    var openCount = pool.filter(function (p) { return currentlyOpen(p, now).length > 0; }).length;
    var text;
    if (!shown) {
      text = t("count.none");
    } else if (state.view === "week") {
      text = shown === 1 ? t("count.weekOne") : tf("count.week", { n: shown });
      if (state.chip === "open") text += t("count.weekOpen");
      text += ".";
    } else {
      text = shown === 1 ? t("count.one") : tf("count.showing", { n: shown });
      if (openCount) text += tf("count.open", { n: openCount });
      text += ".";
      if (state.sort === "near" && geo) text += t("near.suffix");
    }
    document.getElementById("count").textContent = text;
  }

  /* ---------------- orchestrator ---------------- */

  /* ---------------- calendar notices ---------------- */

  var calendar = null;
  var calApplyKey = "";

  function calParse(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?$/.exec(s || "");
    if (!m) return null;
    return { y: +m[1], m: +m[2], d: +m[3], hh: m[4] ? +m[4] : null, mm: m[5] ? +m[5] : null };
  }

  function calDayText(s) {
    var p = calParse(s);
    if (!p) return "";
    return new Intl.DateTimeFormat(locale(), {
      timeZone: "UTC", weekday: "short", month: "short", day: "numeric"
    }).format(new Date(Date.UTC(p.y, p.m - 1, p.d)));
  }

  function calWhenText(n) {
    var a = calParse(n.start);
    if (!a) return "";
    if (a.hh === null) {
      var b = calParse(n.end);
      return calDayText(n.start) + (b && n.end !== n.start ? " \u2013 " + calDayText(n.end) : "");
    }
    function hhmm(h, mm) { return (h < 10 ? "0" + h : h) + ":" + (mm < 10 ? "0" + mm : mm); }
    var tm = fmtTime(hhmm(a.hh, a.mm));
    var b2 = calParse(n.end);
    if (b2 && b2.hh !== null && b2.d === a.d && b2.m === a.m) tm += "\u2013" + fmtTime(hhmm(b2.hh, b2.mm));
    return calDayText(n.start) + " \u00b7 " + tm;
  }

  function applyCalendarClosures() {
    if (!calendar || !data || !data.pantries) return;
    var key = (calendar.syncedAt || "") + "|" + (calendar.notices || []).length;
    if (calApplyKey === key) return;
    calApplyKey = key;
    (calendar.notices || []).forEach(function (n) {
      if (n.kind !== "closure" || !n.pantry) return;
      var p = null;
      data.pantries.forEach(function (x) { if (x.id === n.pantry) p = x; });
      if (!p) return;
      if (!p.closures) p.closures = [];
      var a = calParse(n.start), b = calParse(n.end) || a;
      if (!a) return;
      var cur = new Date(Date.UTC(a.y, a.m - 1, a.d));
      var last = new Date(Date.UTC(b.y, b.m - 1, b.d));
      while (cur.getTime() <= last.getTime()) {
        var isoD = isoDate(cur);
        if (p.closures.indexOf(isoD) === -1) p.closures.push(isoD);
        cur = addDays(cur, 1);
      }
    });
  }

  function renderUpdates(now) {
    var panel = document.getElementById("calendar-updates");
    var list = document.getElementById("cal-list");
    var synced = document.getElementById("cal-synced");
    if (!panel || !list) return;
    var today = isoDate(now.date);
    var items = (calendar && calendar.notices ? calendar.notices : []).filter(function (n) {
      var lastDay = (n.end || n.start || "").slice(0, 10);
      return lastDay >= today;
    });
    list.innerHTML = "";
    items.forEach(function (n) {
      var li = document.createElement("li");
      li.className = "cal-item cal-" + n.kind;
      var badge = document.createElement("span");
      badge.className = "cal-badge";
      badge.textContent = t("cal." + n.kind);
      li.appendChild(badge);
      var body = document.createElement("div");
      body.className = "cal-body";
      var title = document.createElement("strong");
      title.className = "cal-item-title";
      title.textContent = n.title || "";
      body.appendChild(title);
      var when = document.createElement("span");
      when.className = "cal-when";
      when.textContent = calWhenText(n);
      body.appendChild(when);
      if (n.location) {
        var loc = document.createElement("span");
        loc.className = "cal-loc";
        loc.textContent = n.location;
        body.appendChild(loc);
      }
      if (n.description) {
        var desc = document.createElement("p");
        desc.className = "cal-desc";
        desc.textContent = n.description;
        body.appendChild(desc);
      }
      if (n.link) {
        var a = document.createElement("a");
        a.className = "cal-link";
        a.href = n.link;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.textContent = t("cal.source");
        body.appendChild(a);
      }
      li.appendChild(body);
      list.appendChild(li);
    });
    panel.hidden = items.length === 0;
    if (synced) {
      var stamp = calendar && calendar.syncedAt ? Date.parse(calendar.syncedAt) : NaN;
      synced.textContent = isNaN(stamp) ? "" : tf("cal.synced", { date: stampLabel(stamp) });
    }
  }

  /* ---------------- community resources in the search ---------------- */

  var resourcesData = null;

  function fetchResources() {
    return fetch("data/resources.json", { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    }).then(function (json) {
      resourcesData = json;
      return json;
    }).catch(function () { return null; });
  }

  function resNorm(s) {
    return String(s || "").toLowerCase()
      .replace(/[\u2019\u2018]/g, "'").replace(/[^a-z0-9' ]+/g, " ")
      .replace(/\s+/g, " ").trim();
  }

  function resCompact(s) { return resNorm(s).replace(/'/g, ""); }

  var RES_STOP = ["i", "im", "a", "an", "the", "to", "need", "my", "me", "for", "and", "or",
    "of", "in", "on", "is", "it", "can", "cant", "help", "with", "some", "someone", "get",
    "how", "do", "you", "your", "are", "at", "please"];

  function resourceMatches(q) {
    if (!resourcesData || !resourcesData.resources) return null;
    var nq = " " + resNorm(q) + " ";
    var cq = " " + resCompact(q) + " ";
    var ids = {}, cats = {}, directory = false, hit = false;
    (resourcesData.phrases || []).forEach(function (p) {
      var matched = (p.phrases || []).some(function (ph) {
        var np = resNorm(ph), cp = resCompact(ph);
        return (np && nq.indexOf(" " + np + " ") !== -1) ||
          (cp && cq.indexOf(" " + cp + " ") !== -1);
      });
      if (!matched) return;
      hit = true;
      if (p.directory) directory = true;
      (p.ids || []).forEach(function (id) { ids[id] = true; });
      (p.categories || []).forEach(function (c) { cats[c] = true; });
    });
    var list = [];
    if (hit) {
      list = resourcesData.resources.filter(function (r) {
        return ids[r.id] || r.categories.some(function (c) { return cats[c]; });
      });
    } else {
      var words = resCompact(q).split(" ").filter(function (w) {
        return w.length > 1 && RES_STOP.indexOf(w) === -1;
      });
      if (words.length) {
        list = resourcesData.resources.filter(function (r) {
          var hay = resCompact([r.name, r.description, r.descriptionEs, r.area, r.address].join(" "));
          return words.every(function (w) { return hay.indexOf(w) !== -1; });
        });
      }
    }
    return { list: list, directory: directory };
  }

  function resCategoryNames(r) {
    if (!resourcesData.categories) return "";
    return r.categories.slice(0, 2).map(function (id) {
      for (var j = 0; j < resourcesData.categories.length; j++) {
        if (resourcesData.categories[j].id === id) {
          return lang === "es" ? resourcesData.categories[j].es : resourcesData.categories[j].en;
        }
      }
      return id;
    }).join(" · ");
  }

  function renderResourceMatches() {
    var panel = document.getElementById("resource-matches");
    var listEl = document.getElementById("res-match-list");
    var more = document.getElementById("res-more");
    var food = document.getElementById("res-matches-food");
    if (!panel || !listEl || !more) return;
    var q = (state.q || "").trim();
    if (q.length < 2) { panel.hidden = true; return; }
    var match = resourceMatches(q);
    if (!match) { panel.hidden = true; return; }
    if (food) food.hidden = !match.directory;
    if (!match.list.length && !match.directory) { panel.hidden = true; return; }
    listEl.innerHTML = "";
    var limit = Math.min(match.list.length, 4);
    for (var i = 0; i < limit; i++) {
      var r = match.list[i];
      var li = el("li", "res-match-item");
      var a = el("a", "res-match-name", r.name);
      a.href = "resources?q=" + encodeURIComponent(q) + "#resource-" + encodeURIComponent(r.id);
      li.appendChild(a);
      var cats = resCategoryNames(r);
      if (cats) li.appendChild(el("span", "res-match-cat", cats));
      li.appendChild(el("p", "res-match-desc", lang === "es" ? r.descriptionEs : r.description));
      if (r.phone) {
        var tel = el("a", "res-match-phone", r.phone);
        tel.href = "tel:" + String(r.phone).replace(/[^0-9+]/g, "");
        li.appendChild(tel);
      }
      listEl.appendChild(li);
    }
    more.href = "resources?q=" + encodeURIComponent(q);
    panel.hidden = false;
  }

  /* ---------------- city picker ---------------- */

  function renderCity() {
    var select = document.getElementById("city-select");
    var panel = document.getElementById("city-panel");
    var title = document.getElementById("city-panel-title");
    var body = document.getElementById("city-panel-body");
    var suggest = document.getElementById("city-suggest");
    if (select) select.value = state.city;
    var other = state.city !== "Springfield";
    document.body.classList.toggle("city-other", other);
    if (!panel) return;
    panel.hidden = !other;
    if (!other) return;
    if (title) title.textContent = tf("city.resultTitle", { city: state.city });
    if (body) body.textContent = tf("city.resultBody", { city: state.city });
    if (suggest) suggest.textContent = tf("city.suggest", { city: state.city });
  }

  function setCity(city) {
    state.city = city || "Springfield";
    renderCity();
    if (state.city === "Springfield" && data) render();
  }

  function bindCity() {
    var select = document.getElementById("city-select");
    if (select && select.options.length <= 1) {
      IL_CITIES.forEach(function (name) {
        if (name === "Springfield") return;
        var opt = document.createElement("option");
        opt.value = name;
        opt.textContent = name;
        select.appendChild(opt);
      });
    }
    if (select) {
      select.value = state.city;
      select.addEventListener("change", function () { setCity(select.value); });
    }
    var suggest = document.getElementById("city-suggest");
    if (suggest) suggest.addEventListener("click", function () {
      if (state.city !== "Springfield") openContact(state.city);
    });
    var back = document.getElementById("city-back");
    if (back) back.addEventListener("click", function () {
      setCity("Springfield");
      if (select) select.focus();
    });
  }

  function render() {
    renderCity();
    var now = chicagoNow();
    renderLive(now);
    renderClock(now);
    renderStats(now);
    renderUpdates(now);
    renderDays(now);
    renderChips();
    renderCount(now);

    var cards = document.getElementById("cards");
    var week = document.getElementById("week");
    cards.hidden = state.view !== "cards";
    week.hidden = state.view !== "week";

    if (state.view === "cards") renderCards(now);
    else renderWeek(now);
    renderResourceMatches();

    document.getElementById("view-cards").classList.toggle("is-active", state.view === "cards");
    document.getElementById("view-week").classList.toggle("is-active", state.view === "week");
    document.getElementById("view-cards").setAttribute("aria-pressed", String(state.view === "cards"));
    document.getElementById("view-week").setAttribute("aria-pressed", String(state.view === "week"));

    var near = document.getElementById("near-btn");
    if (near) {
      var active = state.sort === "near" && Boolean(geo);
      near.textContent = active ? t("near.active") : t("near.label");
      near.classList.toggle("is-active", active);
      near.setAttribute("aria-pressed", String(active));
    }
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  /* ---------------- language ---------------- */

  function readStoredLang() {
    try {
      var stored = localStorage.getItem(LANG_KEY);
      if (stored === "es" || stored === "en") return stored;
    } catch (e) { /* storage can be blocked */ }
    return "en";
  }

  function applyStaticStrings() {
    document.querySelectorAll("[data-i18n]").forEach(function (node) {
      var key = node.getAttribute("data-i18n");
      var value = t(key);
      if (node.hasAttribute("data-i18n-html")) node.innerHTML = value;
      else node.textContent = value;
    });
    document.querySelectorAll("[data-i18n-aria]").forEach(function (node) {
      node.setAttribute("aria-label", t(node.getAttribute("data-i18n-aria")));
    });
    var listBtn = document.getElementById("view-cards");
    var weekBtn = document.getElementById("view-week");
    if (listBtn) listBtn.textContent = t("view.list");
    if (weekBtn) weekBtn.textContent = t("view.week");
    var search = document.getElementById("search");
    if (search) search.setAttribute("placeholder", t("search.placeholder"));
    var mapBtn = document.getElementById("map-all");
    if (mapBtn) mapBtn.textContent = t("map.opener");
  }

  function updateLangButtons() {
    document.querySelectorAll(".lang-switch button").forEach(function (b) {
      var active = b.getAttribute("data-lang") === lang;
      b.classList.toggle("is-active", active);
      b.setAttribute("aria-pressed", String(active));
    });
  }

  function setLang(next) {
    lang = next === "es" ? "es" : "en";
    try { localStorage.setItem(LANG_KEY, lang); } catch (e) { /* ignore */ }
    document.documentElement.lang = lang;
    setDayNames();
    applyStaticStrings();
    updateLangButtons();
    if (geoState === "ask") showGeoBar("ask");
    else if (geoState) hideGeoBar();
    render();
  }

  function bindLangSwitch() {
    var buttons = document.querySelectorAll(".lang-switch button");
    buttons.forEach(function (b) {
      b.addEventListener("click", function () {
        setLang(b.getAttribute("data-lang"));
      });
    });
  }

  function bindControls() {
    var search = document.getElementById("search");
    search.addEventListener("input", function () {
      state.q = search.value.trim();
      render();
    });

    var searchBox = document.getElementById("search-box");
    var searchToggle = document.getElementById("search-toggle");
    var searchClose = document.getElementById("search-close");
    function openSearch() {
      searchBox.classList.add("is-open");
      searchToggle.setAttribute("aria-expanded", "true");
      search.focus();
    }
    function closeSearch() {
      if (!searchBox.classList.contains("is-open")) return;
      searchBox.classList.remove("is-open");
      searchToggle.setAttribute("aria-expanded", "false");
    }
    if (searchToggle && searchClose && searchBox) {
      searchToggle.addEventListener("click", openSearch);
      searchClose.addEventListener("click", function () {
        closeSearch();
        searchToggle.focus();
      });
      search.addEventListener("keydown", function (e) {
        if (e.key === "Escape") {
          if (search.value) {
            search.value = "";
            state.q = "";
            render();
          }
          closeSearch();
          searchToggle.focus();
        }
      });
      search.addEventListener("blur", function () {
        if (!search.value.trim()) closeSearch();
      });
    }

    document.getElementById("view-cards").addEventListener("click", function () {
      state.view = "cards";
      render();
    });
    document.getElementById("view-week").addEventListener("click", function () {
      state.view = "week";
      render();
    });

    var near = document.getElementById("near-btn");
    if (near) {
      near.addEventListener("click", function () {
        if (state.sort === "near" && geo) {
          state.sort = "schedule";
          setNearNote("");
          render();
        } else if (geo) {
          // Distances are already on screen; this only resorts them.
          state.sort = "near";
          setNearNote("");
          render();
        } else {
          requestLocation();
        }
      });
    }

    var mapAll = document.getElementById("map-all");
    if (mapAll) mapAll.addEventListener("click", openOverview);

    window.addEventListener("hashchange", highlightTarget);
  }

  var wired = false;

  function start(json, cachedAt, fromCache) {
    data = json;
    calApplyKey = "";
    applyCalendarClosures();
    saveCache(json);

    if (!wired) {
      lang = readStoredLang();
      document.documentElement.lang = lang;
      setDayNames();
      applyStaticStrings();
      updateLangButtons();
      bindLangSwitch();
      bindControls();
      bindMapDialog();
      bindReportDialog();
      bindInstall();
      bindGeoBar();
      registerServiceWorker();
      setInterval(render, 60000);
      wired = true;
    }

    render();
    highlightTarget();
    startQuietLocation();

    // A link from the About or Privacy page: /#contact opens the contact form
    // directly, so "Contact Us" there does something instead of dumping you at
    // the top of the list.
    if (location.hash === "#contact") {
      try { history.replaceState(null, "", location.pathname + location.search); } catch (e) { /* ignore */ }
      openContact();
    }

    // Trust what actually arrived: a fresh copy always clears the banner, even when
    // the device still reports itself as offline.
    if (cachedAt) showOffline(tf("offline.showing", { date: stampLabel(cachedAt) }));
    else if (fromCache) showOffline(t("offline.off"));
    else hideOffline();
  }

  function fetchCalendar() {
    return fetch("data/calendar.json", { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    }).catch(function () { return null; });
  }

  function fetchData() {
    return fetch("data/pantries.json", { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      var fromCache = r.headers.get("X-217-From-Cache") === "1";
      return r.json().then(function (json) {
        return { json: json, fromCache: fromCache };
      });
    });
  }

  function retry() {
    var btn = document.getElementById("offline-retry");
    if (btn) btn.disabled = true;
    fetchCalendar().then(function (cal) {
      if (cal) calendar = cal;
      return fetchData();
    }).then(function (result) {
      if (btn) btn.disabled = false;
      start(result.json, null, result.fromCache);
    }).catch(function () {
      if (btn) btn.disabled = false;
      showOffline(t("offline.failed"));
    });
  }

  function boot() {
    // Phones restore the last scroll position on reload, and a home-screen app
    // reopens wherever it was left, which drops people into the middle of the
    // list. Always start at the top unless a deep link asked for a listing.
    try {
      if ("scrollRestoration" in history) history.scrollRestoration = "manual";
    } catch (e) { /* older browsers */ }
    if (!location.hash) window.scrollTo(0, 0);

    var retryBtn = document.getElementById("offline-retry");
    if (retryBtn) retryBtn.addEventListener("click", retry);
    window.addEventListener("online", function () { retry(); });
    window.addEventListener("offline", function () {
      if (data) showOffline(t("offline.off"));
    });

    bindCity();

    fetchResources().then(function () {
      if (data) renderResourceMatches();
    });

    fetchCalendar().then(function (cal) {
      calendar = cal;
      return fetchData();
    }).then(function (result) {
      start(result.json, null, result.fromCache);
    }).catch(function (err) {
      var cached = readCache();
      if (cached) {
        start(cached.json, cached.at);
        return;
      }
      var label = document.getElementById("live-label");
      if (label) label.textContent = t("offline.failed");
      document.getElementById("count").textContent = tf("boot.error", { error: err.message });
      showOffline(t("offline.failed"));
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
