"""What's trending: YouTube's most-popular charts (India, US) and the fastest-growing recent videos in the
channel's niche. Writes data/trends.json and prints a ranked summary.

    python trends.py            # ~800 quota units (7 searches x 100 + cheap chart/stat calls)
"""
import json
import re
from datetime import datetime, timedelta, timezone

import youtube

CHARTS = [("IN", "0", "India, all"), ("IN", "28", "India, Science & Tech"), ("IN", "27", "India, Education"),
          ("US", "28", "US, Science & Tech"), ("US", "27", "US, Education")]
NICHE = ["space documentary", "black hole explained", "what if earth", "AI explained", "future technology",
         "ISRO", "science facts"]


def iso_dur(d: str) -> int:
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 0


def row(v: dict) -> dict:
    pub = datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
    days = max((datetime.now(timezone.utc) - pub).total_seconds() / 86400, 0.25)
    views = int(v["statistics"].get("viewCount", 0))
    return {"id": v["id"], "title": v["snippet"]["title"], "channel": v["snippet"]["channelTitle"],
            "views": views, "per_day": int(views / days), "days": round(days, 1),
            "secs": iso_dur(v["contentDetails"]["duration"]), "category": v["snippet"].get("categoryId")}


def main():
    yt = youtube.client()
    out = {"generated": datetime.now().isoformat(timespec="minutes"), "charts": {}, "niche": {}}
    for region, cat, label in CHARTS:
        try:
            r = yt.videos().list(part="snippet,statistics,contentDetails", chart="mostPopular", regionCode=region,
                                 videoCategoryId=cat, maxResults=50).execute()
            out["charts"][label] = [row(v) for v in r.get("items", [])]
        except Exception as e:
            out["charts"][label] = {"error": youtube.error_text(e)}
    after = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat().replace("+00:00", "Z")
    for q in NICHE:
        try:
            s = yt.search().list(part="id", q=q, type="video", order="viewCount", publishedAfter=after,
                                 maxResults=25, relevanceLanguage="en").execute()
            ids = [i["id"]["videoId"] for i in s.get("items", [])]
            v = yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids)).execute() if ids else {"items": []}
            out["niche"][q] = sorted((row(x) for x in v["items"]), key=lambda r: -r["per_day"])
        except Exception as e:
            out["niche"][q] = {"error": youtube.error_text(e)}
    json.dump(out, open("data/trends.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    for label, rows in out["charts"].items():
        print(f"\n=== Trending: {label}")
        if isinstance(rows, dict):
            print("  ", rows["error"]); continue
        for r in rows[:15]:
            print(f"  {r['per_day']:>10,}/day {'SHORT' if r['secs'] <= 180 else f'{r[chr(115)+chr(101)+chr(99)+chr(115)]//60}m':>5} | {r['title'][:80]} — {r['channel'][:25]}")
    for q, rows in out["niche"].items():
        print(f"\n=== Niche (last 14 days): {q}")
        if isinstance(rows, dict):
            print("  ", rows["error"]); continue
        for r in rows[:8]:
            print(f"  {r['per_day']:>10,}/day {'SHORT' if r['secs'] <= 180 else f'{r[chr(115)+chr(101)+chr(99)+chr(115)]//60}m':>5} | {r['title'][:80]} — {r['channel'][:25]}")


if __name__ == "__main__":
    main()
