"""Build launcher icons (legacy + adaptive) from the supplied Illinois Help Network logo."""
import os
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", ".cloud-attachments",
                   "3aed1d19814410f888600c49756433ad41eccfe5f7b5fb5ef72cc4c4dcec507a.webp")

DENSITIES = [("mdpi", 1.0), ("hdpi", 1.5), ("xhdpi", 2.0), ("xxhdpi", 3.0), ("xxxhdpi", 4.0)]

logo = Image.open(SRC).convert("RGB")
corner = logo.getpixel((2, 2))
print("source:", logo.size, "corner pixel:", corner)

hex_color = "#%02X%02X%02X" % corner
values_dir = os.path.join(HERE, "res", "values")
os.makedirs(values_dir, exist_ok=True)
with open(os.path.join(values_dir, "colors.xml"), "w", encoding="utf-8") as f:
    f.write('<?xml version="1.0" encoding="utf-8"?>\n')
    f.write("<resources>\n")
    f.write('    <color name="ic_launcher_background">%s</color>\n' % hex_color)
    f.write("</resources>\n")

for name, scale in DENSITIES:
    folder = os.path.join(HERE, "res", "mipmap-" + name)
    os.makedirs(folder, exist_ok=True)

    # Legacy square icon (48dp)
    side = int(round(48 * scale))
    logo.resize((side, side), Image.LANCZOS).save(os.path.join(folder, "ic_launcher.png"))

    # Adaptive foreground: 108dp canvas, artwork centred at 86% so the mask
    # only ever crops the logo's own dark margin.
    canvas_size = int(round(108 * scale))
    art = int(round(canvas_size * 0.86))
    fg = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    fg.paste(logo.resize((art, art), Image.LANCZOS), ((canvas_size - art) // 2,) * 2)
    fg.save(os.path.join(folder, "ic_launcher_foreground.png"))

    print("wrote mipmap-%s (icon %dpx, foreground %dpx)" % (name, side, canvas_size))

print("background color:", hex_color)
