"""Make a compact link-preview banner from assets/og-preview.png.

The white 1200x630 image is cropped to its content and placed, centred, on a
1200x450 white canvas. The content stays inside the centre 1.91:1 area that
Facebook shows for link previews.

Run:  py -3.15-64 tools/make_og_preview.py
"""
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "og-preview.png")
OUT = os.path.join(ROOT, "assets", "og-preview-wide.png")

WIDTH, HEIGHT = 1200, 450
CONTENT_WIDTH = 760
BAR_COLOR = (20, 80, 60)
BAR_HEIGHT = 14


def main():
    src = Image.open(SRC).convert("RGB")
    w, h = src.size
    px = src.load()

    # Find the top of the full-width green bar at the bottom.
    bar_top = h
    while bar_top > 0 and all(px[x, bar_top - 1] == BAR_COLOR for x in range(w)):
        bar_top -= 1

    # Bounding box of all content above the bar.
    left, top, right, bottom = w, bar_top, 0, 0
    for y in range(bar_top):
        for x in range(w):
            if px[x, y] != (255, 255, 255):
                left = min(left, x)
                right = max(right, x + 1)
                top = min(top, y)
                bottom = max(bottom, y + 1)

    block = src.crop((left, top, right, bottom))
    scale = CONTENT_WIDTH / block.width
    block = block.resize((CONTENT_WIDTH, round(block.height * scale)), Image.LANCZOS)

    canvas = Image.new("RGB", (WIDTH, HEIGHT), (255, 255, 255))
    x = (WIDTH - block.width) // 2
    usable = HEIGHT - BAR_HEIGHT
    y = (usable - block.height) // 2
    canvas.paste(block, (x, y))
    canvas.paste(Image.new("RGB", (WIDTH, BAR_HEIGHT), BAR_COLOR), (0, HEIGHT - BAR_HEIGHT))
    canvas.save(OUT)
    print("og-preview-wide.png: %dx%d, content at x=%d..%d y=%d..%d" %
          (WIDTH, HEIGHT, x, x + block.width, y, y + block.height))


if __name__ == "__main__":
    main()
