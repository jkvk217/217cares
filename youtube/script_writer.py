"""Write an original script for a topic.

Order of attempts:
  1. Ask the configured AI model, check the result with validate.py, and ask
     once or twice for a fix if the checks fail.
  2. If AI is not available or never passes, build a clearly labeled
     built-in template draft from the topic's points. It still passes the
     same content checks, so a video can be produced without any API key.
"""

import re

import llm
import prompts
import validate


class ScriptError(RuntimeError):
    pass


CATEGORY_SCENES = {
    "money": [
        "a modest kitchen table with a notebook, a few bills and a cup of coffee in soft morning light",
        "a hand holding a utility bill beside a calculator on a wooden desk",
        "a person talking on the phone at a small table by a window, calm and relieved",
        "a simple pot of rice and beans on a stove in a cozy kitchen",
        "a folder of papers and a pen on a table beside a glass of water",
        "a person writing a short list in a notebook by a sunny window",
    ],
    "housing": [
        "a front door of a small apartment with a warm porch light at dusk",
        "a person talking on the phone in a quiet living room, soft daylight",
        "a neat folder of papers and a house key on a wooden table",
        "a lamp glowing beside a window in a simple, tidy home",
        "a person walking up the steps of a friendly community office building",
        "a safe, warm porch with two chairs in the evening light",
    ],
    "mind": [
        "a person sitting by a bright window holding a warm cup, calm and reflective",
        "two friends talking on a park bench in soft afternoon light",
        "a person stretching by an open window in the morning",
        "a small notebook and a cup of tea on a table by a sunny window",
        "a quiet neighborhood sidewalk with trees at golden hour",
        "a calm sunrise over a peaceful street, soft warm colors",
    ],
    "rebuild": [
        "a person walking along a sunny neighborhood street toward a bus stop, hopeful mood",
        "a simple one-page resume and a pen on a clean wooden table",
        "a person at a library computer with a notebook, focused and calm",
        "a friendly handshake between a job seeker and a shop manager",
        "a bus arriving on a bright morning street, new beginning mood",
        "a sunrise over a small town skyline, warm and hopeful",
    ],
    "community": [
        "volunteers sorting boxes of canned food at a community hall",
        "two neighbors talking on a front porch in warm afternoon light",
        "a person handing a grocery bag to a neighbor at a doorway",
        "a food pantry shelf stocked with rice, pasta and canned goods",
        "hands packing a box of food on a long table",
        "a small group of volunteers smiling together outside a community center",
    ],
    "humor": [
        "a sunny kitchen table with a short grocery list and a mug of coffee",
        "a person smiling while taping a wobbly chair leg in a bright room",
        "a bus stop on a cheerful morning street with warm sunlight",
        "a tidy stack of clean plates on a kitchen counter, soft daylight",
        "two neighbors laughing together on a front porch in the afternoon",
        "a person walking down a sunny sidewalk with a relaxed, hopeful smile",
    ],
}

SUPPORT_LINE = "These services are free. You do not have to face this alone."
EXTRA_LINES = [
    "You do not have to fix everything at once. One small step today still counts.",
    "You deserve help and respect. Keep this list where you can find it, and share it with someone who needs it.",
]
CLOSERS = [
    "Take one small step today. That is enough to start. If today feels heavy, reach out to someone you trust.",
    "One small step today is enough. You are not alone in this, and help is closer than it feels.",
]


def _words(text):
    return str(text or "").split()


def _sentence(text):
    t = str(text or "").strip()
    if not t:
        return ""
    if t[-1] not in ".!?":
        t += "."
    return t


def _trim_words(text, limit):
    ws = text.split()
    if len(ws) <= limit:
        return text
    return " ".join(ws[:limit]).rstrip(",;:") + "."


def _short(text, limit=7):
    ws = re.sub(r"[\"“”]", "", str(text or "")).split()
    if len(ws) <= limit:
        return " ".join(ws).rstrip(".,;:!?")
    return " ".join(ws[:limit]).rstrip(".,;:!?") + "…"


