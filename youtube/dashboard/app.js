/* Illinois Help Network video studio — dashboard logic (no framework, no build step). */
'use strict';

const $ = (sel, root) => (root || document).querySelector(sel);
const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const linkify = (s) => esc(s).replace(/https?:\/\/[^\s<>"']+/g, (url) => {
  const trail = (url.match(/[.,;:)\]]+$/) || [''])[0];
  const core = trail ? url.slice(0, -trail.length) : url;
  return `<a href="${core}" target="_blank" rel="noopener">${core}</a>${trail}`;
});
const clone = (o) => JSON.parse(JSON.stringify(o));
const words = (s) => String(s || '').trim().split(/\s+/).filter(Boolean).length;
const pad2 = (n) => String(n).padStart(2, '0');
const TITLES = { overview: 'Overview', ideas: 'Ideas', studio: 'Studio', schedule: 'Schedule', settings: 'Settings' };
const STAGE_NAMES = { script: 'Script writing', voice: 'Narration', visuals: 'Scene visuals', captions: 'Captions', render: 'Video rendering', thumbnail: 'Thumbnail', upload: 'YouTube upload', 'youtube-connect': 'YouTube connection', produce: 'Production' };
const JOB_NAMES = { ideas: 'Generating ideas', script: 'Writing script', produce: 'Producing video', upload: 'Uploading to YouTube', connect: 'Waiting for YouTube sign-in' };
const WM_SHAPE_CHOICES = [['original', 'Original shape'], ['square', 'Square (1:1)'], ['circle', 'Circle']];
const wmShapeOptions = (cur) => WM_SHAPE_CHOICES.map(([v, l]) => `<option value="${v}" ${cur === v ? 'selected' : ''}>${l}</option>`).join('');
function wmPreviewSrc(image, shape, size, transparency, scale) {
  const q = new URLSearchParams();
  if (image) q.set('name', image);
  q.set('shape', shape || 'original');
  q.set('size', size || 'medium');
  q.set('transparency', String(transparency != null ? transparency : 0.25));
  q.set('scale', String(scale || 1));
  return '/api/watermark/preview?' + q.toString();
}
function refreshSettingsWmPreview() {
  const img = document.getElementById('s-wm-preview');
  if (!img) return;
  const imgSel = document.getElementById('s-wm-image');
  const shapeSel = document.getElementById('s-wm-shape');
  const image = imgSel ? imgSel.value : '';
  if (shapeSel) shapeSel.disabled = !image;
  const wm = (((state.configData || {}).config || {}).video || {}).watermark || {};
  const size = ['small', 'medium', 'large'].includes(wm.size) ? wm.size : 'medium';
  const tr = Number(wm.transparency != null ? wm.transparency : 0.25);
  img.src = wmPreviewSrc(image, shapeSel ? shapeSel.value : 'original', size, tr, 0.5);
}
function refreshStudioWmPreview() {
  const img = document.getElementById('studio-wm-preview');
  if (!img) return;
  const au = (state.projectPayload && state.projectPayload.audio) || {};
  const wm = au.watermark || {};
  const val = (id, d) => { const e = document.getElementById(id); return e ? e.value : d; };
  img.src = wmPreviewSrc(
    String(wm.image || ''),
    val('studio-wm-shape', wm.shape || 'original'),
    val('studio-wm-size', wm.size || 'medium'),
    Number(val('studio-wm-trans', wm.transparency != null ? wm.transparency : 0.25)),
    0.3
  );
}

const state = {
  view: 'overview', ov: null,
  projectId: localStorage.getItem('cares.projectId') || '',
  project: null, projectPayload: null, draft: null, baseDraft: null, dirty: false,
  posts: {}, basePosts: {}, postsDirty: false, socialBusy: false, descBusy: false,
  studioSig: '', filter: 'all', studioNotice: '',
  topics: null, topicsFilter: 'all', ideasBusy: false, ideasJob: null, ideasError: '', ideasNotice: '', ideasCategory: '', ideaCount: 3,
  refBusy: false, refError: '', refUrl: '',
  uploadBusy: {}, uploadError: {},   connectError: '', connectJobId: '', settingsYtSig: '',
  configData: null, seenJobs: null, scheduleSig: '', settingsOk: false,
  saving: false,
};

/* ------------------------------------------------------------------ utils */
async function api(path, opts) {
  opts = opts || {};
  const init = { method: opts.method || 'GET', headers: {} };
  if (opts.body !== undefined) {
    init.headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(opts.body);
  }
  let res;
  try { res = await fetch(path, init); } catch (e) { throw new Error('Cannot reach the local server. Is it still running?'); }
  let data = null;
  try { data = await res.json(); } catch (e) { data = null; }
  if (!res.ok) throw new Error((data && data.error) || ('Request failed (' + res.status + ')'));
  return data;
}

let toastTimer = null;
function toast(msg, isError) {
  const t = $('#toast');
  t.textContent = msg;
  t.className = 'toast' + (isError ? ' error' : '');
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, isError ? 5200 : 3200);
}

function setBanner(msg, isError) {
  const b = $('#banner');
  if (!msg) { b.hidden = true; return; }
  b.textContent = msg;
  b.hidden = false;
}

function fmtLocal(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return String(iso);
  return d.toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
}

function fmtRelative(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  const diff = (Date.now() - d.getTime()) / 1000;
  if (isNaN(diff)) return '';
  if (diff < 60) return 'just now';
  if (diff < 3600) return Math.round(diff / 60) + ' min ago';
  if (diff < 86400) return Math.round(diff / 3600) + ' h ago';
  if (diff < 86400 * 7) return Math.round(diff / 86400) + ' d ago';
  return d.toLocaleDateString([], { month: 'short', day: 'numeric' });
}

function short(s, n) {
  s = String(s || '');
  return s.length > n ? s.slice(0, n - 1).trimEnd() + '…' : s;
}

function catLabel(cat) {
  const ov = state.ov || {};
  return (ov.categoryLabels && ov.categoryLabels[cat]) || cat || '';
}

function catShort(cat) {
  const m = { money: 'Money', housing: 'Housing', mind: 'Mental health', rebuild: 'Rebuilding', community: 'Community', humor: 'Inspirational humor' };
  return m[cat] || catLabel(cat) || cat;
}

function badge(status, label) {
  return `<span class="badge ${esc(status)}">${esc(label || status)}</span>`;
}

function jobName(j) {
  return JOB_NAMES[j.kind] || j.kind;
}

function jobLabel(j) { return jobName(j) + (typeof j.percent === 'number' && j.kind !== 'connect' ? ' · ' + Math.round(j.percent) + '%' : ''); }

function progressHtml(j) {
  const pct = Math.max(2, Math.min(100, Math.round(j.percent || 0)));
  const log = (j.log || []).slice(-14).join('\n');
  return `<div class="progress-head"><span class="spinner"></span><strong>${esc(jobName(j))}</strong><span class="muted right">${pct}%</span></div>
    <div class="bar"><span style="width:${pct}%"></span></div>
    <p>${esc(j.message || 'Working…')}</p>
    ${log ? `<pre class="joblog">${esc(log)}</pre>` : ''}`;
}

function geminiFix(ai) {
  const keyFile = (ai.gemini && ai.gemini.keyFile) || 'keys/gemini-key.txt';
  return `Free option: get a key at aistudio.google.com/apikey and save it in ${keyFile} (one line, the key only). Or install Ollama, run "ollama pull qwen2.5:7b", start it, and set the model in Settings.`;
}

function ytFix(yt) {
  if (!yt.libraries) return 'The Google API libraries are missing from youtube/.venv.';
  if (!yt.clientSecret) return 'In Google Cloud Console: enable YouTube Data API v3, create an OAuth client ID (Desktop app), and save the JSON as keys/youtube-client.json.';
  if (!yt.token) return 'Click "Connect YouTube" below and sign in with the channel account in the browser window.';
  return '';
}

function serviceRows(h) {
  if (!h) return [];
  const ai = h.ai || {};
  const yt = h.youtube || {};
  const rows = [];
  rows.push({ name: 'FFmpeg and FFprobe', ok: !!(h.ffmpeg && h.ffmpeg.ok && h.ffprobe && h.ffprobe.ok), cls: (h.ffmpeg && h.ffmpeg.ok) ? 'ok' : 'bad', label: (h.ffmpeg && h.ffmpeg.ok) ? 'Ready' : 'Missing', detail: 'Joins scene clips, adds narration and captions, and builds the MP4.', fix: (h.ffmpeg && h.ffmpeg.ok) ? '' : 'Keep ffmpeg.exe and ffprobe.exe in youtube/bin.' });
  rows.push({ name: 'Speech (edge-tts)', ok: true, cls: h.voice && h.voice.ok ? 'ok' : 'warn', label: 'Ready', detail: (h.voice && h.voice.detail) || 'Free Microsoft Edge voices with word timings.', fix: '' });
  rows.push({ name: 'AI writer (Gemini or Ollama)', ok: !!ai.active, cls: ai.active ? 'ok' : 'warn', label: ai.active === 'gemini' ? 'Gemini ready' : ai.active === 'ollama' ? 'Ollama ready' : 'Not set up', detail: ai.active ? 'Writes scripts and ideas, repairs drafts that fail the content checks, and analyzes reference titles.' : 'Without AI, scripts use the built-in template draft from the topic points. Idea generation and reference analysis need AI.', fix: ai.active ? '' : geminiFix(ai) });
  rows.push({ name: 'Scene images (Pollinations)', ok: true, cls: 'ok', label: 'Free, with fallback', detail: 'Free AI images, no key. The free service is slow and busy at times, so each scene falls back to a branded text card.', fix: '' });
  rows.push({ name: 'YouTube upload', ok: !!yt.connected, cls: yt.connected ? 'ok' : (yt.clientSecret ? 'warn' : 'warn'), label: yt.connected ? 'Connected' : (yt.clientSecret ? 'Needs sign-in' : 'Not set up'), detail: yt.connected ? 'Official YouTube Data API v3. Uploads are private, unlisted, public, or scheduled for a publish time.' : 'Needed only for automatic upload and scheduling. You can still upload the MP4 by hand.', fix: yt.connected ? '' : ytFix(yt) });
  rows.push({ name: 'Background music', ok: true, cls: 'ok', label: 'Built-in tones', detail: (h.music && h.music.detail) || 'Built-in background music loops: calm, hopeful, warm, light. Choose music for each video in Studio.', fix: '' });
  return rows;
}

/* ------------------------------------------------------------------ chrome + polling */
function updateChrome() {
  const ov = state.ov;
  if (!ov) return;
  const active = ov.activeJobs || [];
  const pill = $('#job-pill');
  if (active.length) {
    if (pill.hidden) pill.hidden = false;
    const first = active[0];
    const pillText = jobLabel(first) + (active.length > 1 ? ' (+' + (active.length - 1) + ' more)' : '');
    const pillTextEl = $('#job-pill-text');
    if (pillTextEl.textContent !== pillText) pillTextEl.textContent = pillText;
  } else if (!pill.hidden) pill.hidden = true;
  const ready = (ov.counts && ov.counts.ready_for_review) || 0;
  const b = $('#badge-ready');
  if (b.hidden !== !ready) b.hidden = !ready;
  if (b.textContent !== String(ready)) b.textContent = String(ready);
  const chip = $('#ai-chip');
  const ai = ov.ai || {};
  const chipText = ai.active === 'gemini' ? 'AI: Gemini ready' : ai.active === 'ollama' ? 'AI: Ollama ready' : 'AI: template mode';
  const chipCls = 'chip ' + ((ai.active === 'gemini' || ai.active === 'ollama') ? 'ok' : 'warn');
  if (chip.textContent !== chipText) chip.textContent = chipText;
  if (chip.className !== chipCls) chip.className = chipCls;
}

function handleFinishedJobs(ov) {
  const finished = ov.recentJobs || [];
  if (state.seenJobs === null) { state.seenJobs = new Set(finished.map((j) => j.id)); return; }
  let ideasChanged = false;
  for (const j of finished) {
    if (state.seenJobs.has(j.id)) continue;
    state.seenJobs.add(j.id);
    if (j.kind === 'ideas') {
      state.ideasBusy = false; state.ideasJob = null; ideasChanged = true;
      if (j.status === 'done') {
        const res = j.result || {};
        state.ideasNotice = 'Added ' + ((res.added && res.added.length) || 0) + ' new idea(s) to the queue.' + (res.source === 'template' ? ' (Built-in ideas: no AI was used.)' : '');
      }
      else state.ideasError = j.error || 'Idea generation failed.';
    } else if (j.kind === 'upload') {
      if (j.projectId) delete state.uploadBusy[j.projectId];
      if (j.status === 'error' && j.projectId) state.uploadError[j.projectId] = j.error || 'Upload failed.';
      else if (j.projectId) delete state.uploadError[j.projectId];
    } else if (j.kind === 'connect') {
      if (j.status === 'error') state.connectError = j.error || 'Connection failed.';
      else {
        state.connectError = '';
        for (const pid of Object.keys(state.uploadError)) {
          if (/not connected|Connect YouTube/i.test(state.uploadError[pid])) delete state.uploadError[pid];
        }
      }
    }
  }
  if (ideasChanged && state.view === 'ideas') loadIdeas();
  if (state.view === 'ideas' && ideasChanged) renderIdeas();
}

let overviewBusy = false;
async function refreshOverview(skipIfBusy) {
  if (skipIfBusy && overviewBusy) return;
  overviewBusy = true;
  try {
    let ov;
    try { ov = await api('/api/overview'); } catch (e) { setBanner('The local server is not answering. ' + e.message, true); return; }
    setBanner('');
    state.ov = ov;
    updateChrome();
    handleFinishedJobs(ov);
    if (state.view === 'overview') renderOverview();
    else if (state.view === 'studio') studioTick(ov);
    else if (state.view === 'ideas') ideasTick(ov);
    else if (state.view === 'schedule') scheduleTick(ov);
    else if (state.view === 'settings') settingsYtTick(ov);
  } finally {
    overviewBusy = false;
  }
}

function showView(view) {
  state.view = view;
  $$('.view').forEach((v) => { v.hidden = v.id !== 'view-' + view; });
  $$('[data-view]').forEach((b) => b.classList.toggle('active', b.dataset.view === view));
  $('#view-title').textContent = TITLES[view] || 'Illinois Help Network';
  try { history.replaceState(null, '', '#' + view); } catch (e) { /* ignore */ }
  window.scrollTo({ top: 0 });
}

async function switchView(view) {
  showView(view);
  await loadView();
}

async function loadView() {
  if (state.view === 'overview') renderOverview();
  else if (state.view === 'ideas') await loadIdeas();
  else if (state.view === 'studio') await enterStudio();
  else if (state.view === 'schedule') { if (!state.ov) await refreshOverview(); renderSchedule(); }
  else if (state.view === 'settings') await loadSettings();
}

