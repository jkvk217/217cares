"""Local web dashboard server for the Illinois Help Network video studio.

Start it with:
    youtube\\.venv\\Scripts\\python.exe youtube\\server.py
Then open http://127.0.0.1:8765 in a browser (desktop or phone on the same Wi-Fi).

It binds to 127.0.0.1 by default. Use --host 0.0.0.0 only if you want to open
the dashboard from a phone on your home network (there is no login, so do this
only on a network you trust).
"""

import argparse
import io
import json
import mimetypes
import os
import re
import sys
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import ideas as ideas_mod
import llm
import musicgen
import pipeline
import references as refs_mod
import social as social_mod
import storage
import visuals
import voice as voice_mod
from storage import BASE, LOCK, TOPICS_PATH, now_iso, slugify

DASH = os.path.join(BASE, "dashboard")
MAX_BODY = 1_500_000
MAX_UPLOAD = 250_000_000
PRESENTER_EXTS = {
    "photo": (".jpg", ".jpeg", ".png", ".webp"),
    "clip": (".mp4", ".mov", ".m4v", ".webm"),
    "watermark": (".jpg", ".jpeg", ".png", ".webp"),
}
PRESENTER_LABELS = {"photo": "Photo", "clip": "Talking clip", "watermark": "Watermark image"}
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp")

CURATED_VOICES = [
    "en-US-AvaMultilingualNeural",
    "en-US-AndrewMultilingualNeural",
    "en-US-EmmaMultilingualNeural",
    "en-US-BrianMultilingualNeural",
    "en-US-JennyNeural",
    "en-US-AriaNeural",
    "en-US-GuyNeural",
    "en-US-DavisNeural",
]
VOICE_NOTES = {
    "en-US-AvaMultilingualNeural": "Warm, calm female voice (default)",
    "en-US-AndrewMultilingualNeural": "Warm, steady male voice",
    "en-US-EmmaMultilingualNeural": "Bright, friendly female voice",
    "en-US-BrianMultilingualNeural": "Calm, approachable male voice",
    "en-US-JennyNeural": "Clear, gentle female voice",
    "en-US-AriaNeural": "Expressive female voice",
    "en-US-GuyNeural": "Plain, friendly male voice",
    "en-US-DavisNeural": "Low, relaxed male voice",
}
VOICE_GENDERS = {
    "en-US-AvaMultilingualNeural": "female",
    "en-US-AndrewMultilingualNeural": "male",
    "en-US-EmmaMultilingualNeural": "female",
    "en-US-BrianMultilingualNeural": "male",
    "en-US-JennyNeural": "female",
    "en-US-AriaNeural": "female",
    "en-US-GuyNeural": "male",
    "en-US-DavisNeural": "male",
}

MEDIA_RE = re.compile(r"^(video\.mp4|thumbnail\.jpg|captions\.srt|narration\.mp3|images/[A-Za-z0-9_.-]+\.(?:jpg|png))$")
PROJECT_PATH_RE = re.compile(r"^/api/projects/([A-Za-z0-9][A-Za-z0-9._-]{0,80})(?:/([a-z/]+))?$")
JOB_RE = re.compile(r"^/api/jobs/([a-f0-9]+)$")
TOPIC_RE = re.compile(r"^/api/topics/([A-Za-z0-9._-]+)(?:/(delete))?$")
REF_RE = re.compile(r"^/api/references/(\d+)(?:/(delete))?$")
MEDIA_PATH_RE = re.compile(r"^/media/([A-Za-z0-9][A-Za-z0-9._-]{0,80})/(.+)$")


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _num(value, name, lo, hi, cast=float):
    try:
        v = cast(value)
    except (TypeError, ValueError):
        raise ApiError("%s must be a number." % name) from None
    if not (lo <= v <= hi):
        raise ApiError("%s must be between %s and %s." % (name, lo, hi))
    return v


