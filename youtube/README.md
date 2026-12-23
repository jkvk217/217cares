# Illinois Help Network video studio

A local tool that makes short videos for Illinois Help Network and puts them in a review
dashboard. Vertical 1080x1920 is the default for YouTube Shorts; each video can also be
Horizontal 1920x1080 (16:9) or Square 1080x1080 (1:1). A person checks each video and approves it.
Nothing goes to YouTube without approval.

## Is this feasible, and what does it cost?

| Part | Status | Cost | Notes |
| --- | --- | --- | --- |
| Script writing | Real, optional | Free with Gemini free tier or a local Ollama model | Without either, the tool writes a built-in template draft from the topic points and says so in the dashboard. |
| Narration | Real, can be turned off per video | Free (Microsoft Edge text-to-speech, `edge-tts`, or local My voice cloning with Sopro) | Edge needs internet and takes about 10 s per scene. My voice runs locally on the CPU with the open-source Sopro model (Apache-2.0): it reads each scene's script in a voice cloned from your talking clip and takes about 1–2 minutes for a video. The model downloads once (then works offline), and no voice audio leaves this computer. With narration off, captions are timed for reading instead. |
| Background music | Real (simple generated loops) | Free (built with Python on this computer) | Four tones: calm, hopeful, warm, light. Turn music on or off and pick the tone at the top of Studio. These are simple loops, not finished songs. |
| Scene images | Real, unreliable | Free (Pollinations, no key) | The free tier is often busy or rate limited (HTTP 402/503). When it fails, the scene gets a branded text card made with Pillow. |
| Presenter and narrator (you in the video) | Real, optional | Free | Scene images and AI voice by default. At the top of Studio, pick the narrator (AI voice or My voice) and the presenter (scene images only, my photo, or my talking clip). Upload your photo and talking clip in Settings → Presenter files. My voice uses the talking clip as a voice sample and reads the script of every scene with Sopro, a local CPU voice-cloning model. This laptop cannot make a lip-synced talking clip by itself; make the clip outside the studio (SadTalker on Colab or a web tool) from the project's `narration.mp3`. |
| Watermark | Real, optional | Free | Off by default. At the top of Studio, add the watermark and pick its placement (top-right, top-left, bottom-right, bottom-left), size (small, medium, large), and transparency (0% solid to 70% see-through). A pill with the channel name is drawn into the video on the next production. In Settings → Video and images, upload a PNG, JPG, or WebP watermark image to use instead of the pill. Pick a watermark shape (Original, Square, or Circle) in Studio or Settings. The image is trimmed to fit the shape, not stretched. |
| Captions | Real | Free | Drawn as PNG overlays with Pillow plus a `captions.srt` file. Timed from the narration word boundaries. |
| Video render | Real | Free (FFmpeg) | H.264 + AAC, slow zoom per scene, caption overlays, outro card. Vertical 1080x1920 (9:16, Shorts) by default; pick Horizontal 1920x1080 (16:9) or Square 1080x1080 (1:1) per video at the top of Studio. |
| Orientation and resolution | Real, optional | Free | At the top of Studio, pick the format for each video: Vertical 1080×1920 (9:16, Shorts), Horizontal 1920×1080 (16:9), or Square 1080×1080 (1:1). Scene images, cards, captions, watermark, and outro adapt to the chosen size. |
| Thumbnail | Real | Free | First scene image plus title, with the website logo in the upper-right corner. |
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

## Presenter and narrator (you in the video)

At the top of Studio, the **Voice** options row has two separate choices for each video:

**Narrator** (who speaks):

- **AI voice** (default): the Edge voice picked with Voice gender and Narration voice.
- **My voice**: the studio clones your voice from your uploaded talking clip (up to 20 seconds of its sound, saved as `voice/voice_ref.wav`) with Sopro, then reads each scene's script words in that cloned voice. Each scene gets its own generated audio, so scene lengths and captions follow the spoken script (then the outro is silent). Voice gender and Narration voice are grayed out. The talking clip must exist and have sound. Voice cloning runs on this computer and needs no key; the first run downloads the Sopro model (about 650 MB) from Hugging Face, and later runs use the local cache. It takes about 15–35 seconds per scene on this CPU. Voice sample audio stays on this computer. The tool uses Sopro 2.2.0 (Apache-2.0) by Samuel Vitorino; the model is `samuel-vitorino/sopro-v2-turbo` (Apache-2.0).

**Presenter** (who is on screen):

