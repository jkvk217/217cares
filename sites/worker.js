/**
 * Worker for the 217 Cares site.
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
      from_name: "217 Cares site"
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
    from: env.REPORT_FROM || "217 Cares site <onboarding@resend.dev>",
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
  const subject = clean(data.subject, 120) || "Message from the 217 Cares site";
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

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/api/report") {
      // A read-only tell so the page can show the copy-and-email path until a sender exists.
      if (request.method === "GET") return json({ ok: true, configured: sendingConfigured(env) });
      if (request.method !== "POST") return json({ error: "method" }, 405);
      return handleReport(request, env);
    }
    return env.ASSETS.fetch(request);
  }
};
