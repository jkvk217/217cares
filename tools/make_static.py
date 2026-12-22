"""Generate the per-pantry share pages and the search-engine structured data.

Run after changing data/pantries.json (or the site address):
    python3 tools/make_static.py
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://illinoishelpnetwork.freebuff.site/"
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
FB_URL = "https://www.facebook.com/217CaresOfficial"
YT_URL = "https://www.youtube.com/@217CaresOfficial"
DAY_NAMES = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
DAY_SHORT = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


def load():
    with open(os.path.join(ROOT, "data", "pantries.json"), encoding="utf-8") as fh:
        return json.load(fh)


def fmt_time(hhmm):
    h, m = (int(x) for x in hhmm.split(":"))
    out = "%d" % (h % 12 or 12)
    if m:
        out += ":%02d" % m
    return out + ("pm" if h >= 12 else "am")


def fmt_range(service):
    if service.get("end"):
        return "%s–%s" % (fmt_time(service["start"]), fmt_time(service["end"]))
    return fmt_time(service["start"])


def ranges(days):
    uniq = sorted(days)
    runs = []
    for d in uniq:
        if runs and d == runs[-1][1] + 1:
            runs[-1][1] = d
        else:
            runs.append([d, d])
    return ", ".join(
        DAY_SHORT[a] if a == b else "%s–%s" % (DAY_SHORT[a], DAY_SHORT[b]) for a, b in runs
    )


def schedule_label(service):
    if service.get("daily"):
        return "Every day"
    if service.get("weekly"):
        return ranges(service["weekly"])
    if service.get("monthly"):
        ords = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th", -1: "Last"}
        day = DAY_NAMES[service["monthly"]["weekday"]]
        return ", ".join(
            "%s %s" % (ords.get(n, str(n)), day) for n in sorted(service["monthly"].get("nth", []))
        )
    return ""


def summary(pantry):
    """One line for link previews: what it offers and when."""
    offers = []
    if "meal" in pantry["offers"]:
        offers.append("hot meals")
    if "pantry" in pantry["offers"]:
        offers.append("groceries")
    if not offers:
        offers.append("food")
    first = sorted(pantry["services"], key=lambda s: s["start"])[0]
    return "%s at %s — %s · %s." % (
        " and ".join(offers).capitalize(),
        pantry["name"],
        schedule_label(first),
        fmt_range(first),
    )


def page(pantry, checked):
    title = "%s — food pantry hours in Springfield, IL" % pantry["name"]
    desc = summary(pantry)
    rows = "".join(
        "<tr><th>%s</th><td>%s · %s</td></tr>"
        % (schedule_label(s), s["title"], fmt_range(s))
        for s in pantry["services"]
    )
    notes = "".join("<li>%s</li>" % n for n in pantry["notes"])
    limit = ""
    if pantry.get("limitDays"):
        limit = "<p class=\"note\">Visit limit: once every %d days.</p>" % pantry["limitDays"]
    idr = pantry.get("idRequired")
    id_line = {
        "no": "<p class=\"note ok\">No ID required.</p>",
        "yes": "<p class=\"note\">ID required.</p>",
        "maybe": "<p class=\"note\">ID may be required — call ahead.</p>",
    }.get(idr, "")

    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{title}</title>
<meta name="description" content="{desc}" />
<link rel="canonical" href="{site}food#{pid}" />
<meta property="og:type" content="website" />
<meta property="og:site_name" content="Illinois Help Network — Food Pantries of Springfield" />
<meta property="fb:app_id" content="2166854617304068" />
<meta property="og:title" content="{name} — {hours}" />
<meta property="og:description" content="{desc}" />
<meta property="og:url" content="{site}food#{pid}" />
<meta property="og:image" content="{site}assets/og-preview-wide.png" />
<meta property="og:image:width" content="1200" />
<meta property="og:image:height" content="450" />
<meta property="og:locale" content="en_US" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="{name} — {hours}" />
<meta name="twitter:description" content="{desc}" />
<meta name="twitter:image" content="{site}assets/og-preview-wide.png" />
<link rel="icon" href="../assets/favicon-32.png" sizes="32x32" />
<style>
  :root {{ --ink:#16241d; --muted:#5c6b62; --green:#14503c; --cream:#faf7f0; --line:#ddd6c6; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--cream); color:var(--ink);
    font-family:system-ui,-apple-system,"Segoe UI",sans-serif; line-height:1.5; }}
  .wrap {{ max-width:560px; margin:0 auto; padding:26px 20px 44px; }}
  .brand {{ display:flex; align-items:center; gap:10px; margin-bottom:22px; }}
  .brand img {{ width:44px; height:44px; border-radius:11px; }}
  .brand span {{ font-size:12px; letter-spacing:.14em; text-transform:uppercase; color:var(--muted); }}
  h1 {{ font-family:Georgia,serif; font-size:30px; line-height:1.15; margin:0 0 6px; }}
  .addr {{ color:var(--muted); margin:0 0 18px; }}
  .addr a.tel {{ color:var(--green); font-weight:600; text-decoration:none;
    border-bottom:1px solid rgba(20,80,60,.28); }}
  table {{ width:100%; border-collapse:collapse; margin:0 0 16px; }}
  th {{ text-align:left; font-weight:600; color:var(--green); padding:8px 0; width:42%;
    border-bottom:1px solid var(--line); vertical-align:top; }}
  td {{ padding:8px 0; border-bottom:1px solid var(--line); }}
  ul {{ margin:0 0 16px; padding-left:20px; }}
  li {{ margin-bottom:6px; }}
  .note {{ margin:0 0 10px; font-size:14px; color:#8a4b12; }}
  .note.ok {{ color:var(--green); }}
  .cta {{ display:inline-block; background:var(--green); color:#fff; text-decoration:none;
    padding:14px 22px; border-radius:10px; font-weight:700; margin-top:6px; }}
  footer {{ margin-top:26px; font-size:12px; color:var(--muted); }}
  footer strong {{ font-weight:600; }}
  footer .disclaimer {{ white-space:nowrap; font-size:min(11.5px, calc(100vw / 47 - 1px)); }}
  footer .foot-links {{ margin:8px 0 0; }}
  footer .foot-links a {{ color:var(--green); font-weight:600; text-decoration:underline;
    text-underline-offset:2px; }}
  footer .foot-links span {{ color:var(--muted); margin:0 6px; }}
  footer .copy {{ margin:32px 0 0; font-size:11.5px; font-style:italic; text-align:center; color:#6d766d; }}
  .nav {{ display:flex; flex-wrap:wrap; align-items:center; gap:8px 16px; margin-bottom:18px;
    font-size:13px; font-weight:600; }}
  .nav > a {{ color:var(--green); text-decoration:none; padding-bottom:2px;
    border-bottom:1px solid rgba(20,80,60,.28); }}
  .nav > a:hover {{ border-bottom-color:var(--green); }}
  .social {{ display:inline-flex; align-items:center; gap:6px; margin-left:auto; }}
  .social a {{ display:inline-flex; align-items:center; justify-content:center; width:40px; height:40px;
    background:#fff; border:1px solid var(--line); border-radius:50%; }}
  .social svg {{ display:block; width:22px; height:22px; }}
  .social-foot {{ margin:16px auto 0; }}
</style>
</head>
<body>
<div class="wrap">
  <nav class="nav" aria-label="Site">
    <a href="../food">Food Resources</a>
    <a href="../resources">Resources</a>
    <a href="../about">About</a>
    <a href="../privacy">Privacy</a>
    <span class="social">
      <a href="{fb_url}" target="_blank" rel="noopener noreferrer" aria-label="Follow Illinois Help Network on Facebook">{fb}</a>
      <a href="{yt_url}" target="_blank" rel="noopener noreferrer" aria-label="Follow Illinois Help Network on YouTube">{yt}</a>
    </span>
  </nav>
  <div class="brand">
    <img src="../assets/icon-192.png" alt="" />
    <span><strong>Illinois Help Network</strong> · Springfield, Illinois</span>
  </div>
  <h1>{name}</h1>
  <p class="addr">{address}{phone_html}</p>
  <table>
    <tbody>{rows}</tbody>
  </table>
  {limit}{id_line}
  <ul>{notes}</ul>
  <a class="cta" href="../food#{pid}">See this pantry and what's open now →</a>
  <footer>
    <p class="disclaimer"><strong>Hours and rules may change without notice — check with the pantry before you make the trip.</strong></p>
    <p class="disclaimer"><strong>This page is unofficial and not run by any of the organizations listed.</strong></p>
    <p class="foot-links">
      <a href="../resources">Community Resources</a><span aria-hidden="true"> · </span><a href="../about">About</a><span aria-hidden="true"> · </span><a href="../privacy">Privacy</a>
    </p>
    <div class="social social-foot">
      <a href="{fb_url}" target="_blank" rel="noopener noreferrer" aria-label="Follow Illinois Help Network on Facebook">{fb}</a>
      <a href="{yt_url}" target="_blank" rel="noopener noreferrer" aria-label="Follow Illinois Help Network on YouTube">{yt}</a>
    </div>
    <p>Hours checked {checked}. Something wrong? Email 217cares@gmail.com.</p>
    <p class="copy">© 2026 Illinois Help Network. An independently maintained community resource directory. Not affiliated with any government agency or registered nonprofit organization.</p>
  </footer>
</div>
</body>
</html>
""".format(
        title=title,
        desc=desc,
        site=SITE,
        pid=pantry["id"],
        name=pantry["name"],
        hours="%s %s" % (
            schedule_label(pantry["services"][0]),
            fmt_range(pantry["services"][0]),
        ),
        address=pantry["address"],
        phone_html=(
            '<br /><a class="tel" href="tel:%s">Call %s</a>'
            % (re.sub(r"[^0-9+]", "", pantry["phone"]), pantry["phone"])
        ) if pantry.get("phone") else "",
        rows=rows,
        limit=limit,
        id_line=id_line,
        notes=notes,
        checked=checked,
        fb=FB_SVG,
        yt=YT_SVG,
        fb_url=FB_URL,
        yt_url=YT_URL,
    )


