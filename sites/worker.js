/**
 * Worker for the Illinois Help Network site.
 *
 * Everything is static except POST /api/report, which forwards a report or question
 * to 217cares@gmail.com. Two senders are supported, checked in this order:
 *
 *   1. EmailJS  (EMAILJS_SERVICE_ID + EMAILJS_TEMPLATE_ID + EMAILJS_PUBLIC_KEY,
 *                plus EMAILJS_PRIVATE_KEY when the account has "Use Private Key" on).
 *                Because a Worker is not a browser, the EmailJS account must also allow
 *                "EmailJS API for non-browser applications".
 *   2. Resend   (RESEND_API_KEY).
 *
 * All keys live in site secrets, never in this file or the page. With neither sender
 * configured the endpoint answers "not_configured" and the page offers copy-and-email.
 */

const EMAILJS_ENDPOINT = "https://api.emailjs.com/api/v1.0/email/send";
const RESEND_ENDPOINT = "https://api.resend.com/emails";
const DEFAULT_TO = "217cares@gmail.com";
const MAX_MESSAGE = 4000;
const MIN_FILL_MS = 2500;
const WINDOW_MS = 60 * 1000;
const MAX_PER_WINDOW = 3;

// Per-isolate throttle: cheap, resets on cold start, not a security boundary.
const recentByIp = new Map();

function json(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store"
    }
  });
}

function clean(value, max) {
  return typeof value === "string" ? value.trim().slice(0, max) : "";
}

function looksLikeEmail(value) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(value);
}

function throttled(ip) {
  const now = Date.now();
  const hits = (recentByIp.get(ip) || []).filter((t) => now - t < WINDOW_MS);
  if (hits.length >= MAX_PER_WINDOW) return true;
  hits.push(now);
  recentByIp.set(ip, hits);
  return false;
}

function emailjsConfigured(env) {
  return Boolean(env.EMAILJS_SERVICE_ID && env.EMAILJS_TEMPLATE_ID && env.EMAILJS_PUBLIC_KEY);
}

function sendingConfigured(env) {
  return emailjsConfigured(env) || Boolean(env.RESEND_API_KEY);
}

// The template in the EmailJS dashboard reads these names: {{to_email}}, {{subject}},
// {{message}}, {{reply_to}}, {{from_name}}.
async function sendWithEmailJs(env, { subject, message, email }) {
  const payload = {
    service_id: env.EMAILJS_SERVICE_ID,
    template_id: env.EMAILJS_TEMPLATE_ID,
    user_id: env.EMAILJS_PUBLIC_KEY,
    template_params: {
      to_email: env.REPORT_TO || DEFAULT_TO,
      subject,
      message,
      reply_to: email,
      from_name: "Illinois Help Network site"
    }
  };
  if (env.EMAILJS_PRIVATE_KEY) payload.accessToken = env.EMAILJS_PRIVATE_KEY;

  const res = await fetch(EMAILJS_ENDPOINT, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload)
  });
  // EmailJS answers 200 "OK" as plain text; anything else is an error worth reporting.
  return { ok: res.ok, status: res.status };
}

async function sendWithResend(env, { subject, message, email }) {
  const payload = {
    from: env.REPORT_FROM || "Illinois Help Network site <onboarding@resend.dev>",
    to: [env.REPORT_TO || DEFAULT_TO],
    subject,
    text: email ? `${message}\n\nReply to: ${email}` : message
  };
  if (email) payload.reply_to = email;

  const res = await fetch(RESEND_ENDPOINT, {
    method: "POST",
    headers: {
      authorization: `Bearer ${env.RESEND_API_KEY}`,
      "content-type": "application/json"
    },
    body: JSON.stringify(payload)
  });
  return { ok: res.ok, status: res.status };
}

