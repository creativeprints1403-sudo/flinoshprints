"""Make and upload the next Bolt & Momo episode to the kids' channel.

Runs from .github/workflows/kids-channel.yml. Episodes are posted in the order they appear in
scripts/kids-episodes.json; uploaded ones are logged in social/kids-posted.json, so adding new
episodes to the end of the file is all it takes to keep the channel going.

Needs YT_CLIENT_ID, YT_CLIENT_SECRET and YT_REFRESH_TOKEN for the kids' channel (the workflow
fills YT_REFRESH_TOKEN from the KIDS_YT_REFRESH_TOKEN secret). Every upload is marked made for
kids, as COPPA requires, and descriptions carry no links or requests for personal details.

  python3 scripts/kids_channel.py            render and upload the next episode
  python3 scripts/kids_channel.py --preview 3   only render the next 3 into out/kids for review
  python3 scripts/kids_channel.py --compilation en   weekly long video of recent episodes (en or hi)

Long videos earn more per view than Shorts and count towards watch hours, so once a week the
latest uploaded episodes of each language are joined into one landscape compilation.
"""
import json
import os
import subprocess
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
FOOTER_HI = ("हर दिन नए बोल्ट और मोमो कार्टून! रंग, गिनती, जानवर, विज्ञान और बहुत कुछ सीखो, "
             "एक प्यारे रोबोट और एक जिज्ञासु उल्लू के साथ।\n\n#shorts #hindicartoon #kidslearning #बच्चों_के_लिए")


def entry_for(ep, video):
    return {"video": str(video.relative_to(ROOT)), "title": ep.get("yt_title") or f"{ep['title']} | Bolt & Momo #shorts",
            "description": ep.get("description", ep["title"]) + "\n\n" + (FOOTER_HI if ep.get("lang") == "hi" else FOOTER),
            "tags": ep.get("tags", []) + ["Bolt and Momo", "kids cartoon"], "category": "27", "language": ep.get("lang", "en"),
            "privacy": "public", "made_for_kids": True}


COMP_TITLE = {"en": "Bolt & Momo Compilation #{n} | {k} Fun Learning Quizzes for Kids",
              "hi": "बोल्ट और मोमो कार्टून संग्रह #{n} | बच्चों के लिए {k} मज़ेदार खेल"}
COMP_INTRO = {"en": "{k} Bolt & Momo cartoons in one video: guess, count, laugh and learn with a friendly robot and a curious owl!",
              "hi": "एक वीडियो में {k} बोल्ट और मोमो कार्टून: एक प्यारे रोबोट और एक जिज्ञासु उल्लू के साथ खेलो, गिनो और सीखो!"}


def landscape(clips, out):
    """Join vertical clips into one 1920x1080 video, each on a soft blurred copy of itself."""
    args, parts = ["ffmpeg", "-v", "error", "-y"], []
    for c in clips:
        args += ["-i", str(c)]
    for i in range(len(clips)):
        parts.append(f"[{i}:v]fps=30,split[a{i}][b{i}];[a{i}]scale=1920:1080:force_original_aspect_ratio=increase,"
                     f"crop=1920:1080,boxblur=30:3,eq=brightness=-0.08[bg{i}];[b{i}]scale=-2:1080[fg{i}];"
                     f"[bg{i}][fg{i}]overlay=(W-w)/2:0,setsar=1[v{i}];[{i}:a]aresample=44100[s{i}]")
    joined = "".join(f"[v{i}][s{i}]" for i in range(len(clips)))
    graph = ";".join(parts) + f";{joined}concat=n={len(clips)}:v=1:a=1[v][a]"
    subprocess.run(args + ["-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium",
                           "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                           str(out)], check=True)


def compilation(lang, posted, episodes):
    by_id = {e["id"]: e for e in episodes}
    used = {i for p in posted if p["id"].startswith("comp-") for i in p.get("episodes", [])}
    fresh = [p["id"] for p in posted if not p.get("failed") and p["id"] in by_id
             and by_id[p["id"]].get("lang", "en") == lang and p["id"] not in used]
    if len(fresh) < 6:
        print(f"Only {len(fresh)} new {lang} episodes since the last compilation; waiting for 6.")
        return None
    pick = [by_id[i] for i in fresh[:10]]
    n = 1 + sum(1 for p in posted if p["id"].startswith(f"comp-{lang}-") and not p.get("failed"))
    clips = [Path(make_kids_shorts.render(ep, str(OUT))) for ep in pick]
    video = OUT / f"comp-{lang}-{n}.mp4"
    landscape(clips, video)
    lines = "\n".join(f"{i + 1}. {ep['title']}" for i, ep in enumerate(pick))
    entry = {"video": str(video.relative_to(ROOT)), "title": COMP_TITLE[lang].format(n=n, k=len(pick)),
             "description": COMP_INTRO[lang].format(k=len(pick)) + "\n\n" + lines + "\n\n" + (FOOTER_HI if lang == "hi" else FOOTER).replace("#shorts ", ""),
             "tags": sorted({t for ep in pick for t in ep.get("tags", [])})[:15] + ["Bolt and Momo", "kids cartoon compilation"],
             "category": "27", "privacy": "public", "made_for_kids": True}
    return f"comp-{lang}-{n}", [ep["id"] for ep in pick], entry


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
    if "--compilation" in sys.argv:
        lang = sys.argv[sys.argv.index("--compilation") + 1]
        made = compilation(lang, posted, episodes)
        if not made:
            return
        cid, ids, entry = made
        access = post_youtube.token()
        stamp = datetime.now(IST).isoformat(timespec="minutes")
        try:
            result = post_youtube.upload(access, entry)
        except post_youtube.urllib.error.HTTPError as e:
            sys.exit(f"Compilation upload failed ({e.code}): {e.read().decode()[:500]}")
        posted.append({"id": cid, "episodes": ids, "video_id": result["id"],
                       "privacy": result.get("status", {}).get("privacyStatus"), "posted_at": stamp})
        POSTED.write_text(json.dumps(posted, indent=2) + "\n")
        print(f"Uploaded {cid} as https://youtu.be/{result['id']}, made for kids.")
        return
    today = datetime.now(IST).date().isoformat()
    per_day = int(os.environ.get("KIDS_PER_DAY") or 3)
    made = sum(1 for p in posted if not p.get("failed") and not p["id"].startswith("comp-")
               and p["posted_at"].startswith(today))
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
