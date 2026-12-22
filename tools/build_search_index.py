"""Build the home page search index (data/search-index.json).

The home page has one search box that looks through every listing the site
publishes:

  food     data/pantries.json     Springfield live directory ("open now")
           data/il_pantries.json  211 Illinois pantry listings, 121 cities
  support  data/resources.json    Springfield & Sangamon community resources
           data/il-resources/*.json  community resources on the 120 city pages

Run it before tools/build.py:

    python3 tools/build_search_index.py

Each item in the output has short keys to keep the file small:

  k  kind ("food" or "support")
  n  name shown in the results
  p  place shown after the name ("" for multi-city items: see s and c)
  u  target URL relative to the site root (assets/home-search.js adds the
     /es/ path or ?lang=es for the Spanish home page)
  d  normalized search text (lowercase, no accents, letters and digits only)
  c  city page slugs that list this resource (multi-city community resources)
  i  resource id, for the #resource-<id> anchor on a city resources page
  s  scope ("local", "regional", "statewide", "national") for multi-city items

A multi-city resource appears on several city resources pages. The browser
picks the reader's chosen city from that list when it can, so the link opens
the resource on a page that lists it.
"""
import datetime
import glob
import json
import os
import re
import sys
import unicodedata
from urllib.parse import quote, quote_plus

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "search-index.json")

DESC_LIMIT = 320


def city_slug(name):
    """Same slug rule as citySlug() in assets/app.js and city-page.js."""
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"['.]", "", str(name).lower())).strip("-")


def norm(value):
    """Lowercase, drop accents, and keep only letters, digits and single spaces."""
    text = unicodedata.normalize("NFKD", str(value or "").lower())
    out = []
    for ch in text:
        if unicodedata.combining(ch):
            continue
        out.append(ch if (("a" <= ch <= "z") or ("0" <= ch <= "9")) else " ")
    return " ".join("".join(out).split())