async function handleReport(request, env) {
  let data;
  try {
    data = await request.json();
  } catch (e) {
    return json({ error: "bad_json" }, 400);
  }

  // A field only a bot fills in, and a form nobody can read and submit in two seconds.
  if (clean(data.website, 100)) return json({ ok: true });
  if ((Number(data.elapsed) || 0) < MIN_FILL_MS) return json({ error: "too_fast" }, 400);

  const message = clean(data.message, MAX_MESSAGE);
  const email = clean(data.email, 200);
  const subject = clean(data.subject, 120) || "Message from the Illinois Help Network site";
  if (message.length < 5) return json({ error: "empty" }, 400);
  if (email && !looksLikeEmail(email)) return json({ error: "bad_email" }, 400);

  if (throttled(request.headers.get("cf-connecting-ip") || "unknown")) {
    return json({ error: "rate_limited" }, 429);
  }

  if (!sendingConfigured(env)) return json({ error: "not_configured" }, 503);

  const text = email ? `${message}\n\nReply to: ${email}` : message;
  const sent = emailjsConfigured(env)
    ? await sendWithEmailJs(env, { subject, message: text, email })
    : await sendWithResend(env, { subject, message, email });

  if (!sent.ok) return json({ error: "send_failed", status: sent.status }, 502);
  return json({ ok: true });
}

/* ---------------- public calendar feed ----------------
 *
 * data/calendar.json is built from the public iCal feed of the Illinois Help Network
 * Google Calendar, so volunteer edits there show up here without a deploy.
 * The parsed result is cached for ten minutes. If Google cannot be reached,
 * the page gets the last good copy (marked stale) or the static file built by
 * tools/sync_calendar.py; a failure never blanks the notices.
 *
 * Volunteers add notices as events whose title starts with a tag:
 *   [CLOSED] St. John's Breadline     (also CERRADO)
 *   [RECALL] Brand of peanut butter   (also RETIRO)  - put the source link in the description
 *   [EVENT] Free produce distribution
 *   [ALERT]  Water main break near 5th St
 *   [NOTICE] Holiday schedule change
 */

const CAL_ICS_URL =
  "https://calendar.google.com/calendar/ical/53100762bb0a31e1847ea2ac716fb70b6083f9d78d6bab3c0581b22850c1a228%40group.calendar.google.com/public/basic.ics";
const CAL_NAME = "Food Pantries | Springfield, IL";
const CAL_TTL_MS = 10 * 60 * 1000;
const CAL_WINDOW_DAYS = 90;
const CAL_MAX_OCCURRENCES = 60;
const CAL_TAGS = {
  CLOSED: "closure", CERRADO: "closure", CERRADA: "closure",
  RECALL: "recall", RETIRO: "recall",
  EVENT: "event", EVENTO: "event",
  ALERT: "alert", ALERTA: "alert",
  NOTICE: "notice", AVISO: "notice"
};
const CAL_DAY_WD = { MO: 1, TU: 2, WE: 3, TH: 4, FR: 5, SA: 6, SU: 0 };

function calPad(n, w) { return String(n).padStart(w || 2, "0"); }
function calNorm(s) { return String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, ""); }
function calNthSunday(year, month, n) {
  const first = new Date(Date.UTC(year, month, 1)).getUTCDay();
  return 1 + ((7 - first) % 7) + 7 * (n - 1);
}
function calCentral(ms) {
  const u = new Date(ms);
  const y = u.getUTCFullYear();
  const dstStart = Date.UTC(y, 2, calNthSunday(y, 2, 2), 8, 0);
  const dstEnd = Date.UTC(y, 10, calNthSunday(y, 10, 1), 7, 0);
  const off = ms >= dstStart && ms < dstEnd ? -5 : -6;
  const c = new Date(ms + off * 3600000);
  return {
    y: c.getUTCFullYear(), m: c.getUTCMonth() + 1, d: c.getUTCDate(),
    h: c.getUTCHours(), mi: c.getUTCMinutes()
  };
}
function calDayKey(p) { return p.y + "-" + calPad(p.m) + "-" + calPad(p.d); }
function calStamp(p) { return calDayKey(p) + "T" + calPad(p.h) + ":" + calPad(p.mi); }
function calUtcMid(p) { return new Date(Date.UTC(p.y, p.m - 1, p.d)); }
function calIdate(dt) { return Date.UTC(dt.getUTCFullYear(), dt.getUTCMonth(), dt.getUTCDate()); }

