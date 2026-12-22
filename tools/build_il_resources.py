"""Generate one community resources page per Illinois city.

Reads the Illinois community resources file in data/illinois_community_resources.json
and the hand-checked Springfield data in data/resources.json, and writes:

    resources/<city>.html            English page (bilingual in place, like /resources)
    data/il-resources/<city>.json    the listings for that city

Springfield keeps the hand-checked page at resources.html and data/resources.json.
The city drop-down on the home page, the food pantry pages and every resources page
opens these pages. Run after tools/build_resources.py, then tools/build.py:

    py -3 tools/build_il_resources.py
"""
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "illinois_community_resources.json")
BASE = os.path.join(ROOT, "data", "resources.json")
IL = os.path.join(ROOT, "data", "il_pantries.json")
OUT_PAGES = os.path.join(ROOT, "resources")
OUT_DATA = os.path.join(ROOT, "data", "il-resources")
SW = os.path.join(ROOT, "service-worker.js")
SITE = "https://illinoishelpnetwork.freebuff.site/"

SCOPES = ["local", "regional", "statewide", "national"]
SCOPE_MAP = {"local": "local", "regional": "regional", "statewide": "statewide",
             "nationwide": "national", "national": "national"}
UNIVERSAL_EMERGENCY = {"911", "988", "211", "samhsa", "ndvh"}
METHOD_MAP = {"in person": "in-person", "in-person": "in-person",
              "phone": "phone", "online": "online"}

FB_URL = "https://www.facebook.com/217CaresOfficial"
YT_URL = "https://www.youtube.com/@217CaresOfficial"
FB_SVG = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="#1877F2" '
    'd="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 '
    '1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 '
    '3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z" /></svg>'
)
YT_SVG = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="#FF0000" '
    'd="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 '
    '.502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 '
    '9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z" /></svg>'
)

VERIFY_EN = (
    "Listings come from published sources and are not independently verified. Each shows the "
    "date its source was checked. Visitor reports go to 217cares@gmail.com and are reviewed "
    "by a volunteer before anything is published."
)
VERIFY_ES = (
    "Las entradas provienen de fuentes publicadas y no se verificaron de forma independiente. "
    "Cada una muestra la fecha en que se revisó su fuente. Los reportes de visitantes llegan a "
    "217cares@gmail.com y un voluntario los revisa antes de publicar cualquier cambio."
)

LEDE_EN = (
    "Practical help for hard moments in {city} — housing, recovery, health, legal aid, "
    "veterans, seniors, youth, and more. Search in your own words, filter by what you need, "
    "or call one of the emergency numbers below."
)
LEDE_ES = (
    "Ayuda práctica para momentos difíciles en {city}: vivienda, recuperación, salud, ayuda "
    "legal, veteranos, personas mayores, jóvenes y más. Busca con tus propias palabras, filtra "
    "según lo que necesitas o llama a uno de los números de emergencia."
)
HINT_EN = (
    "Illinois Help Network lists community resources for {city} on this page. Pick another city to open "
    "its resources page."
)
HINT_ES = (
    "Illinois Help Network incluye recursos comunitarios para {city} en esta página. Elige otra ciudad "
    "para abrir su página de recursos."
)
FOODLINK_EN = "Looking for food? Open the food pantry directory for {city}"
FOODLINK_ES = "¿Buscas comida? Abre las despensas de comida de {city}"
CURRENT_EN = "{city} — community resources listed below"
CURRENT_ES = "{city} — recursos comunitarios abajo"
TITLE_EN = "Community Resources &amp; Support — Illinois Help Network, {city} IL"
TITLE_ES = "Recursos y apoyo comunitario — Illinois Help Network, {city} IL"


def esc(value):
    return html.escape(str(value), quote=True)


def clean(value):
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def norm_key(value):
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()


def http_url(value):
    text = clean(value)
    if text and (text.startswith("https://") or text.startswith("http://")):
        return text
    return None


