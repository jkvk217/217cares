"""Narration with Microsoft Edge text-to-speech (free, no key) or My voice.

Each scene gets its own MP3 plus word-level timing data, so captions match the
spoken words. A short silence is added after each scene to let the words land.

My voice uses Sopro (local, CPU voice cloning, Apache-2.0) to read each scene's
script words in a voice cloned from the uploaded talking clip. No audio leaves
this computer after the first model download.
"""

import asyncio
import os
import re
import threading
import time

from media import MediaError, ffmpeg, ffprobe_duration
from storage import tool_path

SOPRO_MODEL = "samuel-vitorino/sopro-v2-turbo"
_SOPRO_LOCK = threading.Lock()
_SOPRO_MODEL_CACHE = None
_SOPRO_REF_CACHE = {}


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


def _pad_scene_file(raw, scene_path, pad, speech_dur):
    """Add the short scene pause and turn one raw clip into an MP3."""
    scene_dur = speech_dur + pad
    try:
        ffmpeg(["-i", raw, "-af", "apad=pad_dur=%.3f" % pad, "-t", "%.3f" % scene_dur,
                "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", scene_path])
        return ffprobe_duration(scene_path), scene_path
    except MediaError:
        # If padding fails for any reason, fall back to the raw clip.
        return speech_dur, raw


def _join_scene_files(scene_files, narration):
    """Join scene files in order into one narration.mp3 and return its duration."""
    if len(scene_files) == 1:
        ffmpeg(["-i", scene_files[0], "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", narration])
    else:
        args = []
        for f in scene_files:
            args += ["-i", f]
        streams = "".join("[%d:a]" % k for k in range(len(scene_files)))
        ffmpeg(args + ["-filter_complex", "%sconcat=n=%d:v=0:a=1[out]" % (streams, len(scene_files)),
                       "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100", narration])
    return ffprobe_duration(narration)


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
        actual, scene_mp3 = _pad_scene_file(raw, scene_mp3, pad, speech_dur)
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
    total = _join_scene_files(scene_files, narration)
    log("    Narration ready: %d scenes, %.1f seconds." % (len(scenes), total))
    return {"file": "narration.mp3", "duration": round(total, 3), "voice": voice,
            "scenes": out_scenes, "tool": "edge-tts (" + tool_path("ffmpeg") + ")"}


_DIGIT_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
_ONES = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
         "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
         "seventeen", "eighteen", "nineteen")
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_PHONE_RE = re.compile(r"(?<![\w-])(?:988|2-1-1|211|911)(?![\w-])")
# Full phone numbers with separators (1-800-662-4357, (800) 662-4357, 800.662.4357)
# and short text codes (88788, 741741). Both are read digit by digit.
_LONG_PHONE_RE = re.compile(
    r"(?<![\w-])(?:\+?1[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]\d{3}[\s.-]\d{4}(?![\w-])")
_SHORT_CODE_RE = re.compile(r"(?<![\w-])\d{5,6}(?![\w-])")


def _phone_digits(digits):
    """Say a phone number the way people say it: one, eight hundred, six six two, ..."""
    digits = re.sub(r"\D", "", digits)
    parts = []
    if len(digits) == 11 and digits.startswith("1"):
        parts.append("one")
        digits = digits[1:]
    if len(digits) == 10:
        area, prefix, line = digits[:3], digits[3:6], digits[6:]
        area_words = "eight hundred" if area == "800" else " ".join(_DIGIT_WORDS[int(c)] for c in area)
        parts.append(area_words)
        parts.append(" ".join(_DIGIT_WORDS[int(c)] for c in prefix))
        parts.append(" ".join(_DIGIT_WORDS[int(c)] for c in line))
        return ", ".join(parts)
    return " ".join(_DIGIT_WORDS[int(c)] for c in digits if c.isdigit())