- **Scene images only** (default): scene images plus voice and captions.
- **My photo**: your photo on a branded card with a slow zoom and gentle sway, with captions, music, and outro.
- **My talking clip**: a talking clip of you replaces the scene images (the outro card stays). The studio fits it to the chosen frame (blurred fill around clips that do not match its shape), loops it when it is shorter than the narration, and adds captions.

You can combine them. For example, pick Narrator: My voice and Presenter: My talking clip to show your clip on screen while the cloned voice reads the script. To have the script read in the usual AI voice with your clip on screen, pick Narrator: AI voice and Presenter: My talking clip.

Upload your photo and talking clip in Settings → **Presenter files**. Files are saved in `youtube/presenter/` (not committed): a clear, front-facing photo (JPG, PNG, WebP) and a talking clip (MP4, MOV, M4V, WebM). Each upload is selected in Settings. To make a free talking clip, use your photo and the project's `narration.mp3` with SadTalker on Google Colab or a web talking-photo tool, then upload the result here. The upload still sets YouTube's altered/synthetic content label.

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
- **Ideas** – built-in topics with categories (some with gentle humor), add your own, and **Generate ideas**. The category field takes a built-in category (money, housing, mind, rebuild, community, or Inspirational humor) or your own word (for example food or sleep); your own word needs AI to write ideas. With Gemini or Ollama set up, the AI writes fresh ideas (about one in three light-hearted; all Inspirational humor ideas are light and hopeful). Without AI, the button adds unused ready-made ideas from a built-in list of 30 (5 per category, marked "Built-in idea"), and says so. The list is in `ideas.py` (`TEMPLATE_IDEAS`). Reference channels are checked with YouTube RSS/oEmbed.
- **Studio** – at the top, three option rows for this video. **Remove from projects** moves a project from the Projects list to the **Library** list in Studio without deleting its files. In the Library list, click **Add back to the library** on an item to put it back in the Projects list. **Delete** (with a confirmation prompt) removes the project folder from this computer for good. Removing a scene asks for confirmation before it is taken out of the script. **Format**: pick the orientation and standard resolution (Vertical 1080×1920, Horizontal 1920×1080, or Square 1080×1080). **Voice**: add or remove narration, pick the narrator (AI voice or My voice), pick **Female voice** or **Male voice** and the narration voice for the AI voice, and pick the presenter (Scene images only, My photo, My talking clip). **Video**: add or remove background music and its tone (calm, hopeful, warm, light), and add or remove the watermark with its placement, size, and transparency. Then edit the script, run content checks, produce the video, watch the preview, then **Approve** or **Reject** (with a note). A **Script tone** picker (Standard or Gentle humor) sits beside the script buttons; the AI uses it when it writes or rewrites the script (mental health videos stay calm). If the script or the video options change, the old video is marked out of date until you produce it again. A **Description and social posts** card drafts the YouTube description and all social posts from the script (AI when set up, else a clearly labeled built-in template). You can edit each post, see its character limit, and copy it. Drafts say where they came from (`social.source`), and content checks block invented numbers, links, or promises.
- **Schedule** – approved videos, upload now or schedule (`publishAt`), YouTube connection state.
- **Settings** – channel, voice speed and pitch, upload and pick presenter photo and talking clip files, watermark image, video size, AI provider/key, upload defaults. The voice, presenter style, and watermark choices are per video and sit at the top of Studio.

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
   run `run.py --auth`). See `notes/youtube-setup.md`. If an upload says the
   API is turned off (error `accessNotConfigured`), open the Console link in
   the error and click **Enable**, wait 2 minutes, then upload again. Do not
   reconnect YouTube.
3. **Music:** built-in generated loops need no setup. Use **Add background music** and **Music tone** at the top of Studio. To use music you have the rights to (for example from the YouTube Audio Library), put it in `youtube/music/` and select it in Settings; older projects that never saved audio choices use that file automatically. The generated loops are stored in `youtube/cache/music/` and are not committed.
4. **Thumbnail image for Pollinations:** no key is needed. If it keeps failing,
   videos still render with branded text cards.
5. **My voice (optional, free):** the studio venv needs the `sopro` package
   (`youtube\.venv\Scripts\python.exe -m pip install sopro`). The first My voice
   production downloads the Sopro voice-clone model (about 650 MB) from
   Hugging Face; later runs use the local cache and need no internet. My voice
   uses the talking clip from Settings → Presenter files as its voice sample.

Do not commit `keys/`, `youtube/token.json`, `youtube/.venv/`, `youtube/bin/`,
`youtube/work/` or `youtube/projects/` (all are gitignored).