def date_str(value):
    text = clean(value)
    if text and re.match(r"^\d{4}-\d{2}-\d{2}", text):
        return text[:10]
    return None


def city_slug(name):
    """Same slug rule as citySlug() in assets/app.js and city-page.js."""
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"['.]", "", str(name).lower())).strip("-")


def build_number():
    with open(SW, encoding="utf-8") as fh:
        match = re.search(r'var VERSION = "217cares-v(\d+)"', fh.read())
    if not match:
        raise SystemExit("service-worker.js: no 217cares-vN VERSION line")
    return match.group(1)


def cost_fields(raw):
    text = clean(raw)
    if not text:
        return "unknown", None
    low = text.lower()
    if "not free" in low or "fee" in low:
        return "unknown", text
    if "free" in low and "low" not in low:
        return "free", None
    if "sliding" in low or "low cost" in low or "low-cost" in low or "reduced" in low:
        return "low-cost", None
    return "unknown", text


def access_field(value):
    if isinstance(value, bool):
        return "Walk-in" if value else "Appointment only"
    return clean(value)


def to_resource(r, catmap):
    raw_cats = r.get("categories") or []
    if not raw_cats and r.get("category"):
        raw_cats = [r["category"]]
    cats = []
    for name in raw_cats:
        cid = catmap.get(norm_key(name))
        if cid and cid not in cats:
            cats.append(cid)
    scope = SCOPE_MAP.get(str(r.get("scope") or "").lower(), "local")
    cost, cost_note = cost_fields(r.get("cost"))
    methods = []
    for way in (r.get("ways_to_get_help") or []):
        mapped = METHOD_MAP.get(norm_key(way))
        if mapped and mapped not in methods:
            methods.append(mapped)
    return {
        "id": clean(r.get("id")),
        "name": clean(r.get("name")),
        "categories": cats,
        "description": clean(r.get("description")) or "",
        "phone": clean(r.get("phone")),
        "phoneNote": None,
        "email": clean(r.get("email")),
        "website": http_url(r.get("website")),
        "address": clean(r.get("address")),
        "area": clean(r.get("area_served")),
        "scope": scope,
        "cost": cost,
        "costNote": cost_note,
        "emergency": bool(r.get("emergency")),
        "methods": methods,
        "hours": clean(r.get("hours")),
        "eligibility": clean(r.get("eligibility")),
        "access": access_field(r.get("walk_in_or_appointment")),
        "accessibility": clean(r.get("accessibility")),
        "sourceUrl": http_url(r.get("source_url")),
        "sourceChecked": date_str(r.get("source_retrieved")),
        "verified": date_str(r.get("last_verified")),
        "sensitive": False,
    }


def county_phrase(counties, city, lang):
    if counties:
        if lang == "es":
            return "%s y el condado de %s, Illinois" % (city, counties[0])
        return "%s &amp; %s County, Illinois" % (esc(city), esc(counties[0]))
    return esc(city) + ", Illinois"


def city_strings(city, counties):
    return {
        "en": {
            "res.pageTitle": TITLE_EN.format(city=city).replace("&amp;", "&"),
            "res.eyebrow": county_phrase(counties, city, "en").replace("&amp;", "&"),
            "res.lede": LEDE_EN.format(city=city),
            "res.foodLink": FOODLINK_EN.format(city=city),
            "res.areaPlaceholder": "%s or ZIP code" % city,
            "res.verifyNote": VERIFY_EN,
            "city.hint": HINT_EN.format(city=city),
            "city.current": CURRENT_EN.format(city=city),
        },
        "es": {
            "res.pageTitle": TITLE_ES.format(city=city).replace("&amp;", "&"),
            "res.eyebrow": county_phrase(counties, city, "es").replace("&amp;", "&"),
            "res.lede": LEDE_ES.format(city=city),
            "res.foodLink": FOODLINK_ES.format(city=city),
            "res.areaPlaceholder": "%s o código postal" % city,
            "res.verifyNote": VERIFY_ES,
            "city.hint": HINT_ES.format(city=city),
            "city.current": CURRENT_ES.format(city=city),
        },
    }


