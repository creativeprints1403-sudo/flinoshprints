#!/usr/bin/env python3
"""Publish one-off Threads posts listed in social/threads-oneoff.json.

Each entry: {"id", "text", "topic_tag" (optional, one per post), "video" or
"image" (optional URL)}. Entries without "media_id" are posted once, then
"media_id", "permalink" and "posted_at" are written back. Used for posts that
aren't part of the product rotation, such as the AdCut offer for Goa shops.
Threads allows only one topic tag per post (1-50 chars, no "." or "&").
"""
import json
import os
import sys
import time
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

import post_threads as th

FILE = Path(__file__).resolve().parent.parent / "social" / "threads-oneoff.json"
IST = timezone(timedelta(hours=5, minutes=30))


def publish(user, token, entry):
    params = {"text": entry["text"], "access_token": token}
    if entry.get("topic_tag"):
        params["topic_tag"] = entry["topic_tag"]
    if entry.get("video"):
        params.update(media_type="VIDEO", video_url=entry["video"])
    elif entry.get("image"):
        params.update(media_type="IMAGE", image_url=entry["image"])
    else:
        params["media_type"] = "TEXT"
    container = th.post(f"{user}/threads", params)["id"]
    for _ in range(60):
        time.sleep(5)
        try:
            state = th.get(container, fields="status,error_message", access_token=token)
        except urllib.error.HTTPError:
            state = {}
        if state.get("status") in ("FINISHED", None):
            break
        if state.get("status") == "ERROR":
            raise th.ig.ApiError(f"Threads could not process the media: {state.get('error_message')}")
    media_id = th.post(f"{user}/threads_publish", {"creation_id": container, "access_token": token})["id"]
    try:
        link = th.get(media_id, fields="permalink", access_token=token).get("permalink")
    except urllib.error.HTTPError:
        link = None
    return media_id, link


def main():
    user, token = os.environ.get("THREADS_USER_ID") or "me", os.environ.get("THREADS_ACCESS_TOKEN")
    if not token:
        print("THREADS_ACCESS_TOKEN not set; skipping.")
        return
    entries = json.loads(FILE.read_text()) if FILE.exists() else []
    todo = [e for e in entries if not e.get("media_id")]
    if not todo:
        print("No new one-off posts.")
        return
    failed = False
    for e in todo:
        if len(e["text"]) > 500:
            print(f"{e['id']}: text is {len(e['text'])} characters; Threads allows 500.")
            failed = True
            continue
        try:
            media_id, link = publish(user, token, e)
        except th.ig.ApiError as err:
            print(f"Could not post {e['id']}: {err}")
            failed = True
            continue
        e.update(media_id=media_id, permalink=link,
                 posted_at=datetime.now(IST).isoformat(timespec="minutes"))
        FILE.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n")
        print(f"Posted {e['id']}: {link or media_id}")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
