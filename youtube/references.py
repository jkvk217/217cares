"""Look up public YouTube channels or videos for broad creative inspiration.

Uses only public pages and the public RSS feed, so no API key or quota is
needed. The analysis looks at titles and themes only and never copies wording,
footage, or scripts.
"""

import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import llm
import prompts
from storage import now_iso

UA = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Accept-Language": "en-US,en;q=0.9",
}
ATOM = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
CHANNEL_RE = re.compile(r"^https?://(?:www\.|m\.)?youtube\.com/channel/(UC[0-9A-Za-z_-]{22})")


class ReferenceError_(RuntimeError):
    pass


def _get(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ReferenceError_("YouTube answered HTTP %s for %s" % (e.code, url)) from None
    except Exception as e:  # noqa: BLE001
        raise ReferenceError_("Could not reach YouTube (%s)" % e) from None


def _oembed(url):
    api = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url, safe="")
    try:
        return json.loads(_get(api, timeout=15))
    except ReferenceError_:
        return {}
    except ValueError:
        return {}


def _normalize_input(text):
    raw = str(text or "").strip()
    if not raw:
        raise ReferenceError_("Enter a YouTube channel link, a video link, or an @handle.")
    if raw.startswith("@"):
        return "https://www.youtube.com/" + raw
    if not re.match(r"^https?://", raw):
        raw = "https://" + raw.lstrip("/")
    parsed = urllib.parse.urlparse(raw)
    host = parsed.netloc.lower().replace("www.", "").replace("m.", "")
    if host not in ("youtube.com", "youtu.be"):
        raise ReferenceError_("Only YouTube links or @handles are supported.")
    return raw


def _channel_id_from_page(page_url):
    html = _get(page_url, timeout=30)
    m = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[0-9A-Za-z_-]{22})"', html)
    if m:
        return m.group(1)
    m = CHANNEL_RE.match(page_url)
    if m:
        return m.group(1)
    m = re.search(r'"externalId":"(UC[0-9A-Za-z_-]{22})"', html)
    if m:
        return m.group(1)
    raise ReferenceError_("Could not find the channel on that page. Check that the link points to a public YouTube channel.")


def _rss_videos(channel_id):
    xml = _get("https://www.youtube.com/feeds/videos.xml?channel_id=" + channel_id, timeout=20)
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        raise ReferenceError_("YouTube returned an unreadable feed for this channel.") from None
    name = (root.findtext("a:title", default="", namespaces=ATOM) or "").strip()
    videos = []
    for entry in root.findall("a:entry", ATOM)[:15]:
        link_el = entry.find("a:link", ATOM)
        vid = entry.findtext("yt:videoId", default="", namespaces=ATOM)
        videos.append({
            "id": vid,
            "title": (entry.findtext("a:title", default="", namespaces=ATOM) or "").strip(),
            "url": (link_el.get("href") if link_el is not None else "") or ("https://www.youtube.com/watch?v=" + vid),
            "published": entry.findtext("a:published", default="", namespaces=ATOM) or "",
        })
    return name, videos


def resolve_reference(text):
    """Turn a channel link, video link, or @handle into a reference record (no AI)."""
    url = _normalize_input(text)
    parsed = urllib.parse.urlparse(url)
    host = parsed.netloc.lower().replace("www.", "").replace("m.", "")
    from_video = ""
    page_url = url.split("&")[0] if "watch" in parsed.path else url

    if host == "youtu.be" or parsed.path.startswith(("/watch", "/shorts/", "/live/", "/embed/")):
        info = _oembed(url)
        from_video = info.get("title", "")
        author = info.get("author_url") or ""
        if not author:
            raise ReferenceError_("Could not read that video's public details. Check that the video is public.")
        page_url = author
    channel_id = _channel_id_from_page(page_url)
    name, videos = _rss_videos(channel_id)
    return {
        "input": str(text).strip(),
        "channelId": channel_id,
        "name": name or "YouTube channel",
        "url": "https://www.youtube.com/channel/" + channel_id,
        "fromVideo": from_video,
        "videos": videos,
        "notes": "",
        "useForInspiration": True,
        "analysis": None,
        "analysisError": "",
        "analysisModel": "",
        "fetchedAt": now_iso(),
    }


def analyze_with_ai(cfg, ref, log=print):
    """Optional: ask the AI model for general, non-copying observations about the titles."""
    try:
        system, prompt = prompts.reference_prompt(ref)
        data, model, _ = llm.generate_json(cfg, system, prompt, kind="research", temperature=0.5, log=log)
        out = {
            "summary": str(data.get("summary", "")).strip(),
            "themes": [str(x) for x in (data.get("themes") or [])][:6],
            "hookPatterns": [str(x) for x in (data.get("hookPatterns") or [])][:5],
            "pacing": str(data.get("pacing", "")).strip(),
            "takeaways": [str(x) for x in (data.get("takeaways") or [])][:5],
            "caution": str(data.get("caution", "")).strip(),
        }
        ref["analysis"] = out
        ref["analysisModel"] = model
        ref["analysisError"] = ""
    except llm.LLMError as e:
        ref["analysis"] = None
        ref["analysisError"] = str(e)
        log("    Reference note analysis skipped: %s" % e)
    return ref