def _resource_lines(resources):
    """Spoken help lines built only from the allowed resources."""
    out = []
    for r in resources:
        how = r.get("how") or []
        if not how:
            continue
        line = how[0]
        out.append(_sentence(line))
        if len(out) == 3:
            break
    return out


def _clean_prompt(text):
    return re.sub(r"\s+", " ", str(text or "")).strip().rstrip(".")


def template_script(cfg, topic, resources):
    """Build a deterministic draft from the topic points. No AI involved."""
    lim = cfg.get("limits", {})
    vcfg = cfg.get("video", {})
    style = vcfg.get("imageStyle", "")
    min_scenes = int(vcfg.get("minScenes", 5))
    max_scenes = int(vcfg.get("maxScenes", 8))
    min_words = int(lim.get("minWords", 50))
    max_words = int(lim.get("maxWords", 185))
    min_scene_words = int(lim.get("minSceneWords", 8))
    max_scene_words = int(lim.get("maxSceneWords", 36))
    label = (cfg.get("categoryLabels") or {}).get(topic.get("category"), topic.get("category", "help"))
    cat = topic.get("category") if topic.get("category") in CATEGORY_SCENES else "community"
    visuals = CATEGORY_SCENES[cat]
    title = str(topic.get("title", "")).strip()
    points = [str(p).strip() for p in (topic.get("points") or []) if str(p).strip()][:5]

    scenes = []

    def add(narration, on_screen, image_prompt):
        scenes.append({
            "narration": narration.strip(),
            "onScreenText": on_screen,
            "imagePrompt": image_prompt,
        })

    # 1. Hook
    hook = "%s This short video gives you a few clear steps you can use today." % _sentence(title)
    hook = _trim_words(hook, max_scene_words)
    if len(hook.split()) < min_scene_words:
        hook += " Take it one step at a time."
    add(hook, _short(title, 7), "%s, %s" % (visuals[0], style))

    # 2. One scene per point
    for i, point in enumerate(points):
        narration = _sentence(point)
        if len(_words(narration)) < min_scene_words:
            narration += " Take it one step at a time."
        narration = _trim_words(narration, max_scene_words)
        add(narration, _short(point, 7), "%s, %s" % (visuals[(i + 1) % len(visuals)], style))

    # 3. Where to get help
    help_lines = _resource_lines(resources)
    help_narration = " ".join(help_lines + [SUPPORT_LINE]).strip()
    help_narration = _trim_words(help_narration, max_scene_words)
    if len(help_lines) == 0:
        help_narration = "You do not have to face this alone. Ask a trusted person for help today."
    add(help_narration, "Where to get help", "%s, %s" % (visuals[-2], style))

    # 4. Close
    close_narration = _sentence(CLOSERS[sum(ord(c) for c in title) % len(CLOSERS)])
    if topic.get("category") == "mind":
        spoken_so_far = " ".join(s["narration"] for s in scenes) + " " + close_narration
        if "988" not in spoken_so_far:
            close_narration += " Call or text 988."
    add(close_narration, "One step is enough", "%s, %s" % (visuals[-1], style))

    # 5. Fit the total word limits without breaking the scene limits.
    def total():
        return sum(len(s["narration"].split()) for s in scenes)

    extra_i = 0
    while total() < min_words and len(scenes) < max_scenes and extra_i < len(EXTRA_LINES):
        line = EXTRA_LINES[extra_i]
        extra_i += 1
        # Insert before the closing scene.
        if len(scenes) + 1 <= max_scenes:
            scenes.insert(len(scenes) - 1, {
                "narration": line,
                "onScreenText": "One step at a time",
                "imagePrompt": "%s, %s" % (visuals[3 % len(visuals)], style),
            })
        if total() >= min_words:
            break
    # If the total is over the cap, shorten the longest scenes gently.
    guard = 0
    while total() > max_words and guard < 20:
        guard += 1
        longest = max(range(len(scenes) - 1), key=lambda k: len(scenes[k]["narration"].split()))
        ws = scenes[longest]["narration"].split()
        if len(ws) <= min_scene_words:
            break
        scenes[longest]["narration"] = _trim_words(scenes[longest]["narration"], len(ws) - 2)
    if len(scenes) < min_scenes:
        # Very short topics: add a supportive scene before the close.
        scenes.insert(len(scenes) - 1, {
            "narration": EXTRA_LINES[0],
            "onScreenText": "One step at a time",
            "imagePrompt": "%s, %s" % (visuals[4 % len(visuals)], style),
        })

    # Description and tags
    desc = template_description(cfg, topic, resources, title=title)

    tags = []
    for t in [label.lower(), "illinois help network", "shorts", "practical help", "hope", str(topic.get("category", ""))]:
        t = t.strip().lower()[:30]
        if t and t not in tags:
            tags.append(t)
    pinned = "%s %s" % (prompts.AI_DISCLOSURE, prompts.DISCLAIMER)
    return {
        "title": title[:90],
        "description": desc,
        "tags": tags,
        "pinnedComment": pinned,
        "scenes": scenes,
    }