/* ------------------------------------------------------------------ overview */
function renderOverview() {
  const el = $('#view-overview');
  const ov = state.ov;
  if (!ov) { el.innerHTML = '<div class="empty">Loading…</div>'; return; }
  const c = ov.counts || {};
  const ch = ov.channel || {};
  const projects = ov.projects || [];
  const hasYt = (p) => Boolean(p.youtube && p.youtube.videoId);
  const ytProjects = projects.filter((p) => hasYt(p) || ['scheduled', 'uploaded', 'published'].includes(p.status));
  const reviewProjects = projects.filter((p) => p.status === 'ready_for_review' && !hasYt(p));
  const approvedProjects = projects.filter((p) => p.status === 'approved' && !hasYt(p));
  const hour = new Date().getHours();
  const hello = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
  const stats = [
    { label: 'Ready for review', value: reviewProjects.length, sub: 'Watch, then approve or reject', view: 'studio', filter: 'review', tone: 'amber' },
    { label: 'Scripts to check', value: c.script_ready || 0, sub: 'Edit, then produce the video', view: 'studio', filter: 'scripts', tone: 'green' },
    { label: 'Approved', value: approvedProjects.length, sub: 'Ready to upload or schedule', view: 'schedule', tone: 'green' },
    { label: 'On YouTube', value: ytProjects.length, sub: 'Scheduled, uploaded, or public', view: 'schedule', tone: 'ink' },
    { label: 'Ideas waiting', value: (ov.topics && ov.topics.unused) || 0, sub: 'of ' + ((ov.topics && ov.topics.total) || 0) + ' topics in the queue', view: 'ideas', tone: 'amber' },
  ];
  const running = ov.activeJobs || [];
  const finishedErrors = (ov.recentJobs || []).filter((j) => j.status === 'error').slice(0, 3);
  const failed = projects.filter((p) => p.status === 'failed');
  const recent = projects.slice(0, 6);

  const steps = [
    ['Pick or write an idea', 'Use the built-in topic queue, add your own, or ask the AI for new ideas.'],
    ['Write and check the script', 'AI draft or built-in draft. Every phone number, link, and promise is checked before rendering.'],
    ['Produce the video', 'Narration, scene images, timed captions, outro, and thumbnail are built automatically.'],
    ['Review and approve', 'Watch the preview yourself. Nothing moves forward without your approval.'],
    ['Upload or schedule', 'Send to YouTube as private, unlisted, public, or scheduled for a publish time.'],
  ];

  el.innerHTML = `
    <div class="hero card">
      <div>
        <p class="eyebrow">${esc(hello)} · Illinois Help Network faceless Shorts</p>
        <h2>Helpful videos, made with care and checked by you.</h2>
        <p class="lede">Turn one topic into an original script, a narrated vertical video with captions, and a YouTube-ready listing. Every step stays on this computer until you approve it.</p>
        <div class="hero-actions">
          <button class="btn primary" data-action="quick-new">New video from next topic</button>
          <button class="btn ghost" data-view="ideas">Browse ideas</button>
          <button class="btn ghost" data-view="studio">Open studio</button>
        </div>
      </div>
      <div class="hero-steps">
        ${steps.map((s, i) => `<div class="step"><b>${i + 1}</b><span>${esc(s[0])}<em>${esc(s[1])}</em></span></div>`).join('')}
      </div>
    </div>

    <div class="stat-grid">
      ${stats.map((s) => `<button class="stat ${s.tone}" data-view="${s.view}" data-filter="${s.filter || ''}">
        <span class="num">${s.value}</span><span class="lbl">${esc(s.label)}</span><span class="sub">${esc(s.sub)}</span></button>`).join('')}
    </div>

    ${running.length ? `<div class="card stack" style="margin-bottom:16px">
      <h3>Working now</h3>
      ${running.map((j) => `<div class="progress-card">${progressHtml(j)}</div>`).join('')}
    </div>` : ''}

    ${(failed.length || finishedErrors.length) ? `<div class="card stack attn" style="margin-bottom:16px">
      <h3>Needs attention</h3>
      ${failed.map((p) => `<div class="spread"><div><strong>${esc(p.title)}</strong><div class="hint">${esc((p.error && p.error.message) || 'The last task failed.')}</div></div><button class="btn small" data-action="open-project" data-pid="${esc(p.id)}">Open in Studio</button></div>`).join('')}
      ${finishedErrors.filter((j) => j.kind !== 'produce' && j.kind !== 'script').map((j) => `<div class="spread"><div><strong>${esc(jobName(j))} failed</strong><div class="hint">${esc(j.error || '')}</div></div><button class="btn small" data-view="${j.kind === 'ideas' ? 'ideas' : 'schedule'}">Open</button></div>`).join('')}
    </div>` : ''}

    <div class="two-col">
      <div class="card">
        <div class="spread" style="margin-bottom:6px"><h3 style="margin:0">Recent projects</h3><button class="btn small ghost" data-view="studio">All projects</button></div>
        ${recent.length ? recent.map((p) => `<button class="proj-row" data-action="open-project" data-pid="${esc(p.id)}">
            <div class="pr-main"><span class="pr-title">${esc(p.title)}</span><span class="pr-sub">${esc(catShort(p.category))} · ${esc(p.duration ? p.duration.toFixed(1) + ' s · ' : '')}updated ${esc(fmtRelative(p.updatedAt))}${p.stale ? ' · script changed' : ''}</span></div>
            ${badge(p.status, p.statusLabel)}
          </button>`).join('') : `<div class="empty"><h3>No projects yet</h3><p>Start with the next topic in the queue, or pick an idea from the Ideas tab.</p><div class="row" style="justify-content:center;margin-top:12px"><button class="btn primary" data-action="quick-new">New video from next topic</button></div></div>`}
      </div>
      <div class="card">
        <div class="spread" style="margin-bottom:6px"><h3 style="margin:0">Services</h3><button class="btn small ghost" data-view="settings">Settings</button></div>
        ${serviceRows(ov.health).map((r) => `<div class="svc"><span class="dot ${r.cls}"></span><div class="grow"><div class="svc-name">${esc(r.name)}</div><div class="svc-state">${esc(r.label)}</div></div></div>`).join('')}
      </div>
    </div>`;
}

/* ------------------------------------------------------------------ ideas */
async function loadIdeas() {
  try {
    state.topics = await api('/api/topics');
  } catch (e) {
    $('#view-ideas').innerHTML = `<div class="alert error">${esc(e.message)}</div>`;
    return;
  }
  if (state.topics && state.topics.ai) state.ov && (state.ov.ai = state.topics.ai);
  if (!state.ideasCategory) {
    const first = (state.topics.categories || [])[0] || '';
    state.ideasCategory = ((state.topics.categoryLabels || {})[first]) || first;
  }
  renderIdeas();
}

function ideasTick(ov) {
  const active = (ov.activeJobs || []).find((j) => j.kind === 'ideas');
  const box = document.getElementById('ideas-job');
  if (active) {
    state.ideasBusy = true; state.ideasJob = active;
    if (box) { box.hidden = false; box.innerHTML = progressHtml(active); }
  } else if (box && !state.ideasBusy) {
    box.hidden = true;
  }
}

function topicCardHtml(t, labels) {
  const res = (t.resourceInfo || []).map((r) => `<span class="chip" title="${esc((r.how || []).join('; '))}">${esc(r.name)}</span>`).join('');
  return `<article class="card topic-card ${t.used ? 'used' : ''}">
    <div class="topic-meta">
      <span class="chip cat">${esc(labels[t.category] || t.category)}</span>
      ${t.tone === 'light' ? '<span class="chip warn">Light humor</span>' : ''}
      ${t.used ? '<span class="chip">Used</span>' : ''}
      ${t.createdBy === 'ai' ? '<span class="chip ok">AI idea</span>' : t.createdBy === 'template' ? '<span class="chip">Built-in idea</span>' : t.createdBy === 'owner' ? '<span class="chip ink">Your idea</span>' : ''}
    </div>
    <h4>${esc(t.title)}</h4>
    <ul>${(t.points || []).map((p) => `<li>${esc(p)}</li>`).join('')}</ul>
    <div class="topic-meta">${res}</div>
    <div class="topic-foot">
      ${t.used
        ? (t.usedInfo && t.usedInfo.projectId ? `<button class="btn small" data-action="open-project" data-pid="${esc(t.usedInfo.projectId)}">Open project</button>` : '<span class="hint">Already used in a project.</span>')
        : `<button class="btn primary small" data-action="topic-use" data-topic="${esc(t.id)}">Write script</button><button class="btn small ghost danger" data-action="topic-delete" data-topic="${esc(t.id)}" data-title="${esc(short(t.title, 40))}">Delete</button>`}
    </div>
  </article>`;
}

function renderIdeas() {
  const el = $('#view-ideas');
  const data = state.topics;
  if (!data) { el.innerHTML = '<div class="empty">Loading ideas…</div>'; return; }
  const labels = data.categoryLabels || {};
  const cats = (data.categories || []).slice();
  const topics = data.topics || [];
  topics.forEach((t) => { if (t.category && !cats.includes(t.category)) cats.push(t.category); });
  const stats = data.stats || { total: topics.length, unused: topics.filter((t) => !t.used).length };
  const filters = [{ k: 'all', label: 'All' }, { k: 'unused', label: 'Unused' }, { k: 'used', label: 'Used' }]
    .concat(cats.map((c) => ({ k: c, label: labels[c] || c })));
  const shown = topics.filter((t) => {
    if (state.topicsFilter === 'all') return true;
    if (state.topicsFilter === 'unused') return !t.used;
    if (state.topicsFilter === 'used') return t.used;
    return t.category === state.topicsFilter;
  });
  if (!state.ideasCategory) state.ideasCategory = labels[cats[0]] || cats[0] || '';
  const aiReady = !!(data.ai && data.ai.active);
  const refs = data.references || [];

  el.innerHTML = `
    <div class="card stack" style="margin-bottom:16px">
      <div class="spread"><h3 style="margin:0">Idea generator</h3><span class="chip ${aiReady ? 'ok' : 'warn'}">${aiReady ? 'AI ready: ' + esc(data.ai.active) : 'Built-in ideas (no AI)'}</span></div>
      <div class="gen-panel">
        <p class="hint" style="max-width:62ch">Pick a category or type your own word (for example food, sleep, or jobs) to add new topics in that area. Ideas use only the checked help resources, and the titles are checked against your existing queue. Some ideas use gentle humor. ${aiReady ? 'AI writes fresh ideas.' : 'No AI is set up, so the button adds ready-made ideas from the built-in list, clearly labeled "Built-in idea". A new word needs AI: add a free Gemini key or start Ollama in Settings.'}</p>
        <div class="gen-controls">
          <label class="field"><span>Category or your own word</span>
            <input type="text" id="idea-cat" list="idea-cat-list" maxlength="40" placeholder="Type a word, like food or sleep" value="${esc(state.ideasCategory)}" autocomplete="off">
            <datalist id="idea-cat-list">${cats.map((c) => `<option value="${esc(labels[c] || c)}"></option>`).join('')}</datalist>
          </label>
          <label class="field" style="min-width:96px"><span>How many</span>
            <select id="idea-count">${[1, 2, 3, 4, 5].map((n) => `<option value="${n}" ${n === state.ideaCount ? 'selected' : ''}>${n}</option>`).join('')}</select>
          </label>
          <button class="btn primary" data-action="ideas-generate" ${state.ideasBusy ? 'disabled' : ''}>${state.ideasBusy ? 'Generating…' : 'Generate ideas'}</button>
        </div>
      </div>
      <div id="ideas-job" class="progress-card" ${state.ideasBusy && state.ideasJob ? '' : 'hidden'}>${state.ideasBusy && state.ideasJob ? progressHtml(state.ideasJob) : ''}</div>
      ${state.ideasError ? `<div class="alert error"><strong>Idea generation failed.</strong> ${esc(state.ideasError)}</div>` : ''}
      ${state.ideasNotice ? `<div class="alert ok">${esc(state.ideasNotice)}</div>` : ''}
    </div>

    <div class="section-head">
      <div><h2>Idea queue</h2><p class="muted small">${stats.unused} unused of ${stats.total} topics. Each run picks the next unused topic in category rotation.</p></div>
    </div>
    <div class="filters">
      ${filters.map((f) => {
        const n = f.k === 'all' ? topics.length : f.k === 'unused' ? topics.filter((t) => !t.used).length : f.k === 'used' ? topics.filter((t) => t.used).length : topics.filter((t) => t.category === f.k).length;
        return `<button class="pill ${state.topicsFilter === f.k ? 'active' : ''}" data-action="topic-filter" data-filter="${esc(f.k)}">${esc(f.label)}<span class="n">${n}</span></button>`;
      }).join('')}
    </div>
    ${shown.length ? `<div class="topic-grid">${shown.map((t) => topicCardHtml(t, labels)).join('')}</div>` : '<div class="card empty">No ideas in this filter yet.</div>'}

    <details class="card" id="add-idea-box" style="margin-top:16px" ${state.addIdeaOpen ? 'open' : ''}>
      <summary style="cursor:pointer;font-weight:700">Add your own idea</summary>
      <div class="stack" style="margin-top:14px">
        <div class="form-grid">
          <label class="field full"><span>Title <em>— 6 to 75 characters, clear and honest</em></span><input type="text" id="ni-title" maxlength="75" placeholder="Example: How to ask for a payment plan without shame"></label>
          <label class="field"><span>Category</span><select id="ni-cat">${cats.map((c) => `<option value="${esc(c)}">${esc(labels[c] || c)}</option>`).join('')}</select></label>
          <label class="field"><span>Help resources <em>— pick 1 to 5</em></span></label>
        </div>
        <div class="res-checks" id="ni-res">${(data.resources || []).map((r) => `<label class="check"><input type="checkbox" value="${esc(r.id)}"><span>${esc(r.name)}</span></label>`).join('')}</div>
        <label class="field"><span>Talking points <em>— 3 to 5 lines, one per line, each 24 words or fewer</em></span><textarea id="ni-points" rows="4" placeholder="List what you must pay first.&#10;Call the companies you owe before the due date.&#10;Ask 211 for local help."></textarea></label>
        <label class="check"><input type="checkbox" id="ni-tone"><span>Gentle humor (light tone). Not used for mental health ideas.</span></label>
        <div class="row"><button class="btn primary" data-action="add-idea">Add idea to queue</button><span class="hint">Mental health ideas always include 988 automatically.</span></div>
      </div>
    </details>

    <div class="section-head" style="margin-top:26px">
      <div><h2>Reference channels</h2><p class="muted small">Look up public YouTube channels or videos for broad inspiration only: themes, hook styles, pacing. Nothing is copied, and only public titles are read.</p></div>
    </div>
    <div class="card stack" style="margin-bottom:14px">
      <div class="gen-controls">
        <label class="field grow" style="flex:1;min-width:220px"><span>Channel link, video link, or @handle</span><input type="url" id="ref-url" placeholder="https://www.youtube.com/@handle" value="${esc(state.refUrl)}"></label>
        <button class="btn primary" data-action="ref-add" ${state.refBusy ? 'disabled' : ''}>${state.refBusy ? 'Analyzing…' : 'Analyze channel'}</button>
      </div>
      <p class="hint">Uses YouTube's public page and free RSS feed. No API key is needed. AI notes are optional and only read recent titles.</p>
      ${state.refError ? `<div class="alert error"><strong>Could not analyze that link.</strong> ${esc(state.refError)}</div>` : ''}
    </div>
    ${refs.length ? refs.map((r, i) => `<div class="card ref-card" style="margin-bottom:12px">
      <div class="spread">
        <div><a href="${esc(r.url)}" target="_blank" rel="noopener"><strong>${esc(r.name)}</strong></a> <span class="hint">· ${(r.videos || []).length} recent public videos · checked ${esc(fmtRelative(r.fetchedAt))}</span>${r.fromVideo ? `<div class="hint">Found from video: ${esc(r.fromVideo)}</div>` : ''}</div>
        <div class="row">
          <button class="btn tiny ${r.useForInspiration ? 'primary' : 'ghost'}" data-action="ref-toggle" data-i="${i}" data-use="${r.useForInspiration ? '1' : '0'}">${r.useForInspiration ? 'Used as inspiration' : 'Not used'}</button>
          <button class="btn tiny danger" data-action="ref-delete" data-i="${i}">Remove</button>
        </div>
      </div>
      <details><summary class="hint" style="cursor:pointer">Recent video titles (public)</summary><ul class="ref-videos" style="margin-top:8px">${(r.videos || []).map((v) => `<li><a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(v.title)}</a></li>`).join('') || '<li>No public videos found.</li>'}</ul></details>
      ${r.analysis ? `<div class="ref-analysis">
        <div><strong>AI notes</strong> <span class="hint">(${esc(r.analysisModel || 'AI')}, from titles only)</span><div>${esc(r.analysis.summary || '')}</div></div>
        ${(r.analysis.themes || []).length ? `<div><strong>Themes:</strong> ${(r.analysis.themes || []).map((x) => `<span class="chip">${esc(x)}</span>`).join(' ')}</div>` : ''}
        ${(r.analysis.hookPatterns || []).length ? `<div><strong>Hook patterns:</strong><ul>${(r.analysis.hookPatterns || []).map((x) => `<li>${esc(x)}</li>`).join('')}</ul></div>` : ''}
        ${r.analysis.pacing ? `<div><strong>Pacing:</strong> ${esc(r.analysis.pacing)}</div>` : ''}
        ${(r.analysis.takeaways || []).length ? `<div><strong>Ideas for Illinois Help Network:</strong><ul>${(r.analysis.takeaways || []).map((x) => `<li>${esc(x)}</li>`).join('')}</ul></div>` : ''}
        ${r.analysis.caution ? `<div class="hint"><strong>Careful:</strong> ${esc(r.analysis.caution)}</div>` : ''}
      </div>` : (r.analysisError ? `<div class="alert info">AI notes are not available yet: ${esc(r.analysisError)}</div>` : '')}
      <label class="field"><span>Your own notes <em>— tone, pacing, things to try (never wording to copy)</em></span><textarea rows="2" data-ref-notes="${i}" placeholder="Calm tone, one idea per video, starts with the problem in plain words.">${esc(r.notes || '')}</textarea></label>
      <div class="row"><button class="btn small" data-action="ref-save" data-i="${i}">Save notes</button></div>
    </div>`).join('') : '<div class="card empty">No reference channels yet. Add one above to study its themes and pacing.</div>'}`;
}

/* ------------------------------------------------------------------ studio */
function blankDraft() { return { title: '', description: '', tagsText: '', pinnedComment: '', scenes: [] }; }

function draftFromScript(s) {
  const d = clone(s || {});
  d.tagsText = (d.tags || []).join(', ');
  delete d.tags;
  d.scenes = (d.scenes || []).map((sc) => ({ narration: sc.narration || '', onScreenText: sc.onScreenText || '', imagePrompt: sc.imagePrompt || '' }));
  return d;
}

function cleanDraft(d) {
  const out = clone(d);
  out.tagsText = String(out.tagsText || '').split(',').map((x) => x.trim()).filter(Boolean).join(', ');
  return out;
}

