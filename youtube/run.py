#!/usr/bin/env python3
"""Illinois Help Network YouTube workflow, command line.

This is the one-video-per-run front end for the studio in this folder. It uses the same
pipeline as the dashboard (server.py) and the same content checks, so a video made here
is identical to a video made in the browser.

    youtube/.venv/Scripts/python.exe youtube/run.py --list
    youtube/.venv/Scripts/python.exe youtube/run.py --demo --dry-run
    youtube/.venv/Scripts/python.exe youtube/run.py --demo
    youtube/.venv/Scripts/python.exe youtube/run.py                    (next unused topic)
    youtube/.venv/Scripts/python.exe youtube/run.py --topic mind-two-minute --dry-run
    youtube/.venv/Scripts/python.exe youtube/run.py --upload --privacy private
    youtube/.venv/Scripts/python.exe youtube/run.py --auth

Without AI (no Gemini key and no Ollama) the script uses the built-in template draft.
--upload counts as the channel owner's approval for the project it just made, then
uploads with youtube_upload.py. Without --upload nothing leaves this computer.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pipeline  # noqa: E402
import storage  # noqa: E402
import youtube_upload  # noqa: E402


def log(msg=""):
    print(msg, flush=True)


def run_sync(kind, target, **kwargs):
    """Run one pipeline job to the end and return the finished job record."""
    job = pipeline._new_job(kind, kwargs.get("project_id"))
    pipeline._run_job(job, target, kwargs)
    return pipeline.get_job(job["id"]) or job


def pick_category_topic(category):
    used = (pipeline.load_state().get("usedTopics") or {})
    for t in pipeline.load_topics().get("topics") or []:
        if t.get("category") == category and t.get("id") not in used:
            return t["id"]
    return None


def print_list():
    state = pipeline.load_state()
    used = state.get("usedTopics") or {}
    topics = pipeline.load_topics().get("topics") or []
    log("Topics: %d total, %d unused" % (len(topics), sum(1 for t in topics if t.get("id") not in used)))
    for t in topics:
        mark = "x" if t.get("id") in used else " "
        log("  [%s] %-9s %-24s %s" % (mark, t.get("category", ""), t.get("id", ""), t.get("title", "")))
    projects = pipeline.list_projects()
    if projects:
        log("")
        log("Projects: %d" % len(projects))
        for p in sorted(projects, key=lambda x: x.get("id", ""))[-12:]:
            yt = p.get("youtube") or {}
            log("  %-52s %-16s %s" % (p.get("id", ""), p.get("status", ""), yt.get("url", "")))
    published = state.get("published") or []
    if published:
        log("")
        log("Published:")
        for p in published:
            log("  %s  %s" % (p.get("at", ""), p.get("url", "")))


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Illinois Help Network YouTube workflow (command line over pipeline.py)")
    ap.add_argument("--list", action="store_true", help="list topics and projects")
    ap.add_argument("--auth", action="store_true", help="connect the YouTube channel once (opens a browser)")
    ap.add_argument("--topic", help="use this topic id (even if it was already used)")
    ap.add_argument("--category", help="pick the next unused topic from this category")
    ap.add_argument("--demo", action="store_true", help="use the sample topic money-week-plan (never uploaded)")
    ap.add_argument("--dry-run", action="store_true", help="write the script only; no video is rendered")
    ap.add_argument("--no-research", action="store_true", help="kept for compatibility; the studio has no separate research step")
    ap.add_argument("--upload", action="store_true", help="approve the new video and upload it to YouTube")
    ap.add_argument("--privacy", choices=["private", "unlisted", "public"], help="upload privacy (default: config.json upload.privacy)")
    ap.add_argument("--publish-at", default="", help="optional ISO time to publish a private upload (scheduled release)")
    ap.add_argument("--count", type=int, default=1, help="build this many videos in a row")
    args = ap.parse_args()

    if args.list:
        print_list()
        return 0

    if args.auth:
        try:
            youtube_upload.connect(log=log)
        except youtube_upload.UploadError as e:
            log("YouTube sign-in failed: %s" % e)
            return 1
        return 0

    for n in range(max(1, args.count)):
        if args.count > 1:
            log("=== video %d of %d ===" % (n + 1, args.count))
        cfg = pipeline.load_config()
        topic_id = None
        if args.demo:
            topic_id = "money-week-plan"
        elif args.topic:
            topic_id = args.topic
        elif args.category:
            topic_id = pick_category_topic(args.category)
            if not topic_id:
                log("No unused topic is left in category '%s'. Add topics on the Ideas tab." % args.category)
                return 1

        try:
            project = pipeline.create_project(cfg=cfg, topic_id=topic_id)
        except pipeline.PipelineError as e:
            log("Could not start a project: %s" % e)
            return 1
        pid = project["id"]
        log("Project: %s" % pid)
        log("Topic:   %s [%s] - %s" % (project.get("topicId"), project.get("category"), project.get("title")))

        job = run_sync("script", pipeline.job_script, project_id=pid)
        if job.get("status") != "done":
            log("Script failed: %s" % (job.get("error") or "unknown error"))
            return 1
        project = pipeline.load_project(pid)
        script = project["script"]
        meta = project.get("scriptMeta") or {}
        log("")
        log("TITLE: %s" % script.get("title", ""))
        for i, sc in enumerate(script.get("scenes") or [], 1):
            log("  %d. %s" % (i, sc.get("narration", "")))
        source = meta.get("model") or meta.get("source") or "unknown"
        log("Script source: %s%s" % (source, (" | " + meta["warning"]) if meta.get("warning") else ""))
        log("")

        if args.dry_run:
            log("Dry run: script only. Nothing was rendered and nothing was uploaded.")
            log("Folder: %s" % os.path.relpath(pipeline.project_dir(pid), storage.ROOT))
            log("")
            continue

        log("Producing the video (narration, images, captions, render).")
        log("On the free image service this takes several minutes.")
        job = run_sync("produce", pipeline.job_produce, project_id=pid)
        if job.get("status") != "done":
            log("Production failed: %s" % (job.get("error") or "unknown error"))
            return 1
        project = pipeline.load_project(pid)
        out = project.get("output") or {}
        pdir = pipeline.project_dir(pid)
        video_rel = os.path.relpath(os.path.join(pdir, out.get("video", "video.mp4")), storage.ROOT)
        log("Video:   %s (%.1f s, %sx%s)" % (video_rel, out.get("duration") or 0, out.get("width"), out.get("height")))
        log("Status:  %s" % project.get("status"))

        if args.upload:
            if args.demo:
                log("Refusing to upload the demo video. Run without --demo.")
                return 1
            privacy = args.privacy or (cfg.get("upload") or {}).get("privacy", "private")
            try:
                pipeline.approve_project(pid, "Approved via run.py --upload")
            except pipeline.PipelineError as e:
                log("Could not approve the video: %s" % e)
                return 1
            log("Uploading to YouTube as %s..." % privacy)
            job = run_sync("upload", pipeline.job_upload, project_id=pid, privacy=privacy, publish_at=args.publish_at or "")
            if job.get("status") != "done":
                log("Upload failed: %s" % (job.get("error") or "unknown error"))
                return 1
            res = job.get("result") or {}
            log("Uploaded: %s (%s)" % (res.get("url", ""), res.get("status", privacy)))
        else:
            log("Not uploaded. Watch the file, then approve and upload in the studio, or rerun with --upload.")
        log("")
    return 0


if __name__ == "__main__":
    sys.exit(main())