def category_tag(cfg, topic):
    """The category's short label, used as a YouTube tag (lowercase, max 30 chars)."""
    cat = str((topic or {}).get("category") or "")
    label = (cfg.get("categoryLabels") or {}).get(cat) or ""
    return str(label).strip().lower()[:30]


def ensure_category_tag(tags, cfg, topic):
    """Add the category label to the tag list when it is not there yet."""
    out = [str(t).strip() for t in (tags or []) if str(t).strip()]
    tag = category_tag(cfg, topic)
    if not tag or tag in [t.lower() for t in out]:
        return out
    if len(out) >= 15:
        return out[:14] + [tag]
    return out + [tag]


def site_url(cfg):
    return str(((cfg or {}).get("channel") or {}).get("siteUrl") or "").strip().rstrip("/")


def ensure_site_link(desc, cfg):
    """Add the channel website line when the description does not have it yet."""
    desc = str(desc or "").strip()
    site = site_url(cfg)
    if not site:
        return desc
    if site.lower() in desc.lower():
        return desc
    line = "More help: " + site
    idx = desc.lower().find(prompts.AI_DISCLOSURE.lower())
    if idx >= 0:
        return (desc[:idx].rstrip() + "\n" + line + "\n" + desc[idx:]).strip()
    return (desc + "\n" + line).strip()


def template_description(cfg, topic, resources, title=None):
    """Build the YouTube description from the topic and resources. No AI involved."""
    cfg = cfg or {}
    topic = topic or {}
    resources = resources or []
    label = (cfg.get("categoryLabels") or {}).get(topic.get("category"), topic.get("category", "help"))
    title = str(title or topic.get("title") or "").strip()
    res_lines = []
    for r in resources:
        how = "; ".join(r.get("how") or []) or r.get("url", "")
        res_lines.append("- %s: %s. %s" % (r.get("name", ""), how, r.get("url", "")))
    site = site_url(cfg)
    site_line = ("More help: " + site + "\n") if site else ""
    return (
        "%s\n\n"
        "Small, practical steps for %s from Illinois Help Network. General guidance only. "
        "Share it with someone who could use it.\n\n"
        "Where to get help:\n%s\n\n%s%s\n%s"
    ) % (_sentence(title), label.lower(), "\n".join(res_lines), site_line, prompts.AI_DISCLOSURE, prompts.DISCLAIMER)


