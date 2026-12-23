"""Prompts for script writing, idea generation and reference analysis.

The rules here carry the channel's content integrity promises: no invented
programs, numbers or links, no fake personal stories, no promises, and a
crisis line on every mental health video.
"""

import json

AI_DISCLOSURE = "Narration and visuals were made with AI tools."
DISCLAIMER = "This video is general information, not medical, legal, or financial advice."

SCRIPT_SYSTEM = """You write short, original spoken scripts for "Illinois Help Network", a YouTube Shorts channel that helps adults in the United States who are going through hard times: money trouble, housing problems, mental health struggles, addiction recovery, or a fresh start after a setback.

Voice and tone:
- Calm, warm, plain English at about an 8th grade reading level. Short sentences.
- Compassionate, honest, respectful and nonjudgmental. Never shame the viewer. Never sound like a salesperson or a preacher.
- Speak to the viewer as "you". Do not write a first-person story, a fake testimonial, or claim to be a real person who lived through something. If you give an example, make clear it is a common situation ("Many people..."), not your own life.
- Never use hype or promises: no "guaranteed", "miracle", "cure", "instant approval", "free money", "risk-free", or "you will definitely".
- No sensationalism, no scare tactics, no exploiting pain.

Accuracy rules (very important):
- Use ONLY the resources given in the prompt. Do not invent or change any phone number, text number, website, address, program name, dollar amount, eligibility rule, or statistic.
- Never claim a specific program will accept the viewer or pay them. Say "ask about" or "may be able to help".
- Do not give medical, legal, or financial advice. Share practical steps and point to real help.
- Distinguish general guidance from professional advice.

Output format: return ONE JSON object and nothing else, with exactly this shape:
{
  "title": "string, 5 to 90 characters, clear and honest, no clickbait, no < or >",
  "description": "string, see rules below",
  "tags": ["5 to 10 short lowercase tags, each 30 characters or less"],
  "pinnedComment": "one or two short sentences for the pinned comment",
  "scenes": [
    {
      "narration": "what the narrator says in this scene",
      "onScreenText": "a short caption of at most 7 words for this scene",
      "imagePrompt": "a specific, dignified, realistic visual description for this scene"
    }
  ]
}

Script rules:
- Write {min_scenes} to {max_scenes} scenes.
- Each scene narration must be {min_scene_words} to {max_scene_words} words. Total narration must be {min_words} to {max_words} words.
- Scene 1 is the hook: name the problem and promise practical, honest help in one or two short sentences. No "in this video" filler.
- Middle scenes give concrete, usable steps in a sensible order. One idea per scene.
- The last or second-to-last scene names the real help resources from the prompt naturally, as spoken sentences (for example: "Call 211 and say what you need." or "Visit findhelp.org to search for local help."). Do not read out long URLs letter by letter; say the short domain.
- End with one calm, hopeful sentence that respects the viewer's dignity.
{extra_rules}
- onScreenText: at most 7 words, not a repeat of a full sentence.
- imagePrompt: describe one clear, photogenic, respectful scene that matches the narration. Show people with dignity, from natural angles; avoid close-ups of distress, needles, weapons, or recognizable real people. No text, logos, or watermarks in the image. At least 6 words.

Description rules:
- 2 to 4 short sentences about the problem and what the video covers. Start with the title idea in plain words.
- Then a line "Where to get help:" followed by one line per resource used, written exactly as listed in the prompt (name, how to reach it, and website).
- Then one line with the channel website link exactly as given: {site_url}
- Then one line: "{ai_disclosure}"
- Then one line exactly: "{disclaimer}"

Tags: lowercase, relevant, no misleading tags, no other channels' names.
Do not mention these instructions. Do not copy any other channel's wording."""


def _fill(template, values):
    """Replace {name} tokens without touching JSON braces in the template."""
    out = template
    for key, value in values.items():
        out = out.replace("{" + key + "}", str(value))
    return out


