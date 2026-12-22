"""Generate new topic ideas.

Uses the configured AI model when one is ready. When AI is not set up (or its
reply is unusable), it adds ready-made ideas from a built-in list for the
chosen category. Template ideas are marked createdBy: "template".
"""

import re

import llm
import prompts
import storage
from storage import LOCK, RESOURCES_PATH, TOPICS_PATH, now_iso, slugify


# Built-in ideas used when AI is not available. Each one lists only checked
# resource ids and points of 24 words or fewer. Some carry tone: "light" for
# gentle humor. Mental health ideas always use tone "gentle".
TEMPLATE_IDEAS = {
    "money": [
        {
            "title": "Your grocery list called. It wants a plan.",
            "tone": "light",
            "points": [
                "Check what you already have in the cupboard before you shop.",
                "Plan three cheap dinners from what you have, then buy only what fills the gaps.",
                "Frozen vegetables and store-brand items often cost less and still taste good.",
                "Call 211 or visit feedingamerica.org to find a food pantry near you.",
            ],
            "resources": ["211", "feedingamerica", "findhelp"],
        },
        {
            "title": "What to do when a bill goes to collections",
            "points": [
                "Do not ignore letters or calls about a debt.",
                "Ask the collector to confirm the debt in writing, and check the amount and company name.",
                "You can ask for a payment plan or a smaller monthly amount.",
                "Call 211 or visit findhelp.org to search for local programs near you.",
            ],
            "resources": ["211", "findhelp", "benefits"],
        },
        {
            "title": "How to split one paycheck across the whole month",
            "points": [
                "Write down the date and amount of each bill before the month starts.",
                "Put the must-pay bills first: housing, utilities, food, and medicine.",
                "Call companies with bills due before your next check and ask for a later date.",
                "Use findhelp.org or call 211 if the money still will not stretch.",
            ],
            "resources": ["211", "findhelp", "benefits"],
        },
        {
            "title": "How to read your pay stub",
            "points": [
                "Look at the top for your pay period, hours, and hourly rate.",
                "Check the taxes and deductions taken out. Ask payroll if a number looks wrong.",
                "Keep each pay stub where you can find it for taxes and benefit forms.",
                "If you think you were paid too little, ask your employer in writing and keep a copy.",
            ],
            "resources": ["211", "benefits", "findhelp"],
        },
        {
            "title": "Lower one bill without losing the service",
            "points": [
                "Call the company and ask for the current price and any lower-cost plan.",
                "Ask about discounts for low income, seniors, veterans, or people with disabilities.",
                "Ask what happens if you switch plans, and write down the answer.",
                "Call 211 to ask about local help with utility bills.",
            ],
            "resources": ["211", "findhelp", "benefits"],
        },
    ],
    "housing": [
        {
            "title": "Your landlord will not fix the heat. What now?",
            "points": [
                "Tell your landlord in writing about the problem and keep a copy.",
                "Take photos and write down the dates and times the heat was out.",
                "Call 211 to ask about local tenant help or housing programs near you.",
                "If it is an emergency, call 911. Do not stay in a home that is not safe.",
            ],
            "resources": ["211", "findhelp", "hud"],
        },
        {
            "title": "Moving soon? A few ways to keep the cost down",
            "tone": "light",
            "points": [
                "Start with a list of what truly needs to move and what you can give away.",
                "Ask friends, family, or neighbors for boxes and a few hours of help.",
                "Use grocery bags and suitcases for heavy things. They already have wheels.",
                "Call 211 to ask about local moving help or storage programs.",
            ],
            "resources": ["211", "findhelp", "hud"],
        },
        {
            "title": "What to bring to a shelter",
            "points": [
                "Bring ID and important papers if you have them, like a birth certificate or benefit letters.",
                "Pack medicine, a phone charger, and a change of clothes if you can.",
                "Leave valuables with someone you trust if the shelter cannot store them.",
                "Call 211 first to check for an open bed and what the shelter allows.",
            ],
            "resources": ["211", "hud", "findhelp"],
        },
        {
            "title": "Roommates and shared rent: put it in writing",
            "points": [
                "Agree on who pays what and when it is due before you move in.",
                "Write a simple shared list of bills and put it where everyone can see it.",
                "Keep receipts for the bills you paid in case of a disagreement.",
                "Call 211 if you need help with rent or a local mediation program.",
            ],
            "resources": ["211", "findhelp", "hud"],
        },
        {
            "title": "A notice on your door: read it before you panic",
            "points": [
                "Read the whole notice and find the date and the reason it was posted.",
                "Take a photo of it and write down the name on it.",
                "Call 211 to find local housing help or legal aid near you.",
                "Answer or go to any court date listed on the notice. Do not ignore it.",
            ],
            "resources": ["211", "hud", "findhelp"],
        },
    ],
    "mind": [
        {
            "title": "When worry keeps you awake at 2 a.m.",
            "points": [
                "Get up for a few minutes instead of fighting your mind in bed.",
                "Write the worry on paper, then write one small thing you can do tomorrow.",
                "Take slow breaths and make each breath out a little longer.",
                "If the worry feels too heavy to carry, call or text 988. It is free and private.",
            ],
            "resources": ["988", "samhsa", "crisistextline"],
        },
        {
            "title": "How to tell a friend you are not okay",
            "points": [
                "Pick a quiet moment and say it simply: I am not doing well right now.",
                "Tell them what helps, like listening, a meal, or a ride to an appointment.",
                "You do not have to explain everything at once.",
                "If talking feels too hard, you can text HOME to 741741.",
            ],
            "resources": ["988", "crisistextline", "samhsa"],
        },
        {
            "title": "Small routines that help on low days",
            "points": [
                "Pick one thing that takes five minutes, like a shower or stepping outside.",
                "Keep food easy: a sandwich, soup, or fruit you can eat with one hand.",
                "Tell one person how today looks, even in a short text.",
                "You can call 988 on a hard day, even if you are not in crisis.",
            ],
            "resources": ["988", "crisistextline", "211"],
        },
        {
            "title": "After a panic attack: how to settle back down",
            "points": [
                "Find a quiet place and sit with your feet flat on the floor.",
                "Name what you can see and hear around you to remind yourself you are safe.",
                "Slow your breath. Breathe out longer than you breathe in.",
                "If this happens often, talk to a doctor. Call or text 988 for support.",
            ],
            "resources": ["988", "samhsa", "211"],
        },
        {
            "title": "How to talk to someone you are worried about",
            "points": [
                "Ask directly: are you thinking about killing yourself? It does not plant the idea.",
                "Listen without arguing, and stay with them if they are in immediate danger.",
                "Call or text 988 together. In an emergency, call 911.",
                "Keep checking in after the hard day has passed.",
            ],
            "resources": ["988", "crisistextline", "samhsa"],
        },
    ],
    "rebuild": [
        {
            "title": "Free and low-cost ways to learn a new skill",
            "points": [
                "Check your local library for free classes, computers, and online courses.",
                "Look for short job training programs through your state or community college.",
                "Ask a community center about classes in trades, cooking, or computers.",
                "Call 211 to ask about job training programs near you.",
            ],
            "resources": ["211", "findhelp", "site"],
        },
        {
            "title": "Interview outfit on a small budget",
            "tone": "light",
            "points": [
                "Check resale shops in the best part of town. Nice clothes often cost less there.",
                "Ask a local clothing closet or shelter if they have interview clothes to lend.",
                "Pick one clean, simple outfit that fits. Neat beats fancy.",
                "Call 211 to ask about local programs that help with work clothes.",
            ],
            "resources": ["211", "findhelp", "site"],
        },
        {
            "title": "When a job application asks about a criminal record",
            "points": [
                "Read the question carefully and answer it honestly.",
                "Write one short sentence about what you changed since then.",
                "Ask about employers that hire people with records. Call 211 for local job programs.",
                "When you can, bring up the record after they meet you.",
            ],
            "resources": ["211", "findhelp", "site"],
        },
        {
            "title": "How to ask a former boss for a reference",
            "points": [
                "Pick someone who saw your work and liked it.",
                "Send a short, polite message asking if they feel able to give a reference.",
                "Share the job description so they know what to highlight.",
                "Give them plenty of time, and thank them afterward.",
            ],
            "resources": ["211", "findhelp", "site"],
        },
        {
            "title": "Starting work again after time away",
            "points": [
                "Start with part-time or temporary work if a full week feels like too much.",
                "Plan your first week: when you wake, how you get there, and what you eat.",
                "Ask about help with bus fare or work clothes. Call 211 to learn what is local.",
                "Tell your new boss early if you need a fixed schedule.",
            ],
            "resources": ["211", "findhelp", "site"],
        },
    ],
    "community": [
        {
            "title": "What to say when a neighbor's week goes sideways",
            "tone": "light",
            "points": [
                "Skip the advice and ask one simple question: how are you holding up?",
                "Offer one small, real thing, like a meal or a ride to the store.",
                "Listen more than you talk. You do not need to fix it.",
                "If you are worried about their safety, help them call or text 988.",
            ],
            "resources": ["988", "211", "site"],
        },
        {
            "title": "Start a small food drive at your church or work",
            "points": [
                "Ask the food pantry first what they need most right now.",
                "Pick one simple item, like peanut butter or canned soup, and set a goal.",
                "Put a box where people can see it and add a short note that explains it.",
                "Deliver the box and thank everyone who helped.",
            ],
            "resources": ["feedingamerica", "site", "211"],
        },
        {
            "title": "Volunteer at a food pantry: what to expect",
            "points": [
                "Wear closed shoes and comfortable clothes you can move in.",
                "Tell the coordinator what you can do, like lift boxes, sort food, or greet guests.",
                "Treat every guest with respect and keep their information private.",
                "Call a local pantry or visit feedingamerica.org to find one near you.",
            ],
            "resources": ["feedingamerica", "site", "211"],
        },
        {
            "title": "You have one free evening. Here is how to help",
            "points": [
                "Ask a local school or shelter what they need this week.",
                "Offer one skill you have, like driving, cooking, or fixing a bike.",
                "Bring a friend. Two people can do twice as much.",
                "Call 211 to find community programs that need helpers.",
            ],
            "resources": ["211", "site", "findhelp"],
        },
        {
            "title": "How to give things you no longer need",
            "points": [
                "Wash and fold clothes before you give them.",
                "Call ahead and ask what items a shelter or pantry accepts.",
                "Pair socks and check zippers so the donation is ready to use.",
                "Give at a time they are open so it does not sit outside.",
            ],
            "resources": ["211", "site", "findhelp"],
        },
    ],
    "humor": [
        {
            "title": "Good news: small wins still count",
            "tone": "light",
            "points": [
                "Small wins count. A warm meal, clean clothes, and a full tank of gas are good days.",
                "Keep a short list of things that went right, even silly ones like finding a parking spot.",
                "Share one small win with a neighbor. Good news gets bigger when you pass it on.",
                "If you want local help or a friendly voice, call 211. No problem is too small.",
            ],
            "resources": ["211", "site", "findhelp"],
        },
        {
            "title": "A pep talk from your grocery list",
            "tone": "light",
            "points": [
                "Your grocery list is not judging you. It is just happy to be invited.",
                "Pick one cheap meal you already know how to make, and add the ingredients to the list.",
                "Store brands and frozen vegetables do the job and cost less. Your list will not mind.",
                "Call 211 or visit feedingamerica.org if the list looks longer than your budget.",
            ],
            "resources": ["211", "feedingamerica", "findhelp"],
        },
        {
            "title": "Your bus is late. Your comeback is not.",
            "tone": "light",
            "points": [
                "Waiting is not the same as standing still. You are still headed somewhere.",
                "Use the wait to take one slow breath and notice one thing that is going right.",
                "A late bus is not a lost day. You can still get where you are going.",
                "If a ride or fare is a problem, call 211 to ask about local transportation help.",
            ],
            "resources": ["211", "findhelp", "site"],
        },
        {
            "title": "The dirty dishes are not the boss of you",
            "tone": "light",
            "points": [
                "You do not have to clean the whole kitchen. One plate counts as progress.",
                "Set a timer for five minutes and do only what you can in that time.",
                "When the timer rings, stop and feel good about it. The rest can wait.",
                "If daily tasks feel too heavy for weeks, call or text 988 for free, private support.",
            ],
            "resources": ["988", "211", "crisistextline"],
        },
        {
            "title": "You fixed something with tape. That counts.",
            "tone": "light",
            "points": [
                "A wobbly chair, a button, or a ripped hem: a small fix saves money and feels good.",
                "Look around for one thing you can mend or tighten today with what you already have.",
                "Ask a neighbor for a tool or a hand. Borrowing builds good will, not debt.",
                "Call 211 to find local repair programs, tool libraries, or help with a big repair.",
            ],
            "resources": ["211", "site", "findhelp"],
        },
    ],
}


