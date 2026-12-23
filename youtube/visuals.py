"""Visuals: scene images, branded fallback cards, outro card and thumbnail.

Scene photos come from Pollinations (free, no key, anonymous tier). That free
service is rate limited and sometimes busy, so every image has a local
fallback: a branded text card drawn with Pillow. The project record says which
source each scene used.
"""

import io
import os
import time
import urllib.parse
import urllib.request

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from storage import BASE, WATERMARKS, WATERMARK_SHAPES, now_iso

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) IllinoisHelpNetworkVideoBot/1.0"}

FONT_FILES = {
    "black": ["C:/Windows/Fonts/seguibl.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"],
    "bold": ["C:/Windows/Fonts/segoeuib.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "semibold": ["C:/Windows/Fonts/seguisb.ttf", "C:/Windows/Fonts/segoeuib.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "regular": ["C:/Windows/Fonts/segoeui.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    "serif": ["C:/Windows/Fonts/georgiab.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"],
}

_fonts = {}


class ImageError(RuntimeError):
    pass


def font(kind, size):
    key = (kind, int(size))
    if key in _fonts:
        return _fonts[key]
    for path in FONT_FILES.get(kind) or FONT_FILES["bold"]:
        if os.path.exists(path):
            try:
                f = ImageFont.truetype(path, int(size))
                _fonts[key] = f
                return f
            except OSError:
                continue
    try:
        f = ImageFont.load_default(size=int(size))
    except TypeError:
        f = ImageFont.load_default()
    _fonts[key] = f
    return f


def hex_rgb(value, default=(20, 80, 60)):
    v = str(value or "").strip().lstrip("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    if len(v) != 6:
        return default
    try:
        return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return default


def brand_colors(cfg):
    b = ((cfg or {}).get("video") or {}).get("brand") or {}
    return {
        "ink": hex_rgb(b.get("ink"), (11, 30, 25)),
        "green": hex_rgb(b.get("green"), (20, 80, 60)),
        "amber": hex_rgb(b.get("amber"), (227, 154, 59)),
        "paper": hex_rgb(b.get("paper"), (250, 247, 240)),
    }


def wrap_text(draw, text, fnt, max_width):
    words = str(text or "").split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=fnt) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def _seed(*parts):
    import hashlib
    raw = "|".join(str(p) for p in parts).encode("utf-8")
    return int(hashlib.sha256(raw).hexdigest()[:8], 16) % 1000000


# --------------------------------------------------------------------------- #
# Pollinations fetch
# --------------------------------------------------------------------------- #

def fetch_pollinations(prompt, out_path, seed, width=720, height=1280, retries=3, log=print):
    """Download one image from Pollinations. Raise ImageError after all retries."""
    params = {"width": int(width), "height": int(height), "seed": int(seed), "nologo": "true"}
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt, safe="")
           + "?" + urllib.parse.urlencode(params))
    delays = [6, 10]
    last = "no attempt"
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=100) as res:
                data = res.read()
                status = getattr(res, "status", 200)
            if status == 200 and len(data) > 4000 and data[:2] == b"\xff\xd8":
                im = Image.open(io.BytesIO(data))
                im.load()
                with open(out_path, "wb") as fh:
                    fh.write(data)
                return {"width": im.width, "height": im.height}
            last = "HTTP %s, %d bytes" % (status, len(data))
        except Exception as e:  # noqa: BLE001 - HTTPError, timeouts, bad image data
            last = str(e) or e.__class__.__name__
        log("    Image attempt %d of %d did not work (%s)." % (attempt + 1, retries, last[:120]))
        if attempt < retries - 1:
            time.sleep(delays[min(attempt, len(delays) - 1)])
    raise ImageError(last)


def prepare_photo(src, dst, width, height):
    """Crop the small service watermark strip at the bottom, then cover-fit and upscale."""
    im = Image.open(src).convert("RGB")
    w, h = im.size
    if h > 200:
        im = im.crop((0, 0, w, int(h * 0.94)))
        w, h = im.size
    scale = max(width / float(w), height / float(h))
    nw, nh = int(w * scale + 0.5), int(h * scale + 0.5)
    im = im.resize((nw, nh), Image.LANCZOS)
    left = (nw - width) // 2
    top = (nh - height) // 2
    im = im.crop((left, top, left + width, top + height))
    im = ImageEnhance.Contrast(im).enhance(1.03)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=55, threshold=3))
    im.save(dst, "JPEG", quality=92, optimize=True)


# --------------------------------------------------------------------------- #
# Locally drawn brand images
# --------------------------------------------------------------------------- #

