# Illinois Help Network video studio

A local tool that makes short vertical videos (YouTube Shorts) for Illinois Help Network and
puts them in a review dashboard. A person checks each video and approves it.
Nothing goes to YouTube without approval.

## Is this feasible, and what does it cost?

| Part | Status | Cost | Notes |
| --- | --- | --- | --- |
| Script writing | Real, optional | Free with Gemini free tier or a local Ollama model | Without either, the tool writes a built-in template draft from the topic points and says so in the dashboard. |
| Narration | Real, can be turned off per video | Free (Microsoft Edge text-to-speech, `edge-tts`) | Needs internet. About 10 s per scene. With narration off, captions are timed for reading instead. |
| Background music | Real (simple generated loops) | Free (built with Python on this computer) | Four tones: calm, hopeful, warm, light. Turn music on or off and pick the tone at the top of Studio. These are simple loops, not finished songs. |
| Scene images | Real, unreliable | Free (Pollinations, no key) | The free tier is often busy or rate limited (HTTP 402/503). When it fails, the scene gets a branded text card made with Pillow. |
| Captions | Real | Free | Drawn as PNG overlays with Pillow plus a `captions.srt` file. Timed from the narration word boundaries. |
| Video render | Real | Free (FFmpeg) | 1080x1920, H.264 + AAC, slow zoom per scene, caption overlays, outro card. |
| Thumbnail | Real | Free | First scene image plus title. |
| YouTube upload | Real, not tested here | Free (YouTube Data API v3) | Needs a Google Cloud OAuth client and channel sign-in. Uploads go private or scheduled. The daily upload bucket is 100 per project. |
| YouTube description and social posts | Real, drafts only | Free with Gemini free tier or Ollama; built-in template without AI | Drafts the YouTube description and posts for Instagram, Facebook, X, TikTok, LinkedIn, Threads, Bluesky, Pinterest, and Nextdoor. Nothing is posted automatically: copy each post and post it yourself. |

No paid service is required. The free tiers have limits: Pollinations is the
weakest link, and the built-in template draft is simpler than an AI-written
script (so use Gemini or Ollama for better scripts).

## What is real and what is a fallback

- The project record says where each script and each image came from
  (`scriptMeta.source`, `output.images[].source`, and the Studio log).
- "Built-in template draft" means AI was not available or its reply failed the
  content checks. The dashboard shows a warning.
- "Branded card" means Pollinations did not return a usable image, so a local
  text card is used for that scene. The video still renders.
- The three scripts that call AI (`script_writer.py`, `ideas.py`, the research
  step in `run.py`) were written against the documented APIs but could not be
  tried without a key or a running model.

## How it works

```
topic ─► script (AI or template) ─► content checks ─► narration (edge-tts)
      ─► scene images (Pollinations, fallback card) ─► captions (Pillow)
      ─► render (FFmpeg) ─► thumbnail ─► READY FOR REVIEW
      ─► owner approves ─► upload (YouTube Data API) ─► private / scheduled / public
```

Files:

- `pipeline.py` – projects, background job queue, production steps, approve/reject.
- `server.py` – local web server (dashboard + JSON API, `127.0.0.1:8765`).
- `dashboard/` – the review dashboard (plain HTML/CSS/JS, no build step).
- `script_writer.py`, `social.py`, `prompts.py`, `llm.py`, `ideas.py` – AI drafting (Gemini or Ollama): scripts, YouTube descriptions, social posts, and idea generation.
- `voice.py`, `visuals.py`, `captions.py`, `render.py` – media stages.
- `youtube_upload.py` – OAuth sign-in, upload, thumbnail, schedule, synthetic-media flag.
- `validate.py` – content checks (resource accuracy, 988 for mental-health topics, AI disclosure line, no fake first-person stories).
- `run.py`, `upload.py` – the original command-line workflow (one video per run, optional GitHub Actions). Still works.
- `topics.json`, `resources.json`, `config.json`, `state.json` – topics, verified help resources, settings, topic progress.
- `projects/<id>/` – one folder per video (script, narration, images, captions, `video.mp4`, log).