def meta_description(city, counties):
    where = "%s, %s County, Illinois" % (city, counties[0]) if counties else "%s, Illinois" % city
    return (
        "Community resources and support in %s: housing, recovery, mental health, rent and "
        "utility help, medical care, legal aid, veterans, seniors, youth, and more." % where
    )


def page(city, slug, counties, data_src, build):
    c = esc(city)
    eyebrow = county_phrase(counties, city, "en")
    food_href = "../pantries/%s" % slug
    resources_href = "../resources/%s" % slug
    lede = esc(LEDE_EN.format(city=city))
    hint = esc(HINT_EN.format(city=city))
    current = esc(CURRENT_EN.format(city=city))
    food_link = esc(FOODLINK_EN.format(city=city))
    desc = esc(meta_description(city, counties))
    placeholder = esc("%s or ZIP code" % city)
    title = "Community Resources &amp; Support — Illinois Help Network, %s IL" % c
    version = build

    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}</title>
  <meta name="description" content="{desc}" />
  <link rel="icon" type="image/png" sizes="32x32" href="../assets/favicon-32.png" />
  <link rel="icon" type="image/png" sizes="192x192" href="../assets/favicon-192.png" />
  <link rel="apple-touch-icon" sizes="180x180" href="../assets/apple-touch-icon.png" />
  <link rel="manifest" href="../manifest.webmanifest" />
  <meta name="theme-color" content="#14503c" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <meta name="apple-mobile-web-app-title" content="Illinois Help Network" />
  <meta name="apple-mobile-web-app-status-bar-style" content="default" />
  <link rel="canonical" href="{site}resources/{slug}" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="Illinois Help Network" />
  <meta property="fb:app_id" content="2166854617304068" />
  <meta property="og:locale" content="en_US" />
  <meta property="og:title" content="{title}" />
  <meta property="og:description" content="{desc}" />
  <meta property="og:url" content="{site}resources/{slug}" />
  <meta property="og:image" content="{site}assets/og-preview-card.png" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content="Illinois Help Network — food pantries and community resources in Illinois" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{title}" />
  <meta name="twitter:description" content="{desc}" />
  <meta name="twitter:image" content="{site}assets/og-preview-card.png" />
  <link rel="stylesheet" href="../assets/styles.css" />
  <script src="../assets/scroll-top.js"></script>
  <script src="../assets/theme.js"></script>
  <script src="../assets/emailjs-config.js?v={version}" defer></script>
  <script src="../assets/report-send.js?v={version}" defer></script>
  <script src="../assets/resources.js" defer></script>
