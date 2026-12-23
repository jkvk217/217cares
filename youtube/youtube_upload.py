"""Upload to YouTube with the official YouTube Data API v3.

Setup (one time, by the channel owner):
  1. In Google Cloud Console create a project, enable "YouTube Data API v3",
     and configure the OAuth consent screen (External, add your channel's
     Google account as a test user).
  2. Create an OAuth client ID of type "Desktop app" and download the JSON.
     Save it as youtube/client_secret.json. Never commit it.
  3. In the dashboard, open Schedule and click "Connect YouTube". A browser
     opens for consent. The token is saved to youtube/token.json.

Notes:
- Uploads count against the project's daily YouTube API quota. Google moved
  uploads to their own quota bucket: 1 unit per call, default 100 uploads per
  day per project, so this is no longer the 1,600-unit limit of the past.
- A scheduled video is uploaded as private with status.publishAt. YouTube makes
  it public at that time. publishAt only works while private and never published.
- status.containsSyntheticMedia is set to true, so the channel discloses
  realistic AI-made content through the API as YouTube's rules require.
"""

import glob
import json
import os
import re

from script_writer import ensure_site_link
from storage import BASE, now_iso

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
TOKEN_PATH = os.path.join(BASE, "token.json")
KEYS = os.path.join(os.path.dirname(BASE), "keys")


class UploadError(RuntimeError):
    pass


def find_secret_file():
    """OAuth client JSON. The same file location as the CLI (keys/youtube-client.json) is checked first."""
    env = os.environ.get("YOUTUBE_CLIENT_SECRET_FILE", "").strip()
    if env and os.path.isfile(env):
        return env
    for path in (os.path.join(KEYS, "youtube-client.json"), os.path.join(BASE, "client_secret.json")):
        if os.path.isfile(path):
            return path
    found = sorted(glob.glob(os.path.join(BASE, "client_secret*.json")))
    return found[0] if found else ""


def find_token_file():
    """Existing token from either the dashboard or the CLI sign-in."""
    for path in (TOKEN_PATH, os.path.join(KEYS, "youtube-token.json")):
        if os.path.isfile(path):
            return path
    return ""


def libraries_ok():
    try:
        import googleapiclient.discovery  # noqa: F401
        import google_auth_oauthlib.flow  # noqa: F401
        import google.oauth2.credentials  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def status():
    secret = find_secret_file()
    token = find_token_file()
    return {
        "libraries": libraries_ok(),
        "clientSecret": bool(secret),
        "clientSecretName": os.path.basename(secret) if secret else "",
        "clientSecretPath": "keys/youtube-client.json",
        "token": bool(token),
        "connected": bool(token and libraries_ok()),
        "scopes": SCOPES,
    }


def connect(log=print):
    """Run the OAuth consent flow in the user's browser and save the token."""
    if not libraries_ok():
        raise UploadError("The Google API libraries are missing from youtube/.venv. Run: "
                          "youtube\\.venv\\Scripts\\pip.exe install google-api-python-client google-auth-oauthlib")
    secret = find_secret_file()
    if not secret:
        raise UploadError(
            "No Google OAuth client file was found. In Google Cloud Console: enable YouTube Data API v3, "
            "create an OAuth client ID of type 'Desktop app', download the JSON, and save it as "
            "keys/youtube-client.json. Then click Connect YouTube again.")
    from google_auth_oauthlib.flow import InstalledAppFlow
    log("    Opening the browser for Google sign-in. Choose the channel's Google account and allow upload access.")
    flow = InstalledAppFlow.from_client_secrets_file(secret, SCOPES)
    try:
        creds = flow.run_local_server(port=0, prompt="consent", access_type="offline", open_browser=True, timeout_seconds=300)
    except Exception as e:  # noqa: BLE001
        if isinstance(e, TimeoutError) or "timed out" in str(e).lower():
            raise UploadError("Google sign-in timed out after 5 minutes. Click Connect YouTube and finish the sign-in in the browser window.") from None
        raise UploadError("Google sign-in did not finish: %s" % e) from None
    with open(TOKEN_PATH, "w", encoding="utf-8") as fh:
        fh.write(creds.to_json())
    log("    YouTube connected. Token saved to youtube/token.json (do not share this file).")
    return {"connected": True}


def credentials():
    if not libraries_ok():
        raise UploadError("The Google API libraries are missing from youtube/.venv.")
    token_path = find_token_file()
    if not token_path:
        raise UploadError("YouTube is not connected yet. Open Schedule and click Connect YouTube.")
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    try:
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    except Exception as e:  # noqa: BLE001
        raise UploadError("youtube/token.json could not be read (%s). Delete it and connect YouTube again." % e) from None
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception as e:  # noqa: BLE001
                raise UploadError("Google refused to refresh the login (%s). Click Connect YouTube again." % e) from None
            with open(TOKEN_PATH, "w", encoding="utf-8") as fh:
                fh.write(creds.to_json())
        else:
            raise UploadError("The YouTube login is no longer valid. Click Connect YouTube again.")
    return creds