def _vertical_gradient(size, top, bottom):
    w, h = size
    strip = Image.new("RGB", (1, h))
    px = strip.load()
    for y in range(h):
        t = y / float(max(1, h - 1))
        px[0, y] = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
    return strip.resize((w, h))


def _glow(base, box, color, alpha, blur):
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse(box, fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(layer)


def _wordmark(draw, x, y, colors, size=34):
    f = font("semibold", size)
    letter_gap = int(size * 0.16)
    cx = x
    for ch in "ILLINOIS HELP NETWORK":
        if ch != " ":
            draw.text((cx, y), ch, font=f, fill=colors["paper"])
            cx += draw.textlength(ch, font=f) + letter_gap
        else:
            cx += int(size * 0.55)


def make_scene_card(text, kicker, dst, width, height, colors):
    """A calm branded card used when an AI image cannot be fetched."""
    ref = min(width, height)
    bg = _vertical_gradient((width, height), colors["green"], colors["ink"]).convert("RGBA")
    _glow(bg, (int(width * 0.45), int(height * 0.18), int(width * 1.15), int(height * 0.62)),
          colors["amber"], 46, 150)
    _glow(bg, (-int(width * 0.35), int(height * 0.62), int(width * 0.45), int(height * 1.1)),
          colors["paper"], 20, 160)
    draw = ImageDraw.Draw(bg)

    # Top brand row
    x0, y0 = int(width * 0.09), int(height * 0.075)
    draw.rounded_rectangle((x0, y0, x0 + 74, y0 + 9), radius=4, fill=colors["amber"])
    _wordmark(draw, x0, y0 + 30, colors, size=int(ref * 0.032))

    # Centered message
    msg = str(text or "").strip() or "Illinois Help Network"
    size = int(ref * 0.082)
    fnt = font("black", size)
    while size > int(ref * 0.045):
        fnt = font("black", size)
        lines = wrap_text(draw, msg, fnt, int(width * 0.80))
        if len(lines) <= 4:
            break
        size -= 6
    line_h = int(size * 1.22)
    block_h = line_h * len(lines)
    cy = int(height * 0.47)
    y = cy - block_h // 2
    for line in lines:
        tw = draw.textlength(line, font=fnt)
        draw.text(((width - tw) / 2, y), line, font=fnt, fill=colors["paper"])
        y += line_h

    # Bottom accent + small kicker
    draw.rounded_rectangle((x0, int(height * 0.885), x0 + 56, int(height * 0.885) + 6),
                           radius=3, fill=colors["amber"])
    kf = font("regular", int(ref * 0.030))
    draw.text((x0, int(height * 0.885) + 22), str(kicker or "Illinois Help Network"), font=kf,
              fill=colors["paper"] + (200,))
    _save_image(bg.convert("RGB"), dst)


def _save_image(im, dst, **kwargs):
    """Save as PNG or JPEG to match the file extension."""
    if str(dst).lower().endswith(".png"):
        im.save(dst, "PNG", optimize=True)
    else:
        im.save(dst, "JPEG", quality=kwargs.get("quality", 92), optimize=True)


def make_presenter_card(cfg, photo_path, dst, width, height, colors):
    """Branded card with the channel owner's photo, used for presenter mode."""
    ref = min(width, height)
    bg = _vertical_gradient((width, height), colors["green"], colors["ink"]).convert("RGBA")
    _glow(bg, (int(width * 0.45), int(height * 0.10), int(width * 1.15), int(height * 0.62)),
          colors["amber"], 46, 150)
    _glow(bg, (-int(width * 0.35), int(height * 0.62), int(width * 0.45), int(height * 1.1)),
          colors["paper"], 20, 160)
    draw = ImageDraw.Draw(bg)

    # Top brand row, same as the branded scene card.
    x0, y0 = int(width * 0.09), int(height * 0.075)
    draw.rounded_rectangle((x0, y0, x0 + 74, y0 + 9), radius=4, fill=colors["amber"])
    _wordmark(draw, x0, y0 + 30, colors, size=int(ref * 0.032))

    # Rounded photo frame in the upper-middle area, clear of the caption band below.
    bx0, by0 = int(width * 0.08), int(height * 0.16)
    bx1, by1 = width - bx0, int(height * 0.635)
    bw, bh = bx1 - bx0, by1 - by0
    radius = int(width * 0.045)
    photo = Image.open(photo_path).convert("RGB")
    sc = max(bw / float(photo.width), bh / float(photo.height))
    nw, nh = max(bw, int(photo.width * sc + 0.5)), max(bh, int(photo.height * sc + 0.5))
    photo = photo.resize((nw, nh), Image.LANCZOS)
    left = (nw - bw) // 2
    top = int((nh - bh) * 0.40)  # favor the upper part of tall photos (the face)
    photo = photo.crop((left, top, left + bw, top + bh))
    mask = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, bw - 1, bh - 1), radius=radius, fill=255)
    bg.paste(photo, (bx0, by0), mask)
    draw.rounded_rectangle((bx0, by0, bx1, by1), radius=radius, outline=colors["amber"], width=6)

    # Footer accent + channel tagline.
    draw.rounded_rectangle((x0, int(height * 0.885), x0 + 56, int(height * 0.885) + 6),
                           radius=3, fill=colors["amber"])
    kicker = (cfg.get("channel") or {}).get("tagline") or "Illinois Help Network"
    draw.text((x0, int(height * 0.885) + 22), str(kicker), font=font("regular", int(ref * 0.030)),
              fill=colors["paper"] + (200,))
    _save_image(bg.convert("RGB"), dst)


