#!/usr/bin/env python3
"""Find YouTube videos that have captions, and check which ones suit a learner. Standard library plus youtube-transcript-api.

  search.py "indonesian vlog for beginners" [--max 8] [--lang id] [--max-minutes 0]

Prints JSON: candidates with title, channel, length and caption type. Only videos whose captions exist in --lang
(when given, confirmed as the spoken language) and whose length is at most --max-minutes (0 = no limit, the default; longer videos are cut to their first 10 minutes later) are kept.
"""
import argparse
import json
import time
import re
import sys
import urllib.parse
import urllib.request

import ytnet

ytnet.install()

CAPTIONS_FILTER = "EgIoAQ%253D%253D"  # YouTube's own "Subtitles/CC" filter
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Accept-Language": "en-US,en;q=0.9",
    "Cookie": "CONSENT=PENDING+987; SOCS=CAI",
}


NO_CONNECTION = ("This computer cannot reach YouTube right now. A VPN, firewall or network filter is the usual cause: "
                 "turn it off for a moment or switch network, then try again.")
NET_ERRORS = ("SSLError", "URLError", "ConnectionError", "ConnectTimeout", "ReadTimeout", "Timeout", "TimeoutError",
              "ConnectionResetError", "ConnectionRefusedError", "gaierror", "ProxyError", "MaxRetryError")


def results(query: str) -> list:
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query) + "&sp=" + CAPTIONS_FILTER
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=20) as response:
        page = response.read().decode("utf-8", "replace")
    found = re.search(r"var ytInitialData = (\{.*?\});</script>", page, re.S)
    if not found:
        return []
    data = json.loads(found.group(1))
    out, seen = [], set()

    def walk(node):
        if isinstance(node, dict):
            renderer = node.get("videoRenderer")
            if renderer and renderer.get("videoId") and renderer["videoId"] not in seen:
                seen.add(renderer["videoId"])
                runs = renderer.get("title", {}).get("runs", [])
                out.append({
                    "video_id": renderer["videoId"],
                    "title": runs[0]["text"] if runs else "",
                    "channel": (renderer.get("ownerText", {}).get("runs") or [{}])[0].get("text", ""),
                    "length": renderer.get("lengthText", {}).get("simpleText", ""),
                    "thumbnail": f"https://i.ytimg.com/vi/{renderer['videoId']}/mqdefault.jpg",
                })
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(data)
    return out


def embeddable(video_id: str) -> bool:
    """Skip videos the game could not show (owner blocks other sites, age limit, blocked here, private)."""
    return ytnet.embed_ok(video_id) is not False


def minutes(length: str) -> float:
    parts = [int(p) for p in re.findall(r"\d+", length)]
    seconds = 0
    for p in parts:
        seconds = seconds * 60 + p
    return seconds / 60 if parts else 0.0


def captions(video_id: str, lang: str):
    """(caption type, spoken language confirmed). YouTube makes automatic captions only for the language that is
    actually spoken, so an automatic track in the target language is the proof; a subtitle track alone may be a translation."""
    from youtube_transcript_api import YouTubeTranscriptApi

    try:
        tracks = list(YouTubeTranscriptApi().list(video_id))
    except Exception as error:
        if type(error).__name__ in ("RequestBlocked", "IpBlocked", "TooManyRequests"):
            return "busy", False
        return None, False
    wanted = (lang or "").lower().split("-")[0]
    matching = [t for t in tracks if not wanted or t.language_code.lower().split("-")[0] == wanted]
    if not matching:
        return None, False
    kind = "written by a person" if any(not t.is_generated for t in matching) else "automatic"
    return kind, any(t.is_generated for t in matching)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("query")
    p.add_argument("--max", type=int, default=5)
    p.add_argument("--lang", default="")
    p.add_argument("--max-minutes", type=float, default=0.0)
    p.add_argument("--allow-unsure", action="store_true", help="also keep videos whose spoken language could not be confirmed")
    args = p.parse_args()
    from transcript import UNSUPPORTED, UNSUPPORTED_MSG
    if args.lang.lower().split("-")[0] in UNSUPPORTED:
        print(json.dumps({"error": "unsupported_language", "message": UNSUPPORTED_MSG}, ensure_ascii=False)); sys.exit(0)

    try:
        try:
            found = results(args.query)
        except Exception as error:
            if type(error).__name__ not in NET_ERRORS:
                raise
            ytnet.force()
            found = results(args.query)
    except Exception as error:
        if type(error).__name__ in NET_ERRORS:
            print(json.dumps({"error": "no_connection", "message": NO_CONNECTION}))
            sys.exit(2)
        print(json.dumps({"error": "search_failed", "message": f"YouTube search did not work from here ({type(error).__name__}). Ask the learner to paste a link instead."}))
        sys.exit(2)

    if not found:
        print(json.dumps({"error": "no_results", "message": "YouTube search gave no results. Try other search words; if that fails too, YouTube may be limiting this computer: if a VPN is on, turn it off or switch its server; otherwise wait a while (sometimes an hour or more), or ask the learner to paste a link."}))
        sys.exit(2)
    candidates, busy, checked = [], 0, 0
    for item in found:
        length = minutes(item["length"])
        if not item["length"] or (args.max_minutes and length > args.max_minutes) or length < 0.5:
            continue
        if not embeddable(item["video_id"]):
            continue
        if checked:
            time.sleep(1.5)  # spread the caption checks: many at once is what makes YouTube block this computer
        checked += 1
        kind, spoken = captions(item["video_id"], args.lang)
        if kind == "busy":
            busy += 1
            break
        if kind and (spoken or args.allow_unsure or not args.lang):
            candidates.append({**item, "captions": kind, "spoken_language_confirmed": spoken})
        if len(candidates) >= args.max:
            break
    if not candidates and busy:
        print(json.dumps({"error": "youtube_busy", "message": "YouTube is not giving captions to this computer right now. If a VPN is on, turn it off or switch to another server: many people share a VPN's address, so YouTube often blocks it, and waiting does not help. Otherwise it was too many requests in a short time: wait a while (sometimes an hour or more) and try again, or use another network (for example a phone hotspot)."}))
        sys.exit(2)
    candidates.sort(key=lambda c: c["captions"] != "written by a person")
    print(json.dumps({"query": args.query, "checked": len(found), "candidates": candidates, **({"youtube_busy": True} if busy else {})}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
