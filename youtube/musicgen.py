"""Simple background music loops generated on this computer.

No internet connection and no music files are needed. Each tone is a short,
quiet loop of soft synthesized notes (pads, a bass note and gentle plucked
notes). The result is written as a 16-bit mono WAV file in youtube/cache/music
and reused by later videos.

These are simple generated loops, not finished songs. If you have music you are
allowed to use, you can still put it in youtube/music for older projects.
"""

import array
import math
import os
import wave

from storage import CACHE

SAMPLE_RATE = 44100
DEFAULT_TONE = "calm"

TONES = [
    {"id": "calm", "label": "Calm", "note": "Slow, soft pads. Good for gentle or heavy topics."},
    {"id": "hopeful", "label": "Hopeful", "note": "Rising notes. Warm and forward-looking."},
    {"id": "warm", "label": "Warm", "note": "Mellow low chords. Friendly and steady."},
    {"id": "light", "label": "Light", "note": "Playful and bouncy. Fits a little gentle humor."},
]
TONE_IDS = [t["id"] for t in TONES]

# One chord per bar, four bars in a loop. Notes are MIDI numbers.
_PRESETS = {
    "calm": {
        "bpm": 62, "arp_oct": 12, "arp_level": 0.30, "arp_len": 0.9, "bass_beats": [0],
        "chords": [[48, 55, 60, 64], [45, 52, 57, 60], [41, 48, 53, 57], [43, 50, 55, 59]],
        "arp": [0, 2, 1, 2],
    },
    "hopeful": {
        "bpm": 76, "arp_oct": 12, "arp_level": 0.50, "arp_len": 0.55, "bass_beats": [0],
        "chords": [[43, 50, 55, 59], [48, 55, 60, 64], [45, 52, 57, 60], [50, 57, 62, 66]],
        "arp": [0, 1, 2, 3, 2, 1, 2, 3],
    },
    "warm": {
        "bpm": 66, "arp_oct": 12, "arp_level": 0.28, "arp_len": 1.1, "bass_beats": [0],
        "chords": [[41, 48, 53, 57], [46, 53, 58, 62], [48, 55, 60, 64], [43, 50, 55, 59]],
        "arp": [0, 2, 1],
    },
    "light": {
        "bpm": 104, "arp_oct": 12, "arp_level": 0.55, "arp_len": 0.32, "bass_beats": [0, 2],
        "chords": [[48, 55, 60, 64], [45, 52, 57, 60], [41, 48, 53, 57], [43, 50, 55, 59]],
        "arp": [0, 1, 2, 1, 3, 1, 2, 1],
    },
}


def tone_ids():
    return list(TONE_IDS)


def is_tone(value):
    return str(value or "").strip().lower() in TONE_IDS


def normalize_tone(value):
    v = str(value or "").strip().lower()
    return v if v in TONE_IDS else DEFAULT_TONE


def tone_label(tone):
    tone = normalize_tone(tone)
    for t in TONES:
        if t["id"] == tone:
            return t["label"]
    return "Calm"


def _freq(midi):
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def _add(buf, start, dur, freq, amp, attack=0.02, release=0.08, decay=0.0, harm=0.0):
    """Add one soft note to the sample buffer."""
    sr = SAMPLE_RATE
    i0 = int(start * sr)
    if i0 >= len(buf):
        return
    n = min(int(dur * sr), len(buf) - i0)
    if n <= 0:
        return
    a = max(1, min(n, int(attack * sr)))
    r = max(1, min(n, int(release * sr)))
    w = 2.0 * math.pi * freq / sr
    for k in range(n):
        env = 1.0
        if k < a:
            env = k / a
        elif k > n - r:
            env = max(0.0, (n - k) / r)
        if decay:
            env *= math.exp(-(k / sr) / decay)
        v = math.sin(w * k)
        if harm:
            v += harm * math.sin(2.0 * w * k)
        buf[i0 + k] += amp * env * v


def _synth(tone):
    """Build one loop of samples (floats around -0.6 to 0.6)."""
    p = _PRESETS[normalize_tone(tone)]
    beat = 60.0 / float(p["bpm"])
    bar = beat * 4.0
    n_bars = len(p["chords"])
    total = bar * n_bars
    n_samples = int(round(total * SAMPLE_RATE))
    buf = [0.0] * n_samples
    arp = p["arp"]
    step = bar / len(arp)
    for b, chord in enumerate(p["chords"]):
        t0 = b * bar
        for note in chord:  # soft pad held for the bar
            _add(buf, t0, bar, _freq(note), 0.085, attack=bar * 0.25, release=bar * 0.35, harm=0.15)
        for bi in p["bass_beats"]:  # low steady bass note
            _add(buf, t0 + bi * beat, beat * 1.8, _freq(chord[0] - 12), 0.13,
                 attack=0.02, release=0.25, decay=0.8)
        for s, idx in enumerate(arp):  # gentle plucked notes
            note = chord[idx % len(chord)] + p["arp_oct"]
            _add(buf, t0 + s * step, step * p["arp_len"], _freq(note), 0.22 * p["arp_level"],
                 attack=0.012, release=0.12, decay=step * 0.55)
    peak = max(abs(x) for x in buf) or 1.0
    scale = 0.55 / peak
    return [x * scale for x in buf]


def tone_dir():
    d = os.path.join(CACHE, "music")
    os.makedirs(d, exist_ok=True)
    return d


def tone_path(tone):
    return os.path.join(tone_dir(), "tone-%s.wav" % normalize_tone(tone))


def ensure_tone(tone):
    """Return the path to the WAV loop for this tone, making it if needed."""
    tone = normalize_tone(tone)
    path = tone_path(tone)
    if not os.path.isfile(path) or os.path.getsize(path) < 40000:
        buf = _synth(tone)
        tmp = path + ".tmp"
        pcm = array.array("h", [max(-32767, min(32767, int(round(s * 32767)))) for s in buf])
        with wave.open(tmp, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SAMPLE_RATE)
            w.writeframes(pcm.tobytes())
        os.replace(tmp, path)
    return path