function scriptFromDraft(d) {
  const out = clone(d);
  out.tags = String(out.tagsText || '').split(',').map((x) => x.trim()).filter(Boolean);
  delete out.tagsText;
  return out;
}

function sigOf(p) {
  if (!p) return 'missing';
  /* Works on both the short overview summary and the full project payload. */
  const version = (p.output && p.output.version) || p.version || 0;
  const stale = ((p.output && p.output.stale) || p.stale) ? 1 : 0;
  const source = p.scriptMeta ? (p.scriptMeta.source || p.scriptMeta.model || '') : (p.scriptSource || '');
  return [p.status, p.updatedAt, version, stale, (p.error && p.error.at) || '', source].join('|');
}

function applyProjectPayload(pay, keepPosts) {
  const kept = keepPosts && state.postsDirty ? clone(state.posts) : null;
  state.project = pay.project;
  state.projectPayload = pay;
  const s = pay.project.script;
  state.baseDraft = s ? cleanDraft(draftFromScript(s)) : null;
  state.draft = s ? cleanDraft(draftFromScript(s)) : null;
  state.dirty = false;
  const base = basePostsFromPayload(pay);
  state.basePosts = clone(base);
  if (kept) {
    Object.keys(base).forEach((k) => { if (typeof kept[k] === 'string') base[k] = kept[k]; });
    state.posts = base; state.postsDirty = true;
  } else {
    state.posts = clone(base); state.postsDirty = false;
  }
  state.studioNotice = '';
  state.studioSig = sigOf(pay.project);
  renderStudio();
}

function basePostsFromPayload(pay) {
  const out = {};
  const saved = ((pay.project || {}).social || {}).posts || {};
  (pay.socialPlatforms || []).forEach((pl) => { out[pl.id] = String(saved[pl.id] || ''); });
  return out;
}

async function loadProject(pid) {
  const pay = await api('/api/projects/' + encodeURIComponent(pid));
  state.projectId = pid;
  try { localStorage.setItem('cares.projectId', pid); } catch (e) { /* ignore */ }
  applyProjectPayload(pay);
}

async function enterStudio() {
  if (!state.ov) await refreshOverview();
  const projects = (state.ov && state.ov.projects) || [];
  if (!projects.some((p) => p.id === state.projectId)) state.projectId = projects.length ? projects[0].id : '';
  if (!state.projectId) { state.project = null; state.projectPayload = null; state.draft = null; renderStudio(); return; }
  if (state.project && state.project.id === state.projectId && state.view === 'studio') { renderStudio(); return; }
  try { await loadProject(state.projectId); } catch (e) { toast(e.message, true); state.projectId = ''; state.project = null; renderStudio(); }
}

function allProjects() {
  const ov = state.ov || {};
  return (ov.projects || []).concat(ov.removedProjects || []);
}

function fitFilter(p) {
  if (p.inLibrary === false) return false;
  if (state.filter === 'all') return true;
  const onYt = Boolean(p.youtube && p.youtube.videoId);
  if (state.filter === 'review') return p.status === 'ready_for_review' && !onYt;
  if (state.filter === 'scripts') return p.status === 'script_ready' || p.status === 'writing' || p.status === 'queued';
  if (state.filter === 'approved') return p.status === 'approved' && !onYt;
  if (state.filter === 'youtube') return onYt || ['scheduled', 'uploaded', 'published'].includes(p.status);
  if (state.filter === 'stopped') return ['failed', 'rejected', 'producing'].includes(p.status);
  return true;
}

function projectListHtml(projects) {
  const running = (state.ov && state.ov.running) || {};
  const shown = projects.filter(fitFilter);
  const library = projects.filter((p) => p.inLibrary === false);
  const inLibrary = projects.filter((p) => p.inLibrary !== false);
  return `<div class="plist-head">
      <div class="spread"><h3 style="margin:0;font-size:18px">Projects</h3><button class="btn tiny primary" data-action="quick-new">+ New</button></div>
      <select id="studio-filter" aria-label="Filter projects">
        <option value="all" ${state.filter === 'all' ? 'selected' : ''}>All projects (${inLibrary.length})</option>
        <option value="review" ${state.filter === 'review' ? 'selected' : ''}>Waiting for review (${inLibrary.filter((p) => p.status === 'ready_for_review' && !(p.youtube && p.youtube.videoId)).length})</option>
        <option value="scripts" ${state.filter === 'scripts' ? 'selected' : ''}>Scripts in progress</option>
        <option value="approved" ${state.filter === 'approved' ? 'selected' : ''}>Approved, not uploaded</option>
        <option value="youtube" ${state.filter === 'youtube' ? 'selected' : ''}>On YouTube</option>
        <option value="stopped" ${state.filter === 'stopped' ? 'selected' : ''}>Failed, rejected, or interrupted</option>
      </select>
    </div>
    <div class="plist-scroll">
      ${shown.length ? shown.map((p) => {
        const r = running[p.id];
        return `<button class="prow ${p.id === state.projectId ? 'active' : ''}" data-action="select-project" data-pid="${esc(p.id)}">
          <span class="prow-top"><span class="prow-title">${esc(p.title)}</span></span>
          <span class="prow-sub">${badge(p.status, p.statusLabel)} <span>${esc(catShort(p.category))} · ${esc(fmtRelative(p.updatedAt))}</span></span>
          ${r ? `<span class="mini-bar"><span style="width:${Math.max(4, Math.round(r.percent || 0))}%"></span></span>` : ''}
        </button>`;
      }).join('') : '<p class="hint" style="padding:8px 4px">No projects match this filter.</p>'}
    </div>
    <div class="library-block">
      <h3 style="margin:0;font-size:15px">Library (${library.length})</h3>
      ${library.length ? `<div class="plist-scroll library-scroll">${library.map((p) => `
        <div class="prow library-row ${p.id === state.projectId ? 'active' : ''}">
          <button class="prow-title library-open" data-action="select-project" data-pid="${esc(p.id)}">${esc(p.title)}</button>
          <span class="prow-sub">${badge(p.status, p.statusLabel)} <span>${esc(catShort(p.category))}</span></span>
          <button class="btn tiny" data-action="restore-to-library" data-pid="${esc(p.id)}">Add back to the library</button>
        </div>`).join('')}</div>` : '<p class="hint">Projects you remove from the list go here.</p>'}
    </div>`;
}

function renderStudio() {
  const el = $('#view-studio');
  if (!el) return;
  const projects = allProjects();
  const mobilePick = projects.length ? `<div class="studio-mobile-pick"><label class="field"><span>Project</span>
      <select id="mobile-project">${projects.map((p) => `<option value="${esc(p.id)}" ${p.id === state.projectId ? 'selected' : ''}>${esc(short(p.title, 40))} — ${esc(p.statusLabel)}${p.inLibrary === false ? ' (in Library)' : ''}</option>`).join('')}</select></label></div>` : '';
  if (!state.project) {
    const emptyCard = `<div class="card empty">
      <h3>Studio</h3>
      <p>Create a project from the next unused topic, or choose an idea in the Ideas tab.</p>
      <div class="row" style="justify-content:center;margin-top:14px">
        <button class="btn primary" data-action="quick-new">New video from next topic</button>
        <button class="btn ghost" data-view="ideas">Browse ideas</button>
      </div>
    </div>`;
    el.innerHTML = projects.length
      ? `${mobilePick}<div class="studio-grid"><aside class="project-list">${projectListHtml(projects)}</aside><div class="workspace">${emptyCard}</div></div>`
      : `${mobilePick}${emptyCard}`;
    return;
  }
  const ws = workspaceHtml();
  el.innerHTML = `${mobilePick}<div class="studio-grid">
    <aside class="project-list">${projectListHtml(projects)}</aside>
    <div class="workspace">${ws}</div>
  </div>`;
  updateStudioCounters();
  updatePostCounters();
  fitPreviewAspect();
}

function fitPreviewAspect() { /* reserved for future layout tweaks */ }

