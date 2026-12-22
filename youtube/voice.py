"""Narration with Microsoft Edge text-to-speech (edge-tts), free and no key.

Each scene gets its own MP3 plus word-level timing data, so captions match the
spoken words. A short silence is added after each scene to let the words land.
"""

import asyncio
import os
import time

from media import MediaError, ffmpeg, ffprobe_duration
from storage import tool_path


class VoiceError(RuntimeError):
    pass


def _signed(value, unit, default="0"):
    v = str(value or "").strip() or default
    if v.startswith(("+", "-")):
        return v
    return "+" + v


async def _stream_once(text, voice, rate, pitch, mp3_path):
    import edge_tts
    communicate = edge_tts.Communicate(
        text, voice, rate=_signed(rate, "%"), pitch=_signed(pitch, "Hz"),
        boundary="WordBoundary")
    words = []
    with open(mp3_path, "wb") as fh:
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                fh.write(chunk["data"])
            elif chunk.get("type") == "WordBoundary":
                offset = float(chunk.get("offset") or 0) / 1e7
                duration = float(chunk.get("duration") or 0) / 1e7
                words.append({
                    "text": str(chunk.get("text") or "").strip(),
                    "start": round(offset, 3),
                    "end": round(offset + duration, 3),
                })
    return [w for w in words if w["text"]]


def synthesize_scene(text, voice, rate, pitch, mp3_path, retries=3, log=print):
    """Create one scene's MP3 and return its word timings."""
    last = None
    for attempt in range(retries):
        try:
            words = asyncio.run(_stream_once(text, voice, rate, pitch, mp3_path))
            if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 800 and words:
                return words
            last = "the speech service returned no audio"
        except Exception as e:  # noqa: BLE001 - network and service errors
            last = str(e) or e.__class__.__name__
        if attempt < retries - 1:
            log("    Speech attempt %d failed (%s); retrying." % (attempt + 1, last))
            time.sleep(2 + 2 * attempt)
    raise VoiceError("Text-to-speech failed: %s" % last)


def narrate(cfg, script, project_dir, log=print, progress=None):
    """Voice every scene, join the audio, and return timing data.

    Creates:
      project_dir/voice/raw_XX.mp3   (as generated)
      project_dir/voice/scene_XX.mp3 (with a short pause at the end)
      project_dir/narration.mp3      (all scenes joined, used for captions + mux)
    """
    voice_cfg = cfg.get("voice") or {}
    voice = voice_cfg.get("name") or "en-US-AvaMultilingualNeural"
    rate = voice_cfg.get("rate") or "+0%"
    pitch = voice_cfg.get("pitch") or "+0Hz"
    pad = max(0.0, float((cfg.get("video") or {}).get("scenePause", 0.35)))
    voice_dir = os.path.join(project_dir, "voice")
    os.makedirs(voice_dir, exist_ok=True)
    scenes = script.get("scenes") or []
    if not scenes:
        raise VoiceError("The script has no scenes.")

    out_scenes = []
    scene_files = []
    cursor = 0.0
    n = len(scenes)
    for i, sc in enumerate(scenes):
        text = str(sc.get("narration", "")).strip()
        if not text:
            raise VoiceError("Scene %d has no narration." % (i + 1))
        raw = os.path.join(voice_dir, "raw_%02d.mp3" % (i + 1))
        scene_mp3 = os.path.join(voice_dir, "scene_%02d.mp3" % (i + 1))
        words = synthesize_scene(text, voice, rate, pitch, raw, log=log)
        speech_dur = ffprobe_duration(raw)
        scene_dur = speech_dur + pad
        try:
            ffmpeg(["-i", raw, "-af", "apad=pad_dur=%.3f" % pad, "-t", "%.3f" % scene_dur,
                    "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", scene_mp3])
            actual = ffprobe_duration(scene_mp3)
        except MediaError:
            # If padding fails for any reason, fall back to the raw clip.
            actual = speech_dur
            scene_mp3 = raw
        limit = actual
        fixed_words = []
        for w in words:
            start = min(max(0.0, w["start"]), limit)
            end = min(max(start + 0.05, w["end"]), limit)
            fixed_words.append({"text": w["text"], "start": round(start, 3), "end": round(end, 3)})
        out_scenes.append({
            "index": i + 1,
            "start": round(cursor, 3),
            "duration": round(actual, 3),
            "speechEnd": round(min(speech_dur, actual), 3),
            "words": fixed_words,
        })
        scene_files.append(scene_mp3)
        cursor += actual
        if progress:
            progress((i + 1) / n, "voice", "Narrated scene %d of %d" % (i + 1, n))

    narration = os.path.join(project_dir, "narration.mp3")
    if len(scene_files) == 1:
        ffmpeg(["-i", scene_files[0], "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", narration])
    else:
        args = []
        for f in scene_files:
            args += ["-i", f]
        streams = "".join("[%d:a]" % k for k in range(len(scene_files)))
        ffmpeg(args + ["-filter_complex", "%sconcat=n=%d:v=0:a=1[out]" % (streams, len(scene_files)),
                       "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", narration])
    total = ffprobe_duration(narration)
    log("    Narration ready: %d scenes, %.1f seconds." % (len(scenes), total))
    return {"file": "narration.mp3", "duration": round(total, 3), "voice": voice,
            "scenes": out_scenes, "tool": "edge-tts (" + tool_path("ffmpeg") + ")"}


def fixed_timing(cfg, script):
    """Scene timing for a video with narration turned off.

    No voice is made. Each scene stays on screen long enough to read the words,
    and fake word timings are spread across the scene so captions still appear.
    """
    pad = max(0.0, float((cfg.get("video") or {}).get("scenePause", 0.35)))
    scenes = script.get("scenes") or []
    out_scenes = []
    cursor = 0.0
    for i, sc in enumerate(scenes):
        words = str(sc.get("narration", "")).split()
        speech = max(2.2, min(9.0, 1.0 + 0.30 * max(1, len(words))))
        dur = round(speech + pad, 3)
        fixed = []
        if words:
            step = speech / len(words)
            for k, word in enumerate(words):
                fixed.append({"text": word, "start": round(k * step, 3),
                              "end": round(max(k * step + 0.05, (k + 1) * step - 0.02), 3)})
        out_scenes.append({"index": i + 1, "start": round(cursor, 3), "duration": dur,
                           "speechEnd": round(speech, 3), "words": fixed})
        cursor += dur
    return {"file": "", "duration": round(cursor, 3), "voice": "", "scenes": out_scenes,
            "tool": "none (narration off)", "silent": True}


def list_voices(language="en-US"):
    """Best-effort list of English voices for the settings screen."""
    try:
        import edge_tts

        async def run():
            return await edge_tts.list_voices()
        voices = asyncio.run(run())
        return sorted(v["ShortName"] for v in voices if str(v.get("ShortName", "")).startswith(language))
    except Exception:  # noqa: BLE001
        return []
