"""Collect numbers and comments for posted reels.

Writes:
  analytics/analytics.json  full numbers per reel
  analytics/reels.csv       one row per reel (what the Loop Keeper reads first)
  analytics/comments.json   latest comments per reel (corrections + "do my country next")
  state/COUNTRIES.csv       marks posted countries "done" and fills in their views
Missing numbers are left empty, never guessed.
"""
import csv
import datetime as dt
import json
import os
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
POSTED = ROOT / "posted"
OUT = ROOT / "analytics"
COUNTRIES = ROOT / "state" / "COUNTRIES.csv"
COUNTRY_FIELDS = ["country", "region", "status", "subject", "cycle", "date", "views", "skip_reason"]
GRAPH = "https://graph.facebook.com/" + os.environ.get("GRAPH_VERSION", "v26.0")


def youtube_data(ids):
    if not ids or not os.environ.get("YT_REFRESH_TOKEN"):
        return {}, {}
    from post import youtube_client
    stats, comments = {}, {}
    yt = youtube_client()
    for i in range(0, len(ids), 50):
        resp = yt.videos().list(part="statistics", id=",".join(ids[i:i + 50])).execute()
        for item in resp.get("items", []):
            s = item.get("statistics", {})
            stats[item["id"]] = {k: int(s[k]) for k in ("viewCount", "likeCount", "commentCount") if k in s}
    for vid in ids:
        try:
            resp = yt.commentThreads().list(part="snippet", videoId=vid, maxResults=50, order="time",
                                            textFormat="plainText").execute()
            comments[vid] = [{
                "author": c["snippet"]["topLevelComment"]["snippet"].get("authorDisplayName"),
                "text": c["snippet"]["topLevelComment"]["snippet"].get("textDisplay", "")[:500],
                "likes": c["snippet"]["topLevelComment"]["snippet"].get("likeCount", 0),
                "at": c["snippet"]["topLevelComment"]["snippet"].get("publishedAt"),
            } for c in resp.get("items", [])]
        except Exception as e:  # comments off, or not allowed yet
            print("YouTube comments skipped for", vid, e)
    return stats, comments


def instagram_data(media_id):
    token = os.environ.get("IG_ACCESS_TOKEN")
    if not token or not media_id:
        return {}, []
    h = {"Authorization": "Bearer " + token}
    data = {}
    r = requests.get(f"{GRAPH}/{media_id}", headers=h,
                     params={"fields": "like_count,comments_count"}, timeout=30).json()
    for k in ("like_count", "comments_count"):
        if k in r:
            data[k] = r[k]
    ins = requests.get(f"{GRAPH}/{media_id}/insights", headers=h,
                       params={"metric": "views,reach,saved,shares,ig_reels_avg_watch_time"}, timeout=30).json()
    if "error" in ins:  # older accounts may not have avg watch time; retry without it
        ins = requests.get(f"{GRAPH}/{media_id}/insights", headers=h,
                           params={"metric": "views,reach,saved,shares"}, timeout=30).json()
    for m in ins.get("data", []):
        vals = m.get("values") or [{}]
        if "value" in vals[0]:
            data[m["name"]] = vals[0]["value"]
    comments = []
    c = requests.get(f"{GRAPH}/{media_id}/comments", headers=h,
                     params={"fields": "text,username,timestamp,like_count", "limit": 50}, timeout=30).json()
    for item in c.get("data", []):
        comments.append({"author": item.get("username"), "text": (item.get("text") or "")[:500],
                         "likes": item.get("like_count", 0), "at": item.get("timestamp")})
    return data, comments