def _clean_config_patch(patch):
    """Validate incoming settings before they are merged into config.json."""
    if not isinstance(patch, dict):
        raise ApiError("Settings must be a JSON object.")
    out = {}
    if "channel" in patch and isinstance(patch["channel"], dict):
        ch = {}
        for key, limit in (("name", 60), ("tagline", 120), ("siteUrl", 200), ("handle", 80)):
            if key in patch["channel"]:
                ch[key] = str(patch["channel"][key] or "").strip()[:limit]
        out["channel"] = ch
    if "voice" in patch and isinstance(patch["voice"], dict):
        v = {}
        if "name" in patch["voice"]:
            name = str(patch["voice"]["name"] or "").strip()
            if not re.match(r"^[a-z]{2}-[A-Z]{2}-[A-Za-z0-9]+Neural$", name):
                raise ApiError("Choose a valid voice name.")
            v["name"] = name
        for key, pat in (("rate", r"^[+-]?\d{1,2}%$"), ("pitch", r"^[+-]?\d{1,2}Hz$")):
            if key in patch["voice"]:
                val = str(patch["voice"][key] or "").strip()
                if not re.match(pat, val):
                    raise ApiError("Voice %s must look like -4%% or -2Hz." % key)
                if not val.startswith(("+", "-")):
                    val = "+" + val
                v[key] = val
        out["voice"] = v
    if "video" in patch and isinstance(patch["video"], dict):
        vc = {}
        src = patch["video"]
        if "imageStyle" in src:
            vc["imageStyle"] = str(src["imageStyle"] or "").strip()[:400]
        if "musicVolume" in src:
            vc["musicVolume"] = _num(src["musicVolume"], "Music volume", 0, 0.5)
        if "scenePause" in src:
            vc["scenePause"] = _num(src["scenePause"], "Scene pause", 0, 2)
        if "outroSeconds" in src:
            vc["outroSeconds"] = _num(src["outroSeconds"], "Outro length", 1, 8)
        if "outro" in src:
            vc["outro"] = bool(src["outro"])
        if "presenter" in src and isinstance(src["presenter"], dict):
            pr_in = src["presenter"]
            pr = {}
            if "mode" in pr_in:
                mode = str(pr_in["mode"] or "off").strip().lower()
                if mode not in ("off", "photo", "clip"):
                    raise ApiError("Presenter style must be off, photo, or clip.")
                pr["mode"] = mode
            if "photo" in pr_in:
                name = os.path.basename(str(pr_in["photo"] or "").strip())[:120]
                if name and not name.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                    raise ApiError("The presenter photo must be a JPG, PNG, or WebP file.")
                pr["photo"] = name
            if "clip" in pr_in:
                name = os.path.basename(str(pr_in["clip"] or "").strip())[:120]
                if name and not name.lower().endswith((".mp4", ".mov", ".m4v", ".webm")):
                    raise ApiError("The presenter clip must be an MP4, MOV, M4V, or WebM file.")
                pr["clip"] = name
            vc["presenter"] = pr
        if "watermark" in src and isinstance(src["watermark"], dict):
            wm_in = src["watermark"]
            wm = {}
            if "enabled" in wm_in:
                wm["enabled"] = bool(wm_in["enabled"])
            if "position" in wm_in:
                pos = str(wm_in["position"] or "").strip().lower()
                if pos not in ("top-left", "top-right", "bottom-left", "bottom-right"):
                    raise ApiError("Watermark placement must be top-left, top-right, bottom-left, or bottom-right.")
                wm["position"] = pos
            if "size" in wm_in:
                size = str(wm_in["size"] or "").strip().lower()
                if size not in ("small", "medium", "large"):
                    raise ApiError("Watermark size must be small, medium, or large.")
                wm["size"] = size
            if "transparency" in wm_in:
                try:
                    tr = float(wm_in["transparency"])
                except (TypeError, ValueError):
                    raise ApiError("Watermark transparency must be a number from 0 to 0.8.")
                if not (0.0 <= tr <= 0.8):
                    raise ApiError("Watermark transparency must be between 0 and 0.8 (0 is solid).")
                wm["transparency"] = round(tr, 2)
            if "image" in wm_in:
                name = os.path.basename(str(wm_in["image"] or "").strip())[:120]
                if name and not name.lower().endswith(IMAGE_EXTS):
                    raise ApiError("The watermark image must be a PNG, JPG, or WebP file.")
                wm["image"] = name
            if "shape" in wm_in:
                shape = str(wm_in["shape"] or "original").strip().lower()
                if shape not in storage.WATERMARK_SHAPES:
                    raise ApiError("Watermark shape must be original, square, or circle.")
                wm["shape"] = shape
            vc["watermark"] = wm
        if "imageProvider" in src and str(src["imageProvider"]) != "pollinations":
            raise ApiError("Only the 'pollinations' image provider is supported. Local brand cards are the automatic fallback.")
        out["video"] = vc
    if "ai" in patch and isinstance(patch["ai"], dict):
        ai = {}
        if "provider" in patch["ai"]:
            if patch["ai"]["provider"] not in ("auto", "gemini", "ollama"):
                raise ApiError("AI provider must be auto, gemini, or ollama.")
            ai["provider"] = patch["ai"]["provider"]
        if isinstance(patch["ai"].get("ollama"), dict):
            ol = {}
            if "url" in patch["ai"]["ollama"]:
                url = str(patch["ai"]["ollama"]["url"] or "").strip().rstrip("/")
                if not re.match(r"^https?://[^\s]+$", url):
                    raise ApiError("Ollama URL must start with http:// or https://")
                ol["url"] = url[:200]
            if "model" in patch["ai"]["ollama"]:
                ol["model"] = str(patch["ai"]["ollama"]["model"] or "").strip()[:100]
            ai["ollama"] = ol
        out["ai"] = ai
    if "upload" in patch and isinstance(patch["upload"], dict):
        up = {}
        if "privacy" in patch["upload"]:
            if patch["upload"]["privacy"] not in ("private", "unlisted", "public"):
                raise ApiError("Privacy must be private, unlisted, or public.")
            up["privacy"] = patch["upload"]["privacy"]
        if "categoryId" in patch["upload"]:
            up["categoryId"] = str(patch["upload"]["categoryId"] or "22").strip()[:4]
        if "defaultTags" in patch["upload"]:
            tags = patch["upload"]["defaultTags"]
            if isinstance(tags, str):
                tags = [t.strip() for t in tags.split(",")]
            up["defaultTags"] = [str(t).strip()[:30] for t in tags if str(t).strip()][:15]
        out["upload"] = up
    if "models" in patch and isinstance(patch["models"], dict):
        models = {}
        for key in ("script", "research"):
            if key in patch["models"]:
                arr = patch["models"][key]
                if isinstance(arr, str):
                    arr = [x.strip() for x in arr.split(",")]
                models[key] = [str(x).strip() for x in arr if str(x).strip()][:12]
        out["models"] = models
    return out