</head>
<body id="top">
  <a class="skip" href="#main" data-i18n="skip">Skip to the resources</a>

  <nav class="site-nav" aria-label="Site" data-i18n-aria="nav.label">
    <div class="wrap">
      <a class="site-nav-mark" href="../"><img src="../assets/icon-192.png" alt="Illinois Help Network" width="52" height="52" /></a>
      <button type="button" class="theme-toggle" id="theme-toggle" aria-label="Dark mode" aria-pressed="false" title="Dark mode"><svg class="theme-icon theme-icon--moon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5a8.5 8.5 0 1 0 10.7 10.7z" /></svg><svg class="theme-icon theme-icon--sun" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="4" /><path d="M12 2.5v2.2M12 19.3v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6" /></svg></button>
      <ul class="social-links site-nav-social" aria-label="Follow Illinois Help Network" data-i18n-aria="social.label">
        <li><a href="{fb_url}" target="_blank" rel="noopener noreferrer" aria-label="Follow Illinois Help Network on Facebook" data-i18n-aria="social.facebook">{fb}</a></li>
        <li><a href="{yt_url}" target="_blank" rel="noopener noreferrer" aria-label="Follow Illinois Help Network on YouTube" data-i18n-aria="social.youtube">{yt}</a></li>
      </ul>
      <ul class="site-nav-links">
        <li><a href="{food_href}" data-i18n="nav.directory" data-food-link>Food Resources</a></li>
        <li><a href="{resources_href}" aria-current="page" aria-label="Community Resources" data-i18n-aria="nav.resources"><span class="nav-long" data-i18n="nav.resources">Community Resources</span><span class="nav-short" data-i18n="nav.resourcesShort">Resources</span></a></li>
        <li><a href="../about" data-i18n="nav.about">About</a></li>
        <li><a href="../privacy" data-i18n="nav.privacy">Privacy</a></li>
      </ul>
    </div>
  </nav>

  <section class="city-band" aria-labelledby="city-label">
    <div class="wrap">
      <div class="city-bar">
        <label class="city-field" for="city-select">
          <span id="city-label" data-i18n="city.label">Choose your city in Illinois (cities with 20,000+ residents)</span>
          <select id="city-select" data-city="{c}">
            <option value="{c}" selected>{current}</option>
          </select>
        </label>
        <p class="city-hint" data-i18n="city.hint">{hint}</p>
      </div>
    </div>
  </section>

  <header class="hero res-hero">
    <div class="wrap">
      <div class="hero-grid">
        <div>
          <p class="eyebrow" data-i18n="res.eyebrow">{eyebrow}</p>
          <h1 data-i18n="res.title" data-i18n-html>Community <em>resources</em> &amp; support</h1>
          <p class="hero-message" data-i18n="res.message">Whatever you're going through, you don't have to navigate it alone. Illinois Help Network is here to help you find resources, direction, and hope.</p>
          <p class="lede" data-i18n="res.lede">{lede}</p>
          <p class="hero-note">
            <span data-i18n="res.disclaimer">Illinois Help Network is an independent informational resource directory. It is not an emergency service, healthcare provider, or legal advisor.</span>
            <a class="hero-note-link" href="{food_href}" data-i18n="res.foodLink" data-food-link>{food_link}</a>
          </p>
        </div>
        <div class="hero-aside">
          <button type="button" class="theme-toggle theme-toggle--hero" aria-label="Dark mode" aria-pressed="false" title="Dark mode"><svg class="theme-icon theme-icon--moon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5a8.5 8.5 0 1 0 10.7 10.7z" /></svg><svg class="theme-icon theme-icon--sun" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="4" /><path d="M12 2.5v2.2M12 19.3v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6" /></svg><span class="theme-toggle-label">Dark mode</span></button>
          <div class="lang-switch" role="group" aria-label="Language" data-i18n-aria="lang.label">
            <button type="button" data-lang="en" class="is-active" aria-pressed="true">English</button>
            <button type="button" data-lang="es" aria-pressed="false">Español</button>
          </div>
          <img class="hero-mark" src="../assets/logo.png" alt="Illinois Help Network" width="512" height="512" />
        </div>
      </div>
    </div>
  </header>

  <section class="emergency" id="emergency" aria-labelledby="emergency-title">
    <div class="wrap">
      <div class="emergency-head">
        <div>
          <h2 id="emergency-title" data-i18n="em.title">Need help right now?</h2>
          <p class="emergency-sub" data-i18n="em.sub">Call or tap a number. These lines are free and confidential.</p>
        </div>
        <button type="button" class="quick-exit" id="quick-exit" data-i18n="em.quickExit">Quick exit</button>
      </div>
      <ul class="emergency-list" id="emergency-list"></ul>
      <p class="emergency-note" data-i18n="res.safetyNote">If you are in immediate danger, call 911. If someone checks your phone or computer, use a safer device when you can. Quick exit leaves this site at once, but it does not erase your browsing history. Close this tab and clear your history if you need to.</p>
    </div>
  </section>

  <main id="main" data-city="{c}" data-resources-src="{data_src}">
    <div class="wrap">
      <section class="controls res-controls" aria-label="Filter the resources" data-i18n-aria="res.filterLabel">
        <div class="search-row">
          <div class="search res-search">
            <label class="search-field" for="res-search">
              <span class="visually-hidden" data-i18n="res.searchLabel">Search resources</span>
              <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4.2-4.2" /></svg>
              <input id="res-search" type="search" placeholder="Try “I need rehab” or “help with rent”…" autocomplete="off" />
            </label>
          </div>
          <button type="button" id="res-reset" class="tool-btn" data-i18n="res.reset">Reset filters</button>
        </div>

        <div class="res-filter-row">
          <label class="res-field res-field--cat" for="res-category">
            <span data-i18n="res.categoryLabel">Category</span>
            <select id="res-category">
              <option value="all" data-i18n="res.allCategories">All categories</option>
            </select>
          </label>
          <label class="res-field" for="res-area">
            <span data-i18n="res.areaLabel">ZIP code or area</span>
            <input id="res-area" type="text" inputmode="text" placeholder="{placeholder}" autocomplete="off" />
          </label>
        </div>

        <div class="chips res-chips" id="res-chips" role="group" aria-label="Quick filters" data-i18n-aria="res.quickFilters"></div>

        <p class="res-hint" data-i18n="res.hint">You can search in your own words: “I'm homeless”, “I need rehab”, “I can't pay rent”, “I need someone to talk to”.</p>
      </section>

      <p class="near-note" id="res-area-note" role="status" hidden></p>
      <p class="result-count" id="res-count" aria-live="polite"></p>
      <section id="res-cards" class="cards res-cards" aria-label="Community resources" data-i18n-aria="res.cardsLabel"></section>
      <p class="empty" id="res-empty" hidden></p>

      <section class="res-how" aria-labelledby="res-how-title">
        <h2 id="res-how-title" data-i18n="res.howTitle">How these listings are checked</h2>
        <p id="res-verify-note" data-i18n="res.verifyNote">Each listing shows the date it was last checked against its source. Visitor reports go to 217cares@gmail.com and are reviewed by a volunteer before anything is published.</p>
        <p class="res-how-links">
          <button type="button" class="link-btn" id="suggest-resource" data-i18n="res.suggest">Know a resource we should add? Tell us.</button>
          <a href="{food_href}" data-i18n="res.foodLink" data-food-link>{food_link}</a>
        </p>
        <p class="res-disclaimer" data-i18n="res.disclaimer">Illinois Help Network is an independent informational resource directory. It is not an emergency service, healthcare provider, or legal advisor. A listing is not an endorsement and does not mean an organization is affiliated with Illinois Help Network.</p>
      </section>

      <section class="res-extra" id="res-extra" hidden aria-labelledby="res-extra-title">
        <h2 id="res-extra-title" data-i18n="res.extraTitle">Learn &amp; stories</h2>
        <div id="res-extra-body"></div>
      </section>
    </div>
  </main>

  <footer class="site-footer">
    <div class="wrap">
      <p>
        <span data-i18n="res.footerNote">Hours and rules may change without notice — check with the organization before you go.</span>
        <span data-i18n="res.footerDisclaimer">This page is unofficial and not run by any of the organizations listed.</span>
      </p>
      <p class="footer-social-label" data-i18n="social.follow">Follow us</p>
      <ul class="social-links social-links--footer" aria-label="Follow Illinois Help Network" data-i18n-aria="social.label">
        <li><a href="{fb_url}" target="_blank" rel="noopener noreferrer" aria-label="Follow Illinois Help Network on Facebook" data-i18n-aria="social.facebook">{fb}</a></li>
        <li><a href="{yt_url}" target="_blank" rel="noopener noreferrer" aria-label="Follow Illinois Help Network on YouTube" data-i18n-aria="social.youtube">{yt}</a></li>
      </ul>
      <p class="footer-links">
        <a href="{food_href}" data-i18n="nav.directory" data-food-link>Food Resources</a>
        <a href="{resources_href}" data-i18n="nav.resources">Community Resources</a>
        <a href="../about" data-i18n="nav.about">About</a>
        <a href="../privacy" data-i18n="nav.privacy">Privacy</a>
        <a href="#top" data-i18n="footer.top">Back to top</a>
      </p>
      <p class="copyright">© 2026 Illinois Help Network. An independently maintained community resource directory. Not affiliated with any government agency or registered nonprofit organization.</p>
    </div>
  </footer>

  <dialog id="report-dialog" class="map-dialog report-dialog" aria-labelledby="report-title">
    <div class="map-shell">
      <header class="map-head">
        <div>
          <h2 id="report-title"></h2>
          <p class="map-addr" id="report-sub"></p>
        </div>
        <button type="button" class="map-close" id="report-close">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
        </button>
      </header>
      <div class="report-body">
        <label class="report-label" id="report-label" for="report-text"></label>
        <textarea id="report-text" class="report-text" rows="7" spellcheck="true"></textarea>
        <label class="report-email-label" id="report-email-label" for="report-email"></label>
        <input id="report-email" class="report-email" type="email" inputmode="email" autocomplete="email" placeholder="you@example.com" />
        <input id="report-website" class="report-trap" type="text" tabindex="-1" autocomplete="off" aria-hidden="true" />
        <p class="report-hint" id="report-hint"></p>
      </div>
      <footer class="map-foot">
        <p class="map-note" id="report-note" role="status" aria-live="polite"></p>
        <div class="map-actions">
          <button type="button" class="btn btn-ghost" id="report-copy"></button>
          <button type="button" class="btn btn-primary" id="report-send"></button>
        </div>
        <p class="report-fallback" id="report-fallback" hidden>
          <a id="report-mailto" href="#"></a>
        </p>
      </footer>
    </div>
  </dialog>

  <noscript>
    <p class="wrap empty">This page needs JavaScript to load the resource directory. For help by phone, call 211 or 988.</p>
  </noscript>
