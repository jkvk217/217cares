"""Projects, background jobs, and the production steps for Illinois Help Network videos.

The web dashboard (server.py) calls these functions. They can also be run from
the command line for a headless test:

    youtube\\.venv\\Scripts\\python.exe youtube\\pipeline.py selftest
    youtube\\.venv\\Scripts\\python.exe youtube\\pipeline.py new money-week-plan
    youtube\\.venv\\Scripts\\python.exe youtube\\pipeline.py produce <project_id>
"""

import json
import os
import queue
import re
import shutil
import sys
import threading
import time
import traceback
import uuid
from datetime import datetime, timezone

import captions as captions_mod
import ideas as ideas_mod
import llm
import musicgen
import references as refs_mod
import render as render_mod
import script_writer
import social as social_mod
import storage
import validate
import visuals as visuals_mod
import voice as voice_mod
import youtube_upload
from storage import BASE, CONFIG_PATH, LOCK, PROJECTS, RESOURCES_PATH, STATE_PATH, TOPICS_PATH, now_iso, slugify

STATUS_LABELS = {
    "queued": "Queued",
    "writing": "Writing script",
    "script_ready": "Script ready",
    "producing": "Producing video",
    "ready_for_review": "Ready for review",
    "approved": "Approved",
    "rejected": "Rejected",
    "failed": "Failed",
    "uploaded": "Uploaded (not public)",
    "scheduled": "Scheduled on YouTube",
    "published": "Published",
}

STATUS_ORDER = ["ready_for_review", "script_ready", "writing", "producing", "approved", "scheduled",
                "uploaded", "published", "rejected", "failed", "queued"]

PID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")


