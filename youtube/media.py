"""Thin wrappers around FFmpeg and FFprobe."""

import subprocess

from storage import tool_path


class MediaError(RuntimeError):
    pass


def ffmpeg(args, timeout=900):
    """Run FFmpeg quietly. Raise MediaError with the tail of stderr on failure."""
    cmd = [tool_path("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-y"] + list(args)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout)
    except FileNotFoundError:
        raise MediaError("FFmpeg was not found. Put ffmpeg.exe in youtube/bin or install FFmpeg.") from None
    except subprocess.TimeoutExpired:
        raise MediaError("FFmpeg took too long and was stopped.") from None
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip()[-500:]
        raise MediaError("FFmpeg failed: " + (tail or "unknown error"))
    return proc.stdout


def ffprobe_duration(path):
    """Duration of a media file in seconds."""
    cmd = [tool_path("ffprobe"), "-v", "error", "-show_entries", "format=duration",
           "-of", "csv=p=0", path]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=60)
    except FileNotFoundError:
        raise MediaError("FFprobe was not found. Put ffprobe.exe in youtube/bin or install FFmpeg.") from None
    text = (proc.stdout or "").strip().splitlines()
    if proc.returncode != 0 or not text:
        raise MediaError("FFprobe could not read %s: %s" % (path, (proc.stderr or "").strip()[-200:]))
    try:
        return float(text[0])
    except ValueError:
        raise MediaError("FFprobe returned an odd duration for %s" % path) from None


def ffprobe_stream(path):
    """Width, height, duration and audio presence of the finished video."""
    cmd = [tool_path("ffprobe"), "-v", "error", "-show_entries",
           "stream=codec_type,width,height:format=duration", "-of", "json", path]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=60)
    if proc.returncode != 0:
        raise MediaError("FFprobe failed: " + (proc.stderr or "").strip()[-200:])
    import json
    data = json.loads(proc.stdout or "{}")
    info = {"width": 0, "height": 0, "duration": 0.0, "hasAudio": False, "hasVideo": False}
    for st in data.get("streams") or []:
        if st.get("codec_type") == "video" and not info["hasVideo"]:
            info["hasVideo"] = True
            info["width"] = int(st.get("width") or 0)
            info["height"] = int(st.get("height") or 0)
        elif st.get("codec_type") == "audio":
            info["hasAudio"] = True
    try:
        info["duration"] = float((data.get("format") or {}).get("duration") or 0)
    except ValueError:
        pass
    return info


# --------------------------------------------------------------------------- #
# Helpers kept for the original command-line workflow in run.py.
# The dashboard pipeline uses voice.py, visuals.py, captions.py and render.py
# directly; run.py calls these wrappers.
# --------------------------------------------------------------------------- #

import math  # noqa: E402
import os  # noqa: E402
import subprocess  # noqa: E402


def synth_voice(text, voice_cfg, mp3_path, log=print):
    """Narration for one scene with word timings (edge-tts)."""
    from voice import synthesize_scene
    v = voice_cfg or {}
    return synthesize_scene(text, v.get("name") or "en-US-AvaMultilingualNeural",
                            v.get("rate") or "+0%", v.get("pitch") or "+0Hz", mp3_path, log=log)


def duration_of(path):
    return ffprobe_duration(path)


def fetch_pollinations(prompt, jpg_path, seed=1, width=1080, height=1920, log=print):
    """Try the free image service, then prepare a 1080x1920 photo. False means use the fallback card."""
    from visuals import ImageError, fetch_pollinations as _fetch, prepare_photo
    raw = str(jpg_path) + ".raw.jpg"
    # The anonymous free tier serves about 576x1024 to 720x1280; ask for 720x1280 and upscale.
    try:
        _fetch(prompt, raw, int(seed), min(int(width), 720), min(int(height), 1280), log=log)
        prepare_photo(raw, jpg_path, int(width), int(height))
        return True
    except ImageError as e:
        log("    image skipped: %s" % str(e)[:120])
        return False
    finally:
        try:
            os.remove(raw)
        except OSError:
            pass


def make_fallback_image(text, png_path, brand, channel="ILLINOIS HELP NETWORK", site="", size=(1080, 1920)):
    """Branded title card used when no AI image is available."""
    from visuals import hex_rgb, make_scene_card
    brand = brand or {}
    colors = {
        "ink": hex_rgb(brand.get("ink"), (11, 30, 25)),
        "green": hex_rgb(brand.get("green"), (20, 80, 60)),
        "amber": hex_rgb(brand.get("amber"), (227, 154, 59)),
        "paper": hex_rgb(brand.get("paper"), (250, 247, 240)),
    }
    kicker = (channel or "ILLINOIS HELP NETWORK") + (" \u00b7 " + site if site else "")
    make_scene_card(text, kicker, png_path, int(size[0]), int(size[1]), colors)