</body>
</html>
""".format(
        title=title, desc=desc, site=SITE, slug=slug, version=version, c=c, current=current,
        hint=hint, eyebrow=eyebrow, lede=lede, placeholder=placeholder, food_href=food_href,
        resources_href=resources_href, food_link=food_link, data_src=data_src,
        fb_url=FB_URL, yt_url=YT_URL, fb=FB_SVG, yt=YT_SVG,
    )


def main():
    if not os.path.exists(SRC):
        raise SystemExit(
            "data/illinois_community_resources.json is missing. Save the full Illinois "
            "community resources JSON there, then run this script again."
        )
    try:
        with open(SRC, encoding="utf-8") as fh:
            source = json.load(fh)
    except ValueError as exc:
        raise SystemExit(
            "data/illinois_community_resources.json is not valid JSON (%s). The file is "
            "probably incomplete — save the full copy and run again." % exc
        )
    with open(BASE, encoding="utf-8") as fh:
        base = json.load(fh)

    catmap = {norm_key(c["en"]): c["id"] for c in base["categories"]}
    cats_out = [{"id": c["id"], "en": c["en"], "es": c["es"]} for c in base["categories"]]
    emergency_out = [e for e in base["emergency"] if e.get("id") in UNIVERSAL_EMERGENCY]
    phrases_out = base["phrases"]

    resources = {}
    for r in source.get("resources", []):
        rid = clean(r.get("id"))
        if not rid or not clean(r.get("name")):
            continue
        rec = to_resource(r, catmap)
        if not rec["categories"]:
            print("WARN %s: no known category (%r)" % (rid, r.get("category")))
        resources[rid] = rec

    munis = source.get("municipalities") or []
    if not munis:
        raise SystemExit("data/illinois_community_resources.json: municipalities must be a non-empty list")

    shared_ids = source.get("shared_resource_ids") or []
    il_names = {}
    if os.path.exists(IL):
        with open(IL, encoding="utf-8") as fh:
            for m in json.load(fh).get("municipalities", []):
                il_names[city_slug(m.get("name"))] = m.get("name")

    os.makedirs(OUT_PAGES, exist_ok=True)
    os.makedirs(OUT_DATA, exist_ok=True)
    for folder in (OUT_PAGES, OUT_DATA):
        for name in os.listdir(folder):
            if name.endswith((".html", ".json")):
                os.remove(os.path.join(folder, name))

    build = build_number()
    generated = 0
    total = 0
    missing = set()
    seen = set()
    no_local = []
    for m in munis:
        name = str(m.get("name") or "").strip()
        slug = city_slug(name)
        if not name or not slug:
            continue
        if slug in seen:
            print("WARN duplicate city slug %s" % slug)
            continue
        seen.add(slug)
        if slug == "springfield":
            continue
        if il_names and slug not in il_names:
            print("WARN %s is not in data/il_pantries.json" % slug)

        cities = m.get("counties") or []
        ids = list(m.get("local_resource_ids") or []) + list(m.get("regional_resource_ids") or [])
        ids += shared_ids
        picked = []
        used = set()
        local_found = 0
        for rid in ids:
            if rid in used:
                continue
            used.add(rid)
            rec = resources.get(rid)
            if rec is None:
                missing.add(rid)
                continue
            picked.append(rec)
            if rid in (m.get("local_resource_ids") or []):
                local_found += 1
        if not local_found:
            no_local.append(slug)
        picked.sort(key=lambda r: (SCOPES.index(r["scope"]), r["name"].lower()))
        total += len(picked)

        strings = city_strings(name, cities)
        city_meta = {
            "title": "Community Resources & Support",
            "titleEs": "Recursos y apoyo comunitario",
            "region": strings["en"]["res.eyebrow"],
            "regionEs": strings["es"]["res.eyebrow"],
            "lastUpdated": clean(source.get("generated_date")) or clean(base["meta"].get("lastUpdated")),
            "reportEmail": "217cares@gmail.com",
            "message": base["meta"]["message"],
            "messageEs": base["meta"]["messageEs"],
            "disclaimer": base["meta"]["disclaimer"],
            "disclaimerEs": base["meta"]["disclaimerEs"],
            "safetyNote": base["meta"]["safetyNote"],
            "safetyNoteEs": base["meta"]["safetyNoteEs"],
            "verificationNote": VERIFY_EN,
            "verificationNoteEs": VERIFY_ES,
            "unknown": "Not listed — contact provider",
            "unknownEs": "No aparece — comuníquese con el proveedor",
            "pageTitle": strings["en"]["res.pageTitle"],
            "pageTitleEs": strings["es"]["res.pageTitle"],
        }
        payload = {
            "meta": city_meta,
            "areas": {},
            "categories": cats_out,
            "emergency": emergency_out,
            "phrases": phrases_out,
            "resources": picked,
            "city": {"name": name, "slug": slug, "counties": cities,
                     "population": m.get("population")},
            "strings": strings,
        }
        with open(os.path.join(OUT_DATA, slug + ".json"), "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
            fh.write("\n")
        data_src = "../data/il-resources/%s.json" % slug
        with open(os.path.join(OUT_PAGES, slug + ".html"), "w", encoding="utf-8") as fh:
            fh.write(page(name, slug, cities, data_src, build))
        generated += 1

    print("city resources pages: %d files, %d listings shown" % (generated, total))
    if missing:
        print("WARN %d referenced resource id(s) are not in the source resources list" % len(missing))
    if no_local:
        print("WARN %d cities have no local listing in the source (%s)" % (
            len(no_local), ", ".join(no_local[:8]) + ("…" if len(no_local) > 8 else "")))
    unused = [rid for rid in resources if rid not in {
        rid for m in munis for rid in (m.get("local_resource_ids") or []) + (m.get("regional_resource_ids") or [])
    } and rid not in shared_ids]
    if unused:
        print("note: %d source record(s) are not referenced by any city" % len(unused))


if __name__ == "__main__":
    main()
