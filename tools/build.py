"""Assemble the deploy folder.

Copies the public files into dist/ and injects the structured data into the page,
because crawlers expect the JSON-LD inside the HTML rather than in a side file.

    python3 tools/build.py
"""
import json
import os
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
COPY = ["assets", "data", "cal", "qr", "p", "pantries", "resources", "es"]
FILES = [
    "index.html",
    "food.html",
    "about.html",
    "privacy.html",
    "resources.html",
    "poster.html",
    "manifest.webmanifest",
    "service-worker.js",
    "sitemap.xml",
    "robots.txt",
]

# The EmailJS scripts are linked with ?v=<build>, so a cached page asks for a new
# URL after a release. These pages must agree with the service worker's shell.
PAGES = ["food.html", "resources.html", "about.html", "privacy.html", "es/about.html", "es/privacy.html"]
VERSIONED = ["assets/emailjs-config.js", "assets/report-send.js"]


def check_versions():
    """Fail the build when the page links and the service worker disagree."""
    with open(os.path.join(ROOT, "service-worker.js"), encoding="utf-8") as fh:
        sw = fh.read()
    match = re.search(r'var VERSION = "217cares-v(\d+)"', sw)
    if not match:
        raise SystemExit("service-worker.js: no 217cares-vN VERSION line")
    build = match.group(1)
    if '?v=" + BUILD' not in sw:
        raise SystemExit("service-worker.js: SHELL does not version the EmailJS scripts")
    for page in PAGES:
        path = os.path.join(ROOT, page)
        with open(path, encoding="utf-8") as fh:
            html = fh.read()
        for asset in VERSIONED:
            if "%s?v=%s" % (asset, build) not in html:
                raise SystemExit("%s should load %s?v=%s" % (page, asset, build))


def main():
    check_versions()
    # Start from an empty folder: a deploy must never carry content that has been
    # removed from source (an old qr/ folder, for example). Windows can hold a
    # handle on a just-written file, so a failed cleanup must not stop the build,
    # and the copies below overwrite in place if anything survives.
    shutil.rmtree(DIST, ignore_errors=True)
    os.makedirs(DIST, exist_ok=True)
    for name in COPY:
        shutil.copytree(os.path.join(ROOT, name), os.path.join(DIST, name), dirs_exist_ok=True)
    for name in FILES:
        shutil.copy2(os.path.join(ROOT, name), os.path.join(DIST, name))

    with open(os.path.join(ROOT, "data", "schema.jsonld"), encoding="utf-8") as fh:
        schema = fh.read()

    page_path = os.path.join(DIST, "food.html")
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
        raise SystemExit("food.html is missing the <!-- SCHEMA --> marker")

    total = 0
    for base, _dirs, files in os.walk(DIST):
        total += sum(os.path.getsize(os.path.join(base, f)) for f in files)
    print("dist built: %d files, %.1f MB" % (
        sum(len(f) for _b, _d, f in os.walk(DIST)), total / 1048576.0))


if __name__ == "__main__":
    main()