## Run the dashboard

Windows:

```
cd youtube
.venv\Scripts\python.exe server.py
```

Then open <http://127.0.0.1:8765>. To open it from a phone on the same Wi-Fi,
run `server.py --host 0.0.0.0` and open `http://<this PC's IP>:8765` (there is
no login, so only do this on a network you trust).

Views:

- **Overview** – counts, health chips (FFmpeg, edge-tts, AI, Pollinations, YouTube, music), active jobs, recent projects.
- **Ideas** – built-in topics with categories (some with gentle humor), add your own, and **Generate ideas**. The category field takes a built-in category or your own word (for example food or sleep); your own word needs AI to write ideas. With Gemini or Ollama set up, the AI writes fresh ideas (about one in three light-hearted). Without AI, the button adds unused ready-made ideas from a built-in list of 25 (5 per category, marked "Built-in idea"), and says so. The list is in `ideas.py` (`TEMPLATE_IDEAS`). Reference channels are checked with YouTube RSS/oEmbed.
- **Studio** – at the top: buttons to add or remove narration and background music, and a music tone choice (calm, hopeful, warm, light). Then edit the script, run content checks, produce the video, watch the preview, then **Approve** or **Reject** (with a note). If the script or the audio choices change, the old video is marked out of date until you produce it again. A **Description and social posts** card drafts the YouTube description and all social posts from the script (AI when set up, else a clearly labeled built-in template). You can edit each post, see its character limit, and copy it. Drafts say where they came from (`social.source`), and content checks block invented numbers, links, or promises.
- **Schedule** – approved videos, upload now or schedule (`publishAt`), YouTube connection state.
- **Settings** – channel, voice, video size, AI provider/key, upload defaults.

## Command line

```
youtube\.venv\Scripts\python.exe youtube\pipeline.py selftest          # validate every topic's template script
youtube\.venv\Scripts\python.exe youtube\pipeline.py new money-week-plan
youtube\.venv\Scripts\python.exe youtube\pipeline.py produce <project_id>
youtube\.venv\Scripts\python.exe youtube\pipeline.py approve <project_id>
youtube\.venv\Scripts\python.exe youtube\pipeline.py health
```

The original workflow is unchanged:

```
youtube\.venv\Scripts\python.exe youtube\run.py --list
youtube\.venv\Scripts\python.exe youtube\run.py --demo --dry-run
youtube\.venv\Scripts\python.exe youtube\run.py --demo
youtube\.venv\Scripts\python.exe youtube\run.py --upload --privacy private
```

## Setup that needs you

1. **AI script writing (optional, free):** get a key at
   <https://aistudio.google.com/apikey> and save it in `keys/gemini-key.txt`
   (or set `GEMINI_API_KEY`), or install Ollama, pull a model, and select it in
   Settings. Without this the tool uses the template draft.
2. **YouTube (for upload):** in Google Cloud Console enable "YouTube Data API
   v3", create an OAuth client ID of type "Desktop app", save the JSON as
   `keys/youtube-client.json`, then click **Connect YouTube** in Schedule (or
   run `run.py --auth`). See `notes/youtube-setup.md`.
3. **Music:** built-in generated loops need no setup. Use **Add background music** and **Music tone** at the top of Studio. To use music you have the rights to (for example from the YouTube Audio Library), put it in `youtube/music/` and select it in Settings; older projects that never saved audio choices use that file automatically. The generated loops are stored in `youtube/cache/music/` and are not committed.
4. **Thumbnail image for Pollinations:** no key is needed. If it keeps failing,
   videos still render with branded text cards.

Do not commit `keys/`, `youtube/token.json`, `youtube/.venv/`, `youtube/bin/`,
`youtube/work/` or `youtube/projects/` (all are gitignored).