def make_outro_image(png_path, cfg, project_root=None, log=print):
    """Closing brand card."""
    from visuals import make_outro
    vcfg = (cfg or {}).get("video") or {}
    make_outro(cfg, png_path, int(vcfg.get("width", 1080)), int(vcfg.get("height", 1920)))


def render_scene(img_path, mp3_path, mp4_path, duration, fps=30, width=1080, height=1920):
    """One scene clip: slow zoom on the image plus the narration audio."""
    pre_w, pre_h = int(width * 1.5), int(height * 1.5)
    frames = max(1, int(math.ceil(float(duration) * fps)))
    vf = ("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
          "zoompan=z='min(1.10,1+0.0007*on)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=%dx%d:fps=%d,"
          "format=yuv420p") % (pre_w, pre_h, pre_w, pre_h, width, height, fps)
    ffmpeg(["-loop", "1", "-framerate", str(fps), "-i", img_path, "-i", mp3_path, "-vf", vf,
            "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", "%.3f" % float(duration),
            mp4_path])


def render_outro(png_path, mp4_path, seconds=3.0, fps=30, width=1080, height=1920):
    """Closing clip with silent stereo audio, so it joins cleanly with the scene clips."""
    frames = max(1, int(round(float(seconds) * fps)))
    ffmpeg(["-loop", "1", "-framerate", str(fps), "-i", png_path,
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
            "-vf", "scale=%d:%d,format=yuv420p" % (width, height), "-frames:v", str(frames),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(fps),
            "-c:a", "aac", "-b:a", "192k", "-shortest", mp4_path])


def build_ass(narrations, word_events, durations, out_path, brand=""):
    """Write an ASS subtitle file from per-scene word timings (used by run.py)."""
    from captions import build_chunks
    scenes = []
    cursor = 0.0
    for words, dur in zip(word_events, durations):
        scenes.append({"start": cursor, "duration": dur, "words": words})
        cursor += dur
    chunks = build_chunks({"scenes": scenes})
    header = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920",
        "WrapStyle: 2", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,Arial,76,&H00F7F7FA,&H00E39A3B,&H00191E0B,&H90191E0B,-1,0,0,0,100,100,0,0,1,6,0,2,60,60,400,1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    def ts(sec):
        cs = int(round(max(0.0, sec) * 100))
        h, cs = divmod(cs, 360000)
        m, cs = divmod(cs, 6000)
        s, cs = divmod(cs, 100)
        return "%d:%02d:%02d.%02d" % (h, m, s, cs)

    lines = []
    for c in chunks:
        text = str(c["text"]).replace("\\", "\\\u200b").replace("{", "(").replace("}", ")")
        if text:
            text = text[0].upper() + text[1:]
        lines.append("Dialogue: 0,%s,%s,Default,,0,0,0,,{\\fad(80,80)}%s" % (ts(c["start"]), ts(c["end"]), text))
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(header + lines) + "\n")
    return out_path


def concat_parts(parts, out_path, workdir):
    """Join clips with the concat demuxer (stream copy, re-encode as a fallback)."""
    os.makedirs(workdir, exist_ok=True)
    list_path = os.path.join(workdir, "parts.txt")
    with open(list_path, "w", encoding="utf-8", newline="\n") as fh:
        for p in parts:
            fh.write("file '%s'\n" % os.path.abspath(p).replace("\\", "/").replace("'", "'\\''"))
    try:
        ffmpeg(["-f", "concat", "-safe", "0", "-i", list_path, "-c", "copy", out_path])
    except MediaError:
        ffmpeg(["-f", "concat", "-safe", "0", "-i", list_path, "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", out_path])
    return out_path


def burn_subtitles(base_mp4, ass_name, out_mp4, workdir):
    """Burn the ASS captions into the joined video. Runs inside workdir so the filter has no path."""
    cmd = [tool_path("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
           "-i", os.path.abspath(base_mp4), "-vf", "ass=%s" % ass_name,
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "copy", "-movflags", "+faststart", os.path.abspath(out_mp4)]
    proc = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=1200)
    if proc.returncode != 0:
        raise MediaError("Burning captions failed: " + (proc.stderr or "").strip()[-400:])
    return out_mp4
