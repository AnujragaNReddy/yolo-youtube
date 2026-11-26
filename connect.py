"""Connect your YouTube channel and check what the API allows: python connect.py

Needs client_secret.json (a Google Cloud "Desktop app" OAuth client, with YouTube Data API v3 and
YouTube Analytics API enabled) in this folder. The first run opens a browser to sign in; the token is
saved in data/token.json so later runs don't ask again. Nothing is uploaded or changed: this only reads.
"""

import json
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

ROOT = Path(__file__).resolve().parent
SECRET = ROOT / "client_secret.json"
TOKEN = ROOT / "data" / "token.json"
# Everything the full app will need, asked once: upload, manage videos/playlists/comments, read analytics.
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


def credentials() -> Credentials:
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES) if TOKEN.exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        if not SECRET.exists():
            sys.exit(f"\n  client_secret.json not found.\n  Put it here: {SECRET}\n")
        flow = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES)
        creds = flow.run_local_server(port=0, prompt="consent",
                                      success_message="Connected. You can close this tab and go back to the terminal.")
    TOKEN.parent.mkdir(exist_ok=True)
    TOKEN.write_text(creds.to_json())
    return creds


def check(label: str, fn):
    try:
        result = fn()
        print(f"  [OK]   {label}")
        return result
    except HttpError as e:
        reason = (json.loads(e.content or b"{}").get("error", {}).get("errors") or [{}])[0].get("reason", "")
        msg = e.reason or str(e)
        if reason in ("accessNotConfigured", "SERVICE_DISABLED") or "has not been used" in msg or "disabled" in msg:
            msg = "this API is not enabled in your Google Cloud project - enable it in APIs & Services > Library"
        print(f"  [FAIL] {label}: {msg}")
    except Exception as e:
        print(f"  [FAIL] {label}: {e}")


def main() -> None:
    print("\nConnecting to YouTube...")
    creds = credentials()
    yt = build("youtube", "v3", credentials=creds)
    yta = build("youtubeAnalytics", "v2", credentials=creds)
    print("\nChecks:")

    res = check("YouTube Data API v3", lambda: yt.channels().list(
        part="snippet,status,statistics,contentDetails,brandingSettings", mine=True).execute())
    items = (res or {}).get("items") or []
    if res is not None and not items:
        print("  [FAIL] This Google account has no YouTube channel. Create one at youtube.com first.")
        return
    if items:
        ch = items[0]
        sn, st, stats = ch["snippet"], ch.get("status", {}), ch.get("statistics", {})
        uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
        long_ok = st.get("longUploadsStatus")
        print(f"\nChannel:   {sn['title']}  ({sn.get('customUrl', '')})")
        print(f"Link:      https://www.youtube.com/channel/{ch['id']}")
        print(f"Created:   {sn['publishedAt'][:10]}    Country: {sn.get('country', 'not set')}")
        print(f"Stats:     {stats.get('subscriberCount', 'hidden')} subscribers, {stats.get('videoCount', 0)} videos, "
              f"{stats.get('viewCount', 0)} views")
        print(f"Privacy:   {st.get('privacyStatus')}    Made for kids (channel default): {st.get('madeForKids', 'not set')}")
        print(f"Verified:  {'yes - videos over 15 min and custom thumbnails allowed' if long_ok == 'allowed' else f'{long_ok} - verify the channel by phone at youtube.com/verify for custom thumbnails and long videos'}")
        print()
        check("Read uploads list", lambda: yt.playlistItems().list(part="id", playlistId=uploads, maxResults=1).execute())
        check("Read playlists", lambda: yt.playlists().list(part="id", mine=True, maxResults=1).execute())
        check("YouTube Analytics API", lambda: yta.reports().query(
            ids="channel==MINE", startDate="2020-01-01", endDate="2030-01-01", metrics="views").execute())
    granted = set(creds.scopes or [])
    for scope, what in [(SCOPES[0], "upload videos"), (SCOPES[1], "manage videos, playlists, captions, comments"),
                        (SCOPES[2], "read analytics")]:
        print(f"  [{'OK' if scope in granted else 'FAIL'}]   Permission to {what}")
    print("\nNote: until Google audits your API project, videos uploaded through it are forced to Private.\n")


if __name__ == "__main__":
    main()
