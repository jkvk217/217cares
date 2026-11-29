"""Build the installable-app icons and the QR codes used by the poster and share pages.

Run after changing the logo or the site address:  python3 tools/make_assets.py
"""
import json
import os

import segno
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://food-pantries-of-springfield-x4t7p1.freebuff.site/"
CREAM = (250, 247, 240)

LOGO = os.path.join(ROOT, "assets", "logo.png")
DATA = os.path.join(ROOT, "data", "pantries.json")


def rounded(img, radius_ratio=0.22):
    """Give the logo the rounded-square app-icon shape on a cream card."""
    size = img.size[0]
    radius = int(size * radius_ratio)
    mask = Image.new("L", (size, size), 0)
    from PIL import ImageDraw

    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    card = Image.new("RGB", (size, size), CREAM)
    card.paste(img, (0, 0), mask)
    return card


def make_icons():
    logo = Image.open(LOGO).convert("RGB")
    icon = rounded(logo.resize((512, 512), Image.LANCZOS))
    icon.save(os.path.join(ROOT, "assets", "icon-512.png"))
    icon.resize((192, 192), Image.LANCZOS).save(os.path.join(ROOT, "assets", "icon-192.png"))

    # Maskable icons need breathing room: everything important inside the middle 80%.
    safe = rounded(logo.resize((410, 410), Image.LANCZOS))
    canvas = Image.new("RGB", (512, 512), CREAM)
    canvas.paste(safe, ((512 - 410) // 2, (512 - 410) // 2))
    canvas.save(os.path.join(ROOT, "assets", "icon-maskable-512.png"))
    print("icons: icon-192.png, icon-512.png, icon-maskable-512.png")


def save_qr(url, path, scale=10):
    qr = segno.make(url, error="m")
    qr.save(path, scale=scale, border=2, dark="#14503c", light="#ffffff")


def make_qr():
    save_qr(SITE, os.path.join(ROOT, "assets", "qr-site.png"), scale=8)

    out = os.path.join(ROOT, "qr")
    os.makedirs(out, exist_ok=True)
    pantries = json.load(open(DATA, encoding="utf-8"))["pantries"]
    for p in pantries:
        save_qr(SITE + "#" + p["id"], os.path.join(out, p["id"] + ".png"), scale=6)
    print("qr: assets/qr-site.png + %d pantry codes" % len(pantries))


if __name__ == "__main__":
    make_icons()
    make_qr()