def stem(word):
    """Fold -ies to -y so "pantry" and "pantries" match each other."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    return word


def hay(*values):
    """Search text with repeated words removed, so the index stays small."""
    seen = set()
    words = []
    for word in norm(" ".join(x for x in values if x)).split():
        word = stem(word)
        if word not in seen:
            seen.add(word)
            words.append(word)
    return " ".join(words)


def text_of(value, limit=None):
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        text = "; ".join(str(x).strip() for x in value if str(x).strip())
    else:
        text = str(value).strip()
    if limit and len(text) > limit:
        text = text[:limit]
    return text


def read_json(*parts):
    path = os.path.join(DATA, *parts)
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main():
    leftover = sorted(glob.glob(os.path.join(DATA, "*.json")))
    if not any(p.endswith("pantries.json") for p in leftover):
        sys.exit("data/pantries.json is missing")

    cats = {}
    for c in read_json("resources", "categories.json"):
        cats[c["id"]] = c

    items = []

    # ---- 1. Springfield live food pantries (food#<id>) --------------------
    pantries = read_json("pantries.json").get("pantries", [])
    for p in pantries:
        pid = text_of(p.get("id"))
        name = text_of(p.get("name"))
        if not pid or not name:
            continue
        words = []
        for offer in p.get("offers") or []:
            if offer == "meal":
                words.append("free meal hot meal free food comida gratis comida caliente")
            elif offer == "pantry":
                words.append("food pantry groceries despensa de comida alimentos")
            else:
                words.append(str(offer).replace("_", " "))
        services = " ".join(text_of(s.get("title")) for s in (p.get("services") or []))
        items.append({
            "k": "food",
            "n": name,
            "p": "Springfield",
            "u": "food#" + quote(pid, safe="-"),
            "d": hay(name, p.get("address"), p.get("phone"),
                     text_of(p.get("notes")), text_of(p.get("notesEs")),
                     services, text_of(p.get("extras")), text_of(p.get("access")),
                     "Springfield Illinois food pantry meal", " ".join(words)),
        })

    # ---- 2. 211 Illinois pantry listings, every city -----------------------
    dataset = read_json("il_pantries.json")
    munis = dataset.get("municipalities") or []
    slug_to_name = {}
    for m in munis:
        cname = text_of(m.get("name"))
        if not cname:
            continue
        slug = city_slug(cname)
        slug_to_name[slug] = cname
        for rec in m.get("records") or []:
            name = text_of(rec.get("name"))
            if not name:
                continue
            stype = text_of(rec.get("service_type")).lower().replace("_", " ")
            items.append({
                "k": "food",
                "n": name,
                "p": cname,
                "u": "pantries/%s?q=%s" % (slug, quote_plus(name)),
                "d": hay(name, rec.get("address"), cname, "Illinois", rec.get("phone"),
                         stype, text_of(rec.get("services")), text_of(rec.get("hours")),
                         "food pantry free meal groceries despensa de comida comida gratis"),
            })

    # ---- 3. Springfield & Sangamon community resources ---------------------
    sp = read_json("resources.json")
    for r in sp.get("resources", []):
        rid = text_of(r.get("id"))
        name = text_of(r.get("name"))
        if not rid or not name:
            continue
        scope = r.get("scope") or "local"
        place = "Springfield"
        if scope == "statewide":
            place = "Statewide"
        elif scope == "national":
            place = "Nationwide"
        cat_names = []
        for cid in r.get("categories") or []:
            c = cats.get(cid)
            if c:
                cat_names.append(c.get("en", ""))
                cat_names.append(c.get("es", ""))
            else:
                cat_names.append(str(cid).replace("-", " "))
        items.append({
            "k": "support",
            "n": name,
            "p": place,
            "u": "resources#resource-" + quote(rid, safe="-"),
            "d": hay(name, text_of(r.get("description"), DESC_LIMIT),
                     text_of(r.get("descriptionEs"), DESC_LIMIT), " ".join(cat_names),
                     text_of(r.get("area"), 160), r.get("address"), r.get("phone"),
                     text_of(r.get("eligibility"), 200), text_of(r.get("hours"), 160),
                     "Springfield Illinois community resource support"),
        })

    # ---- 4. City resources pages (data/il-resources/<slug>.json) -----------
    by_id = {}
    order = []
    for path in sorted(glob.glob(os.path.join(DATA, "il-resources", "*.json"))):
        slug = os.path.basename(path)[:-5]
        cname = slug_to_name.get(slug)
        if not cname:
            continue
        with open(path, encoding="utf-8") as fh:
            city_data = json.load(fh)
        for r in city_data.get("resources", []):
            rid = text_of(r.get("id"))
            if not rid:
                continue
            entry = by_id.get(rid)
            if entry is None:
                entry = {"r": r, "cities": []}
                by_id[rid] = entry
                order.append(rid)
            if slug not in entry["cities"]:
                entry["cities"].append(slug)

    for rid in order:
        entry = by_id[rid]
        r = entry["r"]
        name = text_of(r.get("name"))
        if not name:
            continue
        cities = entry["cities"]
        address = text_of(r.get("address")).lower()
        if len(cities) > 1 and address:
            # Put the city named in the address first, so the link falls back to
            # the resource's own town when the reader has no city selected.
            def city_key(slug):
                cname = slug_to_name.get(slug, slug).lower()
                return (0 if cname and cname in address else 1, -len(cname), cname)
            cities = sorted(cities, key=city_key)
        scope = r.get("scope") or "local"
        cat_names = []
        for cid in r.get("categories") or []:
            c = cats.get(cid)
            if c:
                cat_names.append(c.get("en", ""))
                cat_names.append(c.get("es", ""))
            else:
                cat_names.append(str(cid).replace("-", " "))
        # Statewide and national resources serve every city, so listing all 120
        # city names would bloat the index (and match every town search).
        city_names = ""
        if scope not in ("statewide", "national") and len(cities) <= 8:
            city_names = " ".join(slug_to_name.get(s, s) for s in cities)
        item = {
            "k": "support",
            "n": name,
            "p": "",
            "u": "",
            "d": hay(name, text_of(r.get("description"), DESC_LIMIT), " ".join(cat_names),
                     text_of(r.get("area"), 160), r.get("address"), r.get("phone"),
                     text_of(r.get("eligibility"), 200), text_of(r.get("hours"), 160),
                     city_names, "Illinois community resource support"),
        }
        if len(cities) == 1:
            item["p"] = slug_to_name.get(cities[0], cities[0])
            item["u"] = "resources/%s#resource-%s" % (cities[0], quote(rid, safe="-"))
        else:
            item["c"] = cities
            item["i"] = rid
            item["s"] = scope
        items.append(item)

    items.sort(key=lambda it: (it["k"], it["n"].lower(), it.get("u", ""), it.get("i", "")))

    places = {slug: slug_to_name[slug] for slug in sorted(slug_to_name)}

    out = {
        "v": 1,
        "built": datetime.date.today().isoformat(),
        "places": places,
        "items": items,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    size = os.path.getsize(OUT) / 1024.0
    food = sum(1 for it in items if it["k"] == "food")
    care = sum(1 for it in items if it["k"] == "support")
    print("search index: %d items (%d food, %d support), %.0f KB -> data/search-index.json"
          % (len(items), food, care, size))


if __name__ == "__main__":
    main()
