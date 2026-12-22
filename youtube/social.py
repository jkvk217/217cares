"""Draft social media posts for one video.

Order of attempts (same idea as script_writer.py):
  1. Ask the configured AI model and check the reply with validate.py.
  2. If AI is not available or never passes, build a clearly labeled built-in
     template set of posts from the script, topic and help resources.

The posts are drafts only. Nothing is posted automatically.
"""

import re

import llm
import prompts
import validate


class SocialError(RuntimeError):
    pass


# Platforms in display order. Limits come from validate.SOCIAL_LIMITS.
PLATFORM_META = [
    ("instagram", "Instagram", "Caption. Hashtags at the end."),
    ("facebook", "Facebook", "Page post."),
    ("x", "X (Twitter)", "Short post, 280 characters."),
    ("tiktok", "TikTok", "Caption above the video."),
    ("linkedin", "LinkedIn", "Calm, professional tone."),
    ("threads", "Threads", "Short and warm."),
    ("bluesky", "Bluesky", "Short post, 300 characters."),
    ("pinterest", "Pinterest", "Pin description."),
    ("nextdoor", "Nextdoor", "Friendly local post."),
]

PLATFORMS = [
    {"id": pid, "label": label, "note": note, "limit": validate.SOCIAL_LIMITS[pid]}
    for pid, label, note in PLATFORM_META
]
PLATFORM_IDS = [p["id"] for p in PLATFORMS]

AI_LINE = "Made with AI tools."


def _sentence(text):
    t = str(text or "").strip()
    if not t:
        return ""
    if t[-1] not in ".!?":
        t += "."
    return t


def _clip(text, limit):
    """Shorten text at a word boundary so it fits in limit characters."""
    t = str(text or "").strip()
    if len(t) <= limit:
        return t
    if limit <= 1:
        return ""
    cut = t[:limit - 1].rstrip()
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(".,;:!? -") + "…"


def _fit(title, lines, limit, min_title=24):
    """Join a title with required lines so the total fits in limit characters.

    Optional lines at the start of `lines` are dropped first if space is tight.
    """
    keep = [str(x) for x in lines if str(x or "").strip()]
    while True:
        used = sum(len(x) for x in keep) + len(keep)
        if limit - used - 1 >= min_title or len(keep) <= 1:
            break
        keep.pop(0)
    used = sum(len(x) for x in keep) + len(keep) if keep else 0
    room = max(8, limit - used - 1) if keep else limit
    head = _clip(title, room)
    out = "\n".join(([head] if head else []) + keep)
    if len(out) > limit:  # very long required lines: hard cut
        out = _clip(out, limit)
    return out


def _how_lines(resources, max_n=3):
    out = []
    for r in resources[:max_n]:
        how = " ".join(str(h).strip() for h in (r.get("how") or []) if str(h).strip())
        if not how:
            continue
        out.append("%s: %s. %s" % (r.get("name", ""), how, r.get("url", "")))
    return out


def _primary_resource(topic, resources):
    """For mental health topics use 988 first; otherwise the first resource."""
    if (topic or {}).get("category") == "mind":
        for r in resources:
            if r.get("id") == "988":
                return r
    return resources[0] if resources else None


def _how_short(topic, resources):
    r = _primary_resource(topic, resources)
    if not r:
        return ""
    how = [str(h).strip() for h in (r.get("how") or []) if str(h).strip()]
    return _sentence(how[0] if how else r.get("name", ""))


def _hashtags(topic):
    cat = re.sub(r"[^a-z0-9]", "", str((topic or {}).get("category") or "help").lower()) or "help"
    return "#IllinoisHelpNetwork #help #hope #" + cat


def _ai_tail(topic, resources):
    """Short closing line with the AI disclosure and 988 for mental health topics."""
    line = AI_LINE
    if (topic or {}).get("category") == "mind" and "988" not in line:
        r = _primary_resource(topic, resources)
        how = ""
        if r:
            how = " ".join(str(h).strip() for h in (r.get("how") or []))
            if "988" not in how:
                how = ""
        line = (how or "Call or text 988") + " " + AI_LINE
    return line


