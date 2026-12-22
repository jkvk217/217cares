"""Generate one food pantry page per Illinois city from data/il_pantries.json.

Reads the 211 Illinois starter directory in data/il_pantries.json and writes:
    pantries/<city>.html        English page
    es/pantries/<city>.html     Spanish page

The city drop-down on the home page opens these pages. Run this after changing
data/il_pantries.json, then run tools/build.py:

    py -3 tools/build_il_pantries.py
"""
import html
import json
import os
import re
import sys
from urllib.parse import quote, quote_plus, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "il_pantries.json")
SITE = "https://217cares.freebuff.site/"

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

WARNING_EN = (
    "Partial extract. No recorded services in a city means no records were captured in this "
    "extract, not that no pantries exist. Records include some referrals, meal programs and "
    "specialty programs. Hours and eligibility are not independently verified; null means "
    "unavailable in retrieved listing."
)
WARNING_ES = (
    "Combinación del extracto inicial y un suplemento investigado. Todas las ciudades "
    "incluidas tienen al menos una opción publicada de ayuda con comida, pero esto no es un "
    "censo completo de despensas. 217 Cares no ha confirmado de forma independiente ningún "
    "registro. Verifica los horarios, la elegibilidad y la dirección física antes de viajar. "
    "Algunos programas están en ciudades cercanas y sirven específicamente a la ciudad de "
    "esta página; record.city es la ciudad donde se reparte la comida. Los programas que "
    "aparecen en varias ciudades pueden repetirse en más de una página. «Sin datos» significa "
    "que la información no estaba disponible o era contradictoria. Algunas entradas son "
    "programas de alimentos especiales, comidas, referencias o microdespensas."
)