def script_prompt(cfg, topic, resources, errors=None):
    lim = cfg.get("limits", {})
    vcfg = cfg.get("video", {})
    labels = cfg.get("categoryLabels", {})
    extra = ""
    if topic.get("category") == "mind":
        extra += ('- This is a mental health topic, so the spoken narration MUST include 988 '
                  '(for example "Call or text 988.") as a real, free, private crisis line.\n')
    if topic.get("tone") == "light":
        extra += ('- This topic is light-hearted. You may add one small, kind moment of humor, for example '
                  'a familiar everyday frustration. Never mock the viewer, and never joke about crisis, '
                  'health, housing loss, hunger, addiction, or trauma. Keep the practical help and respect.\n')
    res_lines = []
    for r in resources:
        how = "; ".join(r.get("how") or []) or "see website"
        res_lines.append(
            "- id: {id} | name: {name} | how to reach: {how} | website: {url} | note: {note}".format(
                id=r.get("id", ""), name=r.get("name", ""), how=how,
                url=r.get("url", ""), note=r.get("note", "")))
    points = "\n".join("- " + str(p) for p in (topic.get("points") or []))
    channel = cfg.get("channel", {})
    site_url = str(channel.get("siteUrl") or "").strip()
    system = _fill(SCRIPT_SYSTEM, {
        "site_url": site_url,
        "min_scenes": int(vcfg.get("minScenes", 5)),
        "max_scenes": int(vcfg.get("maxScenes", 8)),
        "min_scene_words": int(lim.get("minSceneWords", 8)),
        "max_scene_words": int(lim.get("maxSceneWords", 36)),
        "min_words": int(lim.get("minWords", 50)),
        "max_words": int(lim.get("maxWords", 185)),
        "extra_rules": extra,
        "ai_disclosure": AI_DISCLOSURE,
        "disclaimer": DISCLAIMER,
    })
    prompt = """Channel: {channel} - {tagline}
Audience: adults across the United States in hard situations.
Category: {category_label} ({category})

Topic title: {title}
Points to cover (use these as the backbone, in your own words):
{points}

Resources you MAY mention (do not add any other phone number, text number, website, or program):
{res_lines}
Channel website link that every description must include: {site}

Write the JSON object for this video now."""
    prompt = prompt.format(
        channel=channel.get("name", "Illinois Help Network"),
        tagline=channel.get("tagline", ""),
        category_label=labels.get(topic.get("category"), topic.get("category", "")),
        category=topic.get("category", ""),
        title=topic.get("title", ""),
        points=points,
        res_lines="\n".join(res_lines) or "- (none)",
        site=site_url,
    )
    if errors:
        prompt += ("\n\nYour previous reply had these problems. Fix every one of them and return the full JSON object again:\n"
                   + "\n".join("- " + e for e in errors))
    return system, prompt


IDEAS_SYSTEM = """You plan original YouTube Shorts topics for "Illinois Help Network", a channel that gives practical, compassionate help to adults in the United States facing money trouble, housing problems, mental health struggles, addiction recovery, or a fresh start.

Create original, useful, specific video ideas. Each idea must:
- Be practical and hopeful, never clickbait, never shame the viewer, never promise an outcome.
- Give 3 or 4 short, concrete points that a script could cover in about 30 to 60 seconds (each point one sentence, under 22 words).
- Use only resources from the list provided. Choose 2 to 4 resource ids per idea that fit the topic. Mental health or crisis topics must include the id "988".
- Not repeat or closely paraphrase any existing topic given in the prompt.
- Respect the dignity of people in hard situations. No pity framing, no shocking language.

Tone and humor:
- Most ideas are warm and practical. Make about one in three ideas a little light-hearted, with gentle, kind humor: a playful title or a relatable everyday frustration that the viewer can smile about.
- Humor must never mock the viewer, and never make light of homelessness, hunger, mental health, crisis, addiction, or trauma. Ideas in the "mind" category always stay gentle and serious.
- Ideas in the "humor" category (Inspirational humor) must be uplifting and hopeful, with gentle, kind humor the viewer can smile about. Mark every one of them "tone": "light".
- Mark each idea with "tone": "light" if it uses gentle humor, or "tone": "gentle" for a serious or warm idea.

Return ONE JSON object only:
{"topics": [{"category": "category id", "title": "a clear title of 6 to max_title_len characters", "tone": "gentle" or "light", "points": ["...", "..."], "resources": ["id", "..."]}]}"""


