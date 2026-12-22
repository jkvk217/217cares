"""Captions from the narration word timings.

Two outputs:
  captions.srt            standard subtitle file for the project folder
  captions/cap_NNN.png    transparent overlays burned into the video, sized to the video

Drawn with Pillow so typography is exact on every machine (no font lookup in
FFmpeg) and captions sit above the Shorts on-screen controls.
"""

import os
import re

from PIL import Image, ImageDraw

import visuals


def _clean_word(text):
    return re.sub(r"\s+", " ", str(text or "")).strip()


def build_chunks(audio, max_words=3, max_chars=24):
    """Group word timings into short caption chunks with absolute times."""
    chunks = []
    for sc in (audio or {}).get("scenes") or []:
        base = float(sc.get("start") or 0.0)
        cur = []

        def flush():
            if not cur:
                return
            text = " ".join(w["text"] for w in cur).strip()
            if text:
                chunks.append({
                    "start": round(base + cur[0]["start"], 3),
                    "end": round(base + cur[-1]["end"], 3),
                    "text": text,
                })
            cur.clear()
        for w in sc.get("words") or []:
            word = dict(w)
            word["text"] = _clean_word(word.get("text"))
            if not word["text"]:
                continue
            trial = cur + [word]
            trial_text = " ".join(x["text"] for x in trial)
            if cur and (len(trial) > max_words or len(trial_text) > max_chars):
                flush()
            cur.append(word)
            ends_sentence = bool(re.search(r"[.!?][\"')\]]*$", word["text"]))
            soft_break = bool(re.search(r"[,;:]$", word["text"])) and len(cur) >= 2
            if ends_sentence or soft_break:
                flush()
        flush()

    for i, c in enumerate(chunks):
        start = max(0.0, c["start"] - 0.04)
        end = c["end"] + 0.14
        if i + 1 < len(chunks):
            nxt = max(start + 0.2, chunks[i + 1]["start"] - 0.02)
            if end > nxt:
                end = nxt
        c["start"] = round(start, 3)
        c["end"] = round(max(end, start + 0.3), 3)
    return chunks


def _srt_time(seconds):
    ms = int(round(max(0.0, seconds) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def write_srt(chunks, path):
    lines = []
    for i, c in enumerate(chunks, 1):
        lines.append(str(i))
        lines.append("%s --> %s" % (_srt_time(c["start"]), _srt_time(c["end"])))
        lines.append(c["text"])
        lines.append("")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))
    return path


def _display_text(text):
    t = str(text or "").strip()
    if not t:
        return t
    return t[0].upper() + t[1:]


def render_caption_pngs(chunks, out_dir, cfg, width=1080, height=1920):
    """Draw one transparent overlay image per caption chunk."""
    os.makedirs(out_dir, exist_ok=True)
    colors = visuals.brand_colors(cfg)
    # Remove old caption images so a shorter script leaves no stale files.
    for name in os.listdir(out_dir):
        if re.match(r"^cap_\d+\.png$", name):
            try:
                os.remove(os.path.join(out_dir, name))
            except OSError:
                pass
    out = []
    ref = min(width, height)
    center_y = int(height * 0.715)
    for i, c in enumerate(chunks, 1):
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        text = _display_text(c["text"])
        size = int(ref * 0.074)
        fnt = visuals.font("black", size)
        while size > int(ref * 0.048):
            fnt = visuals.font("black", size)
            lines = visuals.wrap_text(draw, text, fnt, int(width * 0.84))
            if len(lines) <= 2:
                break
            size -= 5
        line_h = int(size * 1.20)
        pad_x, pad_y = int(ref * 0.032), int(size * 0.28)
        widths = [draw.textlength(line, font=fnt) for line in lines]
        block_w = max(widths)
        block_h = line_h * len(lines)
        x0 = (width - block_w) / 2 - pad_x
        y0 = center_y - block_h / 2 - pad_y
        x1 = (width + block_w) / 2 + pad_x
        y1 = center_y + block_h / 2 + pad_y
        draw.rounded_rectangle((x0, y0, x1, y1), radius=int(size * 0.36),
                               fill=colors["ink"] + (214,))
        y = center_y - block_h / 2
        for line, tw in zip(lines, widths):
            draw.text(((width - tw) / 2, y + int(size * 0.04)), line, font=fnt, fill=colors["paper"])
            y += line_h
        name = "cap_%03d.png" % i
        img.save(os.path.join(out_dir, name))
        out.append({"file": os.path.join(out_dir, name), "start": c["start"], "end": c["end"], "text": text})
    return out