def _http_detail(err):
    try:
        data = json.loads(err.content.decode("utf-8", "replace"))
        msg = (data.get("error") or {}).get("message") or ""
        reasons = []
        for item in (data.get("error") or {}).get("errors") or []:
            if item.get("reason"):
                reasons.append(item["reason"])
        return (msg + (" [" + ", ".join(reasons) + "]" if reasons else "")).strip() or str(err)
    except Exception:  # noqa: BLE001
        return str(err)


def _api_disabled_message(status, detail):
    """Plain next step when YouTube Data API v3 is off in the Google Cloud project."""
    low = detail.lower()
    if status == 403 and ("accessnotconfigured" in low or "has not been used in project" in low or "is disabled" in low):
        m = re.search(r"https?://console\.developers\.google\.com/\S+", detail)
        url = m.group(0).rstrip(".,;)") if m else ""
        msg = "The YouTube Data API v3 is turned off in your Google Cloud project. "
        if url:
            msg += "Open " + url + " and click Enable. "
        else:
            msg += "Turn on YouTube Data API v3 in Google Cloud Console. "
        msg += "Wait 2 minutes, then try the upload again. You do not need to reconnect YouTube."
        return msg
    return ""


def _reject_message(status, detail):
    return _api_disabled_message(status, detail) or ("YouTube rejected the upload: %s" % detail)


def _insert(service, body, media, log, progress):
    from googleapiclient.errors import HttpError
    request = service.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    attempts = 0
    while response is None:
        try:
            status_, response = request.next_chunk()
            if status_ is not None:
                frac = float(getattr(status_, "progress", lambda: 0)()) or 0.0
                progress(frac)
                log("    Upload progress: %d%%" % int(frac * 100))
        except HttpError as e:
            attempts += 1
            if e.resp.status in (500, 502, 503, 504) and attempts <= 4:
                log("    YouTube server error (%s); retrying the upload." % e.resp.status)
                continue
            raise
    return response


def upload(cfg, script, video_path, thumb_path, privacy="private", publish_at="", log=print, progress=None):
    """Upload the finished video (and thumbnail). Returns dict with videoId and url."""
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    if not os.path.isfile(video_path):
        raise UploadError("video.mp4 is missing. Produce the video first.")
    if privacy not in ("private", "unlisted", "public"):
        raise UploadError("Unknown privacy value: %s" % privacy)
    if publish_at and privacy != "private":
        raise UploadError("A scheduled video must be uploaded as private (YouTube rule).")
    progress = progress or (lambda _f: None)

    up = cfg.get("upload") or {}
    tags = [str(t) for t in (script.get("tags") or [])][:15]
    for t in up.get("defaultTags") or []:
        if t not in tags and len(tags) < 15:
            tags.append(str(t)[:30])
    # Every description must carry the channel website link.
    description = ensure_site_link(script.get("description"), cfg)[:5000]
    snippet = {
        "title": str(script.get("title", ""))[:100],
        "description": description,
        "tags": tags,
        "categoryId": str(up.get("categoryId") or "22"),
        "defaultLanguage": "en",
        "defaultAudioLanguage": "en",
    }
    status_body = {
        "privacyStatus": privacy,
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": True,
    }
    if publish_at:
        status_body["publishAt"] = publish_at
    body = {"snippet": snippet, "status": status_body}

    log("    Connecting to YouTube...")
    service = build("youtube", "v3", credentials=credentials(), cache_discovery=False)
    media = MediaFileUpload(video_path, mimetype="video/mp4", chunksize=-1, resumable=True)
    try:
        try:
            response = _insert(service, body, media, log, progress)
        except HttpError as e:
            detail = _http_detail(e)
            if e.resp.status == 400 and "containsSyntheticMedia" in detail:
                # Older API endpoint: resend without the synthetic-media flag; the description still discloses AI use.
                log("    API did not accept containsSyntheticMedia; uploading without that flag (description still discloses AI use).")
                status_body.pop("containsSyntheticMedia", None)
                media = MediaFileUpload(video_path, mimetype="video/mp4", chunksize=-1, resumable=True)
                response = _insert(service, body, media, log, progress)
            else:
                raise UploadError(_reject_message(e.resp.status, detail)) from None
    except HttpError as e:
        raise UploadError(_reject_message(e.resp.status, _http_detail(e))) from None
    except UploadError:
        raise
    except Exception as e:  # noqa: BLE001
        raise UploadError("The upload failed: %s" % e) from None

    video_id = (response or {}).get("id", "")
    if not video_id:
        raise UploadError("YouTube did not return a video id.")
    log("    Uploaded. Video id: %s" % video_id)

    thumb_ok = False
    if thumb_path and os.path.isfile(thumb_path):
        try:
            service.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(thumb_path, mimetype="image/jpeg")).execute()
            thumb_ok = True
            log("    Thumbnail set.")
        except Exception as e:  # noqa: BLE001
            log("    Video uploaded, but the thumbnail could not be set (%s). Set it in YouTube Studio." % str(e)[:140])

    return {"videoId": video_id, "url": "https://youtu.be/" + video_id, "thumbnail": thumb_ok,
            "uploadedAt": now_iso()}
