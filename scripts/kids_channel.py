"""Make and upload the next Bolt & Momo episode to the kids' channel.

Runs from .github/workflows/kids-channel.yml. Episodes are posted in the order they appear in
scripts/kids-episodes.json; uploaded ones are logged in social/kids-posted.json, so adding new
episodes to the end of the file is all it takes to keep the channel going.

Needs YT_CLIENT_ID, YT_CLIENT_SECRET and YT_REFRESH_TOKEN for the kids' channel (the workflow
fills YT_REFRESH_TOKEN from the KIDS_YT_REFRESH_TOKEN secret). Every upload is marked made for
kids, as COPPA requires, and descriptions carry no links or requests for personal details.

  python3 scripts/kids_channel.py            render and upload the next episode
  python3 scripts/kids_channel.py --preview 3   only render the next 3 into out/kids for review
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_kids_shorts  # noqa: E402
import post_youtube  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EPISODES = ROOT / "scripts" / "kids-episodes.json"
POSTED = ROOT / "social" / "kids-posted.json"
OUT = ROOT / "out" / "kids"
IST = timezone(timedelta(hours=5, minutes=30))
FOOTER = ("New Bolt & Momo cartoons every day! Learn colours, counting, animals, science and more "
          "with a friendly robot and a curious owl.\n\n#shorts #kidslearning #cartoon #education")


def entry_for(ep, video):
    return {"video": str(video.relative_to(ROOT)), "title": ep.get("yt_title") or f"{ep['title']} | Bolt & Momo #shorts",
            "description": ep.get("description", ep["title"]) + "\n\n" + FOOTER,
            "tags": ep.get("tags", []) + ["Bolt and Momo", "kids cartoon"], "category": "27",
            "privacy": "public", "made_for_kids": True}


def main():
    episodes = json.loads(EPISODES.read_text())
    posted = json.loads(POSTED.read_text()) if POSTED.exists() else []
    done = {p["id"] for p in posted if not p.get("failed")}
    todo = [e for e in episodes if e["id"] not in done]
    OUT.mkdir(parents=True, exist_ok=True)

    if "--preview" in sys.argv:
        n = int(sys.argv[sys.argv.index("--preview") + 1]) if len(sys.argv) > sys.argv.index("--preview") + 1 else 3
        only = os.environ.get("KIDS_EPISODE")
        pick = [e for e in episodes if e["id"] == only] if only else todo[:n]
        for ep in pick:
            make_kids_shorts.render(ep, str(OUT))
        print(f"Rendered {len(pick)} episode(s) into {OUT} for review; nothing uploaded.")
        return

    if not all(os.environ.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")):
        print("Kids channel secret KIDS_YT_REFRESH_TOKEN not set yet; skipping.")
        return
    if not todo:
        print("Every episode in kids-episodes.json is already up. Add new ones to the end of the file.")
        return
    today = datetime.now(IST).date().isoformat()
    per_day = int(os.environ.get("KIDS_PER_DAY") or 2)
    made = sum(1 for p in posted if not p.get("failed") and p["posted_at"].startswith(today))
    if made >= per_day:
        print(f"Already uploaded {made} today (limit {per_day}).")
        return

    access = post_youtube.token()
    print(f"Connected to YouTube channel: {post_youtube.channel(access)}")
    ep = todo[0]
    video = Path(make_kids_shorts.render(ep, str(OUT)))
    entry = entry_for(ep, video)
    stamp = datetime.now(IST).isoformat(timespec="minutes")
    try:
        result = post_youtube.upload(access, entry)
    except post_youtube.urllib.error.HTTPError as e:
        posted.append({"id": ep["id"], "failed": True, "posted_at": stamp})
        POSTED.write_text(json.dumps(posted, indent=2) + "\n")
        sys.exit(f"Upload failed ({e.code}): {e.read().decode()[:500]}")
    status = result.get("status", {}).get("privacyStatus")
    posted.append({"id": ep["id"], "video_id": result["id"], "privacy": status, "posted_at": stamp})
    POSTED.write_text(json.dumps(posted, indent=2) + "\n")
    print(f"Uploaded {ep['id']} as https://youtube.com/shorts/{result['id']} ({status}), made for kids.")


if __name__ == "__main__":
    main()
