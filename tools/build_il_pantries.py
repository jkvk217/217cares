"""Generate one food pantry page per Illinois city from data/il_pantries.json.

Reads the 211 Illinois directory in data/il_pantries.json and writes:
    pantries/<city>.html        English page
    es/pantries/<city>.html     Spanish page

Each page uses the same layout as the Springfield food page: hero, green help
bar, city picker, stats row, search, service-type chips and pantry cards, with
the city name in place of Springfield. The city drop-down on the food page opens
these pages. Run this after changing data/il_pantries.json, then tools/build.py:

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
SITE = "https://illinoishelpnetwork.freebuff.site/"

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
PIN_SVG = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    '<path d="M12 21s7-5.4 7-11a7 7 0 1 0-14 0c0 5.6 7 11 7 11z" />'
    '<circle cx="12" cy="10" r="2.6" /></svg>'
)
SEARCH_SVG = (
    '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" />'
    '<path d="M20 20l-4.2-4.2" /></svg>'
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
    "censo completo de despensas. Illinois Help Network no ha confirmado de forma independiente ningún "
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
        "theme_label": "Dark mode",
        "follow_aria": "Follow Illinois Help Network",
        "fb_aria": "Follow Illinois Help Network on Facebook",
        "yt_aria": "Follow Illinois Help Network on YouTube",
        "title": "Food pantries in {city}, Illinois — Illinois Help Network",
        "desc_one": "1 food pantry listing in {city}, Illinois, from the 211 Illinois directory: address, phone, website and services. Call ahead to confirm hours.",
        "desc_many": "{n} food pantry listings in {city}, Illinois, from the 211 Illinois directory: address, phone, website and services. Call ahead to confirm hours.",
        "desc_none": "Food pantry listings for {city}, Illinois. Call 211 for free food help, or see Springfield pantries open now from Illinois Help Network.",
        "eyebrow": "{city}, Illinois",
        "h1_html": "Food pantries <em>&amp;</em> free meals",
        "lede_one": "1 food pantry listing in {city}, Illinois, from the 211 Illinois directory. Search by name or street, and call ahead to confirm hours and rules.",
        "lede_many": "{n} food pantry listings in {city}, Illinois, from the 211 Illinois directory. Search by name or street, and call ahead to confirm hours and rules.",
        "lede_none": "Illinois Help Network has no food pantry listings for {city} yet. Call 211 for free help finding food near you, or tell us about a pantry in {city}.",
        "live_title": "Need food help now?",
        "live_note": "Call <a href=\"tel:211\">211</a> or text your ZIP code to <a href=\"sms:898211\">898211</a> for free food help in {city}. It is free, confidential and open 24/7.",
        "clock_static": "Central time",
        "contact_ask": "Know of additional resources?",
        "contact_link": "Contact us",
        "city_label": "Choose your city in Illinois (cities with 20,000+ residents)",
        "city_current": "{city} — food pantries listed below",
        "city_hint": "Illinois Help Network lists food pantries in {city} on this page. Pick another city to open its food pantry page.",
        "stat_pantries": "Pantries listed",
        "stat_types": "Service types",
        "stat_phone": "With phone",
        "stat_hours": "With hours listed",
        "filter_aria": "Filter the listings",
        "search_label": "Search pantries",
        "search_placeholder": "Search a pantry, street or neighborhood…",
        "chips_aria": "Service type",
        "chip_all": "Everything",
        "count_all_one": "1 pantry listing in {city}.",
        "count_all_many": "{n} pantry listings in {city}.",
        "count_some": "Showing {n} of {total} pantry listings in {city}.",
        "no_match": "No pantry listings match those filters.",
        "cards_aria": "Pantries",
        "field_hours": "Hours",
        "hours_missing": "Not listed — call the pantry.",
        "kind_pantry": "pantry",
        "kind_meal": "meal",
        "call": "Call {phone}",
        "directions": "Directions ↗",
        "website": "Website ↗",
        "empty_title": "No pantry listings for {city} yet",
        "empty_body": "This page has no pantry records for {city} in our 211 Illinois extract yet. That does not mean there are no pantries in {city}. Call 211 or search Community Resources to find food help near you.",
        "about_title": "About these listings",
        "about_warning": WARNING_EN,
        "about_verify": "Illinois Help Network has not checked hours or eligibility for these listings. Call the pantry before you go. A listing is not an endorsement.",
        "food_search": "Search Community Resources for food help",
        "suggest": "Know a pantry in {city}? Tell us",
        "about_link": "About Illinois Help Network",
        "footer_note": "Hours and rules may change without notice — check with the pantry before you make the trip.",
        "footer_disclaimer": "This page is unofficial and not run by any of the organizations listed.",
        "footer_follow": "Follow us",
        "footer_top": "Back to top",
        "copyright": "© 2026 Illinois Help Network. An independently maintained community resource directory. Not affiliated with any government agency or registered nonprofit organization.",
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
        "theme_label": "Modo oscuro",
        "follow_aria": "Sigue a Illinois Help Network",
        "fb_aria": "Sigue a Illinois Help Network en Facebook",
        "yt_aria": "Sigue a Illinois Help Network en YouTube",
        "title": "Despensas de comida en {city}, Illinois — Illinois Help Network",
        "desc_one": "1 entrada de despensa de comida en {city}, Illinois, del directorio de 211 Illinois: dirección, teléfono, sitio web y servicios. Llama antes de ir para confirmar el horario.",
        "desc_many": "{n} entradas de despensas de comida en {city}, Illinois, del directorio de 211 Illinois: dirección, teléfono, sitio web y servicios. Llama antes de ir para confirmar el horario.",
        "desc_none": "Despensas de comida en {city}, Illinois. Llama al 211 para recibir ayuda gratis con comida, o mira las despensas de Springfield abiertas ahora en Illinois Help Network.",
        "eyebrow": "{city}, Illinois",
        "h1_html": "Despensas de comida <em>y</em> comidas gratis",
        "lede_one": "1 entrada de despensa de comida en {city}, Illinois, del directorio de 211 Illinois. Busca por nombre o calle y llama antes de ir para confirmar horarios y reglas.",
        "lede_many": "{n} entradas de despensas de comida en {city}, Illinois, del directorio de 211 Illinois. Busca por nombre o calle y llama antes de ir para confirmar horarios y reglas.",
        "lede_none": "Illinois Help Network todavía no incluye despensas de comida en {city}. Llama al 211 para recibir ayuda gratis y encontrar comida cerca de ti, o cuéntanos sobre una despensa en {city}.",
        "live_title": "¿Necesitas ayuda con comida ahora?",
        "live_note": "Llama al <a href=\"tel:211\">211</a> o envía tu código postal por texto al <a href=\"sms:898211\">898211</a> para recibir ayuda gratis con comida en {city}. Es gratis, confidencial y está disponible las 24 horas.",
        "clock_static": "hora del centro",
        "contact_ask": "¿Conoces otros recursos?",
        "contact_link": "Contáctanos",
        "city_label": "Elige tu ciudad en Illinois (ciudades con 20,000+ residentes)",
        "city_current": "{city} — despensas de comida abajo",
        "city_hint": "Illinois Help Network incluye despensas de comida en {city} en esta página. Elige otra ciudad para abrir su página de despensas.",
        "stat_pantries": "Despensas listadas",
        "stat_types": "Tipos de servicio",
        "stat_phone": "Con teléfono",
        "stat_hours": "Con horario",
        "filter_aria": "Filtrar las entradas",
        "search_label": "Buscar despensas",
        "search_placeholder": "Busca una despensa, calle o colonia…",
        "chips_aria": "Tipo de servicio",
        "chip_all": "Todo",
        "count_all_one": "1 entrada de despensa en {city}.",
        "count_all_many": "{n} entradas de despensas en {city}.",
        "count_some": "Mostrando {n} de {total} entradas de despensas en {city}.",
        "no_match": "Ninguna despensa coincide con esos filtros.",
        "cards_aria": "Despensas",
        "field_hours": "Horario",
        "hours_missing": "No aparece — llama a la despensa.",
        "kind_pantry": "despensa",
        "kind_meal": "comida",
        "call": "Llamar {phone}",
        "directions": "Direcciones ↗",
        "website": "Sitio web ↗",
        "empty_title": "Todavía no hay despensas en {city}",
        "empty_body": "Esta página no tiene registros de despensas en {city} en nuestro extracto de 211 Illinois. Eso no significa que no haya despensas en {city}. Llama al 211 o busca en Recursos comunitarios para encontrar ayuda con comida cerca de ti.",
        "about_title": "Acerca de estas entradas",
        "about_warning": WARNING_ES,
        "about_verify": "Illinois Help Network no ha verificado los horarios ni la elegibilidad de estas entradas. Llama a la despensa antes de ir. Una entrada no es un respaldo.",
        "food_search": "Buscar ayuda con comida en Recursos comunitarios",
        "suggest": "¿Conoces una despensa en {city}? Cuéntanos",
        "about_link": "Acerca de Illinois Help Network",
        "footer_note": "Los horarios y las reglas pueden cambiar sin aviso — confirma con la despensa antes de ir.",
        "footer_disclaimer": "Esta página no es oficial y no es operada por las organizaciones listadas.",
        "footer_follow": "Síguenos",
        "footer_top": "Volver arriba",
        "copyright": "© 2026 Illinois Help Network. An independently maintained community resource directory. Not affiliated with any government agency or registered nonprofit organization.",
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

MEAL_TYPES = {"prepared_meal", "meal_program", "meal_site"}


def city_slug(name):
    """Same slug rule as citySlug() in assets/app.js and city-page.js."""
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
    digits = re.sub(r"[^0-9+]+", "", phone)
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


def card_html(rec, lang):
    t = LANG[lang]
    raw_name = text_of(rec.get("name"))
    address = text_of(rec.get("address"))
    stype = text_of(rec.get("service_type")).lower()
    svc = service_label(stype, lang)
    kind = "meal" if stype in MEAL_TYPES else "pantry"
    phone = text_of(rec.get("phone"))
    services = text_of(rec.get("services"))
    hours = text_of(rec.get("hours"))
    website = text_of(rec.get("website"))
    src = text_of(rec.get("source_url"))

    hay = " ".join(
        x for x in (raw_name, address, text_of(rec.get("city")), services, hours, svc, stype) if x
    ).lower()

    parts = ['<article class="card" data-type="%s" data-search="%s">' % (esc(stype), esc(hay))]
    parts.append('  <div class="card-head">\n    <h3>%s</h3>\n  </div>' % esc(raw_name))
    if address:
        parts.append('  <p class="card-addr">%s<span>%s</span></p>' % (PIN_SVG, esc(address)))
    parts.append(
        '  <ul class="services">\n'
        '    <li class="service">\n'
        '      <span class="kind kind--%s">%s</span>\n'
        '      <div>\n'
        '        <span class="service-title">%s</span>\n'
        '        <span class="service-when"><strong>%s:</strong> %s</span>\n'
        '      </div>\n'
        '    </li>\n'
        '  </ul>'
        % (
            kind,
            esc(t["kind_" + kind]),
            esc(svc),
            esc(t["field_hours"]),
            esc(hours or t["hours_missing"]),
        )
    )
    if services:
        parts.append('  <p class="card-desc">%s</p>' % esc(services))

    links = []
    query = quote_plus(", ".join(x for x in (raw_name, address) if x))
    links.append(
        '<a class="maps" href="https://www.google.com/maps/search/?api=1&amp;query=%s" '
        'target="_blank" rel="noopener noreferrer">%s</a>' % (esc(query), t["directions"])
    )
    if phone:
        links.append(
            '<a class="maps call-link" href="%s">%s</a>'
            % (esc(tel_href(phone)), esc(t["call"].format(phone=phone)))
        )
    if re.match(r"^https?://", website):
        links.append(
            '<a class="maps" href="%s" target="_blank" rel="noopener noreferrer">%s</a>'
            % (esc(website), t["website"])
        )
    if re.match(r"^https?://", src):
        links.append(
            '<a class="maps" href="%s" target="_blank" rel="noopener noreferrer">%s</a>'
            % (esc(src), esc(source_label(src, lang)))
        )
    parts.append('  <div class="card-foot">\n    %s\n  </div>' % "\n    ".join(links))
    parts.append("</article>")
    return "\n".join(parts)


def page(m, dataset, lang):
    t = LANG[lang]
    name = m["name"]
    city = esc(name)
    slug = city_slug(name)
    records = m.get("records") or []
    n = len(records)
    co = dataset.get("coverage") or {}

    if lang == "en":
        base = "../resources" if slug == "springfield" else "../resources/%s" % slug
        p = {
            "assets": "../assets", "home": "../", "food": "../food", "resources": base,
            "resources_q": base + "?q=food",
            "about": "../about", "privacy": "../privacy",
            "contact": "../food?city=%s#contact" % quote(name, safe=""),
        }
    else:
        base = "../../resources" if slug == "springfield" else "../../resources/%s" % slug
        p = {
            "assets": "../../assets", "home": "../../", "food": "../../food?lang=es",
            "resources": base + "?lang=es",
            "resources_q": base + "?lang=es&q=food",
            "about": "../about", "privacy": "../privacy",
            "contact": "../../food?lang=es&city=%s#contact" % quote(name, safe=""),
        }
    # Top-nav "Food Resources" link. On a city page it points at that city's
    # own pantry page, so the chosen city stays in place (Springfield opens the
    # full food directory at /food).
    if lang == "en":
        p["food_nav"] = "../food" if slug == "springfield" else "../pantries/%s" % slug
    else:
        p["food_nav"] = "../../food?lang=es" if slug == "springfield" else "../../es/pantries/%s" % slug
    p["canonical"] = "%spantries/%s" % (SITE, slug) if lang == "en" else "%ses/pantries/%s" % (SITE, slug)

    if n == 1:
        desc = t["desc_one"].format(city=city)
        lede = t["lede_one"].format(city=city)
        count_all = t["count_all_one"].format(city=city)
    elif n > 1:
        desc = t["desc_many"].format(city=city, n=n)
        lede = t["lede_many"].format(city=city, n=n)
        count_all = t["count_all_many"].format(city=city, n=n)
    else:
        desc = t["desc_none"].format(city=city)
        lede = t["lede_none"].format(city=city)
        count_all = ""

    types = []
    type_counts = {}
    with_phone = 0
    with_hours = 0
    for r in records:
        st = text_of(r.get("service_type")).lower()
        if st:
            if st not in type_counts:
                types.append(st)
                type_counts[st] = 0
            type_counts[st] += 1
        if text_of(r.get("phone")):
            with_phone += 1
        if text_of(r.get("hours")):
            with_hours += 1

    stats = [
        (n, t["stat_pantries"]),
        (len(types), t["stat_types"]),
        (with_phone, t["stat_phone"]),
        (with_hours, t["stat_hours"]),
    ]
    stats_html = "\n".join(
        '        <div class="stat"><b>%s</b><span>%s</span></div>' % (num, esc(label))
        for num, label in stats
    )

    ordered_types = sorted(types, key=lambda s: (-type_counts[s], service_label(s, "en")))
    chips = ['<button type="button" class="chip is-active" data-type="" aria-pressed="true">%s</button>'
             % esc(t["chip_all"])]
    for st in ordered_types:
        chips.append(
            '<button type="button" class="chip" data-type="%s" aria-pressed="false">%s</button>'
            % (esc(st), esc(service_label(st, lang)))
        )
    chips_html = "\n        ".join(chips)

    if records:
        cards_html = "\n".join(card_html(r, lang) for r in records)
        listings_html = """      <section class="controls" aria-label="{filter_aria}">
        <div class="search-row">
          <div class="search">
            <label class="search-field" for="city-search">
              <span class="visually-hidden">{search_label}</span>
              {search_svg}
              <input id="city-search" type="search" placeholder="{search_placeholder}" autocomplete="off" />
            </label>
          </div>
        </div>
        <div class="chips" id="city-chips" role="group" aria-label="{chips_aria}">
        {chips_html}
        </div>
      </section>

      <p class="result-count" id="city-count" aria-live="polite" data-all="{count_all}" data-some="{count_some}">{count_all}</p>

      <section id="cards" class="cards" aria-label="{cards_aria}">
{cards_html}
      </section>
      <p class="empty" id="city-none" hidden>{no_match}</p>""".format(
            filter_aria=esc(t["filter_aria"]),
            search_label=esc(t["search_label"]),
            search_svg=SEARCH_SVG,
            search_placeholder=esc(t["search_placeholder"]),
            chips_aria=esc(t["chips_aria"]),
            chips_html=chips_html,
            count_all=esc(count_all),
            count_some=esc(t["count_some"].format(city=city, n="{n}", total="{total}")),
            cards_aria=esc(t["cards_aria"]),
            cards_html=cards_html,
            no_match=esc(t["no_match"]),
        )
    else:
        listings_html = """      <section class="il-city-empty">
        <h2>{empty_title}</h2>
        <p>{empty_body}</p>
      </section>""".format(
            empty_title=esc(t["empty_title"].format(city=city)),
            empty_body=esc(t["empty_body"].format(city=city)),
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
  <meta name="theme-color" content="#14503c" />
  <link rel="canonical" href="{canonical}" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="Illinois Help Network" />
  <meta property="fb:app_id" content="2166854617304068" />
  <meta property="og:locale" content="{og_locale}" />
  <meta property="og:locale:alternate" content="{og_locale_alt}" />
  <meta property="og:title" content="{title}" />
  <meta property="og:description" content="{desc}" />
  <meta property="og:url" content="{canonical}" />
  <meta property="og:image" content="{site}assets/og-preview-wide.png" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="450" />
  <meta property="og:image:alt" content="{og_alt}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{title}" />
  <meta name="twitter:description" content="{desc}" />
  <meta name="twitter:image" content="{site}assets/og-preview-wide.png" />
  <link rel="alternate" hreflang="en" href="{site}pantries/{slug}" />
  <link rel="alternate" hreflang="es" href="{site}es/pantries/{slug}" />
  <link rel="stylesheet" href="{assets}/styles.css" />
  <script src="{assets}/scroll-top.js"></script>
  <script src="{assets}/theme.js"></script>
  <script src="{assets}/lang-sync.js"></script>
</head>
<body id="top">
  <a class="skip" href="#main">{skip}</a>

  <nav class="site-nav" aria-label="{nav_label}">
    <div class="wrap">
      <a class="site-nav-mark" href="{home}"><img src="{assets}/icon-192.png" alt="Illinois Help Network" width="52" height="52" /></a>
      <button type="button" class="theme-toggle" id="theme-toggle" aria-label="Dark mode" aria-pressed="false" title="Dark mode"><svg class="theme-icon theme-icon--moon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5a8.5 8.5 0 1 0 10.7 10.7z" /></svg><svg class="theme-icon theme-icon--sun" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="4" /><path d="M12 2.5v2.2M12 19.3v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6" /></svg></button>
      <ul class="social-links site-nav-social" aria-label="{follow_aria}">
        <li><a href="{fb_url}" target="_blank" rel="noopener noreferrer" aria-label="{fb_aria}">{fb}</a></li>
        <li><a href="{yt_url}" target="_blank" rel="noopener noreferrer" aria-label="{yt_aria}">{yt}</a></li>
      </ul>
      <ul class="site-nav-links">
        <li><a href="{food_nav}" aria-current="page">{nav_food}</a></li>
        <li><a href="{resources}" aria-label="{nav_res}"><span class="nav-long">{nav_res}</span><span class="nav-short">{nav_res_short}</span></a></li>
        <li><a href="{about}">{nav_about}</a></li>
        <li><a href="{privacy}">{nav_privacy}</a></li>
      </ul>
    </div>
  </nav>

  <section class="city-band" aria-labelledby="city-label">
    <div class="wrap">
      <div class="city-bar">
        <label class="city-field" for="city-select">
          <span id="city-label">{city_label}</span>
          <select id="city-select" data-city="{city_attr}" data-lang="{lang}" data-home="{food}" data-current-label="{city_current}">
            <option value="{city_attr}" selected>{city_current}</option>
          </select>
        </label>
        <p class="city-hint">{city_hint}</p>
      </div>
    </div>
  </section>

  <header class="hero">
    <div class="wrap">
      <div class="hero-grid">
        <div>
          <p class="eyebrow">{eyebrow}</p>
          <h1>{h1_html}</h1>
          <p class="lede">{lede}</p>
          <p class="hero-note">
            <span>{footer_note}</span>
            <span>{footer_disclaimer}</span>
            <a class="hero-note-link" href="{about}">{about_link}</a>
          </p>
        </div>
        <div class="hero-aside">
          <button type="button" class="theme-toggle theme-toggle--hero" aria-label="{theme_label}" aria-pressed="false" title="{theme_label}"><svg class="theme-icon theme-icon--moon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5a8.5 8.5 0 1 0 10.7 10.7z" /></svg><svg class="theme-icon theme-icon--sun" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="4" /><path d="M12 2.5v2.2M12 19.3v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6" /></svg><span class="theme-toggle-label">{theme_label}</span></button>
          <div class="lang-switch" role="group" aria-label="{lang_label}">
            <a href="/pantries/{slug}" lang="en" hreflang="en"{en_active}>English</a>
            <a href="/es/pantries/{slug}" lang="es" hreflang="es"{es_active}>Español</a>
          </div>
          <img class="hero-mark" src="{assets}/logo.png" alt="Illinois Help Network" width="512" height="512" />
        </div>
      </div>
    </div>
  </header>

  <section class="live-bar" aria-labelledby="live-title">
    <div class="wrap">
      <div class="live-head">
        <h2 id="live-title">
          <span class="pulse" aria-hidden="true"></span>
          <span>{live_title}</span>
        </h2>
        <div class="live-meta">
          <p class="clock" id="city-clock" data-city="{city_attr}" data-lang="{lang}">{clock_static}</p>
          <p class="live-contact">
            <span>{contact_ask}</span>
            <a class="live-contact-link" href="{contact}">{contact_link}</a>
          </p>
        </div>
      </div>
      <ul class="live-list">
        <li class="live-none">{live_note}</li>
      </ul>
    </div>
  </section>

  <main id="main" data-city="{city_attr}" data-lang="{lang}">
    <div class="wrap">
      <div class="stats" id="stats">
{stats_html}
      </div>

{listings_html}

      <section class="il-city-note">
        <h2>{about_title}</h2>
        <p>{about_w}</p>
        <p>{about_verify}</p>
        <p><a href="{resources_q}">{food_search}</a></p>
        <div class="city-actions">
          <a class="btn btn-primary" href="{contact}">{suggest}</a>
        </div>
      </section>
    </div>
  </main>

  <footer class="site-footer">
    <div class="wrap">
      <p>
        <span>{footer_note}</span>
        <span>{footer_disclaimer}</span>
      </p>
      <p class="footer-social-label">{footer_follow}</p>
      <ul class="social-links social-links--footer" aria-label="{follow_aria}">
        <li><a href="{fb_url}" target="_blank" rel="noopener noreferrer" aria-label="{fb_aria}">{fb}</a></li>
        <li><a href="{yt_url}" target="_blank" rel="noopener noreferrer" aria-label="{yt_aria}">{yt}</a></li>
      </ul>
      <p class="footer-links">
        <a href="{resources}">{nav_res}</a>
        <a href="{about}">{nav_about}</a>
        <a href="{privacy}">{nav_privacy}</a>
        <a href="#top">{footer_top}</a>
      </p>
      <p class="copyright">{copyright}</p>
    </div>
  </footer>

  <script src="{assets}/city-page.js"></script>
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
        og_locale="en_US" if lang == "en" else "es_ES",
        og_locale_alt="es_ES" if lang == "en" else "en_US",
        og_alt=esc("Illinois Help Network — food pantries and community resources in Illinois" if lang == "en" else "Illinois Help Network — despensas de comida y recursos comunitarios en Illinois"),
        skip=t["skip"],
        nav_label=t["nav_label"],
        nav_food=t["nav_food"],
        nav_res=t["nav_res"],
        nav_res_short=t["nav_res_short"],
        nav_about=t["nav_about"],
        nav_privacy=t["nav_privacy"],
        lang_label=t["lang_label"],
        theme_label=esc(t["theme_label"]),
        follow_aria=t["follow_aria"],
        fb_aria=t["fb_aria"],
        yt_aria=t["yt_aria"],
        fb_url=FB_URL,
        yt_url=YT_URL,
        fb=FB_SVG,
        yt=YT_SVG,
        home=p["home"],
        food=p["food"],
        food_nav=p["food_nav"],
        resources=p["resources"],
        resources_q=p["resources_q"],
        about=p["about"],
        privacy=p["privacy"],
        contact=p["contact"],
        en_active=en_active,
        es_active=es_active,
        eyebrow=esc(t["eyebrow"].format(city=city)),
        h1_html=t["h1_html"],
        lede=esc(lede),
        live_title=esc(t["live_title"]),
        city_attr=city,
        clock_static=esc(t["clock_static"]),
        contact_ask=esc(t["contact_ask"]),
        contact_link=esc(t["contact_link"]),
        live_note=t["live_note"].format(city=city),
        city_label=esc(t["city_label"]),
        city_current=esc(t["city_current"].format(city=city)),
        city_hint=esc(t["city_hint"].format(city=city)),
        stats_html=stats_html,
        listings_html=listings_html,
        about_title=esc(t["about_title"]),
        about_w=about_w,
        about_verify=esc(t["about_verify"]),
        food_search=esc(t["food_search"]),
        suggest=esc(t["suggest"].format(city=city)),
        about_link=esc(t["about_link"]),
        footer_note=esc(t["footer_note"]),
        footer_disclaimer=esc(t["footer_disclaimer"]),
        footer_follow=esc(t["footer_follow"]),
        footer_top=esc(t["footer_top"]),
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
