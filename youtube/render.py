"""Assemble the final video with FFmpeg.

Passes:
  1. Each scene image becomes a short clip with a slow zoom at the chosen size.
  2. Clips are joined (same codec settings, so stream copy).
  3. Caption overlays, narration, optional music and the outro are muxed into
     video.mp4 (H.264 + AAC, faststart for web playback).
"""

import math
import os

import musicgen
import visuals
from media import MediaError, ffmpeg, ffprobe_stream
from storage import MUSIC, PRESENTER, WATERMARK_SHAPES

MUSIC_EXTS = (".mp3", ".m4a", ".aac", ".wav", ".ogg", ".flac")
PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp")
CLIP_EXTS = (".mp4", ".mov", ".m4v", ".webm")
WATERMARK_POSITIONS = ("top-left", "top-right", "bottom-left", "bottom-right")


class RenderError(RuntimeError):
    pass


def presenter_choice(cfg):
    """Resolve the optional presenter (the owner on screen) from the config.

    mode "off" keeps the scene-image style. "photo" shows the owner's photo.
    "clip" uses a lip-synced talking clip made outside the studio.
    """
    vcfg = cfg.get("video") or {}
    pr = vcfg.get("presenter") if isinstance(vcfg.get("presenter"), dict) else {}
    mode = str(pr.get("mode") or "off").strip().lower()
    if mode not in ("photo", "clip"):
        return {"mode": "off", "file": "", "name": ""}
    if mode == "photo":
        name = os.path.basename(str(pr.get("photo") or "").strip())
        if not name:
            raise RenderError("Choose a presenter photo in Settings, or set the video style back to Voice only.")
        if not name.lower().endswith(PHOTO_EXTS):
            raise RenderError("The presenter photo must be a JPG, PNG, or WebP image: " + name)
        path = os.path.join(PRESENTER, name)
        if not os.path.isfile(path):
            raise RenderError("Presenter photo not found: put %s in youtube/presenter/." % name)
        return {"mode": "photo", "file": path, "name": name}
    name = os.path.basename(str(pr.get("clip") or "").strip())
    if not name:
        raise RenderError("Choose a presenter talking clip in Settings, or set the video style back to Voice only.")
    if not name.lower().endswith(CLIP_EXTS):
        raise RenderError("The presenter clip must be an MP4, MOV, M4V, or WebM video: " + name)
    path = os.path.join(PRESENTER, name)
    if not os.path.isfile(path):
        raise RenderError("Presenter clip not found: put %s in youtube/presenter/." % name)
    return {"mode": "clip", "file": path, "name": name}


def narrator_clip(cfg):
    """Path to the talking clip used as the voice sample for 'My voice'."""
    vcfg = cfg.get("video") or {}
    pr = vcfg.get("presenter") if isinstance(vcfg.get("presenter"), dict) else {}
    name = os.path.basename(str(pr.get("clip") or "").strip())
    if not name:
        raise RenderError("My voice needs a talking clip with sound as its voice sample. Upload one in Settings → Presenter files, or pick the AI voice.")
    if not name.lower().endswith(CLIP_EXTS):
        raise RenderError("The talking clip must be an MP4, MOV, M4V, or WebM video: " + name)
    path = os.path.join(PRESENTER, name)
    if not os.path.isfile(path):
        raise RenderError("Talking clip not found: put %s in youtube/presenter/." % name)
    if not ffprobe_stream(path).get("hasAudio"):
        raise RenderError("The talking clip has no sound. Add a clip with sound to use it as your voice sample, or pick the AI voice.")
    return path


def watermark_choice(cfg):
    """Watermark on/off, corner placement, size and transparency from the config."""
    vcfg = cfg.get("video") or {}
    wm = vcfg.get("watermark") if isinstance(vcfg.get("watermark"), dict) else {}
    pos = str(wm.get("position") or "top-right").strip().lower()
    if pos not in WATERMARK_POSITIONS:
        pos = "top-right"
    size = str(wm.get("size") or "medium").strip().lower()
    if size not in ("small", "medium", "large"):
        size = "medium"
    try:
        tr = float(wm.get("transparency", 0.25))
    except (TypeError, ValueError):
        tr = 0.25
    tr = round(max(0.0, min(0.8, tr)), 2)
    image = os.path.basename(str(wm.get("image") or "").strip())
    if image and not image.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
        image = ""
    shape = str(wm.get("shape") or "original").strip().lower()
    if shape not in WATERMARK_SHAPES:
        shape = "original"
    return {"enabled": bool(wm.get("enabled", False)), "position": pos, "size": size,
            "transparency": tr, "image": image, "shape": shape}