function workspaceHtml() {
  const p = state.project, pay = state.projectPayload, d = state.draft;
  const ov = state.ov || {};
  const running = (ov.activeJobs || []).find((j) => j.projectId === p.id);
  const freshProducing = p.status === 'producing' && (Date.now() - new Date(p.updatedAt || 0).getTime()) < 120000;
  const busy = !!running || freshProducing;
  const inLibrary = p.inLibrary !== false;
  const errs = pay.validationErrors || [];
  const out = p.output || {};
  const hasOutput = !!(out.video && !out.stale);
  const lim = pay.limits || {};
  const vcfg = pay.video || {};
  const minScenes = vcfg.minScenes || 5, maxScenes = vcfg.maxScenes || 8;
  const minSW = lim.minSceneWords || 8, maxSW = lim.maxSceneWords || 36;
  const minW = lim.minWords || 50, maxW = lim.maxWords || 185;

  const produceLabel = out.stale ? 'Produce again (script or options changed)' : out.version ? 'Produce video again' : 'Produce video';
  const au = pay.audio || { narration: true, music: false, musicTone: 'calm' };
  const tones = pay.musicTones || [];
  const orientations = pay.orientations || [];
  const auOrient = orientations.some((o) => o.id === au.orientation) ? au.orientation : 'vertical';
  const orientOpts = orientations.map((o) => `<option value="${esc(o.id)}" ${o.id === auOrient ? 'selected' : ''}>${esc(o.label)} — ${esc(o.note)}</option>`).join('');
  const shortVoice = (n) => String(n || '').replace(/^en-US-/, '').replace(/MultilingualNeural$/, '').replace(/Neural$/, '');
  const voices = pay.voices || [];
  const auVoice = au.voice || '';
  const curVoiceObj = voices.find((v) => v.name === auVoice) || {};
  const vGender = curVoiceObj.gender === 'male' ? 'male' : 'female';
  const vList = voices.filter((v) => !v.gender || v.gender === vGender);
  if (auVoice && !vList.some((v) => v.name === auVoice)) vList.unshift({ name: auVoice, note: 'Current voice' });
  const vOpts = vList.map((v) => `<option value="${esc(v.name)}" ${v.name === auVoice ? 'selected' : ''}>${esc(shortVoice(v.name))}${v.note ? ' — ' + esc(v.note) : ''}</option>`).join('');
  const presAu = ['voice', 'photo', 'clip'].includes(au.presenter) ? au.presenter : 'voice';
  const presCfg = pay.presenterConfig || {};
  const presFiles = pay.presenterFiles || {};
  let presHint = '';
  if (presAu === 'photo') {
    const f = presCfg.photo || '';
    presHint = f && (presFiles.photos || []).includes(f) ? 'Using your photo: ' + f + ' (gentle zoom and sway)' : 'No photo chosen yet. Add one in Settings → Presenter files.';
  } else if (presAu === 'clip') {
    const f = presCfg.clip || '';
    presHint = f && (presFiles.clips || []).includes(f) ? 'Using your talking clip: ' + f : 'No talking clip chosen yet. Add one in Settings → Presenter files.';
  }
  const wm = (au.watermark && typeof au.watermark === 'object') ? au.watermark : {};
  const wmOn = !!wm.enabled;
  const wmPos = ['top-left', 'top-right', 'bottom-left', 'bottom-right'].includes(wm.position) ? wm.position : 'top-right';
  const wmSize = ['small', 'medium', 'large'].includes(wm.size) ? wm.size : 'medium';
  const wmT = Number(wm.transparency != null ? wm.transparency : 0.25);
  const wmShape = WM_SHAPE_CHOICES.some(([v]) => v === wm.shape) ? wm.shape : 'original';
  const wmImage = String(wm.image || '');
  const wmTList = [0, 0.15, 0.25, 0.4, 0.55, 0.7];
  if (!wmTList.some((x) => Math.abs(x - wmT) < 0.001)) wmTList.push(wmT);
  const wmTLabel = (x) => x === 0 ? '0% — solid' : Math.round(x * 100) + '% see-through';
  const wmTOpts = wmTList.slice().sort((a, b) => a - b).map((x) => `<option value="${x}" ${Math.abs(x - wmT) < 0.001 ? 'selected' : ''}>${esc(wmTLabel(x))}</option>`).join('');
  const wmControls = wmOn ? `
    <label class="audio-tone"><span>Watermark placement</span>
      <select id="studio-wm-pos" aria-label="Watermark placement">${[['top-right', 'Top right'], ['top-left', 'Top left'], ['bottom-right', 'Bottom right'], ['bottom-left', 'Bottom left']].map(([v, l]) => `<option value="${v}" ${wmPos === v ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
    <label class="audio-tone"><span>Watermark size</span>
      <select id="studio-wm-size" aria-label="Watermark size">${[['small', 'Small'], ['medium', 'Medium'], ['large', 'Large']].map(([v, l]) => `<option value="${v}" ${wmSize === v ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
    <label class="audio-tone"><span>Watermark image shape</span>
      <select id="studio-wm-shape" aria-label="Watermark image shape"${wmImage ? '' : ' disabled'}>${wmShapeOptions(wmShape)}</select></label>
    <label class="audio-tone"><span>Watermark transparency</span>
      <select id="studio-wm-trans" aria-label="Watermark transparency">${wmTOpts}</select></label>
    <img id="studio-wm-preview" class="wm-preview" src="${esc(wmPreviewSrc(wmImage, wmShape, wmSize, wmT, 0.3))}" alt="Watermark preview">` : '';
  const pTone = pay.scriptTone || ((p.topic && p.topic.tone === 'light') ? 'light' : 'standard');
  const toneLocked = !!pay.toneLocked || (((p.topic || {}).category || p.category) === 'mind');
  const tonePicker = toneLocked
    ? '<span class="chip" title="Mental health videos always use a calm, serious tone.">Tone: calm (mental health)</span>'
    : `<label class="audio-tone" title="Used when the AI writes or rewrites the script"><span>Script tone</span>
        <select id="script-tone" aria-label="Script tone">
          <option value="standard" ${pTone === 'standard' ? 'selected' : ''}>Standard</option>
          <option value="light" ${pTone === 'light' ? 'selected' : ''}>Gentle humor</option>
        </select></label>`;
  const toneInfo = tones.find((t) => t.id === au.musicTone) || { label: au.musicTone || 'Calm', note: '' };
  const formatBar = `<div class="audio-bar">
    <span class="audio-tag">Format</span>
    <label class="audio-tone"><span>Orientation</span>
      <select id="studio-orientation" aria-label="Video orientation">${orientOpts}</select></label>
    <span class="hint audio-hint">Pick the shape and size for this video. Vertical is for YouTube Shorts.</span>
  </div>`;
  const narratorAu = au.narrator === 'me' ? 'me' : 'ai';
  const voiceOff = narratorAu === 'me' ? ' disabled' : '';
  const voiceToneCls = narratorAu === 'me' ? 'audio-tone is-disabled' : 'audio-tone';
  const voiceTitle = narratorAu === 'me' ? ' title="Not used while your voice is the narrator."' : '';
  const clipFile = presCfg.clip || '';
  const narratorHint = narratorAu === 'me'
    ? (clipFile && (presFiles.clips || []).includes(clipFile)
      ? 'My voice clones your voice from your talking clip (' + clipFile + ') and reads the script for each scene with it. This runs on this computer and takes about 1–2 minutes.'
      : 'My voice needs a talking clip with sound as its voice sample. Add one in Settings → Presenter files.')
    : '';
  const voiceHints = [narratorHint, presHint].filter(Boolean).map((t) => `<span class="hint audio-hint">${esc(t)}</span>`).join('');
  const audioBar = `<div class="audio-bar">
    <span class="audio-tag">Voice</span>
    <button class="btn small ${au.narration !== false ? 'ghost' : 'primary'}" data-action="toggle-narration" title="Turn the spoken voice on or off for this video">${au.narration !== false ? 'Remove narration' : 'Add narration'}</button>
    <label class="audio-tone"><span>Narrator</span>
      <select id="studio-narrator" aria-label="Narrator">
        <option value="ai" ${narratorAu === 'ai' ? 'selected' : ''}>AI voice</option>
        <option value="me" ${narratorAu === 'me' ? 'selected' : ''}>My voice</option>
      </select></label>
    <label class="${voiceToneCls}"${voiceTitle}><span>Voice gender</span>
      <select id="studio-voice-gender" aria-label="Voice gender"${voiceOff}>
        <option value="female" ${vGender === 'female' ? 'selected' : ''}>Female voice</option>
        <option value="male" ${vGender === 'male' ? 'selected' : ''}>Male voice</option>
      </select></label>
    <label class="${voiceToneCls}"${voiceTitle}><span>Narration voice</span>
      <select id="studio-voice-name" aria-label="Narration voice"${voiceOff}>${vOpts}</select></label>
    <label class="audio-tone"><span>Presenter</span>
      <select id="studio-presenter" aria-label="Presenter">
        <option value="voice" ${presAu === 'voice' ? 'selected' : ''}>Scene images only</option>
        <option value="photo" ${presAu === 'photo' ? 'selected' : ''}>My photo</option>
        <option value="clip" ${presAu === 'clip' ? 'selected' : ''}>My talking clip</option>
      </select></label>
    ${voiceHints}
  </div>
  <div class="audio-bar">
    <span class="audio-tag">Video</span>
    <button class="btn small ${au.music ? 'ghost' : 'primary'}" data-action="toggle-music" title="Turn background music on or off for this video">${au.music ? 'Remove background music' : 'Add background music'}</button>
    <label class="audio-tone"><span>Music tone</span>
      <select id="music-tone" aria-label="Background music tone">${tones.map((t) => `<option value="${esc(t.id)}" ${t.id === au.musicTone ? 'selected' : ''}>${esc(t.label)}</option>`).join('')}</select>
    </label>
    <button class="btn small ${wmOn ? 'ghost' : 'primary'}" data-action="toggle-watermark" title="Turn the watermark on or off for this video">${wmOn ? 'Remove watermark' : 'Add watermark'}</button>
    ${wmControls}
    <span class="hint audio-hint">${au.music ? esc(toneInfo.note || '') : 'Background music is off for this video. Pick a tone to add it.'}</span>
  </div>`;
  const head = `<div class="card ws-head">
    <div class="row">
      <span class="chip cat">${esc(catShort(p.category))}</span>
      ${badge(p.status, pay.statusLabels[p.status] || p.status)}
      <span class="hint mono">${esc(p.id)}</span>
    </div>
    <h2 class="ws-title">${esc((d && d.title) || p.title || (p.topic && p.topic.title) || 'Untitled')}</h2>
    <div class="studio-options">${formatBar}${audioBar}</div>
    <div class="ws-actions">
      <button class="btn primary" data-action="save-script" ${(!d || !state.dirty) ? 'disabled' : ''}>Save script</button>
      <button class="btn amber" data-action="produce" ${(busy || !p.script || !d) ? 'disabled' : ''}>${esc(produceLabel)}</button>
      ${tonePicker}
      <button class="btn ghost" data-action="regenerate" ${busy ? 'disabled' : ''} title="Ask the AI writer for a fresh draft. Falls back to the built-in template draft when AI is not available.">${p.script ? 'Regenerate with AI' : 'Write script with AI'}</button>
      <span class="row right" style="margin-left:auto;gap:6px">
        ${inLibrary ? `<button class="btn ghost small" data-action="remove-from-library" ${busy ? 'disabled' : ''} title="Move this project from the Projects list to the Library. The files stay on this computer.">Remove from projects</button>` : ''}
        ${p.status !== 'uploaded' && p.status !== 'scheduled' && p.status !== 'published' ? `<button class="btn danger small" data-action="delete-project" ${busy ? 'disabled' : ''} title="Delete the project folder on this computer. This cannot be undone.">Delete</button>` : ''}
      </span>
    </div>
    <div id="studio-progress" class="progress-card" ${running ? '' : 'hidden'}>${running ? progressHtml(running) : ''}</div>
    <div id="studio-notice" class="alert warn" ${state.studioNotice ? '' : 'hidden'}>${esc(state.studioNotice)} <button class="btn tiny" data-action="force-reload">Reload editor</button></div>
    ${!inLibrary ? `<div class="alert warn"><strong>This project is in the Library.</strong> The files are still on this computer. <button class="btn tiny ghost" data-action="restore-to-library">Add back to the library</button></div>` : ''}
    ${p.error ? `<div class="alert error"><strong>${esc(STAGE_NAMES[p.error.stage] || p.error.stage || 'Task')} failed.</strong> ${linkify(p.error.message)} <button class="btn tiny ghost" data-action="retry" data-stage="${esc(p.error.stage || '')}">Retry</button></div>` : ''}
    ${(!running && p.status === 'producing' && !freshProducing) ? `<div class="alert warn"><strong>Production was interrupted.</strong> The server may have restarted while the video was rendering. Click "${esc(produceLabel)}" to run it again.</div>` : ''}
    ${(p.scriptMeta && p.scriptMeta.warning) ? `<div class="alert warn">${esc(p.scriptMeta.warning)} You can edit this draft freely, or add an AI key in Settings and regenerate it.</div>` : ''}
    ${out.stale ? '<div class="alert warn"><strong>The script or video options changed after the video was made.</strong> Produce the video again before you approve it.</div>' : ''}
    ${(p.status === 'rejected' && p.rejectionNote) ? `<div class="alert warn"><strong>Rejected:</strong> ${esc(p.rejectionNote)}</div>` : ''}
  </div>`;

  let editor;
  if (p.script && d) {
    const tagCount = String(d.tagsText || '').split(',').map((x) => x.trim()).filter(Boolean).length;
    editor = `<div class="card editor-card">
      <div class="editor-head">
        <h3>Script</h3>
        <span class="row"><span class="counter" id="c-total"></span><span class="counter ${errs.length ? 'bad' : 'ok'}" id="c-checks">${errs.length ? errs.length + ' check(s) to fix' : 'Content checks passed'}</span></span>
      </div>
      <div class="editor-body">
        <label class="field"><span>Title <em>— <span class="counter" id="c-title"></span></em></span>
          <input type="text" data-bind="script:title" maxlength="90" value="${esc(d.title)}"></label>
        <label class="field"><span>Description <em>— help resources, AI disclosure, and the general-information line</em></span>
          <textarea rows="8" data-bind="script:description">${esc(d.description)}</textarea></label>
        <div class="row" style="gap:14px">
          <span class="hint">Required lines:</span>
          <span class="chip" id="c-ai-disc">AI disclosure</span>
          <span class="chip" id="c-disclaimer">General information disclaimer</span>
        </div>
        <div class="form-grid">
          <label class="field"><span>Tags <em>— comma separated · <span class="counter" id="c-tags"></span></em></span>
            <input type="text" data-bind="script:tagsText" value="${esc(d.tagsText)}"></label>
          <label class="field"><span>Pinned comment <em>— posted under the video when you publish</em></span>
            <input type="text" data-bind="script:pinnedComment" maxlength="400" value="${esc(d.pinnedComment)}"></label>
        </div>

        <div class="spread" style="margin-top:4px">
          <h4 style="margin:0">Scenes <span class="counter" id="c-scenes"></span></h4>
          ${d.scenes.length < maxScenes ? '<button class="btn small ghost" data-action="add-scene">+ Add scene</button>' : ''}
        </div>
        ${d.scenes.map((sc, i) => `<div class="scene-card">
          <div class="scene-head">
            <strong>Scene ${i + 1}</strong>
            <span class="row">
              <span class="counter" id="c-scene-${i}"></span>
              ${d.scenes.length > minScenes ? `<button class="btn tiny danger" data-action="remove-scene" data-i="${i}">Remove</button>` : ''}
            </span>
          </div>
          <div class="scene-fields">
            <label class="field full"><span>Narration <em>— spoken words · <span class="counter" id="c-scene-w-${i}"></span></em></span>
              <textarea rows="3" data-bind="scene:${i}:narration" maxlength="400">${esc(sc.narration)}</textarea></label>
            <label class="field"><span>On-screen text <em>— <span class="counter" id="c-ost-${i}"></span></em></span>
              <input type="text" data-bind="scene:${i}:onScreenText" maxlength="80" value="${esc(sc.onScreenText)}"></label>
            <label class="field"><span>Image prompt <em>— calm, dignified scene; no text or logos</em></span>
              <textarea rows="2" data-bind="scene:${i}:imagePrompt" maxlength="500">${esc(sc.imagePrompt)}</textarea></label>
          </div>
        </div>`).join('')}

        <div class="checks" id="validation-box">
          ${errs.length
            ? `<strong class="small">Content checks to fix before producing</strong>` + errs.map((e) => `<div class="check-line bad"><span class="mark">!</span><span>${esc(e)}</span></div>`).join('')
            : `<strong class="small">Content checks</strong><div class="check-line ok"><span class="mark">✓</span><span>All checks passed on the last check: word counts, titles, resources, promises, and required lines.</span></div>`}
          <span class="hint" id="validation-note" hidden>These results are from the last check. Save the script to check your edits.</span>
        </div>

        <details class="logs">
          <summary>Topic notes from the idea queue</summary>
          <ul class="ref-videos" style="margin-top:8px">${((p.topic && p.topic.points) || []).map((x) => `<li>${esc(x)}</li>`).join('')}</ul>
          <div class="hint" style="margin-top:8px">Allowed resources for this video:</div>
          <div class="row" style="margin-top:6px">${(pay.topicResources || []).map((r) => `<span class="chip" title="${esc((r.how || []).join('; '))} · ${esc(r.url)}">${esc(r.name)}</span>`).join('')}</div>
        </details>
      </div>
    </div>`;
  } else if (busy) {
    editor = `<div class="card"><div class="row"><span class="spinner"></span><strong>Writing the script…</strong></div><p class="hint" style="margin-top:6px">The AI writer is working on a draft. This page will refresh when it is ready.</p></div>`;
  } else {
    editor = `<div class="card"><h3>No script yet</h3><p class="hint">Use the AI writer to draft one from this topic, or start it again from the button above.</p></div>`;
  }

  let sharing = '';
  if (p.script && d) {
    const platforms = pay.socialPlatforms || [];
    const posts = state.posts || {};
    const soc = p.social || {};
    const socSource = soc.source || '';
    const socSourceLabel = socSource === 'ai' ? 'AI draft' : socSource === 'template' ? 'Built-in template draft' : socSource === 'manual' ? 'Your edits' : 'Not drafted yet';
    const socErrs = soc.validationErrors || [];
    sharing = `<div class="card editor-card share-card">
      <div class="editor-head">
        <h3>Description and social posts</h3>
        <span class="chip ${socSource === 'ai' ? 'ok' : socSource === 'template' ? 'warn' : ''}">${esc(socSourceLabel)}</span>
      </div>
      <div class="editor-body">
        <div class="stack" style="gap:8px">
          <div class="spread">
            <h4 style="margin:0">YouTube description</h4>
            <button class="btn small ghost" data-action="draft-description" ${(busy || state.descBusy) ? 'disabled' : ''}>${state.descBusy ? 'Drafting…' : 'Draft YouTube description'}</button>
          </div>
          <p class="hint">This text goes into the YouTube upload. Edit it in the Script card above, or click the button to draft a new one. The same content checks apply.</p>
          <pre class="post-preview" id="yt-desc-preview">${esc(d.description || '')}</pre>
        </div>
        <div class="stack" style="gap:10px">
          <div class="spread">
            <h4 style="margin:0">Social media posts <span class="hint" style="font-weight:400">— drafts to copy and post by hand. Nothing is posted for you.</span></h4>
            <span class="row">
              <button class="btn small primary" data-action="draft-posts" ${(busy || state.socialBusy) ? 'disabled' : ''}>${state.socialBusy ? 'Drafting…' : (soc.posts && Object.keys(soc.posts).length ? 'Draft all posts again' : 'Draft all posts')}</button>
              <button class="btn small" data-action="save-posts" disabled>Save posts</button>
            </span>
          </div>
          ${soc.warning && socSource === 'template' ? `<div class="alert warn">${esc(soc.warning)} You can edit these drafts freely, or add an AI key in Settings and draft again.</div>` : ''}
          ${socErrs.length ? `<div class="alert error"><strong>Post checks to fix:</strong><br>${socErrs.map((e) => esc(e)).join('<br>')}</div>` : ''}
          <div class="post-grid">
            ${platforms.map((pl) => {
              const val = posts[pl.id] || '';
              return `<div class="post-card">
                <div class="spread">
                  <label class="post-label" for="post-${esc(pl.id)}">${esc(pl.label)}</label>
                  <span class="row">
                    <span class="counter" id="c-post-${esc(pl.id)}">${val.length}/${pl.limit}</span>
                    <button class="btn tiny ghost" data-action="copy-post" data-platform="${esc(pl.id)}" ${val ? '' : 'disabled'}>Copy</button>
                  </span>
                </div>
                <textarea id="post-${esc(pl.id)}" rows="6" data-post="${esc(pl.id)}" placeholder="${esc(pl.note || '')}">${esc(val)}</textarea>
                <span class="hint">${esc(pl.note || '')}</span>
              </div>`;
            }).join('')}
          </div>
        </div>
      </div>
    </div>`;
  }

  let preview = '';
  if (hasOutput) {
    const base = `/media/${encodeURIComponent(p.id)}/`;
    const q = `?v=${out.version}-${encodeURIComponent(out.renderedAt || '')}`;
    const imgs = out.images || [];
    const aiN = imgs.filter((im) => im.source === 'pollinations').length;
    const cardN = imgs.filter((im) => im.source === 'local-card').length;
    const outW = Number(out.width) || 1080, outH = Number(out.height) || 1920;
    const aspectText = outW > outH ? 'horizontal (16:9) format' : (outW === outH ? 'square (1:1) format' : 'vertical Shorts (9:16) format');
    preview = `<div class="card preview-card">
      <div class="spread"><h3 style="margin:0">Preview · version ${out.version}</h3><span class="chip ok">${(out.duration || 0).toFixed(1)} seconds</span></div>
      <div class="preview-grid">
        <div class="phone" style="aspect-ratio: ${outW} / ${outH}"><video controls playsinline preload="metadata" poster="${base}thumbnail.jpg${q}" src="${base}video.mp4${q}"></video></div>
        <div class="stack" style="gap:12px">
          <ul class="facts">
            <li>${out.width} × ${out.height}, ${aspectText}</li>
            <li>${out.captionsShown || 0} timed caption cards burned into the video</li>
            <li>${aiN} AI scene image(s), ${cardN} branded card(s), 1 outro card</li>
            <li>Narration: ${out.narrationOn === false ? 'off — viewers read the captions' : (out.narrator === 'me' ? 'my voice (cloned from my talking clip)' : 'on (' + esc(((out.audio || {}).voice) || '') + ')')}</li>
            <li>Presenter: ${out.presenter ? esc(out.presenter) : 'off — scene images'}</li>
            <li>Watermark: ${out.watermark && out.watermark !== 'off' ? esc(out.watermark) : 'off'}</li>
            <li>Background music: ${out.music ? esc(out.music) : 'none'}</li>
            <li>Made ${esc(fmtLocal(out.renderedAt))}</li>
          </ul>
          <div><h4>Thumbnail</h4><img class="thumb" src="${base}thumbnail.jpg${q}" alt="Thumbnail preview for ${esc(p.title)}"></div>
          <div class="link-row">
            <a class="btn ghost small" href="${base}video.mp4" download="${esc(p.id)}-video.mp4">Download video (MP4)</a>
            <a class="btn ghost small" href="${base}thumbnail.jpg" download="${esc(p.id)}-thumbnail.jpg" target="_blank" rel="noopener">Open thumbnail</a>
            <a class="btn ghost small" href="${base}captions.srt" target="_blank" rel="noopener">Captions (SRT)</a>
            ${out.narration && out.narrationOn !== false ? `<a class="btn ghost small" href="${base}narration.mp3" target="_blank" rel="noopener">Narration (MP3)</a>` : ''}
          </div>
        </div>
      </div>
    </div>`;
  }

  let approval = '';
  const uploaded = p.youtube && p.youtube.videoId ? p.youtube : null;
  const uploadedStatus = ['uploaded', 'scheduled', 'published'].includes(p.status);
  if (uploaded) {
    const outv = p.output || {};
    const heading = uploaded.publishAt ? 'Scheduled on YouTube' : (p.status === 'published' && uploaded.privacy === 'public' ? 'Published on YouTube' : 'Uploaded to YouTube (not public)');
    approval = `<div class="card approval ok stack">
      <div><h3>${heading}</h3>
        <p class="hint">Video id <span class="mono">${esc(uploaded.videoId)}</span> · privacy ${esc(uploaded.privacy)}${uploaded.publishAt ? ' · publishes ' + esc(fmtLocal(uploaded.publishAt)) + ' (your local time)' : ''}${uploaded.uploadedAt ? ' · uploaded ' + esc(fmtLocal(uploaded.uploadedAt)) : ''}${uploaded.thumbnailSet ? ' · thumbnail set' : ' · thumbnail not set, add it in YouTube Studio'}.</p>
        ${uploadedStatus ? '' : `<p class="hint">A newer local version${outv.version ? ' (version ' + esc(String(outv.version)) + ')' : ''} is ${esc((((state.ov || {}).statusLabels) || {})[p.status] || p.statusLabel || p.status)}. This project is already on YouTube, so it cannot be uploaded again. Use <strong>Download video (MP4)</strong> in Preview if you want to replace the video in YouTube Studio.</p>`}
      </div>
      <div class="row"><a class="btn primary" href="${esc(uploaded.url)}" target="_blank" rel="noopener">Open on YouTube</a></div>
    </div>`;
  } else if (p.status === 'ready_for_review' && hasOutput) {
    approval = `<div class="card approval stack">
      <div><h3>Review and approve</h3><p class="hint">Watch the preview and read the script and listing. Approval unlocks upload. You can add an optional note for your records, or write what must change to reject it.</p></div>
      <textarea id="review-note" rows="2" maxlength="500" placeholder="Optional note (required to reject)"></textarea>
      <div class="row">
        <button class="btn primary" data-action="approve">Approve for upload</button>
        <button class="btn danger" data-action="reject">Reject with note</button>
      </div>
    </div>`;
  } else if (p.status === 'approved') {
    const ap = p.approval || {};
    approval = `<div class="card approval ok stack">
      <div><h3>Approved for upload</h3><p class="hint">Approved by the channel owner ${esc(fmtLocal(ap.decidedAt))}${ap.note ? ' · Note: ' + esc(ap.note) : ''}. The video is ready to upload or schedule.</p></div>
      <div class="row"><button class="btn primary" data-view="schedule">Go to Schedule to upload</button><button class="btn ghost" data-action="reopen">Reopen for editing</button></div>
    </div>`;
  } else if (p.status === 'rejected') {
    approval = `<div class="card approval bad stack">
      <div><h3>Rejected</h3><p class="hint">${esc(p.rejectionNote || 'Not approved.')} Edit the script or image prompts, produce the video again, then request review again.</p></div>
      <div class="row"><button class="btn" data-action="reopen">Reopen for editing</button></div>
    </div>`;
  }

  const logs = (p.logs || []).slice(-80).join('\n');
  return `${head}${editor}${sharing}${preview}${approval}
    <details class="card logs"><summary>Activity log (${(p.logs || []).length} entries)</summary><pre>${esc(logs || 'No activity yet.')}</pre></details>`;
}

function updateDirtyUi() {
  const btn = document.querySelector('[data-action="save-script"]');
  if (btn) btn.disabled = !state.dirty || state.saving;
  const note = document.getElementById('validation-note');
  if (note) note.hidden = !state.dirty;
  const chk = document.getElementById('c-checks');
  if (chk) {
    const n = ((state.projectPayload || {}).validationErrors || []).length;
    if (state.dirty) { chk.textContent = 'Unsaved changes — save to re-check'; chk.className = 'counter'; }
    else { chk.textContent = n ? n + ' check(s) to fix' : 'Content checks passed'; chk.className = 'counter ' + (n ? 'bad' : 'ok'); }
  }
}

function setCounter(id, text, cls) {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = text;
  el.className = 'counter' + (cls ? ' ' + cls : '');
}

function updatePostCounters() {
  const platforms = (state.projectPayload && state.projectPayload.socialPlatforms) || [];
  const posts = state.posts || {};
  platforms.forEach((pl) => {
    const el = document.getElementById('c-post-' + pl.id);
    if (!el) return;
    const n = String(posts[pl.id] || '').length;
    el.textContent = n + '/' + pl.limit;
    el.className = 'counter' + (n === 0 ? '' : n <= pl.limit ? ' ok' : ' bad');
  });
  const btn = document.querySelector('[data-action="save-posts"]');
  if (btn) btn.disabled = !state.postsDirty || state.saving;
}

function updateStudioCounters() {
  const d = state.draft, pay = state.projectPayload;
  if (!d || !pay) return;
  const lim = pay.limits || {}, vcfg = pay.video || {};
  const minSW = lim.minSceneWords || 8, maxSW = lim.maxSceneWords || 36, minW = lim.minWords || 95, maxW = lim.maxWords || 185;
  const minScenes = vcfg.minScenes || 5, maxScenes = vcfg.maxScenes || 8;
  let total = 0;
  d.scenes.forEach((sc, i) => {
    const n = words(sc.narration); total += n;
    setCounter('c-scene-w-' + i, n + ' words (' + minSW + '–' + maxSW + ')', n >= minSW && n <= maxSW ? 'ok' : 'bad');
    const ost = words(sc.onScreenText);
    setCounter('c-ost-' + i, ost + '/7 words', ost <= 7 ? '' : 'bad');
    setCounter('c-scene-' + i, 'speech ' + n + 'w', '');
  });
  setCounter('c-total', 'Total narration: ' + total + ' words (' + minW + '–' + maxW + ')', total >= minW && total <= maxW ? 'ok' : 'bad');
  setCounter('c-title', String(d.title || '').length + '/90 characters', String(d.title || '').length >= 5 ? '' : 'bad');
  const tags = String(d.tagsText || '').split(',').map((x) => x.trim()).filter(Boolean);
  const longTag = tags.some((t) => t.length > 30);
  setCounter('c-tags', tags.length + ' tags (3–15, max 30 chars each)', (tags.length >= 3 && tags.length <= 15 && !longTag) ? 'ok' : 'bad');
  setCounter('c-scenes', d.scenes.length + ' of ' + minScenes + '–' + maxScenes + ' scenes', d.scenes.length >= minScenes && d.scenes.length <= maxScenes ? '' : 'bad');
  const desc = String(d.description || '').toLowerCase();
  const aiChip = document.getElementById('c-ai-disc');
  if (aiChip) { const ok = desc.includes('made with ai tools'); aiChip.className = 'chip ' + (ok ? 'ok' : 'bad'); aiChip.textContent = ok ? '✓ AI disclosure' : '✗ AI disclosure line missing'; }
  const dis = document.getElementById('c-disclaimer');
  if (dis) { const ok = desc.includes('not medical, legal, or financial advice'); dis.className = 'chip ' + (ok ? 'ok' : 'bad'); dis.textContent = ok ? '✓ General information disclaimer' : '✗ Disclaimer line missing'; }
  updateDirtyUi();
}

async function refreshStudioLog() {
  if (!state.projectId) return;
  try {
    const pay = await api('/api/projects/' + encodeURIComponent(state.projectId));
    if (!state.dirty && state.project && pay.project.id === state.project.id) {
      state.project = pay.project; state.projectPayload = pay;
      const logEl = document.querySelector('#studio-progress .joblog');
      const active = (state.ov && state.ov.activeJobs || []).find((j) => j.projectId === state.projectId);
      if (active && document.getElementById('studio-progress')) {
        document.getElementById('studio-progress').innerHTML = progressHtml(active);
      } else if (logEl) {
        const logs = (pay.project.logs || []).slice(-14).join('\n');
        if (logs) logEl.textContent = logs;
      }
    }
  } catch (e) { /* ignore transient errors */ }
}

async function studioTick(ov) {
  const pid = state.projectId;
  if (!pid || state.view !== 'studio') return;
  const active = (ov.activeJobs || []).find((j) => j.projectId === pid);
  if (active) {
    const box = document.getElementById('studio-progress');
    if (box) { box.hidden = false; box.innerHTML = progressHtml(active); }
    if (!state.dirty && (!state._logTick || Date.now() - state._logTick > 3000)) { state._logTick = Date.now(); refreshStudioLog(); }
  }
  const sum = allProjects().find((p) => p.id === pid);
  const sig = sum ? sigOf(sum) : 'gone';
  if (sig !== state.studioSig && !state.saving) {
    const editorFocused = document.activeElement && document.activeElement.closest && document.activeElement.closest('.editor-card');
    if (!state.dirty && !state.postsDirty && !editorFocused) { loadProject(pid).catch((e) => toast(e.message, true)); }
    else if (state.dirty || state.postsDirty) {
      state.studioNotice = 'A background task updated this project. Save or discard your edits, then reload.';
      const n = document.getElementById('studio-notice');
      if (n) { n.hidden = false; n.firstChild.textContent = state.studioNotice + ' '; }
    }
  }
}

/* ------------------------------------------------------------------ schedule */
function scheduleSigOf(ov) {
  ov = ov || state.ov || {};
  const projects = ov.projects || [];
  const yt = (ov.health && ov.health.youtube) || {};
  const active = (ov.activeJobs || []).filter((j) => j.kind === 'upload' || j.kind === 'connect');
  const rows = projects
    .filter((p) => ['approved', 'scheduled', 'uploaded', 'published', 'ready_for_review'].includes(p.status) || (p.youtube && p.youtube.videoId))
    .map((p) => {
      const y = p.youtube || {};
      const e = p.error || {};
      return [p.id, p.title, p.status, p.updatedAt, p.duration || '', p.version || 1, p.category || '',
        y.videoId || '', y.privacy || '', y.publishAt || '', y.uploadedAt || '', y.url || '',
        e.at || '', e.message || ''].join('~');
    }).join(',');
  const errs = Object.keys(state.uploadError || {}).sort().map((k) => k + '=' + state.uploadError[k]).join(';');
  const jobs = active.map((j) => (j.projectId || '') + '~' + j.kind + '~' + j.id).sort().join(',');
  return [rows, jobs, errs, state.connectError || '', yt.connected ? 1 : 0, yt.clientSecret ? 1 : 0, yt.libraries ? 1 : 0].join('|');
}

async function renderSchedule() {
  const el = $('#view-schedule');
  if (!state.ov) { el.innerHTML = '<div class="empty">Loading…</div>'; return; }
  if (!state.configData) { try { state.configData = await api('/api/config'); } catch (e) { /* keep going */ } }
  const projects = state.ov.projects || [];
  const yt = (state.ov.health && state.ov.health.youtube) || {};
  const hasYt = (p) => Boolean(p.youtube && p.youtube.videoId);
  const approved = projects.filter((p) => p.status === 'approved' && !hasYt(p));
  const onYt = projects.filter((p) => hasYt(p) || ['scheduled', 'uploaded', 'published'].includes(p.status));
  const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || 'local time';
  const defPrivacy = (state.configData && state.configData.config.upload && state.configData.config.upload.privacy) || 'private';
  const active = (state.ov.activeJobs || []).filter((j) => j.kind === 'upload' || j.kind === 'connect');
  /* Keep the privacy and publish-time choices the owner already made. */
  const keep = {};
  $$('.up-row', el).forEach((row) => {
    const pr = row.querySelector('.up-privacy');
    const wh = row.querySelector('.up-when');
    keep[row.dataset.pid] = { privacy: pr ? pr.value : '', when: wh ? wh.value : '' };
  });

  el.innerHTML = `
    <div class="card yt-card" style="margin-bottom:16px">
      <div class="stack" style="gap:10px">
        <div class="spread"><h3 style="margin:0">YouTube connection</h3><span class="chip ${yt.connected ? 'ok' : (yt.clientSecret ? 'warn' : 'warn')}">${yt.connected ? 'Connected' : yt.clientSecret ? 'Client file found, needs sign-in' : 'Not set up'}</span></div>
        <p class="hint">Uploads use the official YouTube Data API v3 with your channel's permission. A scheduled upload is sent as private with a publish time; YouTube makes it public at that time. Each upload is marked as containing realistic AI-made content (containsSyntheticMedia), and the description also says so.</p>
        ${yt.connected ? '<div class="alert ok">YouTube is connected. Choose a video below to upload or schedule it.</div>'
          : `<ol class="steps-list">
              <li>In Google Cloud Console, create a project and enable <strong>YouTube Data API v3</strong>.</li>
              <li>Configure the OAuth consent screen (External) and add your channel's Google account as a test user.</li>
              <li>Create an OAuth client ID of type <strong>Desktop app</strong>, download the JSON, and save it as <span class="mono">keys/youtube-client.json</span>.</li>
              <li>Click <strong>Connect YouTube</strong> and sign in with the channel's Google account in the browser window that opens.</li>
            </ol>
            ${!yt.libraries ? '<div class="alert error">The Google API libraries are missing from youtube/.venv.</div>' : ''}`}
        ${state.connectError ? `<div class="alert error"><strong>Could not connect.</strong> ${linkify(state.connectError)}</div>` : ''}
        <div class="row">
          ${yt.connected ? '' : `<button class="btn primary" data-action="youtube-connect" ${active.some((j) => j.kind === 'connect') ? 'disabled' : ''}>Connect YouTube</button>`}
          ${yt.connected ? '<span class="hint">Sign-in is saved locally in token files that are never committed.</span>' : ''}
        </div>
      </div>
      <div class="stack" style="gap:8px">
        <h4>Good to know</h4>
        <ul class="steps-list">
          <li><strong>Quota:</strong> uploads use their own daily bucket: default 100 uploads per day per Google Cloud project, 100 per minute.</li>
          <li><strong>API disabled error:</strong> if an upload says YouTube Data API v3 is turned off, open the link in the error and click <strong>Enable</strong>. Wait 2 minutes, then upload again. No need to reconnect.</li>
          <li><strong>New API projects:</strong> until your project passes YouTube's API audit, API uploads may stay private. You can still publish from YouTube Studio.</li>
          <li><strong>Approval first:</strong> only videos you approved in Studio appear here.</li>
          <li><strong>Publish time:</strong> uses your browser's time zone (${esc(tz)}) and is converted to UTC for YouTube.</li>
          <li><strong>No connection?</strong> Download the MP4 from Studio and upload it by hand, then mark the project as uploaded… or connect later.</li>
        </ul>
      </div>
    </div>

    <div id="schedule-progress" class="stack" style="margin-bottom:16px" ${active.length ? '' : 'hidden'}>
      ${active.map((j) => `<div class="progress-card">${progressHtml(j)}</div>`).join('')}
    </div>

    <div class="card" style="margin-bottom:16px">
      <h3>Approved, ready to upload (${approved.length})</h3>
      ${approved.length ? approved.map((p) => {
        const running = active.find((j) => j.projectId === p.id);
        const rawErr = state.uploadError[p.id] || (p.error && p.error.stage === 'upload' ? p.error.message : '');
        const err = yt.connected && /not connected|Connect YouTube/i.test(rawErr) ? '' : rawErr;
        return `<div class="up-row" data-pid="${esc(p.id)}">
          <div><strong>${esc(p.title)}</strong><div class="hint">${p.duration ? p.duration.toFixed(1) + ' seconds · ' : ''}version ${p.version || 1} · approved ${esc(fmtRelative(p.updatedAt))} · ${esc(catShort(p.category))}</div></div>
          ${err ? `<div class="alert error"><strong>Upload did not finish.</strong> ${linkify(err)}</div>` : ''}
          ${running ? `<div class="progress-card">${progressHtml(running)}</div>` : ''}
          <div class="up-controls">
            <label class="field"><span>Privacy</span>
              <select class="up-privacy">
                <option value="private" ${defPrivacy === 'private' ? 'selected' : ''}>Private (only you)</option>
                <option value="unlisted" ${defPrivacy === 'unlisted' ? 'selected' : ''}>Unlisted (link only)</option>
                <option value="public" ${defPrivacy === 'public' ? 'selected' : ''}>Public</option>
              </select>
            </label>
            <label class="field"><span>Publish time <em>— optional, your local time</em></span>
              <input type="datetime-local" class="up-when"></label>
            <button class="btn primary" data-action="upload" data-pid="${esc(p.id)}" ${running ? 'disabled' : ''}>${running ? 'Uploading…' : 'Upload to YouTube'}</button>
            <button class="btn ghost small" data-action="unschedule" data-pid="${esc(p.id)}" ${running ? 'disabled' : ''} title="Take this video off the upload list. It goes back to Studio for review.">Remove from schedule</button>
            <button class="btn ghost small" data-action="open-project" data-pid="${esc(p.id)}">Open in Studio</button>
          </div>
          <p class="hint">Leave the publish time empty to upload with the privacy you chose. With a publish time, the video uploads as private and YouTube publishes it automatically at that moment.</p>
        </div>`;
      }).join('') : `<div class="empty"><p>No approved videos are waiting. Approve a video in Studio and it will show up here.</p></div>`}
    </div>

    <div class="card">
      <h3>Uploaded and scheduled (${onYt.length})</h3>
      ${onYt.length ? onYt.map((p) => {
        const yt = p.youtube || {};
        const when = yt.publishAt ? 'publishes ' + fmtLocal(yt.publishAt) : (yt.uploadedAt ? 'uploaded ' + fmtLocal(yt.uploadedAt) : '');
        const newer = ['uploaded', 'scheduled', 'published'].includes(p.status) ? '' : ' · newer local version ' + esc(String(p.statusLabel || p.status || '').toLowerCase());
        return `<div class="yt-item">
          <div class="grow"><strong>${esc(p.title)}</strong><div class="hint">${esc(catShort(p.category))} · ${esc(when)} · privacy ${esc(yt.privacy || '')}${yt.videoId ? ' · id ' + esc(yt.videoId) : ''}${newer}</div></div>
          ${badge(p.status, p.statusLabel)}
          ${yt.url ? `<a class="btn small primary" href="${esc(yt.url)}" target="_blank" rel="noopener">Open on YouTube</a>` : ''}
          <button class="btn small ghost" data-action="open-project" data-pid="${esc(p.id)}">Open in Studio</button>
        </div>`;
      }).join('') : '<div class="empty"><p>Nothing uploaded yet. Connected uploads and scheduled videos appear here with their YouTube links.</p></div>'}
    </div>`;

  $$('.up-row', el).forEach((row) => {
    const k = keep[row.dataset.pid];
    if (!k) return;
    const pr = row.querySelector('.up-privacy');
    if (pr && k.privacy) pr.value = k.privacy;
    const wh = row.querySelector('.up-when');
    if (wh && k.when) wh.value = k.when;
  });
  state.scheduleSig = scheduleSigOf(state.ov);
  const sel = $('#studio-filter');
  if (sel) sel.value = state.filter;
}

function scheduleTick(ov) {
  const active = (ov.activeJobs || []).filter((j) => j.kind === 'upload' || j.kind === 'connect');
  const box = document.getElementById('schedule-progress');
  if (box) {
    const html = active.map((j) => `<div class="progress-card">${progressHtml(j)}</div>`).join('');
    if (box.hidden !== !active.length) box.hidden = active.length === 0;
    if (box.innerHTML !== html) box.innerHTML = html;
  }
  for (const j of active) {
    if (!j.projectId) continue;
    const row = $$('.up-row').find((r) => r.dataset.pid === j.projectId);
    const card = row ? row.querySelector('.progress-card') : null;
    if (!card) continue;
    const html = progressHtml(j);
    if (card.innerHTML !== html) card.innerHTML = html;
  }
  const sig = scheduleSigOf(ov);
  if (state.scheduleSig === sig) return;
  const view = document.getElementById('view-schedule');
  const sel = window.getSelection ? window.getSelection() : null;
  if (sel && !sel.isCollapsed && sel.anchorNode && view && view.contains(sel.anchorNode)) return;
  renderSchedule();
}

/* ------------------------------------------------------------------ settings */
async function loadSettings() {
  try { state.configData = await api('/api/config'); } catch (e) { $('#view-settings').innerHTML = `<div class="alert error">${esc(e.message)}</div>`; return; }
  renderSettings();
}

function renderSettings() {
  const el = $('#view-settings');
  const data = state.configData;
  if (!data) { el.innerHTML = '<div class="empty">Loading…</div>'; return; }
  const c = data.config || {};
  const ch = c.channel || {}, ai = c.ai || {}, ol = ai.ollama || {}, voice = c.voice || {}, video = c.video || {}, up = c.upload || {}, models = c.models || {};
  const health = data.health || {};
  const healthRefreshed = state.ov && state.ov.health ? state.ov.health : health;
  const hai = healthRefreshed.ai || health.ai || {};
  const hyt = healthRefreshed.youtube || {};
  const connecting = ((state.ov && state.ov.activeJobs) || []).some((j) => j.kind === 'connect');
  const ytc = ytConnectInfo(hyt, connecting);
  state.settingsYtSig = [hyt.connected, hyt.clientSecret, hyt.libraries, connecting, state.connectError].join('|');
  const pr = video.presenter || {};
  const wmCfg = video.watermark || {};
  const wmFiles = data.watermarkFiles || [];
  const wmImage = wmCfg.image || '';
  const wmShapeCfg = WM_SHAPE_CHOICES.some(([v]) => v === wmCfg.shape) ? wmCfg.shape : 'original';
  const wmSizeCfg = ['small', 'medium', 'large'].includes(wmCfg.size) ? wmCfg.size : 'medium';
  const wmTCfg = Number(wmCfg.transparency != null ? wmCfg.transparency : 0.25);
  const pfiles = data.presenterFiles || {};
  const onDiskPhotos = pfiles.photos || [];
  const onDiskClips = pfiles.clips || [];
  const presPhotoOpts = onDiskPhotos.slice();
  if (pr.photo && !presPhotoOpts.includes(pr.photo)) presPhotoOpts.push(pr.photo);
  const presClipOpts = onDiskClips.slice();
  if (pr.clip && !presClipOpts.includes(pr.clip)) presClipOpts.push(pr.clip);
  const presOpt = (list, cur, onDisk, emptyText) => {
    if (!list.length) return `<option value="">${esc(emptyText)}</option>`;
    return list.map((f) => `<option value="${esc(f)}" ${f === cur ? 'selected' : ''}>${esc(f)}${onDisk.includes(f) ? '' : ' (not found in youtube/presenter)'}</option>`).join('');
  };
  const presFileNote = (cur) => cur ? 'Current file: ' + cur : 'No file uploaded yet';

  el.innerHTML = `
    <form id="settings-form" class="stack" onsubmit="return false">
      <div class="settings-grid">
        <div class="settings-col">
        <div class="card stack">
          <h3>Channel</h3>
          <label class="field"><span>Channel name</span><input type="text" id="s-ch-name" maxlength="60" value="${esc(ch.name)}"></label>
          <label class="field"><span>Tagline</span><input type="text" id="s-ch-tagline" maxlength="120" value="${esc(ch.tagline)}"></label>
          <label class="field"><span>Website <em>— shown on the outro card</em></span><input type="text" id="s-ch-site" maxlength="200" value="${esc(ch.siteUrl)}"></label>
          <label class="field"><span>Channel handle <em>— optional, for your records</em></span><input type="text" id="s-ch-handle" maxlength="80" placeholder="@yourchannel" value="${esc(ch.handle)}"></label>
        </div>

        <div class="card stack">
          <h3>AI writer</h3>
          <label class="field"><span>Provider</span>
            <select id="s-ai-provider">
              <option value="auto" ${ai.provider === 'auto' ? 'selected' : ''}>Automatic (Gemini if a key exists, else Ollama)</option>
              <option value="gemini" ${ai.provider === 'gemini' ? 'selected' : ''}>Google Gemini only (free tier)</option>
              <option value="ollama" ${ai.provider === 'ollama' ? 'selected' : ''}>Ollama only (local, on this computer)</option>
            </select>
          </label>
          <div class="alert ${hai.active ? 'ok' : 'warn'}" id="s-ai-alert">${hai.active === 'gemini' ? '<strong>Gemini is ready.</strong> A key was found. The model list is tried in order until one answers.' : hai.active === 'ollama' ? '<strong>Ollama is ready.</strong> Local model: ' + esc(ol.model || '') : '<strong>No AI service is active right now.</strong> Scripts will use the built-in template draft. ' + esc(geminiFix(hai))}</div>
          <label class="field"><span>Gemini API key status</span><input type="text" value="${(hai.gemini && hai.gemini.keyPresent) ? 'Key found (' + esc((hai.gemini.keyFile) || '') + ')' : 'Not found — save a free key in ' + esc((hai.gemini && hai.gemini.keyFile) || 'keys/gemini-key.txt')}" disabled></label>
          <p class="hint">The key is read from <span class="mono">keys/gemini-key.txt</span> or the <span class="mono">GEMINI_API_KEY</span> environment variable. It never appears on this page and is never committed.</p>
          <div class="form-grid">
            <label class="field"><span>Ollama URL</span><input type="text" id="s-ol-url" value="${esc(ol.url || 'http://127.0.0.1:11434')}"></label>
            <label class="field"><span>Ollama model <em>— ${(hai.ollama && hai.ollama.ok) ? 'Ollama is running' : 'Ollama is not answering'}</em></span><input type="text" id="s-ol-model" value="${esc(ol.model || 'qwen2.5:7b')}"></label>
          </div>
          <div class="form-grid">
            <label class="field"><span>Gemini models for scripts <em>— in order tried</em></span><input type="text" id="s-models-script" value="${esc((models.script || []).join(', '))}"></label>
            <label class="field"><span>Gemini models for ideas and research</span><input type="text" id="s-models-research" value="${esc((models.research || []).join(', '))}"></label>
          </div>
        </div>

        <div class="card stack">
          <h3>Voice</h3>
          <div class="form-grid">
            <label class="field"><span>Speed <em>— e.g. -4%</em></span><input type="text" id="s-voice-rate" value="${esc(voice.rate || '-4%')}"></label>
            <label class="field"><span>Pitch <em>— e.g. -2Hz</em></span><input type="text" id="s-voice-pitch" value="${esc(voice.pitch || '-2Hz')}"></label>
          </div>
          <p class="hint">Pick the voice for each video at the top of Studio: choose <strong>Female voice</strong> or <strong>Male voice</strong>, then the narration voice. Speed and pitch apply to every video.</p>
          <p class="hint">edge-tts needs internet access. It has no API key and no cost, but it is a Microsoft online service, not an offline model.</p>
        </div>

        <div class="card stack">
          <h3 style="margin-bottom:0">Presenter files</h3>
          <div class="form-grid">
            <label class="field"><span>Presenter photo</span>
              <select id="s-pres-photo">${presOpt(presPhotoOpts, pr.photo || '', onDiskPhotos, 'No photo uploaded yet')}</select></label>
            <div class="field"><span>Upload presenter photo</span>
              <span class="file-pick">
                <label class="btn ghost small file-btn">Choose file<input type="file" id="s-pres-photo-upload" accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp" /></label>
                <span class="hint" id="s-pres-photo-status">${esc(presFileNote(pr.photo))}</span>
              </span></div>
            <label class="field"><span>Talking clip</span>
              <select id="s-pres-clip">${presOpt(presClipOpts, pr.clip || '', onDiskClips, 'No clip uploaded yet')}</select></label>
            <div class="field"><span>Upload talking clip</span>
              <span class="file-pick">
                <label class="btn ghost small file-btn">Choose file<input type="file" id="s-pres-clip-upload" accept=".mp4,.mov,.m4v,.webm,video/mp4,video/quicktime,video/webm" /></label>
                <span class="hint" id="s-pres-clip-status">${esc(presFileNote(pr.clip))}</span>
              </span></div>
          </div>
          <p class="hint">Upload a clear, front-facing photo (JPG, PNG, WebP) and a talking clip (MP4, MOV, M4V, WebM) here. Files are saved in <span class="mono">youtube/presenter/</span> on this computer and are never committed. In Studio, pick who speaks (<strong>Narrator</strong>: AI voice or My voice) and who is on screen (<strong>Presenter</strong>: scene images, my photo, or my talking clip). The talking clip is also the voice sample for Narrator: My voice. My photo gets a slow zoom and gentle sway. Make the clip outside the studio from the project's <span class="mono">narration.mp3</span> and your photo, for example with SadTalker on Google Colab or a web talking-photo tool. This laptop cannot make a talking clip by itself.</p>
        </div>
        </div>

        <div class="settings-col">
        <div class="card stack">
          <div class="spread"><h3 style="margin:0">YouTube connection</h3><span class="chip ${ytc.chip.cls}" id="s-yt-chip">${esc(ytc.chip.text)}</span></div>
          <p class="hint" id="s-yt-note">${esc(ytc.note)}</p>
          <div class="alert ok" id="s-yt-ok" ${ytc.connected ? '' : 'hidden'}>Signed in. Open Schedule to upload or schedule your approved videos.</div>
          <div class="alert error" id="s-yt-error" ${state.connectError ? '' : 'hidden'}>${state.connectError ? '<strong>Could not connect.</strong> ' + linkify(state.connectError) : ''}</div>
          <div class="row">
            <button class="btn ${ytc.btnCls}" id="s-yt-connect" data-action="youtube-connect" type="button" ${ytc.btnDisabled ? 'disabled' : ''} ${ytc.connected ? 'hidden' : ''}>${ytc.btn}</button>
            <button class="btn ghost small" data-view="schedule" type="button">Open Schedule</button>
          </div>
        </div>

        <div class="card stack">
          <h3>Video and images</h3>
          <label class="field"><span>Image style <em>— added to every scene image prompt</em></span><textarea id="s-v-style" rows="3" maxlength="400">${esc(video.imageStyle || '')}</textarea></label>
          <div class="form-grid">
            <label class="field"><span>Music volume <em>— 0 to 0.5 under the voice</em></span><input type="number" id="s-v-vol" step="0.01" min="0" max="0.5" value="${esc(video.musicVolume != null ? video.musicVolume : 0.1)}"></label>
            <label class="field"><span>Pause after each scene <em>— seconds</em></span><input type="number" id="s-v-pause" step="0.05" min="0" max="2" value="${esc(video.scenePause != null ? video.scenePause : 0.35)}"></label>
            <label class="field"><span>Outro length <em>— seconds</em></span><input type="number" id="s-v-outro-sec" step="0.5" min="1" max="8" value="${esc(video.outroSeconds != null ? video.outroSeconds : 3)}"></label>
          </div>
          <label class="check"><input type="checkbox" id="s-v-outro" ${video.outro !== false ? 'checked' : ''}><span>Add the Illinois Help Network outro card at the end</span></label>
          <p class="hint">Background music uses the free built-in loops with four tones: Calm, Hopeful, Warm, and Light. Turn background music on or off and pick its tone for each video at the top of Studio (Video).</p>
          <div class="form-grid">
            <label class="field"><span>Watermark image</span>
              <select id="s-wm-image"><option value="">Channel-name pill (default)</option>${wmFiles.map((f) => `<option value="${esc(f)}" ${wmImage === f ? 'selected' : ''}>${esc(f)}</option>`).join('')}</select></label>
            <div class="field"><span>Upload watermark image</span>
              <span class="file-pick">
                <label class="btn ghost small file-btn">Choose file<input type="file" id="s-wm-upload" accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp" /></label>
                <span class="hint" id="s-wm-status">${esc(wmImage ? 'Current file: ' + wmImage : 'Using the channel-name pill')}</span>
              </span></div>
            <label class="field"><span>Watermark image shape</span>
              <select id="s-wm-shape"${wmImage ? '' : ' disabled'}>${wmShapeOptions(wmShapeCfg)}</select></label>
            <div class="field"><span>Watermark preview</span><img id="s-wm-preview" class="wm-preview" src="${esc(wmPreviewSrc(wmImage, wmShapeCfg, wmSizeCfg, wmTCfg, 0.5))}" alt="Watermark preview"></div>
          </div>
          <p class="hint">Turn the watermark on or off for each video at the top of Studio (Video): pick its placement, size, shape, and transparency there. Pick a PNG, JPG, or WebP watermark image here (transparent PNG works best), or keep the channel-name pill. Your upload replaces the pill when the watermark is on. Shape trims your image to fit (Square or Circle) and never stretches it.</p>
          <p class="hint">Pick the orientation and size for each video at the top of Studio (Format): Vertical 1080×1920 (9:16, Shorts), Horizontal 1920×1080 (16:9), or Square 1080×1080 (1:1). The free image service returns about 720×1280 images (or the matching shape for the video) that are upscaled to the chosen size, and its small corner mark is cropped off.</p>
        </div>

        <div class="card stack">
          <h3>Upload defaults</h3>
          <label class="field"><span>Default privacy</span>
            <select id="s-up-privacy">
              <option value="private" ${up.privacy === 'private' ? 'selected' : ''}>Private (recommended while you review)</option>
              <option value="unlisted" ${up.privacy === 'unlisted' ? 'selected' : ''}>Unlisted</option>
              <option value="public" ${up.privacy === 'public' ? 'selected' : ''}>Public</option>
            </select>
          </label>
          <div class="form-grid">
            <label class="field"><span>YouTube category id <em>— 22 is People and Blogs</em></span><input type="text" id="s-up-cat" maxlength="4" value="${esc(up.categoryId || '22')}"></label>
            <label class="field"><span>Default tags <em>— comma separated</em></span><input type="text" id="s-up-tags" value="${esc((up.defaultTags || []).join(', '))}"></label>
          </div>
          <p class="hint">Titles must be 90 characters or fewer and descriptions must include the website link, the AI disclosure line, and the general-information line. Content checks enforce these before rendering, and the upload step adds the website link if it is missing.</p>
        </div>
        </div>

        <div class="card stack wide">
          <div class="spread">
            <h3 style="margin:0">Save settings</h3>
            <div class="save-bar">
              <button class="btn primary" data-action="save-settings" type="button">Save settings</button>
              <button class="btn ghost" data-action="reload-settings" type="button">Discard changes</button>
            </div>
          </div>
          <p class="hint">Changes apply to the next script, idea generation, narration, or production run. Existing projects keep the script they already have.</p>
        </div>
      </div>
    </form>

    <div class="card" style="margin-top:16px">
      <h3>Services and requirements</h3>
      <table class="svc-table">
        ${serviceRows(healthRefreshed).map((r) => `<tr>
          <td><strong><span class="dot ${r.cls}" style="display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:7px;background:${r.cls === 'ok' ? '#2E9A6D' : r.cls === 'bad' ? '#A63A2E' : '#E39A3B'}"></span>${esc(r.name)}</strong><span class="chip ${r.cls === 'ok' ? 'ok' : 'warn'}" style="margin-left:6px">${esc(r.label)}</span></td>
          <td>${esc(r.detail)}${r.fix ? `<div class="fix">${esc(r.fix)}</div>` : ''}</td>
        </tr>`).join('')}
      </table>
    </div>

    <div class="card" style="margin-top:16px">
      <h3>Checked help resources</h3>
      <p class="hint" style="margin-bottom:10px">Scripts may only mention these services, phone numbers, and links. Each was checked against its official site; update <span class="mono">youtube/resources.json</span> and its <span class="mono">lastChecked</span> date when you re-verify.</p>
      <div style="overflow-x:auto">
      <table class="res-table">
        <thead><tr><th>Service</th><th>How to reach it</th><th>Website</th><th>Checked</th></tr></thead>
        <tbody>
          ${(data.resources || []).map((r) => `<tr><td><strong>${esc(r.name)}</strong><div class="hint">${esc(r.note || '')}</div></td><td>${esc((r.how || []).join('; '))}</td><td><a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(String(r.url || '').replace(/^https?:\/\//, ''))}</a></td><td>${esc(r.lastChecked || '')}</td></tr>`).join('')}
        </tbody>
      </table>
      </div>
    </div>`;
}

/* ------------------------------------------------------------------ actions */
async function quickNew(customTopicId) {
  try {
    const body = customTopicId ? { topicId: customTopicId } : {};
    const res = await api('/api/projects', { method: 'POST', body });
    state.projectId = res.project.id;
    try { localStorage.setItem('cares.projectId', state.projectId); } catch (e) { /* ignore */ }
    showView('studio');
    applyProjectPayload(res);
    setTimeout(refreshOverview, 400);
  } catch (e) { toast(e.message, true); }
}

async function generatePosts() {
  const p = state.project; if (!p || state.socialBusy) return;
  if (state.postsDirty && !confirm('Replace the current social posts with a new draft? Your edits to them will be lost.')) return;
  state.socialBusy = true; renderStudio();
  try {
    const pay = await api('/api/projects/' + encodeURIComponent(p.id) + '/social/generate', { method: 'POST', body: {} });
    state.socialBusy = false;
    state.projectPayload = pay; state.project = pay.project;
    state.studioSig = sigOf(pay.project);
    const base = basePostsFromPayload(pay);
    state.posts = clone(base); state.basePosts = clone(base); state.postsDirty = false;
    renderStudio();
    const soc = pay.project.social || {};
    toast(soc.source === 'ai' ? 'Social posts drafted with AI.' : 'Social posts drafted with the built-in template.', soc.source !== 'ai');
    refreshOverview();
  } catch (e) { state.socialBusy = false; renderStudio(); toast(e.message, true); }
}

async function savePosts() {
  const p = state.project; if (!p || state.saving) return null;
  state.saving = true; updatePostCounters();
  try {
    const pay = await api('/api/projects/' + encodeURIComponent(p.id) + '/social', { method: 'POST', body: { posts: state.posts } });
    state.saving = false;
    state.projectPayload = pay; state.project = pay.project;
    state.studioSig = sigOf(pay.project);
    const base = basePostsFromPayload(pay);
    state.posts = clone(base); state.basePosts = clone(base); state.postsDirty = false;
    renderStudio();
    const errs = (pay.project.social || {}).validationErrors || [];
    toast(errs.length ? 'Posts saved. ' + errs.length + ' check(s) to fix.' : 'Posts saved.', errs.length > 0);
    refreshOverview();
    return pay;
  } catch (e) { state.saving = false; updatePostCounters(); toast(e.message, true); return null; }
}

async function draftDescription() {
  const p = state.project; if (!p || state.descBusy) return;
  if ((state.dirty || state.postsDirty) && !confirm('Draft a new YouTube description? Your unsaved script or post edits will be replaced.')) return;
  state.descBusy = true; renderStudio();
  try {
    const pay = await api('/api/projects/' + encodeURIComponent(p.id) + '/description', { method: 'POST', body: {} });
    state.descBusy = false;
    const logs = pay.project.logs || [];
    const last = String(logs[logs.length - 1] || '');
    applyProjectPayload(pay);
    toast('YouTube description drafted.' + (/template description/i.test(last) ? ' Used the built-in template (no AI active).' : ''), /template description/i.test(last));
    refreshOverview();
  } catch (e) { state.descBusy = false; renderStudio(); toast(e.message, true); }
}

async function copyPost(platformId) {
  const text = String((state.posts || {})[platformId] || '');
  if (!text) return;
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
      toast('Post copied. Paste it on the social site.');
      return;
    }
  } catch (e) { /* try the fallback below */ }
  const ta = document.getElementById('post-' + platformId);
  if (ta) {
    ta.focus(); ta.select();
    try { if (document.execCommand('copy')) { toast('Post copied. Paste it on the social site.'); return; } } catch (e2) { /* ignore */ }
  }
  toast('Could not copy automatically. Select the text and copy it by hand.', true);
}

let audioSaveQueue = Promise.resolve();
function saveAudio(patch) {
  const p = state.project; if (!p) return Promise.resolve();
  const pid = p.id;
  audioSaveQueue = audioSaveQueue.catch(() => {}).then(async () => {
    if (state.projectId !== pid) return;
    try {
      const pay = await api('/api/projects/' + encodeURIComponent(pid) + '/audio', { method: 'POST', body: patch });
      if (state.projectId !== pid) return;
      state.projectPayload = pay; state.project = pay.project;
      state.studioSig = sigOf(pay.project);
      if (!state.dirty) {
        const s = pay.project.script;
        state.baseDraft = s ? cleanDraft(draftFromScript(s)) : null;
        state.draft = s ? cleanDraft(draftFromScript(s)) : null;
      }
      renderStudio();
      const a = pay.audio || {};
      const tone = (pay.musicTones || []).find((t) => t.id === a.musicTone);
      const w = a.watermark || {};
      const orient = (pay.orientations || []).find((o) => o.id === a.orientation);
      toast('Video options saved: ' + (orient ? orient.label + ' ' + orient.width + '×' + orient.height + ', ' : '') + 'narration ' + (a.narration === false ? 'off' : 'on') + ', background music ' + (a.music ? 'on (' + (tone ? tone.label : a.musicTone) + ')' : 'off') + ', watermark ' + (w.enabled ? 'on (' + Math.round((w.transparency != null ? w.transparency : 0.25) * 100) + '% see-through)' : 'off') + '.');
      refreshOverview();
    } catch (e) { if (state.projectId === pid) toast(e.message, true); }
  });
  return audioSaveQueue;
}

async function saveScript() {
  if (!state.project || !state.draft || state.saving) return null;
  state.saving = true; updateDirtyUi();
  try {
    const pay = await api('/api/projects/' + encodeURIComponent(state.project.id) + '/script', { method: 'PUT', body: { script: scriptFromDraft(state.draft) } });
    state.saving = false;
    applyProjectPayload(pay, true);
    const errs = pay.validationErrors || [];
    toast(errs.length ? 'Saved. ' + errs.length + ' content check(s) still need a fix.' : 'Script saved. All content checks passed.', errs.length > 0);
    refreshOverview();
    return pay;
  } catch (e) {
    state.saving = false; updateDirtyUi();
    toast(e.message, true);
    return null;
  }
}

async function produce() {
  const p = state.project;
  if (!p) return;
  if (state.dirty) {
    const pay = await saveScript();
    if (!pay) return;
    if ((pay.validationErrors || []).length) { toast('Fix the content checks before producing the video.', true); return; }
  }
  await audioSaveQueue.catch(() => {});
  try {
    await api('/api/projects/' + encodeURIComponent(p.id) + '/produce', { method: 'POST', body: {} });
    const box = document.getElementById('studio-progress');
    if (box) { box.hidden = false; box.innerHTML = progressHtml({ kind: 'produce', percent: 1, message: 'Starting production', log: [] }); }
    refreshOverview();
  } catch (e) { toast(e.message, true); }
}

async function regenerate() {
  const p = state.project;
  if (!p) return;
  if ((p.script || state.postsDirty) && !confirm('Replace the current script with a new draft? Your unsaved script or post edits will be lost.')) return;
  try {
    await api('/api/projects/' + encodeURIComponent(p.id) + '/script/generate', { method: 'POST', body: {} });
    state.dirty = false;
    toast('Writing a new script draft…');
    await loadProject(p.id);
  } catch (e) { toast(e.message, true); }
}

async function retry(stage) {
  if (stage === 'upload') { showView('schedule'); loadView(); return; }
  if (stage === 'script') { regenerate(); return; }
  produce();
}

async function approve() {
  const p = state.project; if (!p) return;
  const noteEl = document.getElementById('review-note');
  try {
    const pay = await api('/api/projects/' + encodeURIComponent(p.id) + '/approve', { method: 'POST', body: { note: noteEl ? noteEl.value : '' } });
    applyProjectPayload(pay, true);
    toast('Approved. The video is now ready to upload or schedule.');
    refreshOverview();
  } catch (e) { toast(e.message, true); }
}

async function reject() {
  const p = state.project; if (!p) return;
  const noteEl = document.getElementById('review-note');
  const note = noteEl ? noteEl.value.trim() : '';
  if (!note) { toast('Write a short note that says what needs to change.', true); if (noteEl) noteEl.focus(); return; }
  try {
    const pay = await api('/api/projects/' + encodeURIComponent(p.id) + '/reject', { method: 'POST', body: { note } });
    applyProjectPayload(pay, true);
    toast('Video rejected and sent back with your note.');
    refreshOverview();
  } catch (e) { toast(e.message, true); }
}

async function unschedule(pid) {
  const p = allProjects().find((x) => x.id === pid);
  const msg = 'Remove "' + ((p && p.title) || 'this video') + '" from the schedule?\n\nIt goes back to Studio for review. It will not upload until you approve it again.';
  if (!confirm(msg)) return;
  try {
    await api('/api/projects/' + encodeURIComponent(pid) + '/reopen', { method: 'POST', body: {} });
    delete state.uploadError[pid];
    toast('Removed from the schedule. The project is back in Studio for review.');
    await refreshOverview();
    renderSchedule();
  } catch (e) { toast(e.message, true); }
}

async function reopen() {
  const p = state.project; if (!p) return;
  try {
    const pay = await api('/api/projects/' + encodeURIComponent(p.id) + '/reopen', { method: 'POST', body: {} });
    applyProjectPayload(pay, true);
    toast('Project reopened for editing.');
    refreshOverview();
  } catch (e) { toast(e.message, true); }
}

async function removeFromLibrary() {
  const p = state.project; if (!p) return;
  const msg = 'Move this project from the Projects list to the Library? ' +
    ((state.dirty || state.postsDirty) ? 'Unsaved edits will be lost. ' : '') +
    'The files stay on this computer.';
  if (!confirm(msg)) return;
  try {
    await api('/api/projects/' + encodeURIComponent(p.id) + '/library/remove', { method: 'POST', body: {} });
    state.projectId = ''; state.project = null; state.projectPayload = null; state.draft = null;
    state.dirty = false; state.postsDirty = false;
    try { localStorage.removeItem('cares.projectId'); } catch (e) { /* ignore */ }
    toast('Moved to the Library. The files are kept.');
    await refreshOverview();
    enterStudio();
  } catch (e) { toast(e.message, true); }
}

async function restoreToLibrary(pid) {
  const id = pid || (state.project && state.project.id);
  if (!id) return;
  try {
    await api('/api/projects/' + encodeURIComponent(id) + '/library/restore', { method: 'POST', body: {} });
    if (state.project && state.project.id === id) state.project.inLibrary = true;
    toast('Added back to the library.');
    await refreshOverview();
    renderStudio();
  } catch (e) { toast(e.message, true); }
}

async function deleteProject() {
  const p = state.project; if (!p) return;
  if (!confirm('Delete this project and its generated files from this computer? This cannot be undone. To keep the files and only hide the project, use Remove from projects instead.')) return;
  try {
    await api('/api/projects/' + encodeURIComponent(p.id) + '/delete', { method: 'POST', body: {} });
    state.projectId = ''; state.project = null; state.projectPayload = null; state.draft = null;
    try { localStorage.removeItem('cares.projectId'); } catch (e) { /* ignore */ }
    toast('Project deleted.');
    await refreshOverview();
    enterStudio();
  } catch (e) { toast(e.message, true); }
}

function addScene() {
  const d = state.draft; if (!d) return;
  const maxScenes = (state.projectPayload.video || {}).maxScenes || 8;
  if (d.scenes.length >= maxScenes) { toast('This format allows at most ' + maxScenes + ' scenes.', true); return; }
  d.scenes.push({ narration: '', onScreenText: '', imagePrompt: '' });
  markDirtyAndRender();
}

function removeScene(i) {
  const d = state.draft; if (!d) return;
  const minScenes = (state.projectPayload.video || {}).minScenes || 5;
  if (d.scenes.length <= minScenes) { toast('This format needs at least ' + minScenes + ' scenes.', true); return; }
  const sc = d.scenes[i] || {};
  const snippet = short(String(sc.narration || '').replace(/\s+/g, ' ').trim(), 70);
  const msg = 'Remove scene ' + (i + 1) + '?' + (snippet ? '\n\n"' + snippet + '"' : '')
    + '\n\nThe scenes after it move up one number. Save the script to keep this change.';
  if (!confirm(msg)) return;
  d.scenes.splice(i, 1);
  markDirtyAndRender();
}

function markDirtyAndRender() {
  state.dirty = JSON.stringify(cleanDraft(state.draft)) !== JSON.stringify(state.baseDraft);
  const y = window.scrollY;
  renderStudio();
  window.scrollTo({ top: y });
}

async function useTopic(tid) {
  await quickNew(tid);
}

async function deleteTopic(tid, title) {
  if (!confirm('Delete the idea "' + (title || '') + '" from the queue?')) return;
  try {
    const res = await api('/api/topics/' + encodeURIComponent(tid) + '/delete', { method: 'POST', body: {} });
    state.topics = res.topics;
    renderIdeas();
    toast('Idea deleted.');
  } catch (e) { toast(e.message, true); }
}

async function addIdea() {
  const title = ($('#ni-title') || {}).value || '';
  const category = ($('#ni-cat') || {}).value || '';
  const points = ($('#ni-points') || {}).value || '';
  const resources = $$('#ni-res input:checked').map((el) => el.value);
  const tone = ($('#ni-tone') || {}).checked ? 'light' : '';
  try {
    const res = await api('/api/topics', { method: 'POST', body: { title, category, points, resources, tone } });
    state.topics = res.topics; state.addIdeaOpen = false; state.ideasNotice = 'Added "' + res.topic.title + '" to the queue.';
    renderIdeas();
    toast('Idea added to the queue.');
  } catch (e) { toast(e.message, true); }
}

async function generateIdeas() {
  const category = String(($('#idea-cat') || {}).value || state.ideasCategory || '').trim();
  const count = Number(($('#idea-count') || {}).value || state.ideaCount || 3);
  if (!category) { state.ideasError = 'Choose a category or type a word first.'; state.ideasNotice = ''; renderIdeas(); return; }
  state.ideasCategory = category; state.ideaCount = count;
  state.ideasError = ''; state.ideasNotice = ''; state.ideasBusy = true; state.ideasJob = { kind: 'ideas', percent: 2, message: 'Sending the request', log: [] };
  renderIdeas();
  try {
    const res = await api('/api/ideas', { method: 'POST', body: { category, count } });
    state.ideasJob = res.job; renderIdeas();
  } catch (e) {
    state.ideasBusy = false; state.ideasJob = null; state.ideasError = e.message; renderIdeas();
  }
}

async function addReference() {
  const input = $('#ref-url');
  const url = input ? input.value.trim() : '';
  state.refUrl = url;
  if (!url) { state.refError = 'Paste a YouTube channel link, video link, or @handle first.'; renderIdeas(); return; }
  state.refBusy = true; state.refError = ''; state.ideasNotice = '';
  renderIdeas();
  try {
    await api('/api/references', { method: 'POST', body: { url } });
    state.refBusy = false; state.refUrl = '';
    await loadIdeas();
    toast('Channel analyzed. Notes added below.');
  } catch (e) {
    state.refBusy = false; state.refError = e.message; renderIdeas();
  }
}

async function refCall(i, sub, body) {
  try {
    await api('/api/references/' + i + (sub ? '/' + sub : ''), { method: 'POST', body });
    await loadIdeas();
  } catch (e) { toast(e.message, true); }
}

async function connectYoutube() {
  try {
    state.connectError = '';
    const res = await api('/api/youtube/connect', { method: 'POST', body: {} });
    state.connectJobId = res.job && res.job.id;
    toast('A browser window will open for Google sign-in. Finish there, then come back.');
    refreshOverview();
  } catch (e) { state.connectError = e.message; renderSchedule(); if (state.view === 'settings') settingsYtTick(state.ov); }
}

function ytConnectInfo(yt, connecting) {
  const connected = !!yt.connected;
  const chip = connected ? { text: 'Connected', cls: 'ok' }
    : yt.clientSecret ? { text: 'Client file found, needs sign-in', cls: 'warn' }
      : { text: 'Not set up', cls: 'warn' };
  let note;
  if (connected) note = 'YouTube is connected. Open Schedule to upload or schedule your approved videos.';
  else if (!yt.libraries) note = 'The Google API libraries are missing from youtube/.venv.';
  else if (!yt.clientSecret) note = 'Save your Desktop app OAuth client as keys/youtube-client.json, then click Connect YouTube.';
  else note = 'Click Connect YouTube and sign in with the Google account that owns your channel. A browser window opens for the sign-in.';
  return { connected, chip, note, btn: connected ? 'Reconnect YouTube' : 'Connect YouTube', btnCls: connected ? 'ghost' : 'primary', btnDisabled: !!connecting };
}

function settingsYtTick(ov) {
  const view = document.getElementById('view-settings');
  if (!view) return;
  /* Never touch the Settings page while the owner is typing, pasting, or selecting text in it. */
  const activeEl = document.activeElement;
  if (activeEl && view.contains(activeEl) && /^(INPUT|TEXTAREA|SELECT)$/.test(activeEl.tagName)) return;
  const sel = window.getSelection ? window.getSelection() : null;
  if (sel && !sel.isCollapsed && sel.anchorNode && view.contains(sel.anchorNode)) return;
  const yt = (ov && ov.health && ov.health.youtube) || {};
  const connecting = ((ov && ov.activeJobs) || []).some((j) => j.kind === 'connect');
  const sig = [yt.connected, yt.clientSecret, yt.libraries, connecting, state.connectError].join('|');
  if (state.settingsYtSig === sig) return;
  const chip = document.getElementById('s-yt-chip');
  if (!chip) return;
  state.settingsYtSig = sig;
  const c = ytConnectInfo(yt, connecting);
  if (chip.textContent !== c.chip.text) chip.textContent = c.chip.text;
  chip.className = 'chip ' + c.chip.cls;
  const note = document.getElementById('s-yt-note');
  if (note && note.textContent !== c.note) note.textContent = c.note;
  const ok = document.getElementById('s-yt-ok');
  if (ok && ok.hidden !== !c.connected) ok.hidden = !c.connected;
  const err = document.getElementById('s-yt-error');
  if (err) {
    const errHtml = state.connectError ? '<strong>Could not connect.</strong> ' + linkify(state.connectError) : '';
    if (err.hidden !== !state.connectError) err.hidden = !state.connectError;
    if (err.innerHTML !== errHtml) err.innerHTML = errHtml;
  }
  const btn = document.getElementById('s-yt-connect');
  if (btn) {
    const btnText = c.connected ? 'Connect YouTube' : c.btn;
    if (btn.textContent !== btnText) btn.textContent = btnText;
    btn.className = 'btn ' + c.btnCls;
    btn.disabled = c.btnDisabled;
    if (btn.hidden !== c.connected) btn.hidden = c.connected;
  }
  const aiAlert = document.getElementById('s-ai-alert');
  const ai = (ov && ov.health && ov.health.ai) || {};
  if (aiAlert) {
    const aiCls = 'alert ' + (ai.active ? 'ok' : 'warn');
    const aiHtml = ai.active === 'gemini' ? '<strong>Gemini is ready.</strong> A key was found. The model list is tried in order until one answers.'
      : ai.active === 'ollama' ? '<strong>Ollama is ready.</strong> Local model: ' + esc((ai.ollama && ai.ollama.model) || '') : '';
    if (aiAlert.className !== aiCls) aiAlert.className = aiCls;
    if (aiHtml && aiAlert.innerHTML !== aiHtml) aiAlert.innerHTML = aiHtml;
  }
}

async function uploadProject(pid) {
  const row = document.querySelector('.up-row[data-pid="' + (window.CSS && CSS.escape ? CSS.escape(pid) : pid) + '"]');
  const privacySel = row ? row.querySelector('.up-privacy') : null;
  const whenEl = row ? row.querySelector('.up-when') : null;
  const privacy = privacySel ? privacySel.value : 'private';
  let publishAt = '';
  if (whenEl && whenEl.value) {
    const d = new Date(whenEl.value);
    if (isNaN(d.getTime())) { toast('The publish time is not valid.', true); return; }
    if (d.getTime() <= Date.now() + 60000) { toast('Choose a publish time in the future.', true); return; }
    publishAt = d.toISOString().replace(/\.\d{3}Z$/, 'Z');
  }
  delete state.uploadError[pid];
  try {
    const res = await api('/api/projects/' + encodeURIComponent(pid) + '/upload', { method: 'POST', body: { privacy, publishAt } });
    state.uploadBusy[pid] = res.jobId;
    toast(publishAt ? 'Uploading. YouTube will publish it at the chosen time.' : 'Uploading to YouTube as ' + privacy + '…');
    renderSchedule();
    refreshOverview();
  } catch (e) {
    state.uploadError[pid] = e.message;
    renderSchedule();
    toast(e.message, true);
  }
}

async function uploadPresenterFile(kind, file, inputEl) {
  if (!file) return;
  if (file.size > 250 * 1024 * 1024) throw new Error('That file is too large. The limit is 250 MB.');
  const labels = { photo: 'Photo', clip: 'Talking clip', watermark: 'Watermark image' };
  const targets = { photo: 's-pres-photo', clip: 's-pres-clip', watermark: 's-wm-image' };
  toast('Uploading ' + file.name + '…');
  let res, data = null;
  try {
    res = await fetch('/api/presenter/upload?kind=' + kind + '&name=' + encodeURIComponent(file.name), {
      method: 'POST', headers: { 'Content-Type': file.type || 'application/octet-stream' }, body: file,
    });
  } catch (e) { throw new Error('Upload failed. The server did not answer. Try again.'); }
  try { data = await res.json(); } catch (e) { data = null; }
  if (!res.ok) throw new Error((data && data.error) || 'Upload failed.');
  const sel = document.getElementById(targets[kind]);
  if (sel) {
    if (!Array.from(sel.options).some((o) => o.value === data.name)) sel.add(new Option(data.name, data.name));
    sel.value = data.name;
  }
  if (inputEl) inputEl.value = '';
  const saved = await saveSettings(true);
  const sel2 = document.getElementById(targets[kind]);
  if (sel2) sel2.value = data.name;
  if (!saved) throw new Error(labels[kind] + ' uploaded, but settings were not saved. Click Save settings.');
  toast(labels[kind] + ' uploaded and selected: ' + data.name);
}

async function saveSettings(silent) {
  const v = (id) => { const el = document.getElementById(id); return el ? el.value : ''; };
  const outroEl = document.getElementById('s-v-outro');
  const patch = {
    channel: { name: v('s-ch-name'), tagline: v('s-ch-tagline'), siteUrl: v('s-ch-site'), handle: v('s-ch-handle') },
    ai: { provider: v('s-ai-provider'), ollama: { url: v('s-ol-url'), model: v('s-ol-model') } },
    models: { script: v('s-models-script'), research: v('s-models-research') },
    voice: { rate: v('s-voice-rate'), pitch: v('s-voice-pitch') },
    video: { imageStyle: v('s-v-style'), musicVolume: Number(v('s-v-vol')), scenePause: Number(v('s-v-pause')), outro: !!(outroEl && outroEl.checked), outroSeconds: Number(v('s-v-outro-sec')), presenter: { photo: v('s-pres-photo'), clip: v('s-pres-clip') }, watermark: { image: v('s-wm-image'), shape: v('s-wm-shape') } },
    upload: { privacy: v('s-up-privacy'), categoryId: v('s-up-cat'), defaultTags: v('s-up-tags') },
  };
  try {
    state.configData = await api('/api/config', { method: 'PUT', body: patch });
    renderSettings();
    if (!silent) toast('Settings saved.');
    refreshOverview();
    return true;
  } catch (e) { toast(e.message, true); return false; }
}

const ACTIONS = {
  'quick-new': () => quickNew(),
  'open-project': async (ds) => {
    const pid = ds.pid;
    if ((state.dirty || state.postsDirty) && pid !== state.projectId && !confirm('Discard unsaved changes to the current script or posts?')) return;
    showView('studio');
    try { await loadProject(pid); } catch (e) { toast(e.message, true); }
  },
  'go-stat': async (ds) => {
    if (ds.view === 'studio' && ds.filter) state.filter = ds.filter;
    await switchView(ds.view);
  },
  'select-project': async (ds) => {
    if (ds.pid === state.projectId) return;
    if ((state.dirty || state.postsDirty) && !confirm('Discard unsaved changes to the current script or posts?')) return;
    try { await loadProject(ds.pid); } catch (e) { toast(e.message, true); }
  },
  'save-script': () => saveScript(),
  'toggle-narration': () => { const a = (state.projectPayload && state.projectPayload.audio) || {}; return saveAudio({ narration: a.narration === false }); },
  'toggle-music': () => { const a = (state.projectPayload && state.projectPayload.audio) || {}; return saveAudio({ music: !a.music }); },
  'toggle-watermark': () => { const a = (state.projectPayload && state.projectPayload.audio) || {}; const w = a.watermark || {}; return saveAudio({ watermark: { enabled: !w.enabled } }); },
  'draft-posts': () => generatePosts(),
  'save-posts': () => savePosts(),
  'draft-description': () => draftDescription(),
  'copy-post': (ds) => copyPost(ds.platform),
  'produce': () => produce(),
  'regenerate': () => regenerate(),
  'retry': (ds) => retry(ds.stage),
  'approve': () => approve(),
  'reject': () => reject(),
  'reopen': () => reopen(),
  'unschedule': (ds) => unschedule(ds.pid),
  'delete-project': () => deleteProject(),
  'remove-from-library': () => removeFromLibrary(),
  'restore-to-library': (ds) => restoreToLibrary(ds.pid),
  'add-scene': () => addScene(),
  'remove-scene': (ds) => removeScene(Number(ds.i)),
  'force-reload': async () => { if (state.projectId) { try { await loadProject(state.projectId); } catch (e) { toast(e.message, true); } } },
  'filter-projects': () => {},
  'topic-filter': (ds) => { state.topicsFilter = ds.filter; renderIdeas(); },
  'topic-use': (ds) => useTopic(ds.topic),
  'topic-delete': (ds) => deleteTopic(ds.topic, ds.title),
  'add-idea': () => addIdea(),
  'ideas-generate': () => generateIdeas(),
  'ref-add': () => addReference(),
  'ref-delete': (ds) => refCall(Number(ds.i), 'delete', {}),
  'ref-save': (ds) => { const ta = document.querySelector('[data-ref-notes="' + ds.i + '"]'); refCall(Number(ds.i), '', { notes: ta ? ta.value : '' }).then(() => toast('Notes saved.')); },
  'ref-toggle': (ds) => refCall(Number(ds.i), '', { useForInspiration: ds.use !== '1' }),
  'upload': (ds) => uploadProject(ds.pid),
  'youtube-connect': () => connectYoutube(),
  'save-settings': () => saveSettings(),
  'reload-settings': () => loadSettings(),
};

/* ------------------------------------------------------------------ events + boot */
function bindEvents() {
  document.addEventListener('click', async (e) => {
    const nav = e.target.closest('[data-view]');
    if (nav) {
      if (state.view === 'studio' && (state.dirty || state.postsDirty) && nav.dataset.view !== 'studio' && !confirm('Leave Studio? Unsaved changes to the current script or posts will be lost.')) return;
      e.preventDefault();
      if (nav.dataset.view === 'studio' && nav.dataset.filter) state.filter = nav.dataset.filter;
      await switchView(nav.dataset.view);
      return;
    }
    const el = e.target.closest('[data-action]');
    if (!el) return;
    const fn = ACTIONS[el.dataset.action];
    if (!fn) return;
    e.preventDefault();
    try { await fn(el.dataset, el); } catch (err) { toast(err.message || String(err), true); }
  });

  document.addEventListener('input', (e) => {
    const el = e.target;
    if (!el || !el.dataset) return;
    if (el.id === 'idea-cat') { state.ideasCategory = el.value; return; }
    if (el.dataset.post && state.view === 'studio') {
      state.posts = state.posts || {};
      state.posts[el.dataset.post] = el.value;
      state.postsDirty = JSON.stringify(state.posts) !== JSON.stringify(state.basePosts);
      updatePostCounters();
      return;
    }
    if (!el.dataset.bind || state.view !== 'studio' || !state.draft) return;
    const parts = el.dataset.bind.split(':');
    if (parts[0] === 'script') {
      state.draft[parts[1]] = el.value;
    } else if (parts[0] === 'scene') {
      const sc = state.draft.scenes[Number(parts[1])];
      if (!sc) return;
      sc[parts[2]] = el.value;
      if (parts[2] === 'narration') {
        const titleEl = document.querySelector('.ws-title');
        /* keep the header title in sync only when the title field changes */
      }
    }
    state.dirty = JSON.stringify(cleanDraft(state.draft)) !== JSON.stringify(state.baseDraft);
    updateStudioCounters();
    if (parts[0] === 'script' && parts[1] === 'title') {
      const t = document.querySelector('.ws-title');
      if (t) t.textContent = el.value || 'Untitled';
    }
  });

  document.addEventListener('change', async (e) => {
    const el = e.target;
    if (!el) return;
    if (el.id === 'studio-filter') { state.filter = el.value; renderStudio(); return; }
    if (el.id === 'music-tone') {
      const a = (state.projectPayload && state.projectPayload.audio) || {};
      const patch = { musicTone: el.value };
      if (!a.music) patch.music = true;
      saveAudio(patch);
      return;
    }
    if (el.id === 'mobile-project') {
      if (el.value === state.projectId) return;
      if ((state.dirty || state.postsDirty) && !confirm('Discard unsaved changes to the current script or posts?')) { el.value = state.projectId; return; }
      try { await loadProject(el.value); } catch (err) { toast(err.message, true); }
      return;
    }
    if (el.id === 'studio-voice-gender') {
      const pay = state.projectPayload || {};
      const voices = pay.voices || [];
      const sel = document.getElementById('studio-voice-name');
      if (!sel) return;
      const pick = voices.filter((v) => !v.gender || v.gender === el.value);
      const short = (n) => String(n || '').replace(/^en-US-/, '').replace(/MultilingualNeural$/, '').replace(/Neural$/, '');
      sel.innerHTML = pick.map((v) => `<option value="${esc(v.name)}">${esc(short(v.name))}${v.note ? ' — ' + esc(v.note) : ''}</option>`).join('');
      const first = pick.find((v) => v.gender === el.value) || pick[0];
      if (first) saveAudio({ voice: first.name });
      return;
    }
    if (el.id === 'studio-orientation') { saveAudio({ orientation: el.value }); return; }
    if (el.id === 'studio-voice-name') { saveAudio({ voice: el.value }); return; }
    if (el.id === 'studio-presenter') { saveAudio({ presenter: el.value }); return; }
    if (el.id === 'studio-narrator') { saveAudio({ narrator: el.value }); return; }
    if (el.id === 'studio-wm-pos') { saveAudio({ watermark: { position: el.value } }); return; }
    if (el.id === 'studio-wm-size') { refreshStudioWmPreview(); saveAudio({ watermark: { size: el.value } }); return; }
    if (el.id === 'studio-wm-shape') { refreshStudioWmPreview(); saveAudio({ watermark: { shape: el.value } }); return; }
    if (el.id === 'studio-wm-trans') { refreshStudioWmPreview(); saveAudio({ watermark: { transparency: Number(el.value) } }); return; }
    if (el.id === 'script-tone') {
      const p = state.project; if (!p) return;
      try {
        const pay = await api('/api/projects/' + encodeURIComponent(p.id) + '/tone', { method: 'POST', body: { tone: el.value } });
        state.projectPayload = pay; state.project = pay.project;
        state.studioSig = sigOf(pay.project);
        toast(el.value === 'light' ? 'Script tone saved: gentle humor. Click Regenerate with AI to rewrite the script in this tone.' : 'Script tone saved: standard. Click Regenerate with AI to rewrite the script.');
        refreshOverview();
      } catch (err) { toast(err.message, true); renderStudio(); }
      return;
    }
    if (el.id === 's-pres-photo' || el.id === 's-pres-clip') {
      const st = document.getElementById(el.id + '-status');
      if (st) st.textContent = el.value ? 'Current file: ' + el.value : 'No file uploaded yet';
      return;
    }
    if (el.id === 's-wm-image') {
      const st = document.getElementById('s-wm-status');
      if (st) st.textContent = el.value ? 'Current file: ' + el.value : 'Using the channel-name pill';
      refreshSettingsWmPreview();
      return;
    }
    if (el.id === 's-wm-shape') { refreshSettingsWmPreview(); return; }
    if (el.id === 's-pres-photo-upload' || el.id === 's-pres-clip-upload' || el.id === 's-wm-upload') {
      const kind = el.id === 's-pres-photo-upload' ? 'photo' : el.id === 's-pres-clip-upload' ? 'clip' : 'watermark';
      try { await uploadPresenterFile(kind, el.files && el.files[0], el); }
      catch (err) { el.value = ''; toast(err.message || String(err), true); }
      return;
    }
    if (el.id === 'idea-cat') { state.ideasCategory = el.value; return; }
    if (el.id === 'idea-count') { state.ideaCount = Number(el.value) || 3; return; }
  });

  window.addEventListener('beforeunload', (e) => {
    if (state.dirty || state.postsDirty) { e.preventDefault(); e.returnValue = ''; }
  });
}

async function boot() {
  bindEvents();
  await refreshOverview();
  const hash = (location.hash || '').replace('#', '');
  await switchView(TITLES[hash] ? hash : 'overview');
  setInterval(() => {
    if (document.hidden) return;
    if (state.view === 'settings') {
      /* The Settings page only needs a slow status check unless a YouTube job is running. */
      const active = ((state.ov && state.ov.activeJobs) || []).length > 0;
      if (Date.now() - (state._pollAt || 0) < (active ? 2000 : 15000)) return;
    }
    state._pollAt = Date.now();
    refreshOverview(true);
  }, 2000);
}

document.addEventListener('DOMContentLoaded', boot);
