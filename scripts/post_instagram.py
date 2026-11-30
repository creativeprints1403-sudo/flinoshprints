#!/usr/bin/env python3
"""Publish the next due post from social/instagram-queue.json to Instagram.

Runs from .github/workflows/instagram.yml. Needs two repository secrets:
IG_USER_ID (the Instagram professional account id) and IG_ACCESS_TOKEN.
The token can come from "Instagram API with Instagram login" (starts with
IG, uses graph.instagram.com and is refreshed on every run so it doesn't
lapse) or from Facebook login (a Page token, uses graph.facebook.com).
Without them it does nothing.

Posts at most one entry per run: the oldest entry whose date (IST) is today
or up to STALE_DAYS earlier and that isn't yet in social/instagram-posted.json.
Older missed entries are skipped, since their order-by dates may have passed.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Another account (e.g. AdCut) can use its own files via IG_DIR, e.g. "social/adcut".
DIR = ROOT / os.environ.get("IG_DIR", "social")
QUEUE = DIR / "instagram-queue.json"
POSTED = DIR / "instagram-posted.json"
PRODUCTS = DIR / "instagram-products.json"
API = "https://graph.facebook.com/v21.0"
IG_API = "https://graph.instagram.com/v21.0"
IST = timezone(timedelta(hours=5, minutes=30))
STALE_DAYS = 2
SITE = "https://flinoshprints.com/"


class ApiError(Exception):
    pass


def call(path, params):
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(f"{API}/{path}", data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise ApiError(f"Instagram API error {e.code}: {e.read().decode()[:500]}")


def status(container, token):
    q = urllib.parse.urlencode({"fields": "status_code", "access_token": token})
    with urllib.request.urlopen(f"{API}/{container}?{q}", timeout=60) as r:
        return json.load(r).get("status_code")


def check(user, token):
    """Fail early, with a clear message, if the id or token is wrong."""
    q = urllib.parse.urlencode({"fields": "username", "access_token": token})
    try:
        with urllib.request.urlopen(f"{API}/{user}?{q}", timeout=60) as r:
            print(f"Connected to Instagram as @{json.load(r).get('username')}.")
    except urllib.error.HTTPError as e:
        sys.exit(f"Can't reach the Instagram account ({e.code}): {e.read().decode()[:500]}")
    if not os.environ.get("IG_DIR"):
        page = fb_page(token)
        if page:
            print(f"Will also share to Facebook Page: {page['name']} ({page['id']}).")


def fb_page(token):
    """The Facebook Page this token can post to (FB_PAGE_ID, else the first
    Page it manages), with that Page's own token. Instagram doesn't share
    API posts to Facebook by itself, so the poster shares them there too."""
    if API != "https://graph.facebook.com/v21.0":
        return None
    q = urllib.parse.urlencode({"fields": "id,name,access_token", "access_token": token})
    try:
        with urllib.request.urlopen(f"{API}/me/accounts?{q}", timeout=60) as r:
            pages = json.load(r).get("data", [])
    except urllib.error.HTTPError as e:
        print(f"Can't list Facebook Pages ({e.code}): {e.read().decode()[:300]}")
        return None
    want = os.environ.get("FB_PAGE_ID")
    pages = [p for p in pages if not want or p["id"] == want]
    if not pages:
        print("No Facebook Page available to this token.")
        return None
    return pages[0]


def fb_text(post):
    keep = [l for l in post["caption"].split("\n") if "link in bio" not in l]
    links = ("🛒 Shop on Amazon: " + (post.get("amazon") or "https://www.amazon.in/s?me=A27RXOS2FK94TR")
             + "\n💬 WhatsApp: https://wa.me/919579306816\n🌐 https://flinoshprints.com")
    body = "\n".join(keep).strip()
    while "\n\n\n" in body:
        body = body.replace("\n\n\n", "\n\n")
    parts = body.rsplit("\n\n", 1)  # keep hashtags last
    if len(parts) == 2 and parts[1].lstrip().startswith("#"):
        return f"{parts[0]}\n\n{links}\n\n{parts[1]}"
    return f"{body}\n\n{links}"


def share_facebook(token, post):
    """Post the same photo or video to the Facebook Page; never fatal."""
    page = fb_page(token)
    if not page:
        return None
    try:
        if post.get("video"):
            r = call(f"{page['id']}/videos", {"file_url": post["video"], "description": fb_text(post),
                                              "access_token": page["access_token"]})
        else:
            card = post.get("card")
            url = (SITE + card) if card and (ROOT / card).exists() else post["image"]
            r = call(f"{page['id']}/photos", {"url": url, "message": fb_text(post),
                                              "access_token": page["access_token"]})
        print(f"Shared to Facebook Page {page['name']} as {r.get('post_id') or r.get('id')}.")
        return r.get("post_id") or r.get("id")
    except ApiError as e:
        print(f"Facebook share failed: {e}")
        return None


def refresh(token):
    """Extend an Instagram-login token's 60-day life; failure isn't fatal."""
    q = urllib.parse.urlencode({"grant_type": "ig_refresh_token", "access_token": token})
    try:
        with urllib.request.urlopen(f"https://graph.instagram.com/refresh_access_token?{q}",
                                    timeout=60) as r:
            days = json.load(r).get("expires_in", 0) // 86400
            print(f"Token refreshed, valid for {days} more days.")
    except urllib.error.HTTPError as e:
        print(f"Token refresh failed ({e.code}); posting anyway.")


def media(entry):
    """The photo or video URL an entry posts (videos go out as Reels)."""
    return entry.get("video") or entry["image"]


BOOST = 10  # boosted entries (wedding, shagun) come round this many posts sooner


def next_product(posted, video=None):
    """The product posted longest ago (never-posted first), skipping any
    photo that went out in the last 3 days. Season products (those with an
    "until" date, like Christmas) come before everything else while in date.
    With video=True only Reels are picked, ordered by when they last went out
    (queued or rotated), with "boost" entries coming round sooner; with
    video=False only photos are picked."""
    if not PRODUCTS.exists():
        return None
    today = datetime.now(IST).date().isoformat()
    products = [p for p in json.loads(PRODUCTS.read_text()) if p.get("until", "9999") >= today]
    if video is not None:
        products = [p for p in products if bool(p.get("video")) == video]
    cutoff = (datetime.now(IST) - timedelta(days=3)).isoformat()
    recent = [p["key"] for p in posted if p["posted_at"] >= cutoff]
    fresh = [p for p in products if not any(k.endswith(media(p)) for k in recent)]
    if not fresh:
        return None
    if video:
        def last_out(p):
            hits = [i for i, e in enumerate(posted) if not e.get("failed") and e["key"].endswith(media(p))]
            return (hits[-1] if hits else -len(posted)) - (BOOST if p.get("boost") else 0)
        return min(fresh, key=last_out)
    last = {}
    for i, p in enumerate(posted):
        if p["key"].startswith("product:"):
            last[p["key"][8:]] = i
    return min(fresh, key=lambda p: ("until" not in p, last.get(media(p), -1), p.get("until", "")))


def reel_due(posted):
    """One Reel a day: Reels reach far more people than photo cards (insights,
    2026-11-30), so the day's first rotated post is a Reel unless a Reel
    (queued or rotated) already went out today; the other slot stays a photo."""
    today = datetime.now(IST).date().isoformat()
    return not any(p["posted_at"].startswith(today) and not p.get("failed") and p["key"].endswith(".mp4")
                   for p in posted)


def slot_due(posted):
    """With IG_SLOTS (IST times like "09:00,11:00"), post only while today's
    successful posts are fewer than the slots already passed. The workflow then
    runs often, so a late or dropped GitHub schedule just posts at the next run.
    Manual runs (FORCE=true) always post."""
    slots = [s.strip() for s in os.environ.get("IG_SLOTS", "").split(",") if s.strip()]
    if not slots or os.environ.get("FORCE") == "true":
        return True
    now = datetime.now(IST)
    passed = sum(now.strftime("%H:%M") >= s for s in slots)
    today = now.date().isoformat()
    made = sum(1 for p in posted if not p.get("failed") and p["posted_at"].startswith(today))
    print(f"{made} posted today, {passed} of {len(slots)} slots passed.")
    return made < passed


def main():
    user, token = os.environ.get("IG_USER_ID"), os.environ.get("IG_ACCESS_TOKEN")
    if not user or not token:
        print("IG_USER_ID / IG_ACCESS_TOKEN not set; skipping.")
        return
    global API
    if token.startswith("IG"):
        API = IG_API
        refresh(token)
    check(user, token)
    if os.environ.get("CHECK_ONLY") == "true":
        print("Check only; nothing posted.")
        return
    queue = json.loads(QUEUE.read_text()) if QUEUE.exists() else []
    posted = json.loads(POSTED.read_text()) if POSTED.exists() else []
    done = {p["key"] for p in posted}
    if not slot_due(posted):
        return
    now = datetime.now(IST).date()
    today, oldest = now.isoformat(), (now - timedelta(days=STALE_DAYS)).isoformat()
    due = [p for p in sorted(queue, key=lambda p: p["date"])
           if oldest <= p["date"] <= today and p["date"] + media(p) not in done]
    for _ in range(3):  # a broken photo is logged and skipped, then the next one is tried
        if due:
            post = due.pop(0)
            key = post["date"] + media(post)
        else:
            post = (next_product(posted, video=reel_due(posted))
                    or next_product(posted))
            if not post:
                print(f"Nothing due on {today}.")
                return
            key = "product:" + media(post)
        stamp = datetime.now(IST).isoformat(timespec="minutes")
        try:
            media_id = publish(user, token, post)
        except (ApiError, KeyError) as e:
            print(f"Could not post {key}: {e}")
            posted.append({"key": key, "failed": True, "posted_at": stamp})
            POSTED.write_text(json.dumps(posted, indent=2) + "\n")
            continue
        entry = {"key": key, "media_id": media_id, "posted_at": stamp}
        if not os.environ.get("IG_DIR"):  # AdCut has its own account and no Page here
            fb_id = share_facebook(token, post)
            if fb_id:
                entry["fb_id"] = fb_id
        posted.append(entry)
        POSTED.write_text(json.dumps(posted, indent=2) + "\n")
        print(f"Posted {key} as {media_id}.")
        return
    sys.exit("Three posts in a row failed; see above.")


PROMPTS = [  # (words in the title or caption, closing line that asks for a comment)
    (("christmas", "nativity", "poinsettia", "xmas"), "Comment XMAS and we'll send you prices 🎄"),
    (("wedding",), "Comment WEDDING and we'll send you designs and prices 💌"),
    (("invit",), "Comment INVITE and we'll send you designs and prices 💌"),
    (("shagun", "envelope"), "Which design would you pick? Tell us in the comments 👇"),
    (("calendar", "2027"), "Comment 2027 for bulk prices with your logo 📅"),
    (("bookmark",), "Which one would you keep for yourself? Tell us below 👇"),
]


def with_prompt(post):
    """The caption with a comment prompt before the hashtags (no post had any
    comments by 2026-11-30), unless it already ends by asking for one."""
    caption = post["caption"]
    if "comment" in caption.lower():
        return caption
    text = (post.get("title") or caption.split("\n\n")[0]).lower()  # a queued post has no title
    line = next((l for words, l in PROMPTS if any(w in text for w in words)),
                "Which one would you gift? Tell us in the comments 👇")
    parts = caption.rsplit("\n\n", 1)
    if len(parts) == 2 and parts[1].lstrip().startswith("#"):
        return f"{parts[0]}\n\n{line}\n\n{parts[1]}"
    return f"{caption}\n\n{line}"


def publish(user, token, post):
    params = {"caption": with_prompt(post), "access_token": token}
    if post.get("video"):
        params.update(media_type="REELS", video_url=post["video"], share_to_feed="true")
    else:
        # the premium watermarked card (scripts/make_post_cards.py) once it is built
        card = post.get("card")
        params["image_url"] = (SITE + card) if card and (ROOT / card).exists() else post["image"]
    container = call(f"{user}/media", params)["id"]
    for _ in range(60 if post.get("video") else 12):
        if status(container, token) in ("FINISHED", None):
            break
        time.sleep(5)
    return call(f"{user}/media_publish", {"creation_id": container, "access_token": token})["id"]


if __name__ == "__main__":
    main()