def find_music(cfg):
    """Pick a music file from youtube/music. None means narration only."""
    vcfg = cfg.get("video") or {}
    if not os.path.isdir(MUSIC):
        return None
    wanted = str(vcfg.get("musicFile") or "").strip()
    if wanted:
        p = os.path.join(MUSIC, wanted)
        if os.path.isfile(p):
            return p
    files = sorted(f for f in os.listdir(MUSIC) if f.lower().endswith(MUSIC_EXTS))
    if not files:
        return None
    return os.path.join(MUSIC, files[0])


def render_video(cfg, project_dir, script, images, audio, chunks, caption_dir, log=print, progress=None,
                 audio_opts=None):
    """Build <project_dir>/video.mp4. Returns render info.

    audio_opts: {"narration": bool, "music": bool, "musicTone": "calm"|"hopeful"|"warm"|"light"}
    """
    vcfg = cfg.get("video") or {}
    W = int(vcfg.get("width", 1080))
    H = int(vcfg.get("height", 1920))
    fps = int(vcfg.get("fps", 30))
    outro_seconds = float(vcfg.get("outroSeconds", 3.0)) if vcfg.get("outro", True) else 0.0
    pre_w, pre_h = int(W * 1.5), int(H * 1.5)

    render_dir = os.path.join(project_dir, "render")
    os.makedirs(render_dir, exist_ok=True)
    aopts = dict(audio_opts or {})
    narration_on = bool(aopts.get("narration", True))
    music_on = bool(aopts.get("music", False))
    music_tone = musicgen.normalize_tone(aopts.get("musicTone"))
    narrator_me = bool(narration_on and aopts.get("narrator") == "me")
    narration = os.path.join(project_dir, audio.get("file") or "narration.mp3")
    if narration_on and not os.path.isfile(narration):
        raise RenderError("narration.mp3 is missing. Run the narration step again.")

    # Durations: each scene follows its narration length, the outro gets its own slot.
    durations = []
    for i, _im in enumerate(images):
        if i < len(audio.get("scenes") or []):
            durations.append(float(audio["scenes"][i]["duration"]))
        else:
            durations.append(max(1.0, outro_seconds))
    total = round(sum(durations), 3)
    presenter = presenter_choice(cfg)
    n_voice = min(len(audio.get("scenes") or []), len(images))
    pres_on = presenter["mode"] != "off" and n_voice > 0

    # 1. Scene clips, or one presenter segment covering every spoken scene
    seg_paths = []
    first_card = 0
    if pres_on:
        pdur = sum(durations[:n_voice])
        frames = max(1, int(math.ceil(pdur * fps)))
        seg = os.path.join(render_dir, "seg_presenter.mp4")
        if presenter["mode"] == "photo":
            card = os.path.join(render_dir, "presenter_card.jpg")
            try:
                visuals.make_presenter_card(cfg, presenter["file"], card, W, H, visuals.brand_colors(cfg))
            except Exception as e:  # noqa: BLE001 - image read or Pillow error
                raise RenderError("Could not prepare the presenter photo: %s" % e) from None
            zexpr = "min(1.14,1+0.00035*on)"
            xexpr = "iw/2-(iw/zoom/2)+sin(on/55)*iw*0.012"
            yexpr = "ih/2-(ih/zoom/2)+cos(on/70)*ih*0.008"
            vf = ("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
                  "zoompan=z='%s':x='%s':y='%s':d=1:s=%dx%d:fps=%d,"
                  "format=yuv420p") % (pre_w, pre_h, pre_w, pre_h, zexpr, xexpr, yexpr, W, H, fps)
            try:
                ffmpeg(["-loop", "1", "-framerate", str(fps), "-i", card, "-vf", vf,
                        "-frames:v", str(frames), "-an", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "20", "-r", str(fps), "-g", str(fps * 2), seg])
            except MediaError as e:
                raise RenderError("Presenter photo clip failed: %s" % e) from None
        else:
            # Blurred cover-fit of the clip fills the frame; the clip itself sits on top,
            # above the caption band when it is short, or full height when it is tall.
            fg_y = "if(gt(h,0.64*H),(H-h)/2,(0.64*H-h)/2)"
            fc = ("[0:v]fps=%d,split=2[bgs][fgs];"
                  "[bgs]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
                  "boxblur=24:2,eq=brightness=-0.10:saturation=0.85[bg];"
                  "[fgs]scale=%d:%d:force_original_aspect_ratio=decrease:flags=lanczos[fg];"
                  "[bg][fg]overlay=x=(W-w)/2:y='%s',format=yuv420p[v]"
                  % (fps, W, H, W, H, W, H, fg_y))
            try:
                ffmpeg(["-stream_loop", "-1", "-i", presenter["file"],
                        "-filter_complex", fc, "-map", "[v]", "-frames:v", str(frames), "-an",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-r", str(fps), "-g", str(fps * 2), seg], timeout=1800)
            except MediaError as e:
                raise RenderError("Presenter clip failed: %s" % e) from None
        seg_paths.append(seg)
        first_card = n_voice
        if progress:
            progress(0.55 if not (len(images) - first_card) else 0.35, "render", "Presenter segment ready")

    for i in range(first_card, len(images)):
        im, dur = images[i], durations[i]
        img_path = os.path.join(project_dir, im["file"].replace("/", os.sep))
        if not os.path.isfile(img_path):
            raise RenderError("Scene image is missing: " + im["file"])
        seg = os.path.join(render_dir, "seg_%02d.mp4" % i)
        zip_in = (i % 2 == 0)
        zexpr = "min(1.12,1+0.00085*on)" if zip_in else "max(1.0,1.12-0.00085*on)"
        vf = ("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
              "zoompan=z='%s':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=%dx%d:fps=%d,"
              "format=yuv420p") % (pre_w, pre_h, pre_w, pre_h, zexpr, W, H, fps)
        frames = max(1, int(math.ceil(dur * fps)))
        try:
            ffmpeg(["-loop", "1", "-framerate", str(fps), "-i", img_path, "-vf", vf,
                    "-frames:v", str(frames), "-an", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "20", "-r", str(fps), "-g", str(fps * 2), seg])
        except MediaError as e:
            raise RenderError("Scene %d clip failed: %s" % (i + 1, e)) from None
        seg_paths.append(seg)
        if progress:
            progress(0.35 + 0.20 * (i - first_card + 1) / max(1, len(images) - first_card),
                     "render", "Scene clip %d of %d" % (i + 1, len(images)))

    # 2. Join clips
    list_path = os.path.join(render_dir, "segments.txt")
    with open(list_path, "w", encoding="utf-8", newline="\n") as fh:
        for seg in seg_paths:
            fh.write("file '%s'\n" % seg.replace("\\", "/").replace("'", "'\\''"))
    silent = os.path.join(render_dir, "video_silent.mp4")
    try:
        ffmpeg(["-f", "concat", "-safe", "0", "-i", list_path, "-c", "copy", silent])
    except MediaError as e:
        raise RenderError("Joining the scene clips failed: %s" % e) from None

    # 3. Final mux: captions + narration and/or background music
    music_volume = float(vcfg.get("musicVolume", 0.1))
    args = ["-i", silent]
    idx = 1
    narr_idx = None
    music_idx = None
    silent_idx = None
    if narration_on:
        args += ["-i", narration]
        narr_idx = idx
        idx += 1
    if music_on:
        try:
            music = musicgen.ensure_tone(music_tone)
        except Exception as e:  # noqa: BLE001 - disk or library error
            raise RenderError("Could not prepare the background music: %s" % e) from None
        args += ["-stream_loop", "-1", "-i", music]
        music_idx = idx
        idx += 1
    if not narration_on and not music_on:
        # Keep a silent audio track so the file has the usual video + audio shape.
        args += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono"]
        silent_idx = idx
        idx += 1
    cap_inputs = []
    for c in chunks:
        if os.path.isfile(c["file"]):
            args += ["-i", c["file"]]
            cap_inputs.append({"idx": idx, "start": float(c["start"]), "end": float(c["end"])})
            idx += 1

    wm = watermark_choice(cfg)
    wm_idx = None
    wm_box = (0, 0)
    if wm["enabled"]:
        wm_png = os.path.join(render_dir, "watermark.png")
        try:
            wm_w, wm_h = visuals.make_watermark(cfg, wm_png, W, H)
        except Exception as e:  # noqa: BLE001 - Pillow error
            raise RenderError("Could not prepare the watermark: %s" % e) from None
        args += ["-i", wm_png]
        wm_idx = idx
        idx += 1
        mx = max(20, int(W * 0.035))
        my = max(36, int(H * 0.030))
        wx = mx if wm["position"].endswith("left") else W - wm_w - mx
        wy = my if wm["position"].startswith("top") else H - wm_h - my
        wm_box = (wx, wy)

    parts = ["[0:v]fade=t=in:st=0:d=0.35[v0]"]
    cur = "v0"
    for k, c in enumerate(cap_inputs):
        out = "v%d" % (k + 1)
        parts.append("[%s][%d:v]overlay=0:0:enable='between(t,%.3f,%.3f)'[%s]"
                     % (cur, c["idx"], c["start"], c["end"], out))
        cur = out
    if wm_idx is not None:
        out = "v%d" % (len(cap_inputs) + 1)
        parts.append("[%s][%d:v]overlay=%d:%d[%s]" % (cur, wm_idx, wm_box[0], wm_box[1], out))
        cur = out
    tstr = "%.3f" % total
    fade_st = max(0.0, total - 1.0)
    if narr_idx is not None and music_idx is not None:
        parts.append("[%d:a]apad=whole_dur=%s[na]" % (narr_idx, tstr))
        parts.append("[%d:a]atrim=0:%s,volume=%.2f,afade=t=out:st=%.3f:d=1.0[ma]" % (music_idx, tstr, music_volume, fade_st))
        parts.append("[na][ma]amix=inputs=2:duration=first:normalize=0,atrim=0:%s[aout]" % tstr)
    elif narr_idx is not None:
        parts.append("[%d:a]apad=whole_dur=%s,atrim=0:%s[aout]" % (narr_idx, tstr, tstr))
    elif music_idx is not None:
        parts.append("[%d:a]atrim=0:%s,volume=%.2f,afade=t=out:st=%.3f:d=1.0[aout]" % (music_idx, tstr, music_volume, fade_st))
    else:
        parts.append("[%d:a]atrim=0:%s[aout]" % (silent_idx, tstr))

    out_video = os.path.join(project_dir, "video.mp4")
    try:
        ffmpeg(args + ["-filter_complex", ";".join(parts), "-map", "[%s]" % cur, "-map", "[aout]",
                       "-t", tstr, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                       "-pix_fmt", "yuv420p", "-r", str(fps), "-c:a", "aac", "-b:a", "192k",
                       "-ar", "48000", "-movflags", "+faststart", out_video], timeout=1800)
    except MediaError as e:
        raise RenderError("Final video mux failed: %s" % e) from None

    if progress:
        progress(0.95, "render", "Final video written")
    if not os.path.isfile(out_video) or os.path.getsize(out_video) < 20000:
        raise RenderError("The final video file is missing or too small.")
    info = ffprobe_stream(out_video)
    if info["width"] != W or info["height"] != H or not info["hasAudio"]:
        raise RenderError("The final video has unexpected properties: %s" % info)
    music_desc = ""
    if music_on:
        music_desc = "built-in loop: " + musicgen.tone_label(music_tone).lower()
    if presenter["mode"] == "photo":
        presenter_label = "me in the video (photo: %s)" % presenter["name"]
    elif presenter["mode"] == "clip":
        presenter_label = "me in the video (talking clip: %s)" % presenter["name"]
    else:
        presenter_label = "off — scene images"
    wm_name = ("custom image: " + wm["image"]) if wm.get("image") else "channel-name pill"
    if wm.get("image") and wm.get("shape", "original") != "original":
        wm_name += " (" + wm["shape"] + ")"
    watermark_label = ("on — %s, %s, %s, %d%% see-through" % (
        wm_name,
        wm["position"].replace("-", " "), wm["size"],
        int(round(wm["transparency"] * 100)))) if wm["enabled"] else "off"
    log("    Video ready: %dx%d, %.1f seconds, %d caption cards, %s, %s, presenter: %s, watermark: %s." % (
        info["width"], info["height"], info["duration"], len(cap_inputs),
        ("my voice (cloned from your clip)" if narrator_me else ("narration on" if narration_on else "narration off")),
        ("music: " + music_desc) if music_on else "no music", presenter_label, watermark_label))
    return {
        "width": info["width"], "height": info["height"],
        "duration": round(info["duration"], 2),
        "music": music_desc, "musicTone": music_tone if music_on else "",
        "narrationOn": narration_on, "captionsShown": len(cap_inputs),
        "narrator": "me" if narrator_me else "ai",
        "presenter": presenter_label, "watermark": watermark_label,
    }
