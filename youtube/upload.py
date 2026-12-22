"""Compatibility helpers for the command-line workflow.

The real upload code lives in youtube_upload.py and is driven by pipeline.py
(`run.py --upload` or the dashboard Schedule tab). This module keeps the small
helpers the original CLI exposed.
"""

import youtube_upload


def authorize(project_root=None):
    """Open the browser sign-in once and return the token path (youtube/token.json)."""
    youtube_upload.connect()
    return youtube_upload.TOKEN_PATH


def has_token(project_root=None):
    return bool(youtube_upload.status().get("connected"))


def status(project_root=None):
    return youtube_upload.status()