def _resolve_idea_category(cfg, raw):
    """Turn a category id or label into an id. A new word becomes its own category label."""
    cats = cfg.get("categories") or []
    labels = cfg.get("categoryLabels") or {}
    text = re.sub(r"\s+", " ", str(raw or "")).strip()
    if not text:
        raise ApiError("Choose a category or type a word first.")
    if text in cats:
        return text
    low = text.lower()
    for cid in cats:
        if str(labels.get(cid, cid)).lower() == low:
            return cid
    for cid, label in labels.items():
        if str(label).lower() == low:
            return cid
    clean = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE).strip()[:40].strip()
    if len(clean) < 2:
        raise ApiError("Use 2 to 40 letters for the category word.")
    cid = slugify(clean, "topic")
    if cid not in cats:
        with LOCK:
            fresh = pipeline.load_config()
            fresh.setdefault("categoryLabels", {})[cid] = clean
            pipeline.save_config(fresh)
    return cid


def _clean_new_topic(payload):
    cfg = pipeline.load_config()
    cats = cfg.get("categories") or []
    category = str(payload.get("category") or "").strip()
    if category not in cats:
        raise ApiError("Choose a category.")
    title = re.sub(r"\s+", " ", str(payload.get("title") or "")).strip()
    if not (6 <= len(title) <= 75):
        raise ApiError("The title must be 6 to 75 characters long.")
    points = payload.get("points") or []
    if isinstance(points, str):
        points = [x.strip() for x in points.splitlines()]
    points = [re.sub(r"\s+", " ", str(x)).strip() for x in points if str(x).strip()]
    if not (3 <= len(points) <= 5):
        raise ApiError("Add 3 to 5 talking points, one per line.")
    if any(len(p.split()) > 24 for p in points):
        raise ApiError("Each talking point must be 24 words or fewer.")
    by_id = {r["id"]: r for r in pipeline.load_resources()}
    rids = [str(x) for x in (payload.get("resources") or []) if str(x) in by_id]
    if not rids:
        raise ApiError("Choose at least one help resource.")
    if category == "mind" and "988" not in rids:
        rids.insert(0, "988")
    topic = {"id": "own-" + slugify(title), "category": category, "title": title, "points": points,
             "resources": rids[:5], "createdBy": "owner", "createdAt": now_iso()}
    if category != "mind" and str(payload.get("tone") or "").strip().lower() == "light":
        topic["tone"] = "light"
    return topic