def structured_data(pantries, checked):
    items = []
    for p in pantries:
        specs = []
        for s in p["services"]:
            spec = {"@type": "OpeningHoursSpecification", "opens": s["start"], "closes": s.get("end", s["start"])}
            if s.get("daily"):
                spec["dayOfWeek"] = DAY_NAMES
            elif s.get("weekly"):
                spec["dayOfWeek"] = [DAY_NAMES[d] for d in s["weekly"]]
            else:
                continue  # "2nd Saturday" style rules do not fit this vocabulary
            specs.append(spec)
        entry = {
            "@type": "FoodEstablishment",
            "name": p["name"],
            **({"telephone": p["phone"]} if p.get("phone") else {}),
            "address": {
                "@type": "PostalAddress",
                "streetAddress": p["address"].split(",")[0],
                "addressLocality": "Springfield",
                "addressRegion": "IL",
                "addressCountry": "US",
            },
            "url": "%sfood#%s" % (SITE, p["id"]),
            "description": summary(p),
        }
        if "geo" not in p and isinstance(p.get("lat"), (int, float)):
            entry["geo"] = {"@type": "GeoCoordinates", "latitude": p["lat"], "longitude": p["lng"]}
        if specs:
            entry["openingHoursSpecification"] = specs
        items.append(entry)

    return {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": "Food pantries and free meals in Springfield, Illinois",
        "description": "Every pantry, hot meal, and food giveaway in Springfield, Illinois. Hours checked %s."
        % checked,
        "url": SITE,
        "numberOfItems": len(items),
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "item": item} for i, item in enumerate(items)
        ],
    }