function calUnfold(text) {
  const out = [];
  for (const raw of text.replace(/\r\n/g, "\n").replace(/\r/g, "\n").split("\n")) {
    if ((raw[0] === " " || raw[0] === "\t") && out.length) out[out.length - 1] += raw.slice(1);
    else out.push(raw);
  }
  return out;
}
function calUnescape(s) {
  return s.replace(/\\N/g, "\n").replace(/\\n/g, "\n")
    .replace(/\\,/g, ",").replace(/\\;/g, ";").replace(/\\\\/g, "\\");
}
function calLine(line) {
  const i = line.indexOf(":");
  if (i < 0) return { name: "", params: {}, value: "" };
  const head = line.slice(0, i), value = line.slice(i + 1);
  const chunks = head.split(";");
  const params = {};
  for (const chunk of chunks.slice(1)) {
    const j = chunk.indexOf("=");
    if (j > 0) params[chunk.slice(0, j).toUpperCase()] = chunk.slice(j + 1).replace(/^"|"$/g, "");
  }
  return { name: chunks[0].toUpperCase(), params, value };
}
function calParseDt(value, params) {
  const v = value.trim();
  if (params.VALUE === "DATE" || v.indexOf("T") < 0) {
    return { y: +v.slice(0, 4), m: +v.slice(4, 6), d: +v.slice(6, 8), h: 0, mi: 0, allDay: true };
  }
  if (v.endsWith("Z")) {
    const ms = Date.UTC(+v.slice(0, 4), +v.slice(4, 6) - 1, +v.slice(6, 8), +v.slice(9, 11), +v.slice(11, 13), +v.slice(13, 15) || 0);
    const c = calCentral(ms);
    return { y: c.y, m: c.m, d: c.d, h: c.h, mi: c.mi, allDay: false };
  }
  return { y: +v.slice(0, 4), m: +v.slice(4, 6), d: +v.slice(6, 8), h: +v.slice(9, 11), mi: +v.slice(11, 13), allDay: false };
}
function calParseEvents(text) {
  const events = [];
  let cur = null;
  for (const line of calUnfold(text)) {
    if (line === "BEGIN:VEVENT") { cur = { exdate: [], props: {} }; continue; }
    if (line === "END:VEVENT") { if (cur) events.push(cur); cur = null; continue; }
    if (!cur) continue;
    const p = calLine(line);
    if (p.name === "EXDATE") {
      for (const chunk of p.value.split(",")) {
        const d = calParseDt(chunk, p.params);
        cur.exdate.push(d.y + "-" + calPad(d.m) + "-" + calPad(d.d));
      }
    } else if (p.name === "DTSTART" || p.name === "DTEND") {
      cur.props[p.name] = calParseDt(p.value, p.params);
    } else if (p.name === "RRULE") {
      const rule = {};
      for (const chunk of p.value.split(";")) {
        const j = chunk.indexOf("=");
        if (j > 0) rule[chunk.slice(0, j).toUpperCase()] = chunk.slice(j + 1);
      }
      cur.props.RRULE = rule;
    } else if (p.name) {
      cur.props[p.name] = calUnescape(p.value);
    }
  }
  return events;
}

