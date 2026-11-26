# yolo-youtube

Uploads and manages videos for the YOLO-AIO YouTube channel (@yoloaio) from folders in
`D:\NAG-CODE\Videos` (shared on the home network as `\\192.168.0.111\Videos`), and makes new
videos and Shorts from code.

## Run

```
python connect.py   # once: sign in to the channel (saves data/token.json)
python run.py       # http://127.0.0.1:8050 ; uploads only run while this is open
```

Needs `client_secret.json` (a Google Cloud "Desktop app" OAuth client with YouTube Data API v3
and YouTube Analytics API enabled) in this folder. It, `data/` (login token, settings) and the
big media folders are git-ignored.

## Uploading

Drop a folder into `Videos`:

```
Videos\My-Video\
  my_video_4K.mp4          the video (largest video file, or the one named in the .md)
  youtube-metadata.md      titles, description, tags, settings
  my_video_thumbnail.jpg   1280x720, under 2 MB
  my_video.srt             optional captions
```

`youtube-metadata.md` sections: `## Title (pick one)` (numbered; mark one `(recommended)`),
`## Description`, `## Tags` (comma separated), `## Settings` (`- Category:`, `- Audience:`,
`- Altered or synthetic content:`, `- Language:`, `- Default comments:`, and optionally
`- Playlist:`, `- Visibility: private|unlisted|public`, `- Publish at: 2026-12-01 18:00`),
`## Pinned comment`.

The app checks title length, description size and `< >`, the 500-character tag limit, chapter
rules and the thumbnail. Each folder gets a `status.json` with the YouTube link. An upload that
fails partway resumes from the step that failed (video, thumbnail, captions, playlist).

- **Review mode:** each video waits for **Approve and upload** in the dashboard.
- **Auto-upload** (the toggle at the top): every finished folder that passes the checks uploads by
  itself with its recommended title, **always private and never scheduled**. When YouTube's daily
  quota runs out, it waits and retries every hour.

## Making videos and Shorts

| File | What it does |
|---|---|
| `make_short.py` | Cuts a vertical 1080x1920 Short from a video: hook headline, full frame in the middle, word-timed captions |
| `productions/make_shorts_batch.py` | Finds clips by their spoken words (Whisper timings), renders a batch of Shorts, writes their metadata and hands them to auto-upload |
| `productions/transcribe.py` | Transcribes downloaded videos with faster-whisper (word timings + SRT) |
| `productions/deepest-place/` | "The Deepest Place on Earth": Three.js scenes rendered frame by frame (`render.py`), NOAA footage montage (`scene4.py`), generated score (`audio.py`), assembly with captions and mix (`assemble.py`) |
| `productions/brand/` | Channel logo options (SVG source + PNGs) |
| `channel_setup.py` | Channel description, keywords, playlists, home shelves, "watch next" links (`--dry` to preview) |

Source videos for Shorts are downloaded from the channel with yt-dlp into `productions/sources/`
(git-ignored). FFmpeg comes from `winget install Gyan.FFmpeg`.

## Limits

- Uploads from an API project Google hasn't audited are forced to **private**: make them public
  in YouTube Studio, or apply for the audit to publish and schedule directly.
- YouTube's daily API quota (10,000 units) allows a handful of uploads a day; it resets at
  midnight Pacific time (1:30 pm IST).
- The API can't pin comments, set a Short's related video, or change the profile picture or
  channel name: do those in YouTube Studio.
