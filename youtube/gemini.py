"""Small Gemini REST client for the free tier. No SDK is needed.

The free model list changes. config.json lists models in the order to try, and
this client falls through to the next model on 404 (not found) or 429 (rate
limited). A working model is not stored: the first model that works is used.
"""

import json
import os
import re
import urllib.error
import urllib.request

API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiError(RuntimeError):
    pass


def get_api_key(project_root):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    path = os.path.join(project_root, "keys", "gemini-key.txt")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    return ""


def _post(url, payload, timeout=180):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"content-type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:600]
        raise GeminiError(f"HTTP {e.code}: {body}") from None
    except urllib.error.URLError as e:
        raise GeminiError(f"network error: {e.reason}") from None


def _reply_text(data):
    out = []
    for cand in data.get("candidates") or []:
        for part in (cand.get("content") or {}).get("parts") or []:
            if "text" in part and not part.get("thought"):
                out.append(part["text"])
    return "\n".join(out)


def _search_sources(data):
    urls = []
    for cand in data.get("candidates") or []:
        meta = cand.get("groundingMetadata") or {}
        for chunk in meta.get("groundingChunks") or []:
            web = chunk.get("web") or {}
            if web.get("uri"):
                urls.append({"title": web.get("title", ""), "url": web["uri"]})
    return urls


def extract_json(text):
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    start, end = t.find("{"), t.rfind("}")
    if start < 0 or end < start:
        raise GeminiError("the model reply had no JSON object")
    raw = t[start:end + 1]
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Tolerate trailing commas, a common model slip.
        raw2 = re.sub(r",\s*([}\]])", r"\1", raw)
        try:
            return json.loads(raw2)
        except json.JSONDecodeError as e:
            raise GeminiError(f"the model reply was not valid JSON ({e})") from None


def generate_json(models, api_key, system, prompt, search=False, temperature=0.85, log=print):
    """Ask Gemini for a JSON object. Returns (data, model_name, sources)."""
    if not api_key:
        raise GeminiError("no Gemini API key (set GEMINI_API_KEY or write keys/gemini-key.txt)")
    errors = []
    for model in models:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": 8192},
        }
        # responseMimeType and search grounding do not combine, so only set it without search.
        if search:
            body["tools"] = [{"google_search": {}}]
        else:
            body["generationConfig"]["responseMimeType"] = "application/json"
        url = f"{API_ROOT}/{model}:generateContent?key={api_key}"
        try:
            try:
                data = _post(url, body)
            except GeminiError as e:
                msg = str(e)
                if search and ("HTTP 400" in msg or "not supported" in msg.lower() or "tool" in msg.lower()):
                    body.pop("tools", None)
                    body["generationConfig"]["responseMimeType"] = "application/json"
                    data = _post(url, body)
                else:
                    raise
            text = _reply_text(data)
            if not text.strip():
                raise GeminiError("the model returned an empty reply")
            return extract_json(text), model, _search_sources(data)
        except GeminiError as e:
            msg = str(e)
            errors.append(f"{model}: {msg[:140]}")
            if "HTTP 429" in msg or "RESOURCE_EXHAUSTED" in msg:
                log(f"    {model} is rate limited; trying the next model")
            elif "HTTP 404" in msg or "NOT_FOUND" in msg:
                log(f"    {model} is not on this key; trying the next model")
            else:
                log(f"    {model} failed: {msg[:140]}")
    raise GeminiError("all models failed: " + " | ".join(errors))
