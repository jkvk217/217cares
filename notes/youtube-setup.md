# Illinois Help Network video studio (`youtube/`) — setup and rules

Updated 2026-12-21. The studio makes vertical short films for the Illinois Help Network YouTube
channel and uploads them through the official YouTube Data API. Most of it is free.

```
topic -> research (optional AI web search) -> script -> content checks -> voice
      -> scene images -> captions -> ffmpeg film + thumbnail -> owner approval -> YouTube
```

| Step | Tool | Cost |
| --- | --- | --- |
| Research, scripts, ideas, reference notes | Gemini API free tier (key optional); or local Ollama; or the built-in template draft with no AI at all | free |
| Voice | edge-tts (Microsoft Edge voices, no key), word timings for captions | free, no key |
| Images | Pollinations free endpoint, with a branded Pillow card as fallback | free, 1 image ~45 s per IP, small watermark |
| Captions, thumbnail, logo card | Pillow | free, local |
| Video | ffmpeg 9.1 (`youtube/bin/ffmpeg.exe` on Windows, preinstalled on GitHub runners) | free |
| Upload | YouTube Data API v3 (private, unlisted, public, or scheduled) | free, daily API quota per Google Cloud project |

## Start the studio

```
youtube\.venv\Scripts\python.exe youtube\server.py
```

Open http://127.0.0.1:8765 in a browser. The dashboard has: Overview, Ideas, Studio
(watch the preview, edit the script, approve or reject), Schedule (YouTube connection,
upload now or set a publish time), and Settings (channel, YouTube connection, voice, AI, music).

The same steps work from the command line (useful for tests and automation):

```
youtube\.venv\Scripts\python.exe youtube\pipeline.py selftest          # checks all topics + health
youtube\.venv\Scripts\python.exe youtube\pipeline.py health            # ffmpeg, AI, YouTube status
youtube\.venv\Scripts\python.exe youtube\pipeline.py new               # next unused topic -> script
youtube\.venv\Scripts\python.exe youtube\pipeline.py new mind-two-minute
youtube\.venv\Scripts\python.exe youtube\pipeline.py produce <project_id>   # voice, images, video, thumbnail
youtube\.venv\Scripts\python.exe youtube\pipeline.py approve <project_id>   # unlock upload
youtube\.venv\Scripts\python.exe youtube\pipeline.py ideas <category> 3     # add AI topics (needs AI)
youtube\.venv\Scripts\python.exe youtube\pipeline.py list              # projects and status
```

Each project is stored in `youtube/projects/<id>/` with `project.json`, script, voice
files, scene images, `narration.mp3`, captions, `video.mp4` and `thumbnail.jpg`.
`youtube/state.json` records used topics and published videos so every run moves on.

## What is in `youtube/`

- `config.json` — channel name, site, voice, video size, image style, AI models, upload defaults,
  and the reference channel list.
- `resources.json` — 11 national US help lines and sites, each with `lastChecked` and `source`.
- `topics.json` — 22 topics in 5 categories (money, housing, mind, rebuild, community).
- `server.py` + `dashboard/` — the local studio dashboard (binds 127.0.0.1 by default; no login).
- `pipeline.py` — projects, background jobs, and the production steps.
- `prompts.py`, `script_writer.py`, `validate.py`, `llm.py`, `gemini.py` — research, scripts, checks.
- `ideas.py`, `references.py` — AI topic ideas; public YouTube channel lookup for inspiration.
- `voice.py`, `visuals.py`, `captions.py`, `render.py`, `media.py` — narration to finished film.
- `youtube_upload.py` — YouTube sign-in and upload.
- `gemini.py` — small Gemini REST client (no SDK).
- `.venv/`, `bin/`, `projects/`, `cache/` — local tools and output. Ignored by `youtube/.gitignore`.

## Reference channels (added 2026-12-21)

Four channels are saved in `config.json -> channel.referenceChannels`, resolved from
YouTube's public pages and RSS feed (15 recent titles each). The dashboard shows them on
the Ideas tab. They are tone and theme references only; the prompts say never to copy
their words or ideas.

- Offended Outcast — candid, peer-style talks on financial stress and shame.
- Brain & Behavior Research Foundation (Healthy Minds) — mental health and housing talks.
- The Center • A Place of HOPE — short talks on the emotional toll of money worries.
- The Salvation Army USA — stories on wrap-around support beyond shelter.

Each entry carries your example video as a note. To add more, paste a channel link,
video link, or @handle into the Ideas tab; to remove one, use Remove.

## Step 1 — free Gemini key (optional but recommended for original scripts and research)