def _under_thousand(n):
    out = []
    if n >= 100:
        out.append(_ONES[n // 100] + " hundred")
        n %= 100
    if n >= 20:
        out.append(_TENS[n // 10])
        if n % 10:
            out.append(_ONES[n % 10])
    elif n >= 10:
        out.append(_ONES[n])
    elif n > 0:
        out.append(_ONES[n])
    return " ".join(out)


def _int_words(n):
    if n == 0:
        return "zero"
    parts = []
    for div, name in ((1000000, "million"), (1000, "thousand")):
        if n >= div:
            parts.append(_under_thousand(n // div) + " " + name)
            n %= div
    if n:
        parts.append(_under_thousand(n))
    return " ".join(parts)


def _number_phrase(raw):
    value = str(raw or "").replace(",", "")
    if "." in value:
        whole, frac = value.split(".", 1)
        base = _int_words(int(whole)) if whole else "zero"
        digits = " ".join(_DIGIT_WORDS[int(c)] for c in frac if c.isdigit())
        return (base + " point " + digits).strip()
    try:
        n = int(value)
    except ValueError:
        return raw
    if n >= 1000000000:
        return " ".join(_DIGIT_WORDS[int(c)] for c in str(n) if c.isdigit())
    return _int_words(n)


def speakable_text(text):
    """Turn digits into words so the local voice says phone numbers and amounts clearly."""
    s = str(text or "")
    s = _PHONE_RE.sub(
        lambda m: " ".join(_DIGIT_WORDS[int(c)] for c in re.sub(r"\D", "", m.group(0))), s)
    s = _LONG_PHONE_RE.sub(lambda m: _phone_digits(m.group(0)), s)
    s = _SHORT_CODE_RE.sub(
        lambda m: " ".join(_DIGIT_WORDS[int(c)] for c in m.group(0)), s)
    s = re.sub(r"\$\s*(\d[\d,]*(?:\.\d+)?)",
               lambda m: _number_phrase(m.group(1)) + " dollars", s)
    s = re.sub(r"(\d[\d,]*(?:\.\d+)?)\s*%",
               lambda m: _number_phrase(m.group(1)) + " percent", s)
    s = re.sub(r"(?<![A-Za-z0-9])\d[\d,]*(?:\.\d+)?(?![A-Za-z0-9])",
               lambda m: _number_phrase(m.group(0)), s)
    return re.sub(r"\s+", " ", s).strip()


def _estimate_word_times(words, speech_dur):
    """Spread the scene's own words across its generated speech for captions."""
    if not words:
        return []
    weights = []
    for w in words:
        core = re.sub(r"[^A-Za-z0-9']", "", w)
        weights.append(max(1, len(core)) + (1 if w[-1:] in ".,!?;:" else 0))
    total_w = float(sum(weights)) or 1.0
    gap = min(0.035, 0.12 * speech_dur / max(1, len(words)))
    usable = max(0.1, speech_dur - gap * max(0, len(words) - 1))
    out = []
    cursor = 0.0
    for k, (word, wt) in enumerate(zip(words, weights)):
        dur = max(0.08, usable * wt / total_w)
        start = cursor
        end = speech_dur if k == len(words) - 1 else min(speech_dur, start + dur)
        if end <= start:
            end = min(speech_dur, start + 0.05)
        out.append({"text": word, "start": round(start, 3), "end": round(end, 3)})
        cursor = end + gap
    return out


def _extract_voice_ref(clip_path, out_wav, seconds=20.0):
    """Take up to 20 seconds of mono speech from the talking clip as the voice sample."""
    try:
        ffmpeg(["-i", clip_path, "-t", "%.2f" % seconds, "-vn", "-ac", "1", "-ar", "24000", out_wav])
    except MediaError as e:
        raise VoiceError("Could not read sound from the talking clip: %s" % e) from None
    if not os.path.isfile(out_wav) or os.path.getsize(out_wav) < 4000:
        raise VoiceError("The talking clip has no usable sound for My voice.")
    return out_wav


def _load_clone_model(log=print):
    """Load the local Sopro voice clone model once and keep it in memory."""
    global _SOPRO_MODEL_CACHE
    if _SOPRO_MODEL_CACHE is not None:
        return _SOPRO_MODEL_CACHE
    with _SOPRO_LOCK:
        if _SOPRO_MODEL_CACHE is not None:
            return _SOPRO_MODEL_CACHE
        try:
            from sopro import SoproTTS
        except Exception as e:  # noqa: BLE001 - optional package import
            raise VoiceError("My voice needs the local voice tool 'sopro'. Install it in the studio venv with: .venv\\Scripts\\python.exe -m pip install sopro (%s)" % e) from None
        log("    Loading the local voice clone model (Sopro, CPU)...")
        try:
            _SOPRO_MODEL_CACHE = SoproTTS.from_pretrained(SOPRO_MODEL, device="cpu")
        except Exception as e:  # noqa: BLE001 - download or model load error
            raise VoiceError("Could not load the voice clone model. Check the internet connection for the first model download, then try again. (%s)" % e) from None
        return _SOPRO_MODEL_CACHE


def _clone_reference(model, clip_path, ref_wav):
    """Prepare (and cache) the voice sample from the talking clip."""
    key = (os.path.abspath(clip_path), os.path.getmtime(clip_path), os.path.getsize(clip_path))
    cached = _SOPRO_REF_CACHE.get(key)
    if cached is not None:
        return cached
    _extract_voice_ref(clip_path, ref_wav)
    try:
        ref = model.prepare_reference(ref_audio_path=ref_wav)
    except Exception as e:  # noqa: BLE001 - model audio error
        raise VoiceError("Could not learn your voice from the talking clip: %s" % e) from None
    _SOPRO_REF_CACHE.clear()
    _SOPRO_REF_CACHE[key] = ref
    return ref


def narrate_clone(cfg, script, project_dir, clip_path, log=print, progress=None):
    """Read every scene's script in a voice cloned from the talking clip.

    Creates:
      project_dir/voice/voice_ref.wav  (up to 20 s sample taken from the clip)
      project_dir/voice/raw_XX.wav     (scene speech from the cloned voice)
      project_dir/voice/scene_XX.mp3   (with a short pause at the end)
      project_dir/narration.mp3        (all scenes joined, used for captions + mux)
    """
    pad = max(0.0, float((cfg.get("video") or {}).get("scenePause", 0.35)))
    scenes = script.get("scenes") or []
    if not scenes:
        raise VoiceError("The script has no scenes.")
    voice_dir = os.path.join(project_dir, "voice")
    os.makedirs(voice_dir, exist_ok=True)
    model = _load_clone_model(log=log)
    ref = _clone_reference(model, clip_path, os.path.join(voice_dir, "voice_ref.wav"))

    out_scenes = []
    scene_files = []
    cursor = 0.0
    n = len(scenes)
    for i, sc in enumerate(scenes):
        text = str(sc.get("narration", "")).strip()
        if not text:
            raise VoiceError("Scene %d has no narration." % (i + 1))
        if progress:
            progress(i / n, "voice", "Narrating scene %d of %d in your voice" % (i + 1, n))
        raw = os.path.join(voice_dir, "raw_%02d.wav" % (i + 1))
        scene_mp3 = os.path.join(voice_dir, "scene_%02d.mp3" % (i + 1))
        spoken = speakable_text(text)
        try:
            audio_tensor = model.synthesize(spoken, ref=ref, lang="en")
            model.save_wav(raw, audio_tensor)
        except Exception as e:  # noqa: BLE001 - model generation error
            raise VoiceError("Voice cloning failed on scene %d: %s" % (i + 1, e)) from None
        if not os.path.isfile(raw) or os.path.getsize(raw) < 2000:
            raise VoiceError("Voice cloning returned no audio for scene %d." % (i + 1))
        speech_dur = ffprobe_duration(raw)
        actual, scene_mp3 = _pad_scene_file(raw, scene_mp3, pad, speech_dur)
        out_scenes.append({
            "index": i + 1,
            "start": round(cursor, 3),
            "duration": round(actual, 3),
            "speechEnd": round(min(speech_dur, actual), 3),
            "words": _estimate_word_times(text.split(), speech_dur),
        })
        scene_files.append(scene_mp3)
        cursor += actual
        if progress:
            progress((i + 1) / n, "voice", "Narrated scene %d of %d in your voice" % (i + 1, n))

    narration = os.path.join(project_dir, "narration.mp3")
    total = _join_scene_files(scene_files, narration)
    log("    My voice ready: %d scenes, %.1f seconds (cloned from %s)." % (
        len(scenes), total, os.path.basename(clip_path)))
    return {"file": "narration.mp3", "duration": round(total, 3),
            "voice": "my voice (cloned from clip)", "scenes": out_scenes,
            "tool": "Sopro TTS (local voice clone, CPU)", "cloned": True}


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