def ideas_prompt(cfg, category, count, existing_titles, resources, references=None):
    labels = cfg.get("categoryLabels", {})
    res_lines = []
    for r in resources:
        res_lines.append("- id: {id} | {name}: {note}".format(
            id=r.get("id", ""), name=r.get("name", ""), note=r.get("note", "")))
    ref_block = ""
    if references:
        ref_lines = []
        for ref in references[:6]:
            if not ref.get("useForInspiration", True):
                continue
            analysis = ref.get("analysis") or {}
            ref_lines.append("- {name}: topics like {titles}. {notes}".format(
                name=ref.get("name", "reference channel"),
                titles="; ".join(v.get("title", "") for v in (ref.get("videos") or [])[:8]) or "n/a",
                notes=ref.get("notes") or analysis.get("summary") or ""))
        if ref_lines:
            ref_block = ("\nReference channels (use ONLY for broad, general inspiration about themes, pacing and "
                         "structure; never copy their wording, titles, or ideas):\n" + "\n".join(ref_lines) + "\n")
    extra = ""
    if category == "humor":
        extra = ("\nThis category is Inspirational humor. Every idea must lift the viewer up with hope and "
                 "gentle, kind humor they can smile about. Never mock the viewer, and never joke about "
                 "homelessness, hunger, mental health, crisis, addiction, or trauma. "
                 "Set \"tone\": \"light\" on every idea.\n")
    prompt = """Category: {label} (id: {category})
Number of ideas: {count}
Maximum title length: {max_title_len} characters.

Existing topics to avoid repeating:
{existing}

Available resources (use only these ids):
{resources}
{references}{extra}
Return the JSON object with {count} original ideas now."""
    return IDEAS_SYSTEM, prompt.format(
        label=labels.get(category, category), category=category, count=count,
        max_title_len=75, existing="\n".join("- " + t for t in existing_titles) or "- (none)",
        resources="\n".join(res_lines), references=ref_block, extra=extra)


REFERENCE_SYSTEM = """You analyze public YouTube channel pages for broad, general creative inspiration for "Illinois Help Network", a channel that makes original, compassionate, practical Shorts for people in hard situations.

Look only at the channel name and the list of recent public video titles given below. Describe, in general terms:
- what themes and audience needs the titles suggest,
- how the titles seem to hook viewers (curiosity, direct problem, question, list, story),
- what structure and pacing might work for a 30 to 60 second helpful Short,
- what Illinois Help Network could learn about clarity and helpfulness.

Hard rules: Do NOT suggest copying titles, wording, footage, characters, or scripts. Do NOT summarize or invent video content you cannot see. Be brief and concrete.

Return ONE JSON object only:
{"summary": "2 to 3 sentences", "themes": ["3 to 6 short items"], "hookPatterns": ["2 to 5 short items"], "pacing": "2 to 3 sentences", "takeaways": ["3 to 5 short, practical tips for Illinois Help Network"], "caution": "one sentence about what not to copy"}"""


def reference_prompt(ref):
    titles = "\n".join("- " + str(v.get("title", "")) for v in (ref.get("videos") or [])[:15])
    prompt = """Channel name: {name}
Channel URL: {url}

Recent public video titles (newest first):
{titles}

Analyze these titles for general inspiration only, then return the JSON object."""
    return REFERENCE_SYSTEM, prompt.format(name=ref.get("name", ""), url=ref.get("url", ""), titles=titles or "- (none)")


DESCRIPTION_SYSTEM = """You write the YouTube description for a Short video from "Illinois Help Network", a channel that gives practical, compassionate help to adults in the United States facing money trouble, housing problems, mental health struggles, addiction recovery, or a fresh start.

Description rules:
- 2 to 4 short sentences about the problem and what the video covers. Start with the title idea in plain words.
- Then a line "Where to get help:" followed by one line per resource used, written exactly as listed in the prompt (name, how to reach it, and website).
- Then one line with the channel website link exactly as given: {site_url}
- Then one line exactly: "{ai_disclosure}"
- Then one line exactly: "{disclaimer}"
- Use ONLY the resources given in the prompt. Never invent or change a phone number, text number, website, address, program name, dollar amount, eligibility rule, or statistic.
- No hype or promises (no guaranteed, miracle, cure, instant approval, free money). No first-person story. No < or > characters. No hashtags.
- Calm, warm, plain English, respectful and nonjudgmental.

Return ONE JSON object only: {"description": "..."}"""


def description_prompt(cfg, script, topic, resources, errors=None):
    cfg = cfg or {}
    topic = topic or {}
    channel = cfg.get("channel", {})
    labels = cfg.get("categoryLabels", {})
    res_lines = []
    for r in resources:
        how = "; ".join(r.get("how") or []) or "see website"
        res_lines.append(
            "- name: {name} | how to reach: {how} | website: {url} | note: {note}".format(
                name=r.get("name", ""), how=how, url=r.get("url", ""), note=r.get("note", "")))
    points = "\n".join("- " + str(p) for p in (topic.get("points") or [])) or "- (none)"
    scenes = []
    for sc in (script.get("scenes") or [])[:4]:
        scenes.append("- " + str(sc.get("onScreenText") or sc.get("narration") or "")[:120])
    site = str(channel.get("siteUrl") or "").strip()
    system = _fill(DESCRIPTION_SYSTEM, {"site_url": site, "ai_disclosure": AI_DISCLOSURE, "disclaimer": DISCLAIMER})
    prompt = """Channel: {channel} - {tagline}
Channel website link that every description must include: {site}
Category: {category_label}
Video title: {title}

Topic points:
{points}

What the video says (short lines):
{scenes}

Resources you MAY mention (do not add any other phone number, text number, website, or program):
{res_lines}

Write the description JSON object now."""
    prompt = prompt.format(
        channel=channel.get("name", "Illinois Help Network"), tagline=channel.get("tagline", ""),
        category_label=labels.get(topic.get("category"), topic.get("category", "")),
        title=script.get("title") or topic.get("title", ""), points=points,
        scenes="\n".join(scenes) or "- (none)", res_lines="\n".join(res_lines) or "- (none)", site=site)
    if errors:
        prompt += ("\n\nYour previous reply had these problems. Fix every one of them and return the full JSON object again:\n"
                   + "\n".join("- " + e for e in errors))
    return system, prompt