def update_countries(report):
    rows = []
    if COUNTRIES.exists():
        with COUNTRIES.open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    by_country = {r.get("country", "").strip().lower(): r for r in rows}
    for e in report:
        name = (e.get("country") or "").strip()
        if not name:
            continue
        row = by_country.get(name.lower())
        if row is None:
            row = {k: "" for k in COUNTRY_FIELDS}
            row["country"] = name
            rows.append(row)
            by_country[name.lower()] = row
        row["status"] = "done"
        row["subject"] = row.get("subject") or e.get("subject") or ""
        row["cycle"] = row.get("cycle") or e.get("cycle") or ""
        row["date"] = (e.get("posted_at") or "")[:10] or row.get("date", "")
        views = [v for v in (e["youtube"].get("viewCount"), e["instagram"].get("views")) if isinstance(v, int)]
        if views:
            row["views"] = str(sum(views))
    with COUNTRIES.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COUNTRY_FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in COUNTRY_FIELDS})


def main():
    rows = []
    for folder in sorted(p for p in POSTED.iterdir() if p.is_dir()) if POSTED.exists() else []:
        if folder.name.startswith("test-") or not (folder / "post.json").exists():
            continue
        cfg = json.loads((folder / "post.json").read_text())
        state = json.loads((folder / "status.json").read_text()) if (folder / "status.json").exists() else {}
        rows.append({"slug": folder.name, "cfg": cfg, "state": state})
    yt_ids = [r["state"]["youtube"]["id"] for r in rows if r["state"].get("youtube", {}).get("id")]
    try:
        yts, ytc = youtube_data(yt_ids)
    except Exception as e:  # keep going without YouTube numbers
        print("YouTube stats skipped:", e)
        yts, ytc = {}, {}
    report, comments = [], {}
    for r in rows:
        meta, st = r["cfg"].get("meta", {}), r["state"]
        yid = st.get("youtube", {}).get("id")
        entry = {
            "slug": r["slug"],
            "cycle": meta.get("cycle"),
            "country": meta.get("country"),
            "region": meta.get("region"),
            "subject": meta.get("subject"),
            "era": meta.get("era"),
            "type": meta.get("type"),
            "hook": meta.get("hook"),
            "experiment": meta.get("experiment"),
            "length_s": meta.get("length_s"),
            "posted_at": (st.get("instagram") or st.get("youtube") or {}).get("at"),
            "youtube": yts.get(yid, {}),
        }
        try:
            entry["instagram"], ig_comments = instagram_data(st.get("instagram", {}).get("id"))
        except Exception as e:
            print("Instagram stats skipped for", r["slug"], e)
            entry["instagram"], ig_comments = {}, []
        report.append(entry)
        comments[r["slug"]] = {"country": entry["country"], "youtube": ytc.get(yid, []), "instagram": ig_comments}

    OUT.mkdir(exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    (OUT / "analytics.json").write_text(json.dumps({"updated": now, "posts": report}, indent=2, ensure_ascii=False) + "\n")
    (OUT / "comments.json").write_text(json.dumps({"updated": now, "posts": comments}, indent=2, ensure_ascii=False) + "\n")
    fields = ["slug", "posted_at", "country", "region", "subject", "era", "type", "hook", "experiment", "length_s",
              "yt_views", "yt_likes", "yt_comments", "ig_views", "ig_reach", "ig_likes", "ig_comments",
              "ig_saves", "ig_shares", "ig_avg_watch_ms"]
    with (OUT / "reels.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for e in report:
            y, i = e["youtube"], e["instagram"]
            w.writerow({**{k: e.get(k) for k in fields[:10]},
                        "yt_views": y.get("viewCount"), "yt_likes": y.get("likeCount"), "yt_comments": y.get("commentCount"),
                        "ig_views": i.get("views"), "ig_reach": i.get("reach"), "ig_likes": i.get("like_count"),
                        "ig_comments": i.get("comments_count"), "ig_saves": i.get("saved"), "ig_shares": i.get("shares"),
                        "ig_avg_watch_ms": i.get("ig_reels_avg_watch_time")})
    update_countries(report)
    print(f"analytics for {len(report)} reels")


if __name__ == "__main__":
    main()