class PipelineError(RuntimeError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


# --------------------------------------------------------------------------- #
# Shared files: config, state, topics, resources
# --------------------------------------------------------------------------- #

def load_config():
    cfg = storage.load_json(CONFIG_PATH, {}) or {}
    cfg.setdefault("channel", {"name": "Illinois Help Network", "siteUrl": "", "tagline": "", "referenceChannels": []})
    cfg["channel"].setdefault("referenceChannels", [])
    cfg.setdefault("categories", ["money", "housing", "mind", "rebuild", "community", "humor"])
    cfg.setdefault("categoryLabels", {})
    cfg.setdefault("voice", {"name": "en-US-AvaMultilingualNeural", "rate": "-4%", "pitch": "-2Hz"})
    cfg.setdefault("video", {})
    cfg["video"].setdefault("orientation", "vertical")
    cfg["video"].setdefault("presenter", {"mode": "off", "photo": "", "clip": ""})
    cfg["video"].setdefault("watermark", {"enabled": False, "position": "top-right", "size": "medium", "transparency": 0.25, "image": "", "shape": "original"})
    cfg.setdefault("ai", {"provider": "auto", "ollama": {"url": "http://127.0.0.1:11434", "model": "qwen2.5:7b"}})
    cfg["ai"].setdefault("ollama", {"url": "http://127.0.0.1:11434", "model": "qwen2.5:7b"})
    cfg.setdefault("upload", {"privacy": "private", "categoryId": "22", "defaultTags": []})
    cfg.setdefault("limits", {})
    cfg.setdefault("models", {})
    return cfg


def save_config(cfg):
    with LOCK:
        storage.save_json(CONFIG_PATH, cfg)


def merge_config(patch):
    """Apply a partial update from the settings screen. Only known keys are merged."""
    cfg = load_config()
    allowed_top = {"channel", "voice", "video", "ai", "upload", "limits", "models", "language"}
    for key, value in (patch or {}).items():
        if key not in allowed_top:
            continue
        if isinstance(value, dict):
            cur = cfg.get(key)
            if not isinstance(cur, dict):
                cur = {}
            for k, v in value.items():
                if key == "channel" and k == "referenceChannels":
                    continue  # references are managed by their own endpoints
                if isinstance(v, dict) and isinstance(cur.get(k), dict):
                    merged = dict(cur[k])
                    merged.update(v)
                    cur[k] = merged
                else:
                    cur[k] = v
            cfg[key] = cur
        else:
            cfg[key] = value
    save_config(cfg)
    return cfg


def load_state():
    state = storage.load_json(STATE_PATH, {}) or {}
    state.setdefault("usedTopics", {})
    state.setdefault("published", [])
    state.setdefault("categoryTurn", 0)
    return state


def save_state(state):
    storage.save_json(STATE_PATH, state)


def load_topics():
    return ideas_mod.load_topics_doc()


def load_resources():
    return ideas_mod.load_resources()


# --------------------------------------------------------------------------- #
# Project store
# --------------------------------------------------------------------------- #

def project_dir(pid):
    if not PID_RE.match(str(pid or "")):
        raise PipelineError("Invalid project id.")
    return os.path.join(PROJECTS, pid)


def load_project(pid):
    p = storage.load_json(os.path.join(project_dir(pid), "project.json"))
    if not p:
        raise PipelineError("Project not found: %s" % pid, 404)
    return p


def save_project(p):
    p["updatedAt"] = now_iso()
    storage.save_json(os.path.join(project_dir(p["id"]), "project.json"), p)
    return p


def _proj_log(p, message):
    logs = p.setdefault("logs", [])
    logs.append("%s  %s" % (now_iso(), message))
    if len(logs) > 250:
        del logs[:-250]


def summary(p):
    out = p.get("output") or {}
    yt = p.get("youtube") or {}
    return {
        "id": p["id"],
        "title": p.get("title") or (p.get("topic") or {}).get("title", ""),
        "category": p.get("category", ""),
        "topicId": p.get("topicId", ""),
        "status": p.get("status", ""),
        "statusLabel": STATUS_LABELS.get(p.get("status", ""), p.get("status", "")),
        "inLibrary": p.get("inLibrary", True) is not False,
        "createdAt": p.get("createdAt", ""),
        "updatedAt": p.get("updatedAt", ""),
        "error": p.get("error"),
        "hasScript": bool(p.get("script")),
        "scriptSource": (p.get("scriptMeta") or {}).get("source", ""),
        "scriptWarning": (p.get("scriptMeta") or {}).get("warning", ""),
        "validationErrors": p.get("validationErrors") or [],
        "hasVideo": bool(out.get("video")) and not out.get("stale"),
        "stale": bool(out.get("stale")),
        "duration": out.get("duration"),
        "version": out.get("version"),
        "renderedAt": out.get("renderedAt", ""),
        "aiImages": sum(1 for im in out.get("images") or [] if im.get("source") == "pollinations"),
        "localImages": sum(1 for im in out.get("images") or [] if im.get("source") == "local-card"),
        "approved": bool((p.get("approval") or {}).get("approved")),
        "approvalNote": (p.get("approval") or {}).get("note", ""),
        "rejectionNote": p.get("rejectionNote", ""),
        "youtube": {"videoId": yt.get("videoId", ""), "url": yt.get("url", ""), "privacy": yt.get("privacy", ""),
                    "publishAt": yt.get("publishAt", ""), "uploadedAt": yt.get("uploadedAt", "")} if yt else None,
    }


def list_projects():
    if not os.path.isdir(PROJECTS):
        return []
    items = []
    for name in os.listdir(PROJECTS):
        path = os.path.join(PROJECTS, name, "project.json")
        if os.path.isfile(path):
            try:
                items.append(summary(storage.load_json(path)))
            except Exception:  # noqa: BLE001 - skip a broken folder
                continue
    order = {s: i for i, s in enumerate(STATUS_ORDER)}
    items.sort(key=lambda x: (order.get(x["status"], 99), _neg_time(x["updatedAt"])))
    return items


def _neg_time(text):
    return "".join(chr(0x10FFFF - ord(c)) if ord(c) < 0x110000 else c for c in str(text or ""))


def pick_next_topic(cfg, state):
    topics = load_topics().get("topics") or []
    used = state.get("usedTopics") or {}
    unused = [t for t in topics if t.get("id") not in used]
    if not unused:
        raise PipelineError("Every topic in the queue has been used. Generate new ideas or add a topic first.")
    cats = cfg.get("categories") or []
    turn = int(state.get("categoryTurn") or 0)
    if cats:
        for k in range(len(cats)):
            cat = cats[(turn + k) % len(cats)]
            for t in unused:
                if t.get("category") == cat:
                    return t, (turn + k) % len(cats)
    return unused[0], turn


def create_project(cfg=None, state=None, topic=None, topic_id=None, custom=None):
    cfg = cfg or load_config()
    state = state or load_state()
    if not topic:
        if topic_id:
            topic = next((t for t in load_topics().get("topics") or [] if t.get("id") == topic_id), None)
            if not topic:
                raise PipelineError("Topic not found: %s" % topic_id)
        elif custom:
            topic = _clean_custom_topic(cfg, custom)
        else:
            topic, next_turn = pick_next_topic(cfg, state)
            state["categoryTurn"] = next_turn

    now = now_iso()
    base_id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + slugify(topic.get("title"), "video")[:28]
    pid = base_id
    n = 2
    while os.path.exists(os.path.join(PROJECTS, pid)):
        pid = "%s-%d" % (base_id, n)
        n += 1
    project = {
        "id": pid,
        "topicId": topic.get("id", ""),
        "topic": topic,
        "category": topic.get("category", ""),
        "title": topic.get("title", ""),
        "status": "queued",
        "script": None,
        "scriptMeta": None,
        "scriptAtRender": None,
        "validationErrors": [],
        "approval": {"approved": False, "note": "", "decidedAt": ""},
        "rejectionNote": "",
        "audio": dict(AUDIO_DEFAULTS),
        "social": None,
        "output": None,
        "youtube": None,
        "error": None,
        "logs": [],
        "createdAt": now,
        "updatedAt": now,
    }
    _proj_log(project, "Project created from topic: %s" % topic.get("title", ""))
    with LOCK:
        save_project(project)
        if topic.get("id") and any(t.get("id") == topic.get("id") for t in load_topics().get("topics") or []):
            st = load_state()
            st.setdefault("usedTopics", {})[topic["id"]] = {"projectId": pid, "at": now}
            if state.get("categoryTurn") is not None and state["categoryTurn"] != st.get("categoryTurn"):
                st["categoryTurn"] = state["categoryTurn"]
            save_state(st)
    return project


def _clean_custom_topic(cfg, custom):
    cats = cfg.get("categories") or []
    category = str(custom.get("category") or "").strip()
    if category not in cats:
        raise PipelineError("Choose a valid category.")
    title = re.sub(r"\s+", " ", str(custom.get("title") or "")).strip()
    if not (6 <= len(title) <= 75):
        raise PipelineError("The title must be 6 to 75 characters long.")
    points = custom.get("points") or []
    if isinstance(points, str):
        points = [x.strip() for x in points.splitlines() if x.strip()]
    points = [re.sub(r"\s+", " ", str(x)).strip() for x in points if str(x).strip()]
    if not (3 <= len(points) <= 5):
        raise PipelineError("Add 3 to 5 talking points, one per line.")
    by_id = {r["id"]: r for r in load_resources()}
    rids = [str(x) for x in (custom.get("resources") or []) if str(x) in by_id]
    if not rids:
        raise PipelineError("Choose at least one help resource.")
    if category == "mind" and "988" not in rids:
        rids.insert(0, "988")
    return {"id": "custom-" + slugify(title), "category": category, "title": title,
            "points": points, "resources": rids[:5], "createdBy": "owner", "createdAt": now_iso()}


def delete_project(pid):
    p = load_project(pid)
    if (p.get("youtube") or {}).get("videoId"):
        raise PipelineError("This project is already on YouTube and cannot be deleted here.")
    if _active_for(pid):
        raise PipelineError("A task is running for this project. Wait for it to finish first.")
    with LOCK:
        shutil.rmtree(project_dir(pid), ignore_errors=True)


def set_project_library(pid, in_library):
    """Hide a project from the library (files kept) or put it back."""
    p = load_project(pid)
    if _active_for(pid):
        raise PipelineError("A task is running for this project. Wait for it to finish first.")
    with LOCK:
        p["inLibrary"] = bool(in_library)
        p["removedFromLibraryAt"] = "" if in_library else now_iso()
        _proj_log(p, "Project added back to the library." if in_library else "Project removed from projects (files kept).")
        save_project(p)
    return p


def project_validation(p, cfg=None):
    cfg = cfg or load_config()
    if not p.get("script"):
        return ["No script yet."]
    return validate.validate_script(p["script"], p.get("topic") or {}, ideas_mod.resources_for(p.get("topic") or {}), cfg)


AUDIO_DEFAULTS = {"narration": True, "music": False, "musicTone": musicgen.DEFAULT_TONE,
                  "orientation": "vertical", "narrator": "ai"}
ORIENTATIONS = {
    "vertical": {"label": "Vertical", "note": "1080 × 1920 (9:16, Shorts)",
                 "width": 1080, "height": 1920, "srcWidth": 720, "srcHeight": 1280},
    "horizontal": {"label": "Horizontal", "note": "1920 × 1080 (16:9)",
                   "width": 1920, "height": 1080, "srcWidth": 1280, "srcHeight": 720},
    "square": {"label": "Square", "note": "1080 × 1080 (1:1)",
               "width": 1080, "height": 1080, "srcWidth": 1024, "srcHeight": 1024},
}
PRESENTER_MODES = ("voice", "photo", "clip")
NARRATOR_MODES = ("ai", "me")
WATERMARK_POSITIONS = ("top-left", "top-right", "bottom-left", "bottom-right")
WATERMARK_SIZES = ("small", "medium", "large")
VOICE_RE = r"^[a-z]{2}-[A-Z]{2}-[A-Za-z0-9]+Neural$"


def project_audio(p, cfg=None):
    """Per-video options: narration, music, voice, presenter style and watermark."""
    cfg = cfg or load_config()
    a = p.get("audio") if isinstance(p.get("audio"), dict) else {}
    out = dict(AUDIO_DEFAULTS)
    if "narration" in a:
        out["narration"] = bool(a["narration"])
    if "music" in a:
        out["music"] = bool(a["music"])
    else:
        # A project that never saved audio choices keeps the old default: use a music file if one exists.
        out["music"] = bool(render_mod.find_music(cfg))
    tone = str(a.get("musicTone") or "").strip().lower()
    if tone in musicgen.TONE_IDS:
        out["musicTone"] = tone

    vcfg = cfg.get("video") or {}
    g_or = str(vcfg.get("orientation") or "vertical").strip().lower()
    if g_or not in ORIENTATIONS:
        g_or = "vertical"
    or_in = str(a.get("orientation") or "").strip().lower()
    out["orientation"] = or_in if or_in in ORIENTATIONS else g_or
    gvoice = (cfg.get("voice") or {}).get("name") or "en-US-AvaMultilingualNeural"
    voice = str(a.get("voice") or "").strip()
    out["voice"] = voice if re.match(VOICE_RE, voice) else gvoice

    gmode = str((vcfg.get("presenter") or {}).get("mode") or "off").strip().lower()
    pmode = str(a.get("presenter") or "").strip().lower()
    if pmode in PRESENTER_MODES:
        out["presenter"] = pmode
    else:
        out["presenter"] = gmode if gmode in ("photo", "clip") else "voice"
    nmode = str(a.get("narrator") or "ai").strip().lower()
    out["narrator"] = nmode if nmode in NARRATOR_MODES else "ai"

    gwm = vcfg.get("watermark") if isinstance(vcfg.get("watermark"), dict) else {}
    wm_in = a.get("watermark") if isinstance(a.get("watermark"), dict) else {}
    pos = str(wm_in.get("position", gwm.get("position")) or "top-right").strip().lower()
    size = str(wm_in.get("size", gwm.get("size")) or "medium").strip().lower()
    try:
        transparency = float(wm_in.get("transparency", gwm.get("transparency", 0.25)))
    except (TypeError, ValueError):
        transparency = 0.25
    wm_image = os.path.basename(str(gwm.get("image") or "").strip())
    if wm_image and not wm_image.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
        wm_image = ""
    wm_shape = str(wm_in.get("shape", gwm.get("shape")) or "original").strip().lower()
    if wm_shape not in storage.WATERMARK_SHAPES:
        wm_shape = "original"
    out["watermark"] = {
        "enabled": bool(wm_in.get("enabled", gwm.get("enabled", False))),
        "position": pos if pos in WATERMARK_POSITIONS else "top-right",
        "size": size if size in WATERMARK_SIZES else "medium",
        "transparency": round(max(0.0, min(0.8, transparency)), 2),
        "image": wm_image,
        "shape": wm_shape,
    }
    return out


TONE_IDS = ("standard", "light")


def project_tone(p):
    """Tone for the script writer: 'light' for gentle humor, else 'standard'."""
    t = str(p.get("tone") or "").strip().lower()
    if t in TONE_IDS:
        return t
    topic = p.get("topic") or {}
    if str(topic.get("category") or "") == "mind":
        return "standard"
    if str(topic.get("tone") or "").strip().lower() == "light" or str(topic.get("category") or "") == "humor":
        return "light"
    return "standard"


def tone_topic(p):
    """A copy of the project topic with the chosen tone applied for the script writer."""
    topic = dict(p.get("topic") or {})
    if str(topic.get("category") or "") == "mind":
        topic.pop("tone", None)
    elif project_tone(p) == "light":
        topic["tone"] = "light"
    else:
        topic.pop("tone", None)
    return topic


def set_project_tone(pid, tone):
    """Save the script tone for one video: standard, or light (gentle humor)."""
    p = load_project(pid)
    if _active_for(pid):
        raise PipelineError("A task is running for this project. Wait for it to finish.")
    tone = str(tone or "").strip().lower()
    if tone not in TONE_IDS:
        raise PipelineError("Choose the script tone: standard or light (gentle humor).")
    if tone == "light" and str((p.get("topic") or {}).get("category") or "") == "mind":
        raise PipelineError("Gentle humor is not used for mental health ideas.")
    old = project_tone(p)
    p["tone"] = tone
    if tone != old:
        _proj_log(p, "Script tone set to %s." % ("gentle humor (light)" if tone == "light" else "standard"))
    save_project(p)
    return p


def _refresh_output_state(p, cfg=None, reason=""):
    """Mark the rendered video stale when the script or the audio choices changed."""
    out = p.get("output")
    if not out:
        return
    cfg = cfg or load_config()
    stale = p.get("scriptAtRender") != p.get("script")
    past = out.get("audioOptions")
    if not isinstance(past, dict):
        # Videos made before audio options existed: narration on, music only if a music file was used.
        past = {"narration": True, "music": bool(str(out.get("music") or "").strip()),
                "musicTone": out.get("musicTone") or musicgen.DEFAULT_TONE}
    cur = project_audio(p, cfg)
    # Older renders stored only narration, music, and musicTone. Fill the newer keys
    # from the config defaults so they stay valid until an option really changes.
    past_norm = project_audio({"audio": past}, cfg)
    if past_norm != cur:
        stale = True
    was = bool(out.get("stale"))
    out["stale"] = stale
    if stale and not was:
        if p.get("status") in ("ready_for_review", "approved"):
            p["status"] = "script_ready"
        _proj_log(p, reason or "The script or audio options changed after the video was made. Produce the video again before approval.")
    elif not stale and p.get("status") == "script_ready":
        p["status"] = "ready_for_review"


def update_script(pid, script):
    cfg = load_config()
    p = load_project(pid)
    if _active_for(pid):
        raise PipelineError("A task is running for this project. Wait for it to finish first.")
    norm = script_writer.normalize_script(script)
    p["script"] = norm
    p["validationErrors"] = project_validation(p, cfg)
    _refresh_output_state(p, cfg, "Script edited after the video was made. Produce the video again before approval.")
    save_project(p)
    return p


def set_project_audio(pid, patch):
    """Save the per-video options: narration, music, voice, presenter style, watermark."""
    cfg = load_config()
    p = load_project(pid)
    if _active_for(pid):
        raise PipelineError("A task is running for this project. Wait for it to finish first.")
    if not isinstance(patch, dict):
        raise PipelineError("Send the video options as a JSON object.")
    old = project_audio(p, cfg)
    cur = dict(old)
    cur["watermark"] = dict(old["watermark"])
    if "narration" in patch:
        cur["narration"] = bool(patch["narration"])
    if "music" in patch:
        cur["music"] = bool(patch["music"])
    if "musicTone" in patch:
        tone = str(patch["musicTone"] or "").strip().lower()
        if tone not in musicgen.TONE_IDS:
            raise PipelineError("Choose a music tone: " + ", ".join(musicgen.TONE_IDS) + ".")
        cur["musicTone"] = tone
    if "orientation" in patch:
        orient = str(patch["orientation"] or "").strip().lower()
        if orient not in ORIENTATIONS:
            raise PipelineError("Orientation must be vertical (1080 × 1920), horizontal (1920 × 1080), or square (1080 × 1080).")
        cur["orientation"] = orient
    if "voice" in patch:
        name = str(patch["voice"] or "").strip()
        if not re.match(VOICE_RE, name):
            raise PipelineError("Choose a valid narration voice.")
        cur["voice"] = name
    if "presenter" in patch:
        pm = str(patch["presenter"] or "").strip().lower()
        if pm not in PRESENTER_MODES:
            raise PipelineError("Presenter style must be scene images (voice), photo, or clip.")
        cur["presenter"] = pm
    if "narrator" in patch:
        nm = str(patch["narrator"] or "").strip().lower()
        if nm not in NARRATOR_MODES:
            raise PipelineError("Narrator must be ai (AI voice) or me (my voice).")
        cur["narrator"] = nm
    if "watermark" in patch and isinstance(patch["watermark"], dict):
        wsrc = patch["watermark"]
        wm = cur["watermark"]
        if "enabled" in wsrc:
            wm["enabled"] = bool(wsrc["enabled"])
        if "position" in wsrc:
            pos = str(wsrc["position"] or "").strip().lower()
            if pos not in WATERMARK_POSITIONS:
                raise PipelineError("Watermark placement must be top-left, top-right, bottom-left, or bottom-right.")
            wm["position"] = pos
        if "size" in wsrc:
            size = str(wsrc["size"] or "").strip().lower()
            if size not in WATERMARK_SIZES:
                raise PipelineError("Watermark size must be small, medium, or large.")
            wm["size"] = size
        if "transparency" in wsrc:
            try:
                tr = float(wsrc["transparency"])
            except (TypeError, ValueError):
                raise PipelineError("Watermark transparency must be a number from 0 to 0.8.") from None
            if not (0.0 <= tr <= 0.8):
                raise PipelineError("Watermark transparency must be between 0 and 0.8 (0 is solid).")
            wm["transparency"] = round(tr, 2)
        if "shape" in wsrc:
            shape = str(wsrc["shape"] or "original").strip().lower()
            if shape not in storage.WATERMARK_SHAPES:
                raise PipelineError("Watermark shape must be original, square, or circle.")
            wm["shape"] = shape
    p["audio"] = cur
    _refresh_output_state(p, cfg, "Video options changed after the video was made. Produce the video again before approval.")
    if cur != old:
        parts = []
        if cur["narration"] != old["narration"]:
            parts.append("narration " + ("on" if cur["narration"] else "off"))
        if cur["music"] != old["music"] or cur["musicTone"] != old["musicTone"]:
            parts.append("background music " + (("on (tone: " + musicgen.tone_label(cur["musicTone"]).lower() + ")") if cur["music"] else "off"))
        if cur["orientation"] != old["orientation"]:
            ofmt = ORIENTATIONS[cur["orientation"]]
            parts.append("format %s (%d × %d)" % (ofmt["label"].lower(), ofmt["width"], ofmt["height"]))
        if cur["voice"] != old["voice"]:
            parts.append("voice " + cur["voice"])
        if cur["presenter"] != old["presenter"]:
            parts.append("presenter " + ("scene images only" if cur["presenter"] == "voice" else cur["presenter"]))
        if cur["narrator"] != old["narrator"]:
            parts.append("narrator " + ("my voice (cloned from the talking clip)" if cur["narrator"] == "me" else "AI voice"))
        if cur["watermark"] != old["watermark"]:
            w = cur["watermark"]
            parts.append("watermark " + (("on (%s, %s, %d%% see-through)" % (
                w["position"], w["size"], int(round(w["transparency"] * 100)))) if w["enabled"] else "off"))
        if parts:
            _proj_log(p, "Video options: " + "; ".join(parts) + ".")
    save_project(p)
    return p


def save_social(pid, patch):
    """Save edited social media posts for one video. Posts are drafts only."""
    cfg = load_config()
    p = load_project(pid)
    if _active_for(pid):
        raise PipelineError("A task is running for this project. Wait for it to finish first.")
    posts_in = patch.get("posts") if isinstance(patch, dict) else None
    if not isinstance(posts_in, dict):
        raise PipelineError("Send the posts as a JSON object with one text per platform.")
    social = p.get("social") if isinstance(p.get("social"), dict) else {}
    cur = dict(social.get("posts") or {})
    changed = False
    for key in social_mod.PLATFORM_IDS:
        if key in posts_in:
            val = str(posts_in[key] or "").strip()[:5000]
            if cur.get(key) != val:
                cur[key] = val
                changed = True
    topic = p.get("topic") or {}
    resources = ideas_mod.resources_for(topic)
    social["posts"] = cur
    social["updatedAt"] = now_iso()
    social.setdefault("generatedAt", "")
    if changed:
        social["source"] = "manual"
        social["warning"] = ""
        _proj_log(p, "Social posts edited by the channel owner.")
    social["validationErrors"] = validate.validate_social_posts(cur, topic, resources, cfg) if cur else []
    p["social"] = social
    save_project(p)
    return p


def generate_social(pid):
    """Draft social media posts with AI when available, else the built-in template."""
    cfg = load_config()
    p = load_project(pid)
    if not p.get("script"):
        raise PipelineError("Write a script first.")
    if _active_for(pid):
        raise PipelineError("A task is running for this project. Wait for it to finish first.")
    topic = p.get("topic") or {}
    resources = ideas_mod.resources_for(topic)
    posts, meta = social_mod.write_posts(cfg, p["script"], topic, resources, log=print)
    p = load_project(pid)
    errs = validate.validate_social_posts(posts, topic, resources, cfg)
    now = now_iso()
    p["social"] = {"source": meta.get("source", "template"), "model": meta.get("model", ""),
                   "warning": meta.get("warning", ""), "generatedAt": now, "updatedAt": now,
                   "posts": posts, "validationErrors": errs}
    _proj_log(p, "Social posts drafted (source: %s). %s" % (meta.get("source"), meta.get("warning") or ""))
    save_project(p)
    return p


def regenerate_description(pid):
    """Draft only the YouTube description (script.description) with AI or the template."""
    cfg = load_config()
    p = load_project(pid)
    if not p.get("script"):
        raise PipelineError("Write a script first.")
    if _active_for(pid):
        raise PipelineError("A task is running for this project. Wait for it to finish first.")
    topic = p.get("topic") or {}
    resources = ideas_mod.resources_for(topic)
    desc, meta = script_writer.write_description(cfg, p["script"], topic, resources, log=print)
    p = load_project(pid)
    script = dict(p["script"])
    script["description"] = desc
    p["script"] = script_writer.normalize_script(script)
    p["validationErrors"] = project_validation(p, cfg)
    _refresh_output_state(p, cfg, "The YouTube description was edited after the video was made. Produce the video again before approval.")
    _proj_log(p, "YouTube description drafted (source: %s). %s" % (meta.get("source"), meta.get("warning") or ""))
    save_project(p)
    return p


def approve_project(pid, note=""):
    p = load_project(pid)
    out = p.get("output")
    if not out or not out.get("video"):
        raise PipelineError("Produce the video before approving it.")
    if out.get("stale"):
        raise PipelineError("The script changed after the video was produced. Produce the video again first.")
    if p.get("status") not in ("ready_for_review", "rejected"):
        raise PipelineError("This video is not waiting for review (status: %s)." % STATUS_LABELS.get(p.get("status"), p.get("status")))
    p["approval"] = {"approved": True, "note": str(note or "").strip()[:500], "decidedAt": now_iso()}
    p["rejectionNote"] = ""
    p["status"] = "approved"
    p["error"] = None
    _proj_log(p, "Approved by the channel owner." + (" Note: " + p["approval"]["note"] if p["approval"]["note"] else ""))
    save_project(p)
    return p


def reject_project(pid, note=""):
    p = load_project(pid)
    if p.get("status") not in ("ready_for_review", "approved"):
        raise PipelineError("Only a video in review or approved can be rejected.")
    note = str(note or "").strip()[:500]
    if not note:
        raise PipelineError("Write a short note that says what needs to change.")
    p["approval"] = {"approved": False, "note": "", "decidedAt": now_iso()}
    p["rejectionNote"] = note
    p["status"] = "rejected"
    _proj_log(p, "Rejected by the channel owner. Note: " + note)
    save_project(p)
    return p


def reopen_project(pid):
    p = load_project(pid)
    if p.get("status") not in ("rejected", "approved"):
        raise PipelineError("Only a rejected or approved project can be sent back to editing.")
    p["status"] = "script_ready" if not p.get("output") or p["output"].get("stale") else "ready_for_review"
    p["error"] = None
    _proj_log(p, "Reopened for editing.")
    save_project(p)
    return p


# --------------------------------------------------------------------------- #
# Jobs
# --------------------------------------------------------------------------- #

JOBS = {}
_JOBS_LOCK = threading.Lock()
_QUEUE = queue.Queue()
_WORKER = None


def _job_set(job, **fields):
    with _JOBS_LOCK:
        job.update(fields)


def _job_log(job, message):
    text = str(message)
    print(text, flush=True)
    with _JOBS_LOCK:
        log = job.setdefault("log", [])
        log.append("%s  %s" % (now_iso(), text))
        if len(log) > 300:
            del log[:-300]


def _new_job(kind, project_id=None):
    jid = uuid.uuid4().hex[:12]
    job = {"id": jid, "kind": kind, "projectId": project_id, "status": "queued", "stage": "queued",
           "percent": 0, "message": "Waiting in line", "error": "", "result": None, "log": [],
           "createdAt": now_iso(), "startedAt": "", "finishedAt": ""}
    with _JOBS_LOCK:
        JOBS[jid] = job
        # Keep the job table small.
        finished = [j for j in JOBS.values() if j["status"] in ("done", "error")]
        finished.sort(key=lambda j: j.get("finishedAt") or "")
        for old in finished[:-30]:
            JOBS.pop(old["id"], None)
    return job


def get_job(jid):
    with _JOBS_LOCK:
        job = JOBS.get(jid)
        return json.loads(json.dumps(job)) if job else None


def active_jobs():
    with _JOBS_LOCK:
        return [json.loads(json.dumps(j)) for j in JOBS.values() if j["status"] in ("queued", "running")]


def recent_jobs(limit=8):
    with _JOBS_LOCK:
        items = [json.loads(json.dumps(j)) for j in JOBS.values() if j["status"] in ("done", "error")]
    items.sort(key=lambda j: j.get("finishedAt") or "", reverse=True)
    return items[:limit]


def _active_for(pid, kind=None):
    with _JOBS_LOCK:
        for j in JOBS.values():
            if j.get("projectId") == pid and j["status"] in ("queued", "running"):
                if kind is None or j["kind"] == kind:
                    return json.loads(json.dumps(j))
    return None


def _run_job(job, target, kwargs):
    _job_set(job, status="running", stage="starting", startedAt=now_iso(), message="Starting")
    try:
        result = target(job, **kwargs)
        _job_set(job, status="done", stage="done", percent=100, message="Finished", result=result,
                 finishedAt=now_iso())
    except Exception as e:  # noqa: BLE001 - every failure must reach the dashboard
        known = (llm.LLMError, voice_mod.VoiceError, render_mod.RenderError, PipelineError,
                 youtube_upload.UploadError, script_writer.ScriptError, refs_mod.ReferenceError_)
        if not isinstance(e, known):
            traceback.print_exc()
        msg = str(e) or e.__class__.__name__
        _job_log(job, "ERROR: " + msg)
        _job_set(job, status="error", error=msg, message=msg, finishedAt=now_iso())
        pid = job.get("projectId")
        if pid and job["kind"] in ("produce", "script"):
            try:
                p = load_project(pid)
                p["error"] = {"stage": job.get("stage") or job["kind"], "message": msg, "at": now_iso()}
                p["status"] = "failed"
                _proj_log(p, "ERROR during %s: %s" % (job.get("stage") or job["kind"], msg))
                save_project(p)
            except Exception:  # noqa: BLE001
                traceback.print_exc()
        elif pid and job["kind"] == "upload":
            # A failed upload keeps the project approved so it can be retried.
            try:
                p = load_project(pid)
                p["error"] = {"stage": "upload", "message": msg, "at": now_iso()}
                _proj_log(p, "ERROR during upload: " + msg)
                save_project(p)
            except Exception:  # noqa: BLE001
                traceback.print_exc()


def _worker_loop():
    while True:
        job, target, kwargs = _QUEUE.get()
        try:
            _run_job(job, target, kwargs)
        finally:
            _QUEUE.task_done()


def ensure_worker():
    global _WORKER
    with _JOBS_LOCK:
        if _WORKER is None or not _WORKER.is_alive():
            _WORKER = threading.Thread(target=_worker_loop, name="pipeline-worker", daemon=True)
            _WORKER.start()


def enqueue(kind, job_project_id, target, **kwargs):
    ensure_worker()
    if job_project_id and _active_for(job_project_id):
        raise PipelineError("A task is already running for this project. Wait for it to finish.")
    if kind == "ideas":
        with _JOBS_LOCK:
            if any(j["kind"] == "ideas" and j["status"] in ("queued", "running") for j in JOBS.values()):
                raise PipelineError("The idea generator is already running.")
    job = _new_job(kind, job_project_id)
    _QUEUE.put((job, target, kwargs))
    return job


# --------------------------------------------------------------------------- #
# Job targets
# --------------------------------------------------------------------------- #

def job_script(job, project_id):
    cfg = load_config()
    p = load_project(project_id)
    log = lambda m: _job_log(job, m)
    _proj_log(p, "Writing script for: " + p["title"])
    p["status"] = "writing"
    p["error"] = None
    save_project(p)
    _job_set(job, stage="script", percent=20, message="Asking the AI writer for a draft")
    if project_tone(p) == "light":
        _proj_log(p, "Script tone: gentle humor (light).")
    script, meta = script_writer.write_script(cfg, tone_topic(p), ideas_mod.resources_for(p["topic"]), log=log)
    p = load_project(project_id)
    out = p.get("output")
    if out and p.get("scriptAtRender") != script:
        out["stale"] = True
    p["script"] = script
    p["scriptMeta"] = meta
    p["title"] = script["title"]
    p["validationErrors"] = project_validation(p, cfg)
    p["status"] = "script_ready"
    p["error"] = None
    _proj_log(p, "Script ready (source: %s). %s" % (meta.get("model") or meta.get("source"), meta.get("warning") or ""))
    save_project(p)
    return {"source": meta.get("source"), "model": meta.get("model", ""), "warning": meta.get("warning", "")}


def job_ideas(job, category, count):
    cfg = load_config()
    log = lambda m: _job_log(job, m)
    _job_set(job, stage="ideas", percent=25, message="Generating %d new idea(s)" % int(count))
    result = ideas_mod.generate_ideas(cfg, category, int(count), log=log)
    _job_log(job, "Added %d new idea(s) to the queue (source: %s). %s" % (
        len(result.get("added") or []), result.get("source", "ai"), result.get("warning") or ""))
    return result


def job_produce(job, project_id):
    cfg = load_config()
    p = load_project(project_id)
    if not p.get("script"):
        raise PipelineError("Write a script first.")
    errs = project_validation(p, cfg)
    if errs:
        p["validationErrors"] = errs
        save_project(p)
        raise PipelineError("Fix the content checks before producing: " + errs[0])
    pdir = project_dir(project_id)
    log = lambda m: _job_log(job, m)
    version = int((p.get("output") or {}).get("version") or 0) + 1
    aopts = project_audio(p, cfg)
    run_cfg = json.loads(json.dumps(cfg))
    run_cfg.setdefault("voice", {})["name"] = aopts["voice"]
    vrun = run_cfg.setdefault("video", {})
    ofmt = ORIENTATIONS[aopts["orientation"]]
    vrun["orientation"] = aopts["orientation"]
    vrun["width"] = ofmt["width"]
    vrun["height"] = ofmt["height"]
    vrun["imageSourceWidth"] = ofmt["srcWidth"]
    vrun["imageSourceHeight"] = ofmt["srcHeight"]
    vrun.setdefault("presenter", {})["mode"] = "off" if aopts["presenter"] == "voice" else aopts["presenter"]
    vrun["watermark"] = dict(aopts["watermark"])
    try:
        pres = render_mod.presenter_choice(run_cfg)
        if aopts["narrator"] == "me" and aopts["narration"]:
            render_mod.narrator_clip(run_cfg)
    except render_mod.RenderError as e:
        raise PipelineError(str(e)) from None
    p["status"] = "producing"
    p["error"] = None
    p["validationErrors"] = []
    _proj_log(p, "Production started (version %d)." % version)
    _proj_log(p, "Video options: %s (%d × %d), voice %s, narrator %s, presenter %s, watermark %s." % (
        ofmt["label"].lower(), ofmt["width"], ofmt["height"],
        aopts["voice"],
        "my voice (cloned from the talking clip)" if aopts["narrator"] == "me" else "AI voice",
        "scene images only" if aopts["presenter"] == "voice" else ("me (%s: %s)" % (pres["mode"], pres["name"])),
        ("on (%s, %s, %d%% see-through)" % (aopts["watermark"]["position"], aopts["watermark"]["size"],
                                            int(round(aopts["watermark"]["transparency"] * 100)))) if aopts["watermark"]["enabled"] else "off"))
    save_project(p)

    def prog(lo, hi):
        def cb(frac, stage, detail):
            _job_set(job, stage=stage, percent=round(lo + (hi - lo) * max(0.0, min(1.0, float(frac))), 1),
                     message=detail)
        return cb

    if aopts["narration"]:
        if aopts["narrator"] == "me":
            _job_set(job, stage="voice", percent=3, message="Cloning your voice from the talking clip")
            clip_path = render_mod.narrator_clip(run_cfg)
            audio = voice_mod.narrate_clone(run_cfg, p["script"], pdir, clip_path, log=log, progress=prog(3, 25))
            p = load_project(project_id)
            _proj_log(p, "My voice narration ready: %d scenes, %.1f seconds (cloned from %s)." % (
                len(audio.get("scenes") or []), audio.get("duration", 0), os.path.basename(clip_path)))
        else:
            _job_set(job, stage="voice", percent=3, message="Narrating scenes")
            audio = voice_mod.narrate(run_cfg, p["script"], pdir, log=log, progress=prog(3, 25))
            p = load_project(project_id)
            _proj_log(p, "Narration ready: %d scenes, %.1f seconds." % (len(audio.get("scenes") or []), audio.get("duration", 0)))
    else:
        _job_set(job, stage="voice", percent=20, message="Narration is off: timing the captions")
        audio = voice_mod.fixed_timing(run_cfg, p["script"])
        p = load_project(project_id)
        _proj_log(p, "Narration is off for this video. Captions are timed for reading (%.1f seconds)." % audio["duration"])
    save_project(p)

    _job_set(job, stage="visuals", percent=26, message="Creating scene visuals")
    images, _outro = visuals_mod.generate_images(run_cfg, p["script"], p["topic"], project_id, pdir, log=log, progress=prog(26, 60))

    _job_set(job, stage="captions", percent=62, message="Timing the captions")
    chunks = captions_mod.build_chunks(audio)
    cap_dir = os.path.join(pdir, "captions")
    vcfg = run_cfg.get("video") or {}
    cap_pngs = captions_mod.render_caption_pngs(chunks, cap_dir, run_cfg, int(vcfg.get("width", 1080)), int(vcfg.get("height", 1920)))
    captions_mod.write_srt(chunks, os.path.join(pdir, "captions.srt"))
    log("    %d caption cards timed." % len(cap_pngs))

    _job_set(job, stage="render", percent=65, message="Rendering the video")
    rinfo = render_mod.render_video(run_cfg, pdir, p["script"], images, audio, cap_pngs, cap_dir, log=log,
                                    progress=prog(65, 95), audio_opts=aopts)

    _job_set(job, stage="thumbnail", percent=96, message="Making the thumbnail")
    thumb = os.path.join(pdir, "thumbnail.jpg")
    first_img = os.path.join(pdir, images[0]["file"].replace("/", os.sep))
    visuals_mod.make_thumbnail(first_img, p["script"]["title"], thumb, run_cfg)

    p = load_project(project_id)
    p["output"] = {
        "version": version,
        "video": "video.mp4",
        "thumbnail": "thumbnail.jpg",
        "captions": "captions.srt",
        "narration": "narration.mp3" if aopts["narration"] else "",
        "audioOptions": dict(aopts),
        "orientation": aopts["orientation"],
        "narrationOn": bool(rinfo.get("narrationOn", aopts["narration"])),
        "duration": rinfo["duration"],
        "width": rinfo["width"],
        "height": rinfo["height"],
        "music": rinfo["music"],
        "musicTone": rinfo.get("musicTone", ""),
        "captionsShown": rinfo["captionsShown"],
        "narrator": rinfo.get("narrator", "ai"),
        "presenter": rinfo.get("presenter", ""),
        "watermark": rinfo.get("watermark", "off"),
        "images": [{"file": im["file"], "source": im["source"]} for im in images],
        "audio": audio,
        "renderedAt": now_iso(),
        "stale": False,
    }
    p["scriptAtRender"] = json.loads(json.dumps(p["script"]))
    p["status"] = "ready_for_review"
    p["error"] = None
    p["approval"] = {"approved": False, "note": "", "decidedAt": ""}
    _proj_log(p, "Video ready for review (%.1f seconds, version %d). Waiting for owner approval." % (rinfo["duration"], version))
    save_project(p)
    return {"version": version, "duration": rinfo["duration"], "captions": len(cap_pngs),
            "aiImages": sum(1 for im in images if im["source"] == "pollinations"),
            "localImages": sum(1 for im in images if im["source"] == "local-card")}


def _to_utc_iso(value):
    text = str(value or "").strip()
    if not text:
        return ""
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        raise PipelineError("The publish time is not a valid date and time.") from None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def job_upload(job, project_id, privacy="private", publish_at=""):
    cfg = load_config()
    p = load_project(project_id)
    if p.get("status") != "approved":
        raise PipelineError("Only an approved video can be uploaded (status: %s)." % STATUS_LABELS.get(p.get("status"), p.get("status")))
    out = p.get("output") or {}
    if not out.get("video") or out.get("stale"):
        raise PipelineError("Produce the video again; the current video is missing or out of date.")
    if (p.get("youtube") or {}).get("videoId"):
        raise PipelineError("This project was already uploaded (video id %s)." % p["youtube"]["videoId"])
    privacy = privacy if privacy in ("private", "unlisted", "public") else "private"
    publish_iso = _to_utc_iso(publish_at)
    if publish_iso:
        if publish_iso <= datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"):
            raise PipelineError("The publish time is in the past. Choose a future time.")
        privacy = "private"  # YouTube requires private with publishAt
    log = lambda m: _job_log(job, m)
    pdir = project_dir(project_id)
    p["error"] = None
    _proj_log(p, "Upload started (privacy: %s%s)." % (privacy, ", scheduled for " + publish_iso if publish_iso else ""))
    save_project(p)
    _job_set(job, stage="upload", percent=10, message="Uploading to YouTube")

    def prog(frac):
        _job_set(job, stage="upload", percent=round(10 + 80 * frac, 1), message="Uploading to YouTube (%d%%)" % int(frac * 100))

    upload_script = dict(p["script"])
    upload_script["tags"] = script_writer.ensure_category_tag(upload_script.get("tags"), cfg, p.get("topic") or {})
    res = youtube_upload.upload(cfg, upload_script, os.path.join(pdir, "video.mp4"),
                                os.path.join(pdir, "thumbnail.jpg"), privacy, publish_iso,
                                log=log, progress=prog)
    p = load_project(project_id)
    p["youtube"] = {"videoId": res["videoId"], "url": res["url"], "privacy": privacy,
                    "publishAt": publish_iso, "uploadedAt": now_iso(),
                    "thumbnailSet": bool(res.get("thumbnail")), "containsSyntheticMedia": True}
    if publish_iso:
        p["status"] = "scheduled"
    elif privacy == "public":
        p["status"] = "published"
    else:
        p["status"] = "uploaded"
    p["error"] = None
    _proj_log(p, "Uploaded to YouTube as %s (video id %s)." % (p["status"], res["videoId"]))
    save_project(p)
    with LOCK:
        state = load_state()
        state.setdefault("published", []).append({"projectId": project_id, "videoId": res["videoId"],
                                                  "at": now_iso(), "url": res["url"], "status": p["status"]})
        save_state(state)
    return {"videoId": res["videoId"], "url": res["url"], "status": p["status"], "publishAt": publish_iso}


def clear_connection_upload_errors():
    """Clear old upload errors that only said YouTube was not connected."""
    if not youtube_upload.status().get("connected") or not os.path.isdir(PROJECTS):
        return 0
    cleared = 0
    for name in os.listdir(PROJECTS):
        path = os.path.join(PROJECTS, name, "project.json")
        if not os.path.isfile(path):
            continue
        try:
            p = storage.load_json(path)
        except Exception:  # noqa: BLE001 - keep the cleanup best-effort
            continue
        err = p.get("error")
        msg = str(err.get("message") or "") if isinstance(err, dict) else ""
        if isinstance(err, dict) and err.get("stage") == "upload" and ("not connected" in msg.lower() or "Connect YouTube" in msg):
            p["error"] = None
            _proj_log(p, "Cleared old upload error because YouTube is connected.")
            save_project(p)
            cleared += 1
    return cleared


def job_connect(job):
    _job_set(job, stage="youtube-connect", percent=10, message="Waiting for Google sign-in in the browser")
    log = lambda m: _job_log(job, m)
    res = youtube_upload.connect(log=log)
    clear_connection_upload_errors()
    _job_set(job, percent=95, message="Connected")
    return res


# --------------------------------------------------------------------------- #
# Start helpers used by the server
# --------------------------------------------------------------------------- #

def start_script_job(project_id):
    return enqueue("script", project_id, job_script, project_id=project_id)


def start_ideas_job(category, count):
    return enqueue("ideas", None, job_ideas, category=category, count=int(count))


def start_produce_job(project_id):
    cfg = load_config()
    p = load_project(project_id)
    if not p.get("script"):
        raise PipelineError("Write a script first.")
    errs = project_validation(p, cfg)
    if errs:
        p["validationErrors"] = errs
        save_project(p)
        raise PipelineError("Fix the content checks before producing: " + errs[0])
    return enqueue("produce", project_id, job_produce, project_id=project_id)


def start_upload_job(project_id, privacy, publish_at):
    return enqueue("upload", project_id, job_upload, project_id=project_id, privacy=privacy, publish_at=publish_at)


def start_connect_job():
    return enqueue("connect", None, job_connect)


# --------------------------------------------------------------------------- #
# Overview / health
# --------------------------------------------------------------------------- #

def health(cfg=None):
    cfg = cfg or load_config()
    ffmpeg_ok = os.path.isfile(storage.tool_path("ffmpeg")) or shutil.which("ffmpeg") is not None
    ffprobe_ok = os.path.isfile(storage.tool_path("ffprobe")) or shutil.which("ffprobe") is not None
    music = render_mod.find_music(cfg)
    return {
        "ffmpeg": {"ok": ffmpeg_ok, "detail": "Bundled in youtube/bin" if ffmpeg_ok else "FFmpeg not found"},
        "ffprobe": {"ok": ffprobe_ok, "detail": "Bundled in youtube/bin" if ffprobe_ok else "FFprobe not found"},
        "voice": {"ok": True, "detail": "edge-tts voice %s (free, needs internet)" % (cfg.get("voice") or {}).get("name", "")},
        "ai": llm.status(cfg),
        "images": {"ok": True, "detail": "Pollinations free tier with local branded-card fallback"},
        "youtube": youtube_upload.status(),
        "music": {"ok": True, "detail": "Built-in background music loops: calm, hopeful, warm, light. "
                                           "Choose music for each video in Studio." + ((" Extra music file found: " + os.path.basename(music)) if music else "")},
    }


def overview():
    cfg = load_config()
    state = load_state()
    h = health(cfg)
    projects = list_projects()
    in_library = [p for p in projects if p.get("inLibrary", True)]
    removed = [p for p in projects if not p.get("inLibrary", True)]
    running = {}
    for j in active_jobs():
        if j.get("projectId"):
            running[j["projectId"]] = {"id": j["id"], "kind": j["kind"], "stage": j["stage"],
                                       "percent": j["percent"], "message": j["message"]}
    counts = {}
    for p in in_library:
        counts[p["status"]] = counts.get(p["status"], 0) + 1
    resources = load_resources()
    return {
        "now": now_iso(),
        "channel": cfg.get("channel", {}),
        "categories": cfg.get("categories", []),
        "categoryLabels": cfg.get("categoryLabels", {}),
        "projects": in_library,
        "removedProjects": removed,
        "counts": counts,
        "activeJobs": active_jobs(),
        "recentJobs": recent_jobs(),
        "running": running,
        "topics": {
            "total": len(load_topics().get("topics") or []),
            "unused": sum(1 for t in load_topics().get("topics") or [] if t.get("id") not in (state.get("usedTopics") or {})),
        },
        "resources": [{"id": r["id"], "name": r["name"], "how": r.get("how") or [], "url": r.get("url", ""),
                       "tags": r.get("tags") or [], "note": r.get("note", ""), "lastChecked": r.get("lastChecked", "")}
                      for r in resources],
        "health": h,
        "statusLabels": STATUS_LABELS,
        "ai": h["ai"],
    }


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def _cli(argv):
    def run_sync(kind, target, job_project_id=None, **kwargs):
        job = _new_job(kind, job_project_id)
        _run_job(job, target, kwargs)
        return get_job(job["id"])

    if not argv:
        print(__doc__)
        return 0
    cmd = argv[0]
    if cmd == "selftest":
        cfg = load_config()
        topics = load_topics().get("topics") or []
        bad = 0
        for t in topics:
            script = script_writer.template_script(cfg, t, ideas_mod.resources_for(t))
            errs = validate.validate_script(script, t, ideas_mod.resources_for(t), cfg)
            words = sum(len(s["narration"].split()) for s in script["scenes"])
            if errs:
                bad += 1
                print("FAIL %s: %s" % (t["id"], "; ".join(errs)))
            else:
                print("ok   %-28s %d scenes, %d words" % (t["id"], len(script["scenes"]), words))
        print("\n%d topics, %d failed." % (len(topics), bad))
        h = health(cfg)
        print("Health: ffmpeg=%s ai=%s youtube=%s music=%s" % (
            h["ffmpeg"]["ok"], h["ai"]["active"] or "none", "connected" if h["youtube"]["connected"] else "not connected",
            h["music"]["ok"]))
        return 1 if bad else 0
    if cmd == "health":
        print(json.dumps(health(), indent=2))
        return 0
    if cmd == "list":
        for p in list_projects():
            print("%-52s %-18s %s" % (p["id"], p["status"], p["title"]))
        return 0
    if cmd == "new":
        cfg = load_config()
        if len(argv) > 1:
            p = create_project(cfg=cfg, topic_id=argv[1])
        else:
            p = create_project(cfg=cfg)
        job = run_sync("script", job_script, p["id"], project_id=p["id"])
        p = load_project(p["id"])
        print("Project: %s  status: %s  source: %s" % (p["id"], p["status"], (p.get("scriptMeta") or {}).get("source")))
        if job["status"] != "done":
            print("Script job error:", job["error"])
            return 1
        print("Project id:", p["id"])
        return 0
    if cmd == "produce":
        if len(argv) < 2:
            print("Usage: pipeline.py produce <project_id>")
            return 2
        job = run_sync("produce", job_produce, argv[1], project_id=argv[1])
        print("Result: %s %s" % (job["status"], job.get("error") or job.get("result")))
        return 0 if job["status"] == "done" else 1
    if cmd == "approve":
        if len(argv) < 2:
            print("Usage: pipeline.py approve <project_id>")
            return 2
        p = approve_project(argv[1], argv[2] if len(argv) > 2 else "")
        print("Approved:", p["id"], p["status"])
        return 0
    if cmd == "ideas":
        # pipeline.py ideas <category> <count>
        job = run_sync("ideas", job_ideas, category=argv[1], count=int(argv[2]) if len(argv) > 2 else 3)
        print("Result: %s %s" % (job["status"], job.get("error") or len((job.get("result") or {}).get("added") or [])))
        return 0 if job["status"] == "done" else 1
    print("Unknown command:", cmd)
    return 2


if __name__ == "__main__":
    sys.exit(_cli(sys.argv[1:]))
