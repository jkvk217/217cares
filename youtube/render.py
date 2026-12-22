"""Assemble the final vertical video with FFmpeg.

Passes:
  1. Each scene image becomes a short 1080x1920 clip with a slow zoom.
  2. Clips are joined (same codec settings, so stream copy).
  3. Caption overlays, narration, optional music and the outro are muxed into
     video.mp4 (H.264 + AAC, faststart for web playback).
"""

import math
import os

import musicgen
from media import MediaError, ffmpeg, ffprobe_stream
from storage import MUSIC

MUSIC_EXTS = (".mp3", ".m4a", ".aac", ".wav", ".ogg", ".flac")


class RenderError(RuntimeError):
    pass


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

    # 1. Scene clips
    seg_paths = []
    for i, (im, dur) in enumerate(zip(images, durations)):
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
            progress(0.55 * (i + 1) / len(images), "render", "Scene clip %d of %d" % (i + 1, len(images)))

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

    parts = ["[0:v]fade=t=in:st=0:d=0.35[v0]"]
    cur = "v0"
    for k, c in enumerate(cap_inputs):
        out = "v%d" % (k + 1)
        parts.append("[%s][%d:v]overlay=0:0:enable='between(t,%.3f,%.3f)'[%s]"
                     % (cur, c["idx"], c["start"], c["end"], out))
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
    log("    Video ready: %dx%d, %.1f seconds, %d caption cards, %s, %s." % (
        info["width"], info["height"], info["duration"], len(cap_inputs),
        "narration on" if narration_on else "narration off",
        ("music: " + music_desc) if music_on else "no music"))
    return {
        "width": info["width"], "height": info["height"],
        "duration": round(info["duration"], 2),
        "music": music_desc, "musicTone": music_tone if music_on else "",
        "narrationOn": narration_on, "captionsShown": len(cap_inputs),
    }