1. Create a key at https://aistudio.google.com/apikey
2. Save it as `keys/gemini-key.txt` (one line, the key only; `keys/` is gitignored) or set
   `GEMINI_API_KEY` in the environment. You can also paste it on the Settings tab.
3. The free tier changes often. `config.json -> models` lists several models and the code
   tries each one until one answers. In December 2026 the free tier covers text Flash and
   Flash-Lite models; image, video, and top Pro models are paid only. Free-tier prompts may
   be used by Google to improve its products, so do not paste private data.

No key? The studio still works: scripts fall back to a built-in template draft that is
clearly labeled and passes the same content checks. You can also point it at a local
Ollama model on the Settings tab.

## Step 2 — connect the YouTube channel (once)

1. In Google Cloud Console (https://console.cloud.google.com/) create a project.
2. Enable **YouTube Data API v3** (APIs & Services -> Library).
3. OAuth consent screen: External; add the channel's Google account as a test user;
   add the scope `https://www.googleapis.com/auth/youtube.upload`.
4. Credentials -> Create credentials -> OAuth client ID -> Desktop app. Download the JSON.
5. Save it as `keys/youtube-client.json` (or `youtube/client_secret.json`). Never commit it.
6. In the dashboard open Schedule and click **Connect YouTube**. A browser opens. Sign in
   with the account that owns the channel and approve. The token is saved to `youtube/token.json`.

The studio refuses to upload until you approve the video on the Studio tab.

**Important limit:** until the Google Cloud project passes YouTube's API audit (the
"YouTube API Services - Audit and Quota Extension Form"), videos uploaded through the API
are locked to **private**. You can still watch them in YouTube Studio. Three ways forward:
upload `video.mp4` by hand in Studio, keep API uploads private and publish by hand after a
look, or apply for the audit so API uploads can go public.

Uploads are marked with YouTube's AI disclosure flag (`containsSyntheticMedia: true`).

## Step 3 — make the first video

1. Start the studio, open Ideas, check the topic queue and the reference channels.
2. In Studio, create a project from the next unused topic. Wait for the script.
3. Click Produce. On the free image endpoint this takes roughly 6 to 10 minutes (each image
   can wait up to 45 seconds). If an image fails, that scene gets a branded title card.
4. Watch the preview, read the script, approve it, then upload or schedule it on the
   Schedule tab. You can also upload `video.mp4` by hand in YouTube Studio.

## Automated builds on GitHub

`.github/workflows/youtube.yml` runs Tue/Thu/Sat at 15:00 UTC and on demand. It runs
`pipeline.py new` and `pipeline.py produce`, saves `youtube/state.json` back to the repo,
and keeps `video.mp4` + `thumbnail.jpg` as a workflow artifact. It does not upload:
upload needs the owner's approval and browser sign-in. Add the `GEMINI_API_KEY` repository
secret for AI scripts (without it the template draft is used). The workflow needs the
project pushed to GitHub; this repo has no remote yet.

## Rules the code enforces before anything is rendered

- Narration word count and scene count stay in the short-film range (95 to 185 words, 5 to 8 scenes).
- Every phone number and web address must be one of the checked entries in `resources.json`
  (plus 988, 211, 911). An unknown number or link fails the script and the AI is asked to fix it.
- Promise words ("guaranteed", "get rich", "cure", "instant approval", ...) fail the script.
- First-person fake-experience lines ("I was homeless", "my story") fail the script: the AI
  must never pose as a real witness.
- Every description must include the line "This video is general information, not medical,
  legal, or financial advice." and the AI disclosure "Narration and visuals were made with AI tools."
- Mental health topics must say "988" in the spoken narration.
- A project cannot be uploaded until the owner approves it.

## Content rules that need a human eye

- Re-check `resources.json` numbers against official sites every few months and update `lastChecked`.
- Watch each video before it goes public. The script is AI-written; facts and tone can slip.
- Never add shelter street addresses or local-only numbers to `resources.json` without a source.
- If a topic could attract someone in crisis, add `988` to its `resources` and keep it in the narration.

## Still open

- **Channel link:** `config.json -> channel.handle` is still empty. Paste your channel link
  so the studio can show it and list it in the videos.
- **First Gemini key** and **YouTube sign-in** are not set up yet on this computer
  (`selftest` health line: ai=none, youtube=not connected).
- The projects in `youtube/projects/` dated 2026-12-21 are test builds; review or delete them.
- Check the default voice (`en-US-AvaMultilingualNeural`) and swap it in Settings if a
  different voice fits the channel better.