LANG = {
    "en": {
        "skip": "Skip to the listings",
        "nav_label": "Site",
        "nav_food": "Food Resources",
        "nav_res": "Community Resources",
        "nav_res_short": "Resources",
        "nav_about": "About",
        "nav_privacy": "Privacy",
        "lang_label": "Language",
        "follow_aria": "Follow 217 Cares",
        "fb_aria": "Follow 217 Cares on Facebook",
        "yt_aria": "Follow 217 Cares on YouTube",
        "eyebrow": "Illinois food pantry directory",
        "title": "Food pantries in {city}, Illinois — 217 Cares",
        "desc_one": "1 food pantry listing in {city}, Illinois, from the 211 Illinois directory: address, phone, website and services. Call ahead to confirm hours.",
        "desc_many": "{n} food pantry listings in {city}, Illinois, from the 211 Illinois directory: address, phone, website and services. Call ahead to confirm hours.",
        "desc_none": "Food pantry listings for {city}, Illinois. Call 211 for free food help, or see Springfield pantries open now from 217 Cares.",
        "h1": "Food pantries in {city}, Illinois",
        "lede_one": "217 Cares lists 1 food pantry record for {city}, Illinois, from the 211 Illinois directory. Call ahead to confirm hours and rules.",
        "lede_many": "217 Cares lists {n} food pantry records for {city}, Illinois, from the 211 Illinois directory. Call ahead to confirm hours and rules.",
        "lede_none": "217 Cares has no food pantry listings for {city} yet. Call 211 for free help finding food near you, or tell us about a pantry in {city}.",
        "callout_aria": "Food help now",
        "callout": "Need food help now? Call <a href=\"tel:211\">211</a> or text your ZIP code to <a href=\"sms:898211\">898211</a>. It is free, confidential and open 24/7.",
        "list_one": "1 pantry listing in {city}",
        "list_many": "{n} pantry listings in {city}",
        "field_hours": "Hours",
        "hours_missing": "Not listed — call the pantry.",
        "directions": "Directions ↗",
        "website": "Website ↗",
        "source": "Source: 211 Illinois ↗",
        "empty_title": "No pantry listings for {city} yet",
        "empty_body": "This page has no pantry records for {city} in our 211 Illinois extract yet. That does not mean there are no pantries in {city}. Call 211 or search Community Resources to find food help near you.",
        "about_title": "About these listings",
        "about_warning": WARNING_EN,
        "about_verify": "217 Cares has not checked hours or eligibility for these listings. Call the pantry before you go. A listing is not an endorsement.",
        "food_search": "Search Community Resources for food help",
        "suggest": "Know a pantry in {city}? Tell us",
        "back": "Show Springfield pantries",
        "footer_note1": "<strong>Hours and rules may change without notice — check with the pantry before you make the trip.</strong>",
        "footer_note2": "<strong>This page is unofficial and not run by any of the organizations listed.</strong>",
        "footer_follow": "Follow us",
        "footer_food": "Back to Food Resources",
        "footer_top": "Back to top",
        "copyright": "© 2026 217 Cares. An independently maintained community resource directory. Not affiliated with any government agency or registered nonprofit organization.",
    },
    "es": {
        "skip": "Ir a las despensas",
        "nav_label": "Sitio",
        "nav_food": "Recursos de comida",
        "nav_res": "Recursos comunitarios",
        "nav_res_short": "Recursos",
        "nav_about": "Acerca de",
        "nav_privacy": "Privacidad",
        "lang_label": "Idioma",
        "follow_aria": "Sigue a 217 Cares",
        "fb_aria": "Sigue a 217 Cares en Facebook",
        "yt_aria": "Sigue a 217 Cares en YouTube",
        "eyebrow": "Directorio de despensas de comida de Illinois",
        "title": "Despensas de comida en {city}, Illinois — 217 Cares",
        "desc_one": "1 entrada de despensa de comida en {city}, Illinois, del directorio de 211 Illinois: dirección, teléfono, sitio web y servicios. Llama antes de ir para confirmar el horario.",
        "desc_many": "{n} entradas de despensas de comida en {city}, Illinois, del directorio de 211 Illinois: dirección, teléfono, sitio web y servicios. Llama antes de ir para confirmar el horario.",
        "desc_none": "Despensas de comida en {city}, Illinois. Llama al 211 para recibir ayuda gratis con comida, o mira las despensas de Springfield abiertas ahora en 217 Cares.",
        "h1": "Despensas de comida en {city}, Illinois",
        "lede_one": "217 Cares incluye 1 registro de despensa de comida en {city}, Illinois, del directorio de 211 Illinois. Llama antes de ir para confirmar horarios y reglas.",
        "lede_many": "217 Cares incluye {n} registros de despensas de comida en {city}, Illinois, del directorio de 211 Illinois. Llama antes de ir para confirmar horarios y reglas.",
        "lede_none": "217 Cares todavía no incluye despensas de comida en {city}. Llama al 211 para recibir ayuda gratis y encontrar comida cerca de ti, o cuéntanos sobre una despensa en {city}.",
        "callout_aria": "Ayuda con comida ahora",
        "callout": "¿Necesitas ayuda con comida ahora? Llama al <a href=\"tel:211\">211</a> o envía tu código postal por texto al <a href=\"sms:898211\">898211</a>. Es gratis, confidencial y está disponible las 24 horas.",
        "list_one": "1 entrada de despensa en {city}",
        "list_many": "{n} entradas de despensas en {city}",
        "field_hours": "Horario",
        "hours_missing": "No aparece — llama a la despensa.",
        "directions": "Direcciones ↗",
        "website": "Sitio web ↗",
        "source": "Fuente: 211 Illinois ↗",
        "empty_title": "Todavía no hay despensas en {city}",
        "empty_body": "Esta página no tiene registros de despensas en {city} en nuestro extracto de 211 Illinois. Eso no significa que no haya despensas en {city}. Llama al 211 o busca en Recursos comunitarios para encontrar ayuda con comida cerca de ti.",
        "about_title": "Acerca de estas entradas",
        "about_warning": WARNING_ES,
        "about_verify": "217 Cares no ha verificado los horarios ni la elegibilidad de estas entradas. Llama a la despensa antes de ir. Una entrada no es un respaldo.",
        "food_search": "Buscar ayuda con comida en Recursos comunitarios",
        "suggest": "¿Conoces una despensa en {city}? Cuéntanos",
        "back": "Ver despensas de Springfield",
        "footer_note1": "<strong>Los horarios y las reglas pueden cambiar sin aviso — confirma con la despensa antes de ir.</strong>",
        "footer_note2": "<strong>Esta página no es oficial y no es operada por las organizaciones listadas.</strong>",
        "footer_follow": "Síguenos",
        "footer_food": "Volver a Recursos de comida",
        "footer_top": "Volver arriba",
        "copyright": "© 2026 217 Cares. An independently maintained community resource directory. Not affiliated with any government agency or registered nonprofit organization.",
    },
}

