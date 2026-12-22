"""Merge and check the Community Resources data.

Source files live in data/resources/:
    meta.json            page wording, report email, area ZIP lists
    categories.json      the 25 resource categories
    emergency.json       emergency phone lines shown at the top of /resources
    phrases.json         plain-language search phrases mapped to categories and IDs
    sangamon/*.json      local Springfield / Sangamon County listings
    statewide/*.json     Illinois-wide listings
    national/*.json      nationwide listings

This script checks the files and writes one file for the website: data/resources.json.
Run it after any change, then run tools/build.py:

    py -3 tools/build_resources.py
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "resources")
OUT = os.path.join(ROOT, "data", "resources.json")

SCOPES = ["local", "statewide", "national"]
COSTS = ["free", "low-cost", "unknown"]
METHODS = ["in-person", "phone", "online"]
REQUIRED = ["id", "name", "categories", "description", "descriptionEs", "scope",
            "zipsKey", "cost", "emergency", "methods", "sourceUrl", "verified"]
OPTIONAL_TEXT = ["phone", "phoneNote", "email", "website", "address", "area",
                 "hours", "eligibility", "access", "accessibility", "costNote"]
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def main():
    errors = []
    meta_file = load(os.path.join(SRC, "meta.json"))
    meta = meta_file["meta"]
    areas = meta_file["areas"]
    categories = load(os.path.join(SRC, "categories.json"))
    emergency = load(os.path.join(SRC, "emergency.json"))
    phrases = load(os.path.join(SRC, "phrases.json"))

    cat_ids = [c["id"] for c in categories]
    if len(cat_ids) != len(set(cat_ids)):
        errors.append("categories.json: duplicate category id")
    cat_set = set(cat_ids)

    resources = []
    seen_ids = {}
    seen_names = {}
    folders = sorted(
        d for d in os.listdir(SRC) if os.path.isdir(os.path.join(SRC, d))
    )
    for folder in folders:
        path = os.path.join(SRC, folder)
        for name in sorted(os.listdir(path)):
            if not name.endswith(".json"):
                continue
            items = load(os.path.join(path, name))
            if not isinstance(items, list):
                errors.append("%s/%s: expected a JSON list" % (folder, name))
                continue
            for item in items:
                item["_file"] = "%s/%s" % (folder, name)
                resources.append(item)

    for r in resources:
        where = r.get("_file", "?") + ":" + str(r.get("id", "?"))
        for field in REQUIRED:
            if field not in r:
                errors.append("%s: missing field %s" % (where, field))
        rid = r.get("id", "")
        if not ID_RE.match(rid):
            errors.append("%s: id must be lowercase words separated by hyphens" % where)
        if rid in seen_ids:
            errors.append("%s: duplicate id (also in %s)" % (where, seen_ids[rid]))
        seen_ids[rid] = r["_file"]
        nname = norm(r.get("name", ""))
        if nname in seen_names:
            errors.append("%s: duplicate name (also in %s)" % (where, seen_names[nname]))
        seen_names[nname] = r["_file"]
        if r.get("scope") not in SCOPES:
            errors.append("%s: bad scope %r" % (where, r.get("scope")))
        else:
            folder = r["_file"].split("/")[0]
            expected = folder if folder in ("statewide", "national") else "local"
            if r.get("scope") != expected:
                errors.append("%s: scope %s does not match folder %s" % (where, r.get("scope"), folder))
        if r.get("zipsKey") not in areas:
            errors.append("%s: unknown zipsKey %r" % (where, r.get("zipsKey")))
        if r.get("cost") not in COSTS:
            errors.append("%s: bad cost %r" % (where, r.get("cost")))
        if not r.get("categories"):
            errors.append("%s: needs at least one category" % where)
        for c in r.get("categories", []):
            if c not in cat_set:
                errors.append("%s: unknown category %r" % (where, c))
        if len(set(r.get("categories", []))) != len(r.get("categories", [])):
            errors.append("%s: repeated category" % where)
        for m in r.get("methods", []):
            if m not in METHODS:
                errors.append("%s: bad method %r" % (where, m))
        if not isinstance(r.get("emergency"), bool):
            errors.append("%s: emergency must be true or false" % where)
        if r.get("verified") and not DATE_RE.match(r["verified"]):
            errors.append("%s: verified must be YYYY-MM-DD" % where)
        for field in ("sourceUrl", "website"):
            val = r.get(field)
            if val and not str(val).startswith("https://"):
                errors.append("%s: %s must start with https://" % (where, field))
        if r.get("phone") and not re.match(r"^[0-9+][0-9 -]*$", r["phone"]):
            errors.append("%s: phone looks odd: %r" % (where, r["phone"]))
        for k in list(r.keys()):
            if k != "_file" and k not in REQUIRED and k not in OPTIONAL_TEXT and k != "sensitive":
                errors.append("%s: unknown field %r" % (where, k))

    for p in phrases:
        if not p.get("phrases"):
            errors.append("phrases.json: entry without phrases")
        for c in p.get("categories", []):
            if c not in cat_set:
                errors.append("phrases.json: unknown category %r" % c)
        for rid in p.get("ids", []):
            if rid not in seen_ids:
                errors.append("phrases.json: unknown resource id %r" % rid)

    if errors:
        for e in errors:
            print("ERROR " + e)
        print("%d problem(s). data/resources.json was not written." % len(errors))
        sys.exit(1)

    for r in resources:
        r.pop("_file", None)
    resources.sort(key=lambda r: (SCOPES.index(r["scope"]), r["name"].lower()))

    out = {
        "meta": meta,
        "areas": areas,
        "categories": categories,
        "emergency": emergency,
        "phrases": phrases,
        "resources": resources,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    counts = dict((s, sum(1 for r in resources if r["scope"] == s)) for s in SCOPES)
    missing = {}
    for field in ["phone", "email", "website", "address", "hours", "eligibility",
                  "costNote", "access", "accessibility"]:
        missing[field] = sum(1 for r in resources if not r.get(field))
    unused = [c for c in cat_ids if not any(c in r["categories"] for r in resources)]
    print("resources: %d (local %d, statewide %d, national %d)" % (
        len(resources), counts["local"], counts["statewide"], counts["national"]))
    print("categories: %d (unused: %s)" % (len(categories), ", ".join(unused) if unused else "none"))
    print("emergency lines: %d, phrase groups: %d" % (len(emergency), len(phrases)))
    print("blank fields (shown as 'Contact provider for details'): " +
          ", ".join("%s %d" % (k, v) for k, v in missing.items() if v))
    print("wrote data/resources.json")


if __name__ == "__main__":
    main()