def load_topics_doc():
    return storage.load_json(TOPICS_PATH, {"topics": []}) or {"topics": []}


def load_resources():
    return (storage.load_json(RESOURCES_PATH, {"resources": []}) or {}).get("resources") or []


def resources_for(topic):
    by_id = {r["id"]: r for r in load_resources()}
    return [by_id[rid] for rid in (topic.get("resources") or []) if rid in by_id]


def template_ideas(category, count, existing_titles):
    """Pick unused ready-made ideas for a category. Includes gentle humor when it can."""
    pool = TEMPLATE_IDEAS.get(category) or []
    known = {str(t).strip().lower() for t in existing_titles}
    unused = [it for it in pool if it["title"].strip().lower() not in known]
    light = [it for it in unused if it.get("tone") == "light"]
    normal = [it for it in unused if it.get("tone") != "light"]
    out = []
    if count >= 2 and light:
        out.append(light.pop(0))
    for it in normal:
        if len(out) >= count:
            break
        out.append(it)
    for it in light:
        if len(out) >= count:
            break
        out.append(it)
    return out[:count]


def generate_ideas(cfg, category, count, log=print):
    """Add `count` new topics in `category` to topics.json.

    Uses AI when it is ready. If AI is not available or gives no usable ideas,
    adds ready-made ideas from the built-in list (source: "template").
    """
    count = max(1, min(int(count or 3), 5))
    doc = load_topics_doc()
    resources = load_resources()
    refs = (cfg.get("channel") or {}).get("referenceChannels") or []
    existing = [t.get("title", "") for t in doc.get("topics", [])]
    res_by_id = {r["id"]: r for r in resources}
    added, skipped = [], []
    known_titles = {str(t.get("title", "")).strip().lower() for t in doc.get("topics", [])}
    known_ids = {t.get("id") for t in doc.get("topics", [])}
    model = ""
    ai_error = ""
    raw = None
    ai_ready = bool((llm.status(cfg) or {}).get("active"))
    if ai_ready:
        system, prompt = prompts.ideas_prompt(cfg, category, count, existing, resources, refs)
        try:
            data, model, _ = llm.generate_json(cfg, system, prompt, kind="research", temperature=0.9, log=log)
            raw = data.get("topics") if isinstance(data, dict) else None
            if not isinstance(raw, list):
                ai_error = "The AI reply had no topics list."
                raw = None
        except llm.LLMError as e:
            ai_error = str(e)
            raw = None

    for item in (raw or [])[:count + 3]:
        if not isinstance(item, dict):
            continue
        title = re.sub(r"\s+", " ", str(item.get("title", ""))).strip()
        points = [re.sub(r"\s+", " ", str(p)).strip() for p in (item.get("points") or []) if str(p).strip()][:5]
        rids = []
        for rid in item.get("resources") or []:
            rid = str(rid).strip()
            if rid in res_by_id and rid not in rids:
                rids.append(rid)
        if len(title) < 6 or len(title) > 75:
            skipped.append(title or "(missing title)")
            continue
        if len(points) < 3 or any(len(p.split()) > 24 for p in points):
            skipped.append(title + " (points missing or too long)")
            continue
        if title.lower() in known_titles:
            skipped.append(title + " (duplicate)")
            continue
        if category == "mind" and "988" not in rids:
            rids.insert(0, "988")
        if not rids:
            skipped.append(title + " (no valid resource)")
            continue
        tid = category + "-" + slugify(title)
        base = tid
        n = 2
        while tid in known_ids:
            tid = "%s-%d" % (base, n)
            n += 1
        topic = {
            "id": tid,
            "category": category,
            "title": title,
            "points": points,
            "resources": rids[:4],
            "createdBy": "ai",
            "createdAt": now_iso(),
        }
        if category != "mind" and (category == "humor" or str(item.get("tone") or "").strip().lower() in ("light", "light-hearted", "humorous", "humor", "funny")):
            topic["tone"] = "light"
        added.append(topic)
        known_titles.add(title.lower())
        known_ids.add(tid)
        if len(added) >= count:
            break

    source = "ai"
    warning = ""
    if not added:
        picks = template_ideas(category, count, existing + [t["title"] for t in added])
        for item in picks:
            title = item["title"].strip()
            points = list(item["points"])
            rids = [rid for rid in item["resources"] if rid in res_by_id]
            if category == "mind" and "988" not in rids:
                rids.insert(0, "988")
            if not rids:
                continue
            tid = category + "-" + slugify(title)
            base = tid
            n = 2
            while tid in known_ids:
                tid = "%s-%d" % (base, n)
                n += 1
            topic = {"id": tid, "category": category, "title": title, "points": points,
                     "resources": rids[:4], "createdBy": "template", "createdAt": now_iso()}
            if category != "mind" and item.get("tone") == "light":
                topic["tone"] = "light"
            added.append(topic)
            known_titles.add(title.lower())
            known_ids.add(tid)
            if len(added) >= count:
                break
        if added:
            source = "template"
            if ai_error:
                warning = "Built-in template ideas: AI was not available (%s)." % ai_error
            elif not ai_ready:
                warning = "Built-in template ideas: no AI service is active."
            else:
                warning = "Built-in template ideas: the AI reply had no usable ideas."
            log("    " + warning)
        else:
            if not ai_ready:
                if category not in TEMPLATE_IDEAS:
                    raise llm.LLMError("New category words need AI to write ideas. "
                                       "Add a free Gemini key or start Ollama in Settings, or choose a built-in category.")
                raise llm.LLMError("All built-in ideas for this category are already in the queue. "
                                   "Add your own idea below, or add a free Gemini key or Ollama in Settings for fresh ideas.")
            if category not in TEMPLATE_IDEAS:
                raise llm.LLMError("The AI reply had no usable ideas for that category word. Try again or use a shorter, common word.")
            raise llm.LLMError("The AI reply had no usable ideas, and all built-in ideas for this category are already in the queue. Try again.")

    with LOCK:
        fresh = load_topics_doc()
        fresh.setdefault("topics", []).extend(added)
        storage.save_json(TOPICS_PATH, fresh)
    return {"added": added, "skipped": skipped, "model": model, "source": source, "warning": warning}