function calExpand(start, rule, exdate, winStart, winEnd) {
  const out = [];
  const freq = String(rule.FREQ || "").toUpperCase();
  const interval = Math.max(1, parseInt(rule.INTERVAL || "1", 10) || 1);
  const startMs = calIdate(calUtcMid(start));
  const until = rule.UNTIL
    ? Date.UTC(+rule.UNTIL.slice(0, 4), +rule.UNTIL.slice(4, 6) - 1, +rule.UNTIL.slice(6, 8))
    : null;
  const count = rule.COUNT ? parseInt(rule.COUNT, 10) : null;
  const byday = [];
  for (const token of String(rule.BYDAY || "").split(",")) {
    const m = /^([+-]?\d+)?([A-Z]{2})$/.exec(token.trim());
    if (m) byday.push({ nth: m[1] ? parseInt(m[1], 10) : null, wd: CAL_DAY_WD[m[2]] });
  }
  const bymonthday = String(rule.BYMONTHDAY || "").split(",").filter(Boolean).map(Number);
  const baseWd = new Date(startMs).getUTCDay();
  const limit = Math.min(CAL_MAX_OCCURRENCES, count !== null ? count : CAL_MAX_OCCURRENCES);
  const take = (ms) => {
    if (until !== null && ms > until) return false;
    const dt = new Date(ms);
    const key = dt.getUTCFullYear() + "-" + calPad(dt.getUTCMonth() + 1) + "-" + calPad(dt.getUTCDate());
    if (exdate.indexOf(key) !== -1) return false;
    if (ms >= winStart && ms <= winEnd) out.push(dt);
    return true;
  };

  if (freq === "DAILY") {
    let ms = startMs, produced = 0;
    while (ms <= winEnd && produced < limit) {
      const wd = new Date(ms).getUTCDay();
      if (!byday.length || byday.some((b) => b.wd === wd)) {
        if (until !== null && ms > until) break;
        take(ms);
        produced++;
      }
      ms += interval * 86400000;
    }
  } else if (freq === "WEEKLY") {
    const days = byday.length ? Array.from(new Set(byday.map((b) => b.wd))).sort() : [baseWd];
    const startDt = new Date(startMs);
    let weekMs = calIdate(startDt) - startDt.getUTCDay() * 86400000;
    let produced = 0;
    while (weekMs <= winEnd && produced < limit) {
      for (const wd of days) {
        if (produced >= limit) break;
        const ms = weekMs + wd * 86400000;
        if (ms < startMs) continue;
        if (until !== null && ms > until) break;
        take(ms);
        produced++;
      }
      weekMs += interval * 7 * 86400000;
    }
  } else if (freq === "MONTHLY") {
    let y = start.y, mo = start.m, produced = 0;
    while (produced < limit) {
      if (Date.UTC(y, mo - 1, 1) > winEnd) break;
      const total = new Date(Date.UTC(y, mo, 0)).getUTCDate();
      const cands = [];
      if (bymonthday.length) {
        for (const day of bymonthday) if (day >= 1 && day <= total) cands.push(Date.UTC(y, mo - 1, day));
      } else if (byday.length) {
        for (const b of byday) {
          const matches = [];
          for (let day = 1; day <= total; day++) {
            if (new Date(Date.UTC(y, mo - 1, day)).getUTCDay() === b.wd) matches.push(Date.UTC(y, mo - 1, day));
          }
          if (!matches.length) continue;
          if (b.nth === null) cands.push(...matches);
          else if (b.nth > 0 && b.nth <= matches.length) cands.push(matches[b.nth - 1]);
          else if (b.nth < 0 && -b.nth <= matches.length) cands.push(matches[matches.length + b.nth]);
        }
      } else {
        cands.push(Date.UTC(y, mo - 1, start.d));
      }
      for (const ms of cands.sort((a, b) => a - b)) {
        if (ms < startMs) continue;
        if (until !== null && ms > until) break;
        take(ms);
        produced++;
      }
      mo += interval;
      y += Math.floor((mo - 1) / 12);
      mo = ((mo - 1) % 12) + 1;
    }
  } else {
    take(startMs);
  }
  return out;
}

function calMatchPantry(text, pantries) {
  const hay = calNorm(text);
  for (const p of pantries) {
    const name = calNorm(p.name);
    if (name && name.length > 4 && hay.indexOf(name) !== -1) return p.id;
  }
  return null;
}

