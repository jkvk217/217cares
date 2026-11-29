"""Assemble the deploy folder.

Copies the public files into dist/ and injects the structured data into the page,
because crawlers expect the JSON-LD inside the HTML rather than in a side file.

    python3 tools/build.py
"""
import json
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
COPY = ["assets", "data", "cal", "qr", "p"]
FILES = [
    "index.html",
    "about.html",
    "privacy.html",
    "poster.html",
    "manifest.webmanifest",
    "service-worker.js",
    "sitemap.xml",
    "robots.txt",
]


def main():
    # Windows can hold a handle on a just-written file, so never fail on cleanup:
    # overwrite in place instead of insisting on an empty folder.
    if not os.path.isdir(DIST):
        os.makedirs(DIST)
    for name in COPY:
        shutil.copytree(os.path.join(ROOT, name), os.path.join(DIST, name), dirs_exist_ok=True)
    for name in FILES:
        shutil.copy2(os.path.join(ROOT, name), os.path.join(DIST, name))

    with open(os.path.join(ROOT, "data", "schema.jsonld"), encoding="utf-8") as fh:
        schema = fh.read()

    page_path = os.path.join(DIST, "index.html")
    with open(page_path, encoding="utf-8") as fh:
        html = fh.read()
    marker = "<!-- SCHEMA -->"
    if marker in html:
        html = html.replace(
            marker, '<script type="application/ld+json">\n' + schema + "\n</script>"
        )
        with open(page_path, "w", encoding="utf-8") as fh:
            fh.write(html)
    else:
        raise SystemExit("index.html is missing the <!-- SCHEMA --> marker")

    total = 0
    for base, _dirs, files in os.walk(DIST):
        total += sum(os.path.getsize(os.path.join(base, f)) for f in files)
    print("dist built: %d files, %.1f MB" % (
        sum(len(f) for _b, _d, f in os.walk(DIST)), total / 1048576.0))


if __name__ == "__main__":
    main()