class Handler(BaseHTTPRequestHandler):
    server_version = "CaresStudio/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # keep the console quiet
        pass

    # ------------------------------------------------------------------ helpers
    def _send(self, status, body, ctype, extra=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass

    def _json(self, status, obj):
        self._send(status, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > MAX_BODY:
            raise ApiError("Request is too large.", 413)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ApiError("The request was not valid JSON.") from None
        if not isinstance(data, dict):
            raise ApiError("The request must be a JSON object.")
        return data

    def _file(self, path):
        if not os.path.isfile(path):
            self._json(404, {"error": "File not found."})
            return
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if path.endswith(".srt"):
            ctype = "text/plain; charset=utf-8"
        with open(path, "rb") as fh:
            data = fh.read()
        self._send(200, data, ctype)

    def _media(self, pid, rel):
        rel = urllib.parse.unquote(rel)
        if not MEDIA_RE.match(rel):
            self._json(404, {"error": "File not found."})
            return
        try:
            folder = pipeline.project_dir(pid)
        except pipeline.PipelineError:
            self._json(404, {"error": "File not found."})
            return
        path = os.path.join(folder, rel.replace("/", os.sep))
        if not os.path.isfile(path):
            self._json(404, {"error": "File not found."})
            return
        self._send_media_file(path)

    def _send_media_file(self, path):
        size = os.path.getsize(path)
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        start, end = 0, size - 1
        status = 200
        rng = self.headers.get("Range")
        if rng and size > 0:
            m = re.match(r"^bytes=(\d*)-(\d*)$", rng.strip())
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else size - 1
                else:
                    start = max(0, size - int(m.group(2)))
                    end = size - 1
                end = min(end, size - 1)
                if start > end or start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", "bytes */%d" % size)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                status = 206
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(end - start + 1))
        if status == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            with open(path, "rb") as fh:
                fh.seek(start)
                remaining = end - start + 1
                while remaining > 0:
                    chunk = fh.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass

    # ------------------------------------------------------------------ GET
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            if path in ("/", "/index.html"):
                return self._file(os.path.join(DASH, "index.html"))
            if path.startswith("/assets/"):
                rel = os.path.normpath(urllib.parse.unquote(path[len("/assets/"):]))
                if rel.startswith("..") or os.path.isabs(rel):
                    return self._json(404, {"error": "Not found."})
                return self._file(os.path.join(DASH, rel))
            if path == "/favicon.ico":
                return self._send(204, b"", "image/x-icon")
            if path == "/api/watermark/file":
                qs = urllib.parse.parse_qs(parsed.query)
                name = os.path.basename(urllib.parse.unquote(str((qs.get("name") or [""])[0])))
                path_file = os.path.join(storage.WATERMARKS, name)
                if not name or not name.lower().endswith(IMAGE_EXTS) or not os.path.isfile(path_file):
                    return self._json(404, {"error": "File not found."})
                return self._send_media_file(path_file)
            if path == "/api/watermark/preview":
                qs = urllib.parse.parse_qs(parsed.query)
                qv = lambda k, d="": str((qs.get(k) or [d])[0])
                name = os.path.basename(urllib.parse.unquote(qv("name")))
                if name and (not name.lower().endswith(IMAGE_EXTS)
                             or not os.path.isfile(os.path.join(storage.WATERMARKS, name))):
                    return self._json(404, {"error": "Watermark image not found."})
                cfg = pipeline.load_config()
                vcfg = cfg.setdefault("video", {})
                wm = dict(vcfg.get("watermark") or {})
                wm["enabled"] = True
                wm["image"] = name
                shape = qv("shape").strip().lower()
                if shape in storage.WATERMARK_SHAPES:
                    wm["shape"] = shape
                size_key = qv("size").strip().lower()
                if size_key in ("small", "medium", "large"):
                    wm["size"] = size_key
                if qv("transparency"):
                    try:
                        wm["transparency"] = max(0.0, min(0.8, float(qv("transparency"))))
                    except ValueError:
                        pass
                scale = 1.0
                try:
                    scale = float(qv("scale", "1") or 1)
                except ValueError:
                    pass
                scale = max(0.1, min(1.0, scale))
                pw, ph = max(108, int(1080 * scale)), max(192, int(1920 * scale))
                vcfg["watermark"] = wm
                buf = io.BytesIO()
                try:
                    visuals.make_watermark(cfg, buf, pw, ph)
                except Exception as e:  # noqa: BLE001 - Pillow or file error
                    return self._json(400, {"error": str(e)})
                return self._send(200, buf.getvalue(), "image/png")
            if path == "/api/overview":
                return self._json(200, pipeline.overview())
            if path == "/api/topics":
                return self._json(200, self._topics_payload())
            if path == "/api/config":
                return self._json(200, self._config_payload())
            if path == "/api/voices":
                return self._json(200, {"voices": self._voices_payload()})
            m = JOB_RE.match(path)
            if m:
                job = pipeline.get_job(m.group(1))
                if not job:
                    return self._json(404, {"error": "Job not found (it may have expired)."})
                return self._json(200, job)
            m = MEDIA_PATH_RE.match(path)
            if m:
                return self._media(m.group(1), m.group(2))
            m = PROJECT_PATH_RE.match(path)
            if m and not m.group(2):
                return self._json(200, self._project_payload(m.group(1)))
            return self._json(404, {"error": "Not found."})
        except (pipeline.PipelineError, llm.LLMError, refs_mod.ReferenceError_, ApiError) as e:
            return self._json(getattr(e, "status", 400), {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            return self._json(500, {"error": "Server error: %s" % e})

    def do_HEAD(self):
        self.do_GET()

    # ------------------------------------------------------------------ POST / PUT
    def do_PUT(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            m = PROJECT_PATH_RE.match(path)
            if m and m.group(2) == "script":
                body = self._body()
                if not isinstance(body.get("script"), dict):
                    raise ApiError("Send the script as a JSON object.")
                p = pipeline.update_script(m.group(1), body["script"])
                return self._json(200, self._project_payload(p["id"]))
            if path == "/api/config":
                patch = _clean_config_patch(self._body())
                pipeline.merge_config(patch)
                return self._json(200, self._config_payload())
            return self._json(404, {"error": "Not found."})
        except (pipeline.PipelineError, llm.LLMError, refs_mod.ReferenceError_, ApiError) as e:
            return self._json(getattr(e, "status", 400), {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            return self._json(500, {"error": "Server error: %s" % e})

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            if path == "/api/presenter/upload":
                return self._json(200, self._presenter_upload(parsed.query))
            body = self._body()
            if path == "/api/projects":
                return self._json(200, self._create_project(body))
            if path == "/api/ideas":
                cfg = pipeline.load_config()
                category = _resolve_idea_category(cfg, body.get("category"))
                count = int(body.get("count") or 3)
                job = pipeline.start_ideas_job(category, max(1, min(count, 5)))
                return self._json(200, {"job": pipeline.get_job(job["id"])})
            if path == "/api/topics":
                topic = _clean_new_topic(body)
                with LOCK:
                    doc = pipeline.load_topics()
                    topics = doc.setdefault("topics", [])
                    existing = {t.get("id") for t in topics}
                    base = topic["id"]
                    n = 2
                    while topic["id"] in existing:
                        topic["id"] = "%s-%d" % (base, n)
                        n += 1
                    existing_titles = {str(t.get("title", "")).strip().lower() for t in topics}
                    if topic["title"].lower() in existing_titles:
                        raise ApiError("That idea is already in the queue.")
                    topics.append(topic)
                    storage.save_json(TOPICS_PATH, doc)
                return self._json(200, {"topic": topic, "topics": self._topics_payload()})
            m = TOPIC_RE.match(path)
            if m and m.group(2) == "delete":
                return self._json(200, self._delete_topic(m.group(1)))
            if path == "/api/references":
                url = str(body.get("url") or "").strip()
                ref = refs_mod.resolve_reference(url)
                refs_mod.analyze_with_ai(pipeline.load_config(), ref)
                with LOCK:
                    cfg = pipeline.load_config()
                    refs = cfg["channel"].setdefault("referenceChannels", [])
                    refs[:] = [r for r in refs if r.get("channelId") != ref["channelId"]]
                    refs.insert(0, ref)
                    refs[:] = refs[:12]
                    pipeline.save_config(cfg)
                return self._json(200, {"reference": ref, "config": self._config_payload()})
            m = REF_RE.match(path)
            if m:
                idx = int(m.group(1))
                with LOCK:
                    cfg = pipeline.load_config()
                    refs = cfg["channel"].setdefault("referenceChannels", [])
                    if idx < 0 or idx >= len(refs):
                        raise ApiError("Reference not found.", 404)
                    if m.group(2) == "delete":
                        refs.pop(idx)
                    else:
                        if "notes" in body:
                            refs[idx]["notes"] = str(body["notes"] or "").strip()[:1200]
                        if "useForInspiration" in body:
                            refs[idx]["useForInspiration"] = bool(body["useForInspiration"])
                    pipeline.save_config(cfg)
                return self._json(200, {"config": self._config_payload()})
            if path == "/api/youtube/connect":
                job = pipeline.start_connect_job()
                return self._json(200, {"job": pipeline.get_job(job["id"])})
            m = PROJECT_PATH_RE.match(path)
            if m:
                pid, action = m.group(1), (m.group(2) or "")
                return self._json(200, self._project_action(pid, action, body))
            return self._json(404, {"error": "Not found."})
        except (pipeline.PipelineError, llm.LLMError, refs_mod.ReferenceError_, ApiError) as e:
            return self._json(getattr(e, "status", 400), {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            return self._json(500, {"error": "Server error: %s" % e})

    # ------------------------------------------------------------------ payload builders
    def _voices_payload(self):
        cfg = pipeline.load_config()
        current = (cfg.get("voice") or {}).get("name") or ""
        names = list(CURATED_VOICES)
        if current and current not in names:
            names.insert(0, current)
        return [{"name": n, "note": VOICE_NOTES.get(n, "Current voice" if n == current else "Edge TTS voice"),
                 "gender": VOICE_GENDERS.get(n, "")} for n in names]

    def _presenter_upload(self, query):
        qs = urllib.parse.parse_qs(query)
        kind = str((qs.get("kind") or [""])[0]).strip().lower()
        exts = PRESENTER_EXTS.get(kind)
        raw_name = str((qs.get("name") or [""])[0]).strip()
        name = os.path.basename(urllib.parse.unquote(raw_name))
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", name).strip(" .")
        base, ext = os.path.splitext(name)
        ext = ext.lower()
        error, status = "", 400
        if not exts:
            error = "Upload kind must be photo, clip, or watermark."
        elif not base or ext not in exts:
            error = PRESENTER_LABELS[kind] + " must be one of: " + ", ".join(e.lstrip(".").upper() for e in exts) + "."
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            raise ApiError(error or "Choose a file to upload.")
        if not error and length > MAX_UPLOAD:
            error, status = "That file is too large. The limit is 250 MB.", 413
        path = tmp = ""
        fh = None
        if not error:
            base = re.sub(r"\s+", " ", base)[:80].strip(" .") or kind
            folder = storage.WATERMARKS if kind == "watermark" else storage.PRESENTER
            os.makedirs(folder, exist_ok=True)
            candidate = base + ext
            n = 2
            while os.path.exists(os.path.join(folder, candidate)):
                candidate = "%s-%d%s" % (base, n, ext)
                n += 1
            path = os.path.join(folder, candidate)
            tmp = path + ".upload"
            fh = open(tmp, "wb")
        remaining = length
        try:
            while remaining > 0:
                chunk = self.rfile.read(min(65536, remaining))
                if not chunk:
                    break
                if fh is not None:
                    fh.write(chunk)
                remaining -= len(chunk)
        finally:
            if fh is not None:
                fh.close()
        if error:
            if tmp:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            raise ApiError(error, status)
        if remaining > 0:
            try:
                os.remove(tmp)
            except OSError:
                pass
            self.close_connection = True
            raise ApiError("The upload did not finish. Try again.")
        if kind in ("photo", "watermark"):
            try:
                from PIL import Image
                with Image.open(tmp) as im:
                    im.verify()
            except Exception:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                if kind == "watermark":
                    raise ApiError("That watermark image could not be read. Use a PNG, JPG, or WebP image.") from None
                raise ApiError("That photo could not be read. Use a JPG, PNG, or WebP image.") from None
        os.replace(tmp, path)
        return {"name": candidate, "kind": kind}

    def _presenter_files(self):
        pres_dir = storage.PRESENTER
        present = sorted(os.listdir(pres_dir)) if os.path.isdir(pres_dir) else []
        photos = [f for f in present if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
                  and os.path.isfile(os.path.join(pres_dir, f))]
        clips = [f for f in present if f.lower().endswith((".mp4", ".mov", ".m4v", ".webm"))
                 and os.path.isfile(os.path.join(pres_dir, f))]
        return {"photos": photos, "clips": clips}

    def _watermark_files(self):
        folder = storage.WATERMARKS
        present = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
        return [f for f in present if f.lower().endswith(IMAGE_EXTS)
                and os.path.isfile(os.path.join(folder, f))]

    def _config_payload(self):
        cfg = pipeline.load_config()
        return {"config": cfg, "health": pipeline.health(cfg), "voices": self._voices_payload(),
                "presenterFiles": self._presenter_files(),
                "watermarkFiles": self._watermark_files(),
                "resources": pipeline.load_resources()}

    def _topics_payload(self):
        cfg = pipeline.load_config()
        state = pipeline.load_state()
        used = state.get("usedTopics") or {}
        topics = []
        for t in pipeline.load_topics().get("topics") or []:
            item = dict(t)
            item["used"] = t.get("id") in used
            item["usedInfo"] = used.get(t.get("id")) or None
            topics.append(item)
        res_by_id = {r["id"]: r for r in pipeline.load_resources()}
        out_topics = []
        for t in topics:
            item = dict(t)
            item["resourceInfo"] = [{"id": rid, "name": res_by_id[rid]["name"], "how": res_by_id[rid].get("how") or []}
                                    for rid in (t.get("resources") or []) if rid in res_by_id]
            out_topics.append(item)
        return {
            "topics": out_topics,
            "categories": cfg.get("categories") or [],
            "categoryLabels": cfg.get("categoryLabels") or {},
            "resources": [{"id": r["id"], "name": r["name"], "how": r.get("how") or [], "url": r.get("url", ""),
                           "tags": r.get("tags") or []} for r in pipeline.load_resources()],
            "references": (cfg.get("channel") or {}).get("referenceChannels") or [],
            "ai": llm.status(cfg),
            "stats": {"total": len(out_topics), "unused": sum(1 for t in out_topics if not t.get("used"))},
        }

    def _project_payload(self, pid, extra=None):
        p = pipeline.load_project(pid)
        cfg = pipeline.load_config()
        topic = p.get("topic") or {}
        res_by_id = {r["id"]: r for r in pipeline.load_resources()}
        resources = [{"id": rid, "name": res_by_id[rid]["name"], "how": res_by_id[rid].get("how") or [],
                      "url": res_by_id[rid].get("url", ""), "note": res_by_id[rid].get("note", "")}
                     for rid in (topic.get("resources") or []) if rid in res_by_id]
        running = None
        for j in pipeline.active_jobs():
            if j.get("projectId") == pid:
                running = j
                break
        out = {"project": p, "topicResources": resources, "activeJob": running,
               "validationErrors": pipeline.project_validation(p, cfg) if p.get("script") else [],
               "audio": pipeline.project_audio(p, cfg), "musicTones": musicgen.TONES,
               "orientations": [{"id": k, "label": v["label"], "note": v["note"],
                                 "width": v["width"], "height": v["height"]}
                                for k, v in pipeline.ORIENTATIONS.items()],
               "voices": self._voices_payload(), "presenterFiles": self._presenter_files(),
               "presenterConfig": {"photo": str(((cfg.get("video") or {}).get("presenter") or {}).get("photo") or ""),
                                   "clip": str(((cfg.get("video") or {}).get("presenter") or {}).get("clip") or "")},
               "scriptTone": pipeline.project_tone(p),
               "toneLocked": ((p.get("topic") or {}).get("category") or p.get("category")) == "mind",
               "socialPlatforms": social_mod.PLATFORMS,
               "categoryLabel": (cfg.get("categoryLabels") or {}).get(p.get("category"), p.get("category", "")),
               "limits": cfg.get("limits") or {}, "video": {k: (cfg.get("video") or {}).get(k) for k in ("minScenes", "maxScenes", "width", "height")},
               "statusLabels": pipeline.STATUS_LABELS, "health": pipeline.health(cfg)}
        if extra:
            out.update(extra)
        return out

    def _create_project(self, body):
        cfg = pipeline.load_config()
        if body.get("topicId"):
            project = pipeline.create_project(cfg=cfg, topic_id=str(body["topicId"]))
        elif isinstance(body.get("custom"), dict):
            project = pipeline.create_project(cfg=cfg, custom=body["custom"])
        else:
            project = pipeline.create_project(cfg=cfg)
        job = pipeline.start_script_job(project["id"])
        return self._project_payload(project["id"], {"jobId": job["id"]})

    def _project_action(self, pid, action, body):
        if action == "script/generate":
            job = pipeline.start_script_job(pid)
            return {"jobId": job["id"], "project": pipeline.load_project(pid)}
        if action == "script":
            if not isinstance(body.get("script"), dict):
                raise ApiError("Send the script as a JSON object.")
            p = pipeline.update_script(pid, body["script"])
            return self._project_payload(pid)
        if action == "audio":
            pipeline.set_project_audio(pid, body)
            return self._project_payload(pid)
        if action == "tone":
            pipeline.set_project_tone(pid, body.get("tone"))
            return self._project_payload(pid)
        if action == "social/generate":
            pipeline.generate_social(pid)
            return self._project_payload(pid)
        if action == "social":
            pipeline.save_social(pid, body)
            return self._project_payload(pid)
        if action == "description":
            pipeline.regenerate_description(pid)
            return self._project_payload(pid)
        if action == "produce":
            job = pipeline.start_produce_job(pid)
            return {"jobId": job["id"], "job": pipeline.get_job(job["id"])}
        if action == "approve":
            pipeline.approve_project(pid, str(body.get("note") or ""))
            return self._project_payload(pid)
        if action == "reject":
            pipeline.reject_project(pid, str(body.get("note") or ""))
            return self._project_payload(pid)
        if action == "reopen":
            pipeline.reopen_project(pid)
            return self._project_payload(pid)
        if action == "upload":
            privacy = str(body.get("privacy") or "private")
            publish_at = str(body.get("publishAt") or "")
            job = pipeline.start_upload_job(pid, privacy, publish_at)
            return {"jobId": job["id"], "job": pipeline.get_job(job["id"])}
        if action == "library/remove":
            p = pipeline.set_project_library(pid, False)
            return {"project": p, "removed": pid}
        if action == "library/restore":
            p = pipeline.set_project_library(pid, True)
            return {"project": p, "restored": pid}
        if action == "delete":
            pipeline.delete_project(pid)
            return {"deleted": pid}
        raise ApiError("Unknown project action.", 404)

    def _delete_topic(self, tid):
        state = pipeline.load_state()
        if tid in (state.get("usedTopics") or {}):
            raise ApiError("This idea was already used for a project, so it stays in the list. Delete the project first if it was a mistake.")
        with LOCK:
            doc = pipeline.load_topics()
            topics = doc.get("topics") or []
            keep = [t for t in topics if t.get("id") != tid]
            if len(keep) == len(topics):
                raise ApiError("Idea not found.", 404)
            doc["topics"] = keep
            storage.save_json(TOPICS_PATH, doc)
        return {"deleted": tid, "topics": self._topics_payload()}


def main(argv=None):
    cfg = pipeline.load_config()
    pipeline.clear_connection_upload_errors()
    srv = cfg.get("server") or {}
    ap = argparse.ArgumentParser(description="Illinois Help Network video studio dashboard")
    ap.add_argument("--host", default=os.environ.get("CARES_HOST") or srv.get("host") or "127.0.0.1")
    ap.add_argument("--port", type=int, default=int(os.environ.get("CARES_PORT") or srv.get("port") or 8765))
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    httpd.daemon_threads = True
    print("Illinois Help Network video studio is running at http://%s:%d" % (args.host, args.port), flush=True)
    print("Press Ctrl+C to stop.", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