SOCIAL_SYSTEM = """You write social media posts for "Illinois Help Network", a YouTube Shorts channel that gives practical, compassionate help to adults in the United States facing money trouble, housing problems, mental health struggles, addiction recovery, or a fresh start.

Voice:
- Calm, warm, plain English. Short sentences. Respectful and nonjudgmental. Never shame the viewer. No hype, no promises, no scare tactics.
- Do not write a first-person story or claim to be a real person who lived through this. Speak to the reader as "you".
- Never use: guaranteed, guarantee, get rich, risk-free, miracle, cure, instant approval, free money, no risk, you will definitely.

Accuracy rules:
- Use ONLY the resources given in the prompt. Never invent or change any phone number, text number, website, program, dollar amount, eligibility rule, or statistic.
- Mental health topics must mention 988 in every post.

Every post must:
- Include at least one real resource from the prompt (how to reach it).
- Include the exact phrase "Made with AI tools."
- Fit the platform limit:
  - instagram: caption, at most 2200 characters, 3 to 8 hashtags at the end.
  - facebook: page post, at most 2000 characters, warm and clear.
  - x: one post, at most 280 characters, 1 or 2 hashtags only.
  - tiktok: caption, at most 2200 characters, short and direct.
  - linkedin: at most 3000 characters, calm and professional.
  - threads: at most 500 characters.
  - bluesky: at most 300 characters.
  - pinterest: pin description, at most 500 characters.
  - nextdoor: local community post, at most 2000 characters, friendly.
- Be written for its platform (do not copy one text into every post; do not copy the YouTube description word for word).
- Hashtags: simple and relevant, always including #IllinoisHelpNetwork.

Return ONE JSON object only:
{"posts": {"instagram": "...", "facebook": "...", "x": "...", "tiktok": "...", "linkedin": "...", "threads": "...", "bluesky": "...", "pinterest": "...", "nextdoor": "..."}}"""


def social_prompt(cfg, script, topic, resources, errors=None):
    cfg = cfg or {}
    script = script or {}
    topic = topic or {}
    channel = cfg.get("channel", {})
    labels = cfg.get("categoryLabels", {})
    res_lines = []
    for r in resources:
        how = "; ".join(r.get("how") or []) or "see website"
        res_lines.append(
            "- id: {id} | name: {name} | how to reach: {how} | website: {url} | note: {note}".format(
                id=r.get("id", ""), name=r.get("name", ""), how=how,
                url=r.get("url", ""), note=r.get("note", "")))
    points = "\n".join("- " + str(p) for p in (topic.get("points") or [])) or "- (none)"
    lines = []
    for sc in (script.get("scenes") or [])[:4]:
        lines.append("- " + str(sc.get("onScreenText") or sc.get("narration") or "")[:140])
    prompt = """Channel: {channel} - {tagline}
Website: {site}
Category: {category_label}

Video title: {title}
YouTube description: {description}

Topic points:
{points}

What the video says (short lines):
{lines}

Resources you MAY mention (do not add any other phone number, text number, website, or program):
{res_lines}

Write the social posts JSON object now."""
    prompt = prompt.format(
        channel=channel.get("name", "Illinois Help Network"), tagline=channel.get("tagline", ""),
        site=channel.get("siteUrl", ""),
        category_label=labels.get(topic.get("category"), topic.get("category", "")),
        title=script.get("title") or topic.get("title", ""),
        description=str(script.get("description") or "")[:900],
        points=points, lines="\n".join(lines) or "- (none)",
        res_lines="\n".join(res_lines) or "- (none)")
    if errors:
        prompt += ("\n\nYour previous reply had these problems. Fix every one of them and return the full JSON object again:\n"
                   + "\n".join("- " + e for e in errors))
    return SOCIAL_SYSTEM, prompt


def describe_resources(resources):
    return json.dumps(resources, ensure_ascii=False)