function calNotices(events, pantries, nowMs) {
  const todayP = calCentral(nowMs);
  const todayMs = Date.UTC(todayP.y, todayP.m - 1, todayP.d);
  const todayKey = calDayKey(todayP);
  const winEnd = todayMs + CAL_WINDOW_DAYS * 86400000;
  const tagRe = /^\s*\[([A-Za-z]+)\]\s*([\s\S]*)$/;
  const urlRe = /https?:\/\/[^\s<>"')]+/;
  const out = [];
  for (const ev of events) {
    const props = ev.props;
    if (String(props.STATUS || "").toUpperCase() === "CANCELLED") continue;
    const summary = String(props.SUMMARY || "");
    if (summary.trim().toUpperCase() === "CANCELLED") continue;
    const m = tagRe.exec(summary);
    if (!m) continue;
    const kind = CAL_TAGS[m[1].toUpperCase()];
    if (!kind) continue;
    const title = m[2].trim() || (m[1].charAt(0).toUpperCase() + m[1].slice(1).toLowerCase());
    const start = props.DTSTART;
    if (!start) continue;
    const end = props.DTEND;
    const desc = String(props.DESCRIPTION || "").trim();
    const loc = String(props.LOCATION || "").trim();
    const urlM = urlRe.exec(desc);
    const link = urlM ? urlM[0].replace(/\.$/, "") : null;
    const uid = String(props.UID || calNorm(title));
    let days;
    if (props.RRULE) {
      days = calExpand(start, props.RRULE, ev.exdate, todayMs, winEnd);
    } else {
      const sMs = calIdate(calUtcMid(start));
      days = sMs >= todayMs ? [calUtcMid(start)] : [];
    }
    for (const day of days) {
      if (calIdate(day) > winEnd) continue;
      const dayKey = calDayKey({ y: day.getUTCFullYear(), m: day.getUTCMonth() + 1, d: day.getUTCDate() });
      const item = {
        id: uid + "@" + dayKey,
        kind,
        title,
        pantry: kind === "closure" ? calMatchPantry(title + " " + desc, pantries) : null,
        location: loc,
        allDay: start.allDay,
        start: start.allDay ? dayKey : dayKey + "T" + calPad(start.h) + ":" + calPad(start.mi),
        end: null,
        description: desc,
        link
      };
      if (end) {
        const endMs = calIdate(calUtcMid(end));
        const dayMs = calIdate(day);
        if (start.allDay && endMs > dayMs) {
          const last = new Date(endMs - 86400000);
          item.end = last.getUTCFullYear() + "-" + calPad(last.getUTCMonth() + 1) + "-" + calPad(last.getUTCDate());
        } else if (!start.allDay && (endMs > dayMs || (endMs === dayMs && (end.h * 60 + end.mi) > (start.h * 60 + start.mi)))) {
          const last = new Date(endMs);
          item.end = last.getUTCFullYear() + "-" + calPad(last.getUTCMonth() + 1) + "-" + calPad(last.getUTCDate()) + "T" + calPad(end.h) + ":" + calPad(end.mi);
        }
      }
      const lastDay = (item.end || item.start).slice(0, 10);
      if (lastDay < todayKey) continue;
      out.push(item);
    }
  }
  out.sort((a, b) => (a.start < b.start ? -1 : a.start > b.start ? 1 : a.title.localeCompare(b.title)));
  return out;
}

async function loadPantryList(env, url) {
  try {
    const res = await env.ASSETS.fetch(new Request(new URL("/data/pantries.json", url).toString()));
    if (!res.ok) return [];
    const json = await res.json();
    return Array.isArray(json.pantries) ? json.pantries : [];
  } catch (e) {
    return [];
  }
}

function calJson(body, status, state) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": status === 200 ? "public, max-age=300" : "no-store",
      "x-217-from-cache": state === "STALE" ? "1" : "0"
    }
  });
}

async function handleCalendar(env, url) {
  const cache = typeof caches !== "undefined" && caches.default ? caches.default : null;
  let cached = null;
  if (cache) {
    try {
      const hit = await cache.match(new Request(url.origin + "/__calendar_cache__"));
      if (hit) {
        const body = await hit.json();
        const at = Number(hit.headers.get("x-synced-at") || 0);
        if (body && Array.isArray(body.notices)) cached = { body, at };
      }
    } catch (e) { cached = null; }
  }
  const now = Date.now();
  if (cached && now - cached.at < CAL_TTL_MS) return calJson(cached.body, 200, "HIT");

  try {
    const res = await fetch(CAL_ICS_URL, { headers: { accept: "text/calendar" } });
    if (!res.ok) throw new Error("upstream " + res.status);
    const ics = await res.text();
    const pantries = await loadPantryList(env, url);
    const body = {
      syncedAt: new Date(now).toISOString().replace(/\.\d+Z$/, "Z"),
      calendar: CAL_NAME,
      notices: calNotices(calParseEvents(ics), pantries, now)
    };
    if (cache) {
      try {
        await cache.put(
          new Request(url.origin + "/__calendar_cache__"),
          new Response(JSON.stringify(body), {
            headers: { "content-type": "application/json", "x-synced-at": String(now) }
          })
        );
      } catch (e) { /* cache is best effort */ }
    }
    return calJson(body, 200, "MISS");
  } catch (e) {
    if (cached) return calJson(cached.body, 200, "STALE");
    return calJson({ syncedAt: null, calendar: CAL_NAME, notices: [], error: "calendar_unavailable" }, 503, "NONE");
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/data/calendar.json" && request.method === "GET") {
      return handleCalendar(env, url);
    }
    if (url.pathname === "/api/report") {
      // A read-only tell so the page can show the copy-and-email path until a sender exists.
      if (request.method === "GET") return json({ ok: true, configured: sendingConfigured(env) });
      if (request.method !== "POST") return json({ error: "method" }, 405);
      return handleReport(request, env);
    }
    return env.ASSETS.fetch(request);
  }
};