SERVICE = {
    "food_pantry": ("Food pantry", "Despensa de alimentos"),
    "senior_food_program": ("Senior food program", "Programa de alimentos para personas mayores"),
    "specialized_food_program": ("Specialized food program", "Programa de alimentos especializado"),
    "free_store": ("Free store", "Tienda gratis"),
    "prepared_meal": ("Prepared meals", "Comidas preparadas"),
    "meal_program": ("Meal program", "Programa de comidas"),
    "meal_site": ("Meal site", "Sitio de comidas"),
    "outdoor_grocery_distribution": ("Outdoor grocery distribution", "Distribución de comestibles al aire libre"),
    "wellness_center_food_access": ("Food access at a wellness center", "Acceso a alimentos en un centro de bienestar"),
    "community_services_food_access": ("Food access at community services", "Acceso a alimentos en servicios comunitarios"),
    "support_services_food_access": ("Food access at support services", "Acceso a alimentos en servicios de apoyo"),
    "veteran_food_program": ("Veteran food program", "Programa de alimentos para veteranos"),
    "supplemental_goods": ("Supplemental goods", "Productos suplementarios"),
    "referral": ("Referral", "Referencia"),
    "directory": ("Directory", "Directorio"),
    "specialty_program": ("Specialty program", "Programa especial"),
    "food_distribution": ("Food distribution", "Distribución de comida"),
}


def city_slug(name):
    """Same slug rule as citySlug() in assets/app.js."""
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"['.]", "", str(name).lower())).strip("-")


def esc(value):
    return html.escape(str(value), quote=True)


def text_of(value):
    if value is None:
        return ""
    if isinstance(value, list):
        return "; ".join(str(x).strip() for x in value if str(x).strip())
    return str(value).strip()


def tel_href(phone):
    digits = re.sub(r"[^0-9+]", "", phone)
    if not digits.startswith("+"):
        if len(digits) == 10:
            digits = "+1" + digits
        elif len(digits) == 11 and digits.startswith("1"):
            digits = "+" + digits
    return "tel:" + digits