def template_posts(cfg, script, topic, resources):
    """Build one draft post per platform from the script, topic and resources."""
    cfg = cfg or {}
    topic = topic or {}
    script = script or {}
    resources = resources or []
    title = _sentence(script.get("title") or topic.get("title") or "")
    points = [_sentence(p) for p in (topic.get("points") or []) if str(p).strip()]
    body1 = points[0] if points else ""
    body2 = " ".join(points[:2]).strip() or title
    body3 = " ".join(points[:3]).strip() or title
    hows = _how_lines(resources)
    hows_text = "\n".join(hows)
    how_short = _how_short(topic, resources)
    ai_tail = _ai_tail(topic, resources)
    channel = (cfg.get("channel") or {}).get("name") or "Illinois Help Network"
    tags = _hashtags(topic)
    disclosure = prompts.AI_DISCLOSURE
    disclaimer = prompts.DISCLAIMER

    posts = {}

    posts["instagram"] = "\n\n".join(x for x in [
        title, body2,
        "Where to get help:\n" + hows_text if hows_text else "",
        disclosure + "\n" + disclaimer,
        _hashtags(topic) + " #shorts #community",
    ] if x)

    posts["facebook"] = "\n\n".join(x for x in [
        title, body3,
        "If this helps you or someone you know, share it. Small, practical steps from %s." % channel,
        "Where to get help:\n" + hows_text if hows_text else "",
        disclosure + "\n" + disclaimer,
        tags,
    ] if x)

    posts["x"] = _fit(title, [how_short, "%s %s" % (AI_LINE, "#IllinoisHelpNetwork")], validate.SOCIAL_LIMITS["x"])

    posts["tiktok"] = "\n\n".join(x for x in [
        title, body2, how_short,
        disclaimer,
        ai_tail + "\n" + tags + " #shorts",
    ] if x)

    posts["linkedin"] = "\n\n".join(x for x in [
        title, body3,
        "Practical steps from %s. %s" % (channel, disclaimer),
        "Where to get help:\n" + hows_text if hows_text else "",
        disclosure + "\n" + tags,
    ] if x)

    posts["threads"] = _fit(title, [body1, how_short, "%s %s" % (AI_LINE, "#IllinoisHelpNetwork")],
                            validate.SOCIAL_LIMITS["threads"])

    posts["bluesky"] = _fit(title, [how_short, "%s %s" % (AI_LINE, "#IllinoisHelpNetwork")],
                            validate.SOCIAL_LIMITS["bluesky"])

    posts["pinterest"] = _fit(title, [body1, how_short, "%s %s" % (AI_LINE, "#IllinoisHelpNetwork")],
                              validate.SOCIAL_LIMITS["pinterest"])

    posts["nextdoor"] = "\n\n".join(x for x in [
        title, body2,
        "Know a neighbor who could use this? Share it with them.",
        "Where to get help:\n" + hows_text if hows_text else "",
        disclosure + "\n" + disclaimer,
        tags,
    ] if x)

    return posts


def _normalize_posts(raw):
    posts = {}
    if isinstance(raw, dict):
        for pid in PLATFORM_IDS:
            if raw.get(pid) is not None:
                posts[pid] = str(raw.get(pid) or "").strip()
    return posts


def write_posts(cfg, script, topic, resources, log=print):
    """Returns (posts dict, meta). meta.source is 'ai' or 'template'."""
    last_errors = []
    ai_error = ""
    attempts = 0
    for attempt in range(2):
        system, prompt = prompts.social_prompt(cfg, script, topic, resources,
                                               errors=last_errors if attempt else None)
        try:
            data, model, _ = llm.generate_json(cfg, system, prompt, kind="research",
                                               temperature=0.8 if attempt == 0 else 0.6, log=log)
        except llm.LLMError as e:
            ai_error = str(e)
            break
        attempts += 1
        posts = _normalize_posts(data.get("posts") if isinstance(data, dict) else None)
        errs = validate.validate_social_posts(posts, topic, resources, cfg)
        if not errs:
            log("    AI social posts passed content checks (%s)." % model)
            return posts, {"source": "ai", "model": model, "warning": "", "attempts": attempts}
        last_errors = errs
        log("    AI social posts had %d problem(s); asking for a fix (%s)." % (len(errs), errs[0]))

    posts = template_posts(cfg, script, topic, resources)
    errs = validate.validate_social_posts(posts, topic, resources, cfg)
    if errs:
        raise SocialError("Built-in social posts failed content checks: " + "; ".join(errs))
    if ai_error:
        warning = "Built-in template posts: AI was not available (%s)." % ai_error
    else:
        warning = "Built-in template posts: the AI draft did not pass content checks (%s)." % (
            "; ".join(last_errors[:2]) or "unknown")
    log("    " + warning)
    return posts, {"source": "template", "model": "", "warning": warning, "attempts": attempts}