def write_description(cfg, script, topic, resources, log=print):
    """Draft only the YouTube description. Returns (description, meta)."""
    errors = []
    ai_error = ""
    for attempt in range(2):
        system, prompt = prompts.description_prompt(cfg, script, topic, resources,
                                                    errors=errors if attempt else None)
        try:
            data, model, _ = llm.generate_json(cfg, system, prompt, kind="research",
                                               temperature=0.7 if attempt == 0 else 0.5, log=log)
        except llm.LLMError as e:
            ai_error = str(e)
            break
        desc = str(data.get("description") or "").strip() if isinstance(data, dict) else ""
        desc = ensure_site_link(desc, cfg)
        errs = validate.validate_description(desc, topic or {}, resources or [], cfg)
        if not errs:
            log("    AI description passed content checks (%s)." % model)
            return desc, {"source": "ai", "model": model, "warning": ""}
        errors = errs
        log("    AI description had %d problem(s); asking for a fix (%s)." % (len(errs), errs[0]))
    desc = template_description(cfg, topic, resources, title=script.get("title"))
    errs = validate.validate_description(desc, topic or {}, resources or [], cfg)
    if errs:
        raise ScriptError("Built-in description failed content checks: " + "; ".join(errs))
    if ai_error:
        warning = "Built-in template description: AI was not available (%s)." % ai_error
    else:
        warning = "Built-in template description: the AI draft did not pass content checks (%s)." % (
            "; ".join(errors[:2]) or "unknown")
    log("    " + warning)
    return desc, {"source": "template", "model": "", "warning": warning}


def normalize_script(data):
    """Keep only the fields the pipeline uses, with safe types."""
    if not isinstance(data, dict):
        return data
    scenes = []
    for sc in data.get("scenes") or []:
        if isinstance(sc, dict):
            scenes.append({
                "narration": str(sc.get("narration", "")).strip(),
                "onScreenText": str(sc.get("onScreenText", "")).strip(),
                "imagePrompt": str(sc.get("imagePrompt", "")).strip(),
            })
    tags = data.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    out = {
        "title": str(data.get("title", "")).strip(),
        "description": str(data.get("description", "")).strip(),
        "tags": [str(t).strip().lstrip("#").strip() for t in tags if str(t).strip()],
        "pinnedComment": str(data.get("pinnedComment", "")).strip(),
        "scenes": scenes,
    }
    return out


def write_script(cfg, topic, resources, log=print):
    """Returns (script, meta). meta.source is 'ai' or 'template'."""
    last_errors = []
    ai_error = ""
    ai_attempts = 0
    for attempt in range(3):
        system, prompt = prompts.script_prompt(cfg, topic, resources, errors=last_errors if attempt else None)
        try:
            data, model, _ = llm.generate_json(
                cfg, system, prompt, kind="script",
                temperature=0.85 if attempt == 0 else 0.6, log=log)
        except llm.LLMError as e:
            ai_error = str(e)
            break
        ai_attempts += 1
        script = normalize_script(data)
        script["description"] = ensure_site_link(script.get("description"), cfg)
        script["tags"] = ensure_category_tag(script.get("tags"), cfg, topic)
        errs = validate.validate_script(script, topic, resources, cfg)
        if not errs:
            log("    AI draft passed all content checks (%s)." % model)
            return script, {"source": "ai", "model": model, "attempts": ai_attempts,
                            "warning": "", "checkedAt": storage_now()}
        last_errors = errs
        log("    AI draft had %d problem(s); asking for a fix (%s)." % (len(errs), errs[0]))

    script = template_script(cfg, topic, resources)
    errs = validate.validate_script(script, topic, resources, cfg)
    if errs:
        raise ScriptError("Built-in draft failed content checks: " + "; ".join(errs))
    if ai_error:
        warning = "Built-in template draft: AI was not available (%s)." % ai_error
    else:
        warning = "Built-in template draft: the AI draft did not pass content checks (%s)." % (
            "; ".join(last_errors[:2]) or "unknown")
    log("    " + warning)
    return script, {"source": "template", "model": "", "attempts": ai_attempts,
                    "warning": warning, "checkedAt": storage_now()}


def storage_now():
    import storage
    return storage.now_iso()