def source_label(url, lang):
    host = urlparse(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if host.endswith("211illinois.org"):
        host = "211 Illinois"
    label = "Source" if lang == "en" else "Fuente"
    return "%s: %s ↗" % (label, host) if host else "%s ↗" % label


def service_label(value, lang):
    if not value:
        return ""
    key = value.strip().lower()
    if key in SERVICE:
        return SERVICE[key][0 if lang == "en" else 1]
    return key.replace("_", " ").capitalize()


def record_html(rec, lang):
    t = LANG[lang]
    parts = []
    name = esc(text_of(rec.get("name")))
    address = text_of(rec.get("address"))
    parts.append("<h3>%s</h3>" % name)
    if address:
        parts.append('<p class="il-pantry-addr">%s</p>' % esc(address))
    meta = []
    svc = service_label(text_of(rec.get("service_type")), lang)
    if svc:
        meta.append('<span class="il-tag">%s</span>' % esc(svc))
    phone = text_of(rec.get("phone"))
    if phone:
        meta.append('<a class="il-phone" href="%s">%s</a>' % (esc(tel_href(phone)), esc(phone)))
    if meta:
        parts.append('<p class="il-pantry-meta">%s</p>' % " ".join(meta))
    services = text_of(rec.get("services"))
    if services:
        parts.append('<p class="il-pantry-services">%s</p>' % esc(services))
    hours = text_of(rec.get("hours")) or t["hours_missing"]
    parts.append(
        '<p class="il-pantry-hours"><strong>%s:</strong> %s</p>'
        % (t["field_hours"], esc(hours))
    )
    links = []
    query = quote_plus(", ".join(x for x in (text_of(rec.get("name")), address) if x))
    links.append(
        '<a href="https://www.google.com/maps/search/?api=1&amp;query=%s" '
        'target="_blank" rel="noopener noreferrer">%s</a>' % (esc(query), t["directions"])
    )
    site = text_of(rec.get("website"))
    if re.match(r"^https?://", site):
        links.append(
            '<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>'
            % (esc(site), t["website"])
        )
    src = text_of(rec.get("source_url"))
    if re.match(r"^https?://", src):
        links.append(
            '<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>'
            % (esc(src), esc(source_label(src, lang)))
        )
    parts.append('<p class="il-pantry-links">%s</p>' % " ".join(links))
    return '<li class="il-pantry">\n%s\n</li>' % "\n".join(parts)


def page(m, dataset, lang):
    t = LANG[lang]
    name = m["name"]
    city = esc(name)
    slug = city_slug(name)
    records = m.get("records") or []
    n = len(records)
    co = dataset.get("coverage") or {}

    if lang == "en":
        p = {
            "assets": "../assets", "home": "../", "resources": "../resources",
            "about": "../about", "privacy": "../privacy",
            "contact": "../?city=%s#contact" % quote(name, safe=""),
        }
    else:
        p = {
            "assets": "../../assets", "home": "../../", "resources": "../../resources",
            "about": "../about", "privacy": "../privacy",
            "contact": "../../?city=%s#contact" % quote(name, safe=""),
        }
    p["canonical"] = "%spantries/%s" % (SITE, slug) if lang == "en" else "%ses/pantries/%s" % (SITE, slug)

    if n == 1:
        desc = t["desc_one"].format(city=city)
        lede = t["lede_one"].format(city=city)
        list_title = t["list_one"].format(city=city)
    elif n > 1:
        desc = t["desc_many"].format(city=city, n=n)
        lede = t["lede_many"].format(city=city, n=n)
        list_title = t["list_many"].format(city=city, n=n)
    else:
        desc = t["desc_none"].format(city=city)
        lede = t["lede_none"].format(city=city)
        list_title = ""

    if records:
        records_html = '<h2>%s</h2>\n<ul class="il-pantries">\n%s\n</ul>' % (
            esc(list_title),
            "\n".join(record_html(r, lang) for r in records),
        )
    else:
        records_html = (
            '<section class="il-city-empty">\n<h2>%s</h2>\n<p>%s</p>\n</section>'
            % (esc(t["empty_title"].format(city=city)), esc(t["empty_body"].format(city=city)))
        )

    if lang == "en":
        about_w = esc(co.get("warning") or WARNING_EN)
    else:
        about_w = WARNING_ES

    en_active = ' class="is-active" aria-current="true"' if lang == "en" else ""
    es_active = ' class="is-active" aria-current="true"' if lang == "es" else ""

    return """<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}</title>
  <meta name="description" content="{desc}" />
  <link rel="icon" type="image/png" sizes="32x32" href="{assets}/favicon-32.png" />
  <link rel="icon" type="image/png" sizes="192x192" href="{assets}/favicon-192.png" />
  <link rel="apple-touch-icon" sizes="180x180" href="{assets}/apple-touch-icon.png" />
  <link rel="manifest" href="{assets}/manifest.webmanifest" />
  <meta name="theme-color" content="14503c" />
  <link rel="canonical" href="{canonical}" />
  <link rel="alternate" hreflang="en" href="{site}pantries/{slug}" />
  <link rel="alternate" hreflang="es" href="{site}es/pantries/{slug}" />
  <link rel="stylesheet" href="{assets}/styles.css" />
  <script src="{assets}/lang-sync.js"></script>
</head>
<body id="top">
  <a class="skip" href="#main">{skip}</a>

  <nav class="site-nav" aria-label="{nav_label}">
    <div class="wrap">
      <a class="site-nav-mark" href="{home}"><img src="{assets}/icon-192.png" alt="217 Cares" width="52" height="52" /></a>
      <ul class="social-links site-nav-social" aria-label="{follow_aria}">
        <li><a href="{fb_url}" target="_blank" rel="noopener noreferrer" aria-label="{fb_aria}">{fb}</a></li>
        <li><a href="{yt_url}" target="_blank" rel="noopener noreferrer" aria-label="{yt_aria}">{yt}</a></li>
      </ul>
      <ul class="site-nav-links">
        <li><a href="{home}" aria-current="page">{nav_food}</a></li>
        <li><a href="{resources}" aria-label="{nav_res}"><span class="nav-long">{nav_res}</span><span class="nav-short">{nav_res_short}</span></a></li>
        <li><a href="{about}">{nav_about}</a></li>
        <li><a href="{privacy}">{nav_privacy}</a></li>
      </ul>
    </div>
  </nav>

  <main class="doc il-city" id="main">
    <div class="wrap">
      <div class="doc-inner">
        <div class="doc-lang">
          <span class="lang-switch" role="group" aria-label="{lang_label}">
            <a href="/pantries/{slug}" lang="en" hreflang="en"{en_active}>English</a>
            <a href="/es/pantries/{slug}" lang="es" hreflang="es"{es_active}>Español</a>
          </span>
        </div>
        <p class="eyebrow">{eyebrow}</p>
        <h1>{h1}</h1>
        <p class="doc-lede">{lede}</p>

        <aside class="il-city-callout" aria-label="{callout_aria}">
          <p>{callout}</p>
        </aside>

        {records_html}

        <section class="il-city-note">
          <h2>{about_title}</h2>
          <p>{about_w}</p>
          <p>{about_verify}</p>
          <p><a href="{resources}?q=food">{food_search}</a></p>
          <div class="city-actions">
            <a class="btn btn-primary" href="{contact}">{suggest}</a>
            <a class="btn btn-ghost" href="{home}">{back}</a>
          </div>
        </section>
      </div>
    </div>
  </main>

  <footer class="site-footer">
    <div class="wrap">
      <p>
        <span>{footer_note1}</span>
        <span>{footer_note2}</span>
      </p>
      <p class="footer-social-label">{footer_follow}</p>
      <ul class="social-links social-links--footer" aria-label="{follow_aria}">
        <li><a href="{fb_url}" target="_blank" rel="noopener noreferrer" aria-label="{fb_aria}">{fb}</a></li>
        <li><a href="{yt_url}" target="_blank" rel="noopener noreferrer" aria-label="{yt_aria}">{yt}</a></li>
      </ul>
      <p class="footer-links">
        <a href="{home}">{footer_food}</a>
        <a href="{resources}">{nav_res}</a>
        <a href="{privacy}">{nav_privacy}</a>
        <a href="#top">{footer_top}</a>
      </p>
      <p class="copyright">{copyright}</p>
    </div>
  </footer>
</body>
</html>
""".format(
        lang=lang,
        title=esc(t["title"].format(city=city)),
        desc=esc(desc),
        assets=p["assets"],
        canonical=p["canonical"],
        site=SITE,
        slug=slug,
        skip=t["skip"],
        nav_label=t["nav_label"],
        nav_food=t["nav_food"],
        nav_res=t["nav_res"],
        nav_res_short=t["nav_res_short"],
        nav_about=t["nav_about"],
        nav_privacy=t["nav_privacy"],
        lang_label=t["lang_label"],
        follow_aria=t["follow_aria"],
        fb_aria=t["fb_aria"],
        yt_aria=t["yt_aria"],
        fb_url=FB_URL,
        yt_url=YT_URL,
        fb=FB_SVG,
        yt=YT_SVG,
        home=p["home"],
        resources=p["resources"],
        about=p["about"],
        privacy=p["privacy"],
        contact=p["contact"],
        en_active=en_active,
        es_active=es_active,
        eyebrow=t["eyebrow"],
        h1=esc(t["h1"].format(city=city)),
        lede=esc(lede),
        callout_aria=t["callout_aria"],
        callout=t["callout"],
        records_html=records_html,
        about_title=t["about_title"],
        about_w=about_w,
        about_verify=esc(t["about_verify"]),
        food_search=t["food_search"],
        suggest=esc(t["suggest"].format(city=city)),
        back=t["back"],
        footer_note1=t["footer_note1"],
        footer_note2=t["footer_note2"],
        footer_follow=t["footer_follow"],
        footer_food=t["footer_food"],
        footer_top=t["footer_top"],
        copyright=esc(t["copyright"]),
    )


def main():
    if not os.path.exists(SRC):
        raise SystemExit("data/il_pantries.json is missing")
    with open(SRC, encoding="utf-8") as fh:
        dataset = json.load(fh)
    munis = dataset.get("municipalities")
    if not isinstance(munis, list) or not munis:
        raise SystemExit("data/il_pantries.json: municipalities must be a non-empty list")

    errors = []
    seen = {}
    for m in munis:
        name = str(m.get("name") or "").strip()
        if not name:
            errors.append("municipality without a name")
            continue
        slug = city_slug(name)
        if not slug:
            errors.append("%s: empty slug" % name)
            continue
        if slug in seen:
            errors.append("%s: duplicate slug %s (also %s)" % (name, slug, seen[slug]))
        seen[slug] = name
        recs = m.get("records")
        if recs is None:
            m["records"] = []
        elif not isinstance(recs, list):
            errors.append("%s: records must be a list" % name)
        else:
            for i, r in enumerate(recs):
                if not isinstance(r, dict) or not str(r.get("name") or "").strip():
                    errors.append("%s: record %d needs a name" % (name, i + 1))

    if errors:
        for e in errors:
            print("ERROR " + e)
        print("%d problem(s). No pages were written." % len(errors))
        sys.exit(1)

    outputs = (("en", "pantries"), ("es", os.path.join("es", "pantries")))
    for _lang, sub in outputs:
        out = os.path.join(ROOT, sub)
        os.makedirs(out, exist_ok=True)
        for f in os.listdir(out):
            if f.endswith(".html"):
                os.remove(os.path.join(out, f))

    files = 0
    with_records = 0
    total_records = 0
    for m in munis:
        slug = city_slug(m["name"])
        recs = m.get("records") or []
        if recs:
            with_records += 1
        total_records += len(recs)
        for lang, sub in outputs:
            with open(os.path.join(ROOT, sub, slug + ".html"), "w", encoding="utf-8") as fh:
                fh.write(page(m, dataset, lang))
            files += 1

    cov = dataset.get("coverage") or {}
    print("city pages: %d files (%d cities, %d with records, %d records)" % (
        files, len(munis), with_records, total_records))
    if isinstance(cov.get("records"), int) and cov["records"] != total_records:
        print("note: coverage.records says %d, file has %d" % (cov["records"], total_records))


if __name__ == "__main__":
    main()
