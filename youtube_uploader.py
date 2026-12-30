"""Upload videos to YouTube using YouTube Data API v3.

Secrets used (GitHub Actions / environment variables):
- YOUTUBE_CLIENT_SECRET : OAuth 2.0 Desktop App client secret JSON
- YOUTUBE_TOKEN         : Authorized OAuth token JSON (with refresh_token)
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
DEFAULT_CATEGORY_ID = "27"  # Education
DEFAULT_PRIVACY = "public"


def _parse_secret_json(raw_value: str, secret_name: str) -> Dict[str, Any]:
    """Parse raw JSON secret (also accepts base64-encoded JSON for convenience)."""
    cleaned = raw_value.strip()
    if not cleaned:
        raise ValueError(f"Secret '{secret_name}' khali hai.")
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        try:
            decoded = base64.b64decode(cleaned).decode("utf-8")
            return json.loads(decoded)
        except Exception as exc:
            raise ValueError(
                f"Secret '{secret_name}' valid JSON nahi hai. "
                "Kripya poora JSON content bina badle paste karein."
            ) from exc


def _load_json_secret_or_file(env_name: str, fallback_file: str) -> Dict[str, Any]:
    env_val = os.getenv(env_name)
    if env_val and env_val.strip():
        return _parse_secret_json(env_val, env_name)

    path = Path(fallback_file)
    if path.exists():
        print(f"[YouTube] '{env_name}' env nahi mila, local file '{path}' use ho rahi hai.")
        return json.loads(path.read_text(encoding="utf-8"))

    raise RuntimeError(
        f"'{env_name}' secret set nahi hai aur '{fallback_file}' file bhi nahi mili. "
        "README.md me diye steps follow karke GitHub Secrets add karein."
    )


def _extract_client_config(secret_data: Dict[str, Any]) -> Dict[str, Any]:
    """Handle both 'installed' and 'web' OAuth client_secret JSON formats."""
    if "installed" in secret_data:
        return secret_data["installed"]
    if "web" in secret_data:
        return secret_data["web"]
    return secret_data


def _get_youtube_service():
    """Authenticate via YOUTUBE_CLIENT_SECRET and YOUTUBE_TOKEN and build API client."""
    client_secret_data = _load_json_secret_or_file(
        "YOUTUBE_CLIENT_SECRET", "client_secret.json"
    )
    token_data = _load_json_secret_or_file("YOUTUBE_TOKEN", "token.json")

    client_cfg = _extract_client_config(client_secret_data)

    # Fill missing client fields in token_data from YOUTUBE_CLIENT_SECRET if omitted.
    if not token_data.get("client_id") and client_cfg.get("client_id"):
        token_data["client_id"] = client_cfg["client_id"]
    if not token_data.get("client_secret") and client_cfg.get("client_secret"):
        token_data["client_secret"] = client_cfg["client_secret"]
    if not token_data.get("token_uri"):
        token_data["token_uri"] = client_cfg.get(
            "token_uri", "https://oauth2.googleapis.com/token"
        )

    creds = Credentials.from_authorized_user_info(token_data, scopes=SCOPES)

    if not creds.valid:
        if creds.refresh_token:
            print("[YouTube] Access token refresh ho raha hai...")
            creds.refresh(Request())
        else:
            raise RuntimeError(
                "YOUTUBE_TOKEN valid nahi hai aur usme 'refresh_token' nahi hai. "
                "generate_token.py dubara chala kar naya YOUTUBE_TOKEN secret dalein."
            )

    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _sanitize_tags(tags: Optional[List[str]]) -> List[str]:
    """Ensure YouTube API total tag length stays well under 500 characters."""
    if not tags:
        return []
    clean: List[str] = []
    total = 0
    for tag in tags:
        t = tag.strip().replace("<", "").replace(">", "")
        if not t or t in clean:
            continue
        if total + len(t) + 1 > 450:
            break
        clean.append(t)
        total += len(t) + 1
    return clean


def upload_video(
    video_path: Path | str,
    title: str,
    description: str,
    tags: Optional[List[str]] = None,
    category_id: Optional[str] = None,
    privacy_status: Optional[str] = None,
) -> dict:
    """Upload an MP4 file to YouTube and return API response dict with video URL."""
    path = Path(video_path)
    if not path.exists():
        raise FileNotFoundError(f"Video file nahi mili: {path}")

    safe_title = title.replace("<", "").replace(">", "").strip()[:100]
    safe_desc = description.replace("<", "").replace(">", "").strip()[:5000]
    safe_tags = _sanitize_tags(tags)
    privacy = (privacy_status or os.getenv("YOUTUBE_PRIVACY_STATUS", DEFAULT_PRIVACY)).strip().lower()
    if privacy not in {"public", "unlisted", "private"}:
        privacy = DEFAULT_PRIVACY
    cat_id = (category_id or os.getenv("YOUTUBE_CATEGORY_ID", DEFAULT_CATEGORY_ID)).strip()

    youtube = _get_youtube_service()

    body = {
        "snippet": {
            "title": safe_title,
            "description": safe_desc,
            "tags": safe_tags,
            "categoryId": cat_id,
            "defaultLanguage": "hi",
            "defaultAudioLanguage": "hi",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(
        str(path),
        mimetype="video/mp4",
        chunksize=4 * 1024 * 1024,
        resumable=True,
    )

    print(f"[YouTube] Video upload shuru ho raha hai: '{safe_title}' ({privacy})...")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            pct = int(status.progress() * 100)
            print(f"[YouTube] Upload progress: {pct}%")

    video_id = response["id"]
    video_url = f"https://youtu.be/{video_id}"
    print(f"[YouTube] Upload safal! Video ID: {video_id}")
    print(f"[YouTube] Link: {video_url}")
    return {"id": video_id, "url": video_url, "privacyStatus": privacy}
