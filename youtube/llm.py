"""Language model layer: Google Gemini (free tier) or a local Ollama model.

config.json -> ai.provider:
  "auto"   use Gemini when a key exists, otherwise Ollama when it answers
  "gemini" only Gemini
  "ollama" only Ollama

Gemini uses the small REST client in gemini.py (no SDK). Ollama uses its
local HTTP API with JSON output mode.
"""

import json
import os
import threading
import time
import urllib.error
import urllib.request

import gemini
from storage import ROOT


class LLMError(RuntimeError):
    pass


def _ai(cfg):
    return cfg.get("ai") or {}


def gemini_key(cfg):
    """Read GEMINI_API_KEY from the environment or from the key file named in config."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    rel = _ai(cfg).get("geminiKeyFile") or "keys/gemini-key.txt"
    path = os.path.join(ROOT, rel)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            return fh.read().strip()
    return ""


def ollama_url(cfg):
    return str((_ai(cfg).get("ollama") or {}).get("url") or "http://127.0.0.1:11434").rstrip("/")


def ollama_model(cfg):
    return str((_ai(cfg).get("ollama") or {}).get("model") or "").strip()


_OLLAMA_CACHE = {}
_OLLAMA_LOCK = threading.Lock()
_OLLAMA_TTL = 8.0


def ollama_status(cfg, timeout=1.5):
    """Check the local Ollama server. The answer is cached for a few seconds so status polls stay fast."""
    url = ollama_url(cfg)
    now = time.monotonic()
    with _OLLAMA_LOCK:
        hit = _OLLAMA_CACHE.get(url)
        if hit and now - hit[0] < _OLLAMA_TTL:
            return dict(hit[1], models=list(hit[1].get("models") or []))
    try:
        with urllib.request.urlopen(url + "/api/tags", timeout=timeout) as res:
            data = json.loads(res.read().decode("utf-8"))
        models = [m.get("name", "") for m in (data.get("models") or []) if m.get("name")]
        out = {"ok": True, "url": url, "models": models, "error": ""}
    except Exception as e:  # noqa: BLE001 - any network failure means "not reachable"
        out = {"ok": False, "url": url, "models": [], "error": str(e)}
    with _OLLAMA_LOCK:
        _OLLAMA_CACHE[url] = (now, out)
    return dict(out, models=list(out.get("models") or []))


def status(cfg):
    key = bool(gemini_key(cfg))
    ol = ollama_status(cfg)
    provider = _ai(cfg).get("provider") or "auto"
    if provider == "gemini":
        active = "gemini" if key else ""
    elif provider == "ollama":
        active = "ollama" if (ol["ok"] and ollama_model(cfg)) else ""
    else:
        active = "gemini" if key else ("ollama" if (ol["ok"] and ollama_model(cfg)) else "")
    return {
        "provider": provider,
        "gemini": {"keyPresent": key, "keyFile": _ai(cfg).get("geminiKeyFile") or "keys/gemini-key.txt"},
        "ollama": ol,
        "active": active,
    }


def _ollama_chat(cfg, system, prompt, temperature, timeout=300):
    model = ollama_model(cfg)
    if not model:
        raise LLMError("No Ollama model is set. Open Settings and enter a model name (for example qwen2.5:7b).")
    body = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        "stream": False,
        "format": "json",
        "options": {"temperature": temperature},
    }
    req = urllib.request.Request(
        ollama_url(cfg) + "/api/chat",
        data=json.dumps(body).encode("utf-8"),
        headers={"content-type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            data = json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        if e.code == 404:
            raise LLMError('Ollama does not have the model "%s". Run: ollama pull %s' % (model, model)) from None
        raise LLMError("Ollama HTTP %s: %s" % (e.code, detail)) from None
    except Exception as e:  # noqa: BLE001
        raise LLMError("Could not reach Ollama at %s (%s)" % (ollama_url(cfg), e)) from None
    text = ((data.get("message") or {}).get("content") or "").strip()
    if not text:
        raise LLMError("Ollama returned an empty reply")
    try:
        return gemini.extract_json(text)
    except gemini.GeminiError as e:
        raise LLMError("Ollama reply was not valid JSON (%s)" % e) from None


def generate_json(cfg, system, prompt, kind="script", search=False, temperature=0.85, log=print):
    """Ask the active model for a JSON object. Returns (data, source_label, sources)."""
    st = status(cfg)
    active = st["active"]
    if active == "gemini":
        models = (cfg.get("models") or {}).get(kind) or (cfg.get("models") or {}).get("script") or []
        try:
            data, model, sources = gemini.generate_json(
                models, gemini_key(cfg), system, prompt,
                search=search, temperature=temperature, log=log)
            return data, "gemini:" + model, sources
        except gemini.GeminiError as e:
            raise LLMError(str(e)) from None
    if active == "ollama":
        return _ollama_chat(cfg, system, prompt, temperature), "ollama:" + ollama_model(cfg), []
    raise LLMError(
        "No AI service is ready. Add a free Gemini API key to keys/gemini-key.txt "
        "(from aistudio.google.com/apikey), or install Ollama, pull a model, and set it in Settings."
    )