def make_watermark(cfg, dst, width=1080, height=1920):
    """Small semi-transparent brand pill for the corner of the video. Returns (w, h)."""
    colors = brand_colors(cfg)
    name = str((cfg.get("channel") or {}).get("name") or "Illinois Help Network").strip()
    wm = ((cfg.get("video") or {}).get("watermark")) if isinstance((cfg.get("video") or {}).get("watermark"), dict) else {}
    size_key = str(wm.get("size") or "medium").strip().lower()
    scale_mult = {"small": 0.8, "medium": 1.0, "large": 1.25}.get(size_key, 1.0)
    try:
        transparency = float(wm.get("transparency", 0.25))
    except (TypeError, ValueError):
        transparency = 0.25
    opacity = max(0.2, min(1.0, 1.0 - transparency))
    ref = min(width, height)
    image_name = os.path.basename(str(wm.get("image") or "").strip())
    if image_name:
        src_path = os.path.join(WATERMARKS, image_name)
        if not os.path.isfile(src_path):
            raise ValueError("Watermark image not found: put %s in youtube/watermarks/ or choose the channel-name pill." % image_name)
        shape_key = str(wm.get("shape") or "original").strip().lower()
        if shape_key not in WATERMARK_SHAPES:
            shape_key = "original"
        with Image.open(src_path) as src_img:
            custom = src_img.convert("RGBA")
        mult = {"small": 0.16, "medium": 0.22, "large": 0.30}.get(size_key, 0.22)
        max_w = max(24, int(width * 0.6))
        max_h = max(24, int(height * 0.6))
        if shape_key == "original":
            box_w = min(max(24, int(ref * mult)), max_w)
            ratio = box_w / float(max(1, custom.width))
            box_h = max(1, int(round(custom.height * ratio)))
            custom = custom.resize((box_w, box_h), Image.LANCZOS)
        else:
            box_w = box_h = int(ref * mult * 1.15)
            box_w = max(24, min(box_w, max_w))
            box_h = max(24, min(box_h, max_h))
            # Cover-crop to the chosen shape. Proportions stay correct (no stretch).
            scale_f = max(box_w / float(max(1, custom.width)), box_h / float(max(1, custom.height)))
            new_w = max(box_w, int(round(custom.width * scale_f)))
            new_h = max(box_h, int(round(custom.height * scale_f)))
            custom = custom.resize((new_w, new_h), Image.LANCZOS)
            left = (new_w - box_w) // 2
            top = (new_h - box_h) // 2
            custom = custom.crop((left, top, left + box_w, top + box_h))
            if shape_key == "circle":
                mask = Image.new("L", (box_w, box_h), 0)
                ImageDraw.Draw(mask).ellipse((0, 0, box_w - 1, box_h - 1), fill=255)
                custom.putalpha(Image.composite(custom.getchannel("A"), Image.new("L", (box_w, box_h), 0), mask))
        if opacity < 0.999:
            custom.putalpha(custom.getchannel("A").point(lambda a: int(a * opacity)))
        custom.save(dst, "PNG")
        return custom.size
    scale = 2
    size = max(18, int(30 * ref / 1080.0 * scale_mult)) * scale
    fnt = font("semibold", size)
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    text_w = probe.textlength(name, font=fnt)
    bar_w = max(4, int(6 * ref / 1080.0 * scale_mult) * scale)
    bar_gap = int(14 * ref / 1080.0 * scale_mult) * scale
    pad_x = int(20 * ref / 1080.0 * scale_mult) * scale
    pad_y = int(12 * ref / 1080.0 * scale_mult) * scale
    gap_above_desc = int(size * 0.22)
    w = int(pad_x * 2 + bar_w + bar_gap + text_w)
    h = int(pad_y * 2 + size * 1.25)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill=colors["ink"] + (int(200 * opacity),))
    d.rounded_rectangle((pad_x, pad_y, pad_x + bar_w, h - pad_y), radius=bar_w // 2,
                        fill=colors["amber"] + (int(255 * opacity),))
    d.text((pad_x + bar_w + bar_gap, pad_y - gap_above_desc), name, font=fnt,
           fill=colors["paper"] + (int(255 * opacity),))
    img = img.resize((max(1, w // scale), max(1, h // scale)), Image.LANCZOS)
    img.save(dst, "PNG")
    return img.size


def make_outro(cfg, dst, width, height):
    colors = brand_colors(cfg)
    ch = cfg.get("channel") or {}
    bg = _vertical_gradient((width, height), colors["ink"], colors["green"]).convert("RGBA")
    _glow(bg, (int(width * 0.2), int(height * 0.55), int(width * 0.8), int(height * 1.05)),
          colors["amber"], 52, 170)
    draw = ImageDraw.Draw(bg)
    cx = width // 2
    ref = min(width, height)
    compact = height < width * 1.2

    def centered(text, fnt, y, fill):
        tw = draw.textlength(text, font=fnt)
        draw.text((cx - tw / 2, y), text, font=fnt, fill=fill)

    # Fit the channel name inside the card, also on square and horizontal frames.
    name = str(ch.get("name", "Illinois Help Network"))
    name_size = int(ref * 0.15)
    while name_size > 24:
        nf = font("black", name_size)
        if draw.textlength(name, font=nf) <= int(width * 0.86):
            break
        name_size -= 4
    nf = font("black", name_size)
    if compact:
        accent_y, name_y, tag_y, site_y, note_y = 0.30, 0.34, 0.56, 0.68, 0.80
    else:
        accent_y, name_y, tag_y, site_y, note_y = 0.335, 0.375, 0.50, 0.585, 0.86

    draw.rounded_rectangle((cx - 60, int(height * accent_y), cx + 60, int(height * accent_y) + 8),
                           radius=4, fill=colors["amber"])
    centered(name, nf, int(height * name_y), colors["paper"])
    centered(ch.get("tagline", ""), font("regular", int(ref * 0.040)), int(height * tag_y),
             colors["paper"] + (230,))
    site = str(ch.get("siteUrl", "")).replace("https://", "").replace("http://", "").rstrip("/")
    if site:
        centered(site, font("semibold", int(ref * 0.044)), int(height * site_y), colors["amber"])
    note = "General information only. Not medical, legal, or financial advice."
    fnt = font("regular", int(ref * 0.028))
    lines = wrap_text(draw, note, fnt, int(width * 0.78))
    y = int(height * note_y)
    for line in lines:
        centered(line, fnt, y, colors["paper"] + (170,))
        y += int(ref * 0.040)
    _save_image(bg.convert("RGB"), dst)


def _logo_path():
    """Path to the website logo (assets/logo.png), with the dashboard copy as a fallback."""
    for path in (os.path.join(os.path.dirname(BASE), "assets", "logo.png"),
                 os.path.join(BASE, "dashboard", "logo.png")):
        if os.path.isfile(path):
            return path
    return ""


def make_thumbnail(scene_path, title, dst, cfg):
    """1280x720 review thumbnail. Shorts use the video frame unless the owner sets this."""
    W, H = 1280, 720
    colors = brand_colors(cfg)
    try:
        im = Image.open(scene_path).convert("RGB")
        sc = max(W / float(im.width), H / float(im.height))
        im = im.resize((int(im.width * sc + 0.5), int(im.height * sc + 0.5)), Image.LANCZOS)
        left = (im.width - W) // 2
        top = int((im.height - H) * 0.40)
        im = im.crop((left, top, left + W, top + H))
    except Exception:  # noqa: BLE001
        im = Image.new("RGB", (W, H), colors["green"])
    # Dark gradient from the left so the title stays readable.
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    ink = colors["ink"]
    for x in range(W):
        t = x / float(W - 1)
        a = int(242 * (1 - min(1.0, t / 0.72)) ** 1.25)
        od.line([(x, 0), (x, H)], fill=ink + (a,))
    im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(im)

    # Website logo in the upper-right corner (replaces the old category chip).
    logo_path = _logo_path()
    if logo_path:
        try:
            with Image.open(logo_path) as src:
                logo = src.convert("RGBA")
            side = 104
            logo = logo.resize((side, side), Image.LANCZOS)
            mask = Image.new("L", (side, side), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, side - 1, side - 1),
                                                   radius=int(side * 0.22), fill=255)
            im.paste(logo, (W - 56 - side, 46), mask)
        except Exception:  # noqa: BLE001 - keep the thumbnail working without the logo
            pass

    # Title
    size = 74
    while size > 44:
        tf = font("black", size)
        lines = wrap_text(draw, title, tf, 760)
        if len(lines) <= 3:
            break
        size -= 4
    lh = int(size * 1.16)
    y = 150
    for line in lines:
        draw.text((58, y + 4), line, font=tf, fill=(0, 0, 0))
        draw.text((56, y), line, font=tf, fill=colors["paper"])
        y += lh

    # Wordmark footer
    wf = font("semibold", 30)
    draw.text((58, H - 82), "ILLINOIS HELP NETWORK", font=wf, fill=colors["amber"])
    draw.text((58 + draw.textlength("ILLINOIS HELP NETWORK", font=wf) + 16, H - 82),
              "Connecting communities. Changing lives.", font=font("regular", 26), fill=colors["paper"])
    im.save(dst, "JPEG", quality=90, optimize=True)


# --------------------------------------------------------------------------- #
# Whole-project image pass
# --------------------------------------------------------------------------- #

def generate_images(cfg, script, topic, project_id, project_dir, log=print, progress=None):
    """Create all scene images plus the outro card. Returns (images, outro_file_or_None)."""
    vcfg = cfg.get("video") or {}
    W = int(vcfg.get("width", 1080))
    H = int(vcfg.get("height", 1920))
    colors = brand_colors(cfg)
    style = str(vcfg.get("imageStyle") or "").strip().rstrip(".")
    provider = str(vcfg.get("imageProvider") or "pollinations")
    src_w = int(vcfg.get("imageSourceWidth", 720))
    src_h = int(vcfg.get("imageSourceHeight", 1280))
    label = (cfg.get("categoryLabels") or {}).get(topic.get("category"), topic.get("category", ""))
    img_dir = os.path.join(project_dir, "images")
    os.makedirs(img_dir, exist_ok=True)

    scenes = script.get("scenes") or []
    images = []
    n = len(scenes)
    for i, sc in enumerate(scenes):
        prompt = str(sc.get("imagePrompt") or "").strip().rstrip(".")
        if style and style.lower() not in prompt.lower():
            prompt = (prompt + ", " + style) if prompt else style
        raw = os.path.join(img_dir, "raw_scene_%02d.jpg" % (i + 1))
        out = os.path.join(img_dir, "scene_%02d.jpg" % (i + 1))
        seed = _seed(project_id, i)
        source = "pollinations"
        fetched = False
        if provider == "pollinations":
            try:
                if i > 0 and any(im["source"] == "pollinations" for im in images):
                    time.sleep(6.5)  # the free anonymous tier allows about one request per 5 seconds
                fetch_pollinations(prompt, raw, seed, src_w, src_h, log=log)
                prepare_photo(raw, out, W, H)
                fetched = True
            except ImageError as e:
                log("    Scene %d: image service unavailable (%s). Using a branded card." % (i + 1, str(e)[:90]))
        else:
            log("    Scene %d: image provider '%s' is not supported here. Using a branded card." % (i + 1, provider))
        if not fetched:
            make_scene_card(sc.get("onScreenText") or script.get("title", ""),
                            "Illinois Help Network" + (" · " + label if label else ""), out, W, H, colors)
            source = "local-card"
        try:
            os.remove(raw)
        except OSError:
            pass
        images.append({"index": i + 1, "file": "images/scene_%02d.jpg" % (i + 1),
                       "source": source, "prompt": prompt})
        if progress:
            progress((i + 1) / float(n + 1), "visuals",
                     "Scene image %d of %d (%s)" % (i + 1, n, "AI image" if fetched else "branded card"))

    outro_file = None
    if vcfg.get("outro", True):
        outro_path = os.path.join(img_dir, "outro.jpg")
        make_outro(cfg, outro_path, W, H)
        outro_file = "images/outro.jpg"
        images.append({"index": n + 1, "file": outro_file, "source": "local-brand", "prompt": ""})
    if progress:
        progress(1.0, "visuals", "All visuals ready")
    ai_count = sum(1 for im in images if im["source"] == "pollinations")
    log("    Visuals ready: %d AI images, %d local cards." % (ai_count, len(images) - ai_count))
    return images, outro_file