def main():
    data = load()
    checked = data["source"].get("checked") or data["source"].get("extracted")
    out = os.path.join(ROOT, "p")
    os.makedirs(out, exist_ok=True)
    for pantry in data["pantries"]:
        with open(os.path.join(out, pantry["id"] + ".html"), "w", encoding="utf-8") as fh:
            fh.write(page(pantry, checked))

    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
               "  <url><loc>%s</loc></url>" % SITE,
               "  <url><loc>%sfood</loc></url>" % SITE,
               "  <url><loc>%ses/</loc></url>" % SITE,
               "  <url><loc>%sabout</loc></url>" % SITE,
               "  <url><loc>%sprivacy</loc></url>" % SITE,
               "  <url><loc>%sresources</loc></url>" % SITE,
               "  <url><loc>%ses/about</loc></url>" % SITE,
               "  <url><loc>%ses/privacy</loc></url>" % SITE]
    for pantry in data["pantries"]:
        sitemap.append("  <url><loc>%sp/%s</loc></url>" % (SITE, pantry["id"]))
    il_path = os.path.join(ROOT, "data", "il_pantries.json")
    if os.path.exists(il_path):
        with open(il_path, encoding="utf-8") as fh:
            il_data = json.load(fh)
        slugs = [
            re.sub(r"[^a-z0-9]+", "-", re.sub(r"['.]", "", m["name"].lower())).strip("-")
            for m in il_data.get("municipalities", [])
        ]
        for slug in slugs:
            sitemap.append("  <url><loc>%spantries/%s</loc></url>" % (SITE, slug))
        for slug in slugs:
            sitemap.append("  <url><loc>%ses/pantries/%s</loc></url>" % (SITE, slug))
        for slug in slugs:
            if slug != "springfield":
                sitemap.append("  <url><loc>%sresources/%s</loc></url>" % (SITE, slug))
    sitemap.append("</urlset>")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(sitemap) + "\n")

    schema = structured_data(data["pantries"], checked)
    with open(os.path.join(ROOT, "data", "schema.jsonld"), "w", encoding="utf-8") as fh:
        json.dump(schema, fh, ensure_ascii=False, indent=2)

    print("pages: p/*.html (%d), sitemap.xml, data/schema.jsonld" % len(data["pantries"]))


if __name__ == "__main__":
    main()
