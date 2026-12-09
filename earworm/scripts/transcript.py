#!/usr/bin/env python3
"""Fetch a YouTube video's captions (first N minutes) as JSON. Needs: youtube-transcript-api."""
import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import ytnet

ytnet.install()

ID = re.compile(r"^[\w-]{11}$")


NO_CONNECTION = ("This computer cannot reach YouTube right now. A VPN, firewall or network filter is the usual cause: "
                 "turn it off for a moment or switch network, then try again.")
NET_ERRORS = ("SSLError", "URLError", "ConnectionError", "ConnectTimeout", "ReadTimeout", "Timeout", "TimeoutError",
              "ConnectionResetError", "ConnectionRefusedError", "gaierror", "ProxyError", "MaxRetryError")


def video_id(value: str) -> str:
    value = value.strip()
    if ID.match(value):
        return value
    parsed = urllib.parse.urlparse(value)
    host = (parsed.hostname or "").removeprefix("www.")
    if host == "youtu.be":
        found = parsed.path.lstrip("/").split("/")[0]
    elif host.endswith("youtube.com"):
        parts = [p for p in parsed.path.split("/") if p]
        found = urllib.parse.parse_qs(parsed.query).get("v", [""])[0] if parsed.path == "/watch" else (parts[1] if len(parts) > 1 and parts[0] in ("embed", "shorts", "live") else "")
    else:
        found = ""
    if not ID.match(found):
        raise ValueError("That does not look like a YouTube link.")
    return found


def embeddable(vid: str):
    """False when the game could not show the video (owner blocks other sites, age limit, blocked here, private)."""
    return ytnet.embed_ok(vid)


def title_of(vid: str):
    try:
        url = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={vid}")
        with urllib.request.urlopen(url, timeout=10) as response:
            return json.load(response).get("title")
    except Exception:
        return None


UNSUPPORTED = {"zh", "ja", "th", "lo", "km", "my", "bo", "ar", "he", "iw", "fa", "ur", "yi", "ps", "dv", "sd", "ug",
               "hi", "bn", "ta", "te", "gu", "pa", "mr", "kn", "ml", "ne", "si", "or", "as", "sa", "bho", "mai"}
UNSUPPORTED_MSG = "This language is not supported yet: it is written without spaces between words (e.g. Chinese, Japanese, Thai), from right to left (e.g. Arabic, Hebrew) or in an Indian script (e.g. Hindi, Bengali, Tamil). Offer another language."
TAG = re.compile(r"\[[^\]]*\]|♪")


def word_times(tracks, chosen, start: float, end: float) -> list:
    """When each word is spoken, from YouTube's automatic track in the same language (people-written tracks only
    have line times, and a line can last 10 s and hold several sentences). [] when there is no such track."""
    base = chosen.language_code.lower().split("-")[0]
    auto = [t for t in tracks if t.is_generated and t.language_code.lower().split("-")[0] == base]
    if not auto:
        return []
    try:
        data = json.loads(auto[0]._http_client.get(auto[0]._url + "&fmt=json3", timeout=20).text)
    except Exception:
        return []
    found = []
    for event in data.get("events", []):
        t0 = event.get("tStartMs")
        for seg in event.get("segs") or []:
            text = (seg.get("utf8") or "").strip()
            if t0 is None or not text:
                continue
            t = (t0 + seg.get("tOffsetMs", 0)) / 1000
            if start - 1 <= t < end + 30:
                found.append([round(t, 2), text])
    found.sort(key=lambda x: x[0])
    return found


BUSY = ("RequestBlocked", "IpBlocked", "TooManyRequests")
BUSY_MSG = "YouTube is not giving captions to this computer right now. If a VPN is on, turn it off or switch to another server: many people share a VPN's address, so YouTube often blocks it, and waiting does not help. Otherwise it was too many requests in a short time: wait a while (sometimes an hour or more) and try again, or use another network (for example a phone hotspot)."
CACHE = Path.home() / ".earworm" / "cache"


def cache_file(vid: str, start: float, minutes: float) -> Path:
    return CACHE / f"{vid}-{start:g}-{minutes:g}.json"


def from_cache(vid: str, lang: str, start: float, minutes: float):
    """Captions fetched in the last day (e.g. while checking suggestions), so choosing that video asks YouTube nothing again."""
    import time
    path = cache_file(vid, start, minutes)
    try:
        if time.time() - path.stat().st_mtime > 86400:
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if lang and data["result"]["language_code"].lower().split("-")[0] != lang.lower().split("-")[0]:
        return None
    return data


def retry_busy(call):
    """YouTube's 'too many requests' often lifts within a minute: wait once, then try again."""
    import time
    try:
        return call()
    except Exception as error:
        if type(error).__name__ not in BUSY:
            raise
        time.sleep(45)
        return call()


def out(data: dict) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=1))
    sys.exit(0 if "error" not in data else 2)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("url")
    p.add_argument("--lang", help="caption language code, e.g. id, es, fr")
    p.add_argument("--minutes", type=float, default=10.0)
    p.add_argument("--start", type=float, default=0.0, help="start second; the window is --minutes long from here")
    p.add_argument("--head", type=int, default=0, help="return only the first N lines (a quick look to check the spoken language)")
    p.add_argument("--sample", type=int, default=0, help="return only N lines spread over the whole window (a quick look for songs or another language)")
    args = p.parse_args()

    try:
        vid = video_id(args.url)
    except ValueError as error:
        out({"error": "bad_link", "message": str(error)})

    def finish(result: dict, words: list) -> None:
        saved = None
        if words and not args.head and not args.sample:
            folder = Path.home() / "Documents" / "Earworm" / vid
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "words.json").write_text(json.dumps({"lang": result["language_code"], "words": words}, ensure_ascii=False), encoding="utf-8")
            saved = str(folder / "words.json")
        lines = result["lines"]
        out({**result, "word_times": saved,
             "lines": lines[: args.head] if args.head else ([lines[round(i * (len(lines) - 1) / max(1, args.sample - 1))] for i in range(min(args.sample, len(lines)))] if args.sample else lines)})

    hit = from_cache(vid, args.lang or "", args.start, args.minutes)
    if hit:
        finish(hit["result"], hit["words"])

    if embeddable(vid) is False:
        out({"error": "not_embeddable", "message": "This video cannot play inside the game (its owner allows it only on YouTube, or it has an age limit, is blocked in this country or is private). Choose another video.", "video_id": vid})

    from youtube_transcript_api import YouTubeTranscriptApi

    def tracks_of():
        try:
            return retry_busy(lambda: list(YouTubeTranscriptApi().list(vid)))
        except Exception as error:
            if type(error).__name__ not in NET_ERRORS:
                raise
            ytnet.force()
            return retry_busy(lambda: list(YouTubeTranscriptApi().list(vid)))

    try:
        tracks = tracks_of()
    except Exception as error:
        name = type(error).__name__
        if name in NET_ERRORS:
            out({"error": "no_connection", "message": NO_CONNECTION, "video_id": vid})
        reason = {
            "TranscriptsDisabled": "This video has captions turned off.",
            "VideoUnavailable": "This video is unavailable or private.",
        }.get(name, BUSY_MSG if name in BUSY else f"YouTube would not give the captions ({name}).")
        out({"error": "youtube_busy" if name in BUSY else "no_captions", "message": reason, "video_id": vid})

    available = [{"code": t.language_code, "name": t.language.replace(" (auto-generated)", ""), "auto_generated": bool(t.is_generated)} for t in tracks]
    if not available:
        out({"error": "no_captions", "message": "This video has no captions.", "video_id": vid})

    chosen = None
    if args.lang:
        wanted = args.lang.lower()
        matches = [t for t in tracks if t.language_code.lower() == wanted] or [t for t in tracks if t.language_code.lower().split("-")[0] == wanted.split("-")[0]]
        if not matches:
            out({"error": "language_not_found", "message": f"No captions in '{args.lang}'.", "available": available, "video_id": vid})
        chosen = sorted(matches, key=lambda t: t.is_generated)[0]
    elif len({a["code"].split("-")[0] for a in available}) == 1:
        chosen = sorted(tracks, key=lambda t: t.is_generated)[0]
    else:
        out({"need_language": True, "message": "Several caption languages exist. Ask which language is spoken, then rerun with --lang.", "likely_spoken": sorted({a["code"] for a in available if a["auto_generated"]}), "available": available, "title": title_of(vid), "video_id": vid})

    if chosen.language_code.lower().split("-")[0] in UNSUPPORTED:
        out({"error": "unsupported_language", "message": UNSUPPORTED_MSG, "language_code": chosen.language_code, "video_id": vid})

    try:
        snippets = retry_busy(chosen.fetch)
    except Exception as error:
        name = type(error).__name__
        if name in NET_ERRORS:
            out({"error": "no_connection", "message": NO_CONNECTION, "video_id": vid})
        busy = name in BUSY
        out({"error": "youtube_busy" if busy else "no_captions", "message": BUSY_MSG if busy else f"YouTube would not give the captions ({name}).", "video_id": vid})
    end_limit = args.start + args.minutes * 60
    words = word_times(tracks, chosen, args.start, end_limit)
    # A people-written track can be only a note (e.g. one correction) while the speech is only in the automatic track.
    if not chosen.is_generated and words:
        written = sum(len(s.text.split()) for s in snippets if args.start <= float(s.start) < end_limit)
        auto = [t for t in tracks if t.is_generated and t.language_code.lower().split("-")[0] == chosen.language_code.lower().split("-")[0]]
        if auto and written < 0.3 * len(words):
            try:
                snippets = retry_busy(auto[0].fetch)
                chosen = auto[0]
            except Exception as error:
                name = type(error).__name__
                if name in NET_ERRORS:
                    out({"error": "no_connection", "message": NO_CONNECTION, "video_id": vid})
                if name in BUSY:
                    out({"error": "youtube_busy", "message": BUSY_MSG, "video_id": vid})
    lines = []
    for snippet in snippets:
        start = float(snippet.start)
        if start < args.start or start >= end_limit:
            continue
        text = " ".join(snippet.text.replace("\n", " ").split())
        if text:
            lines.append({"start": round(start, 1), "end": round(start + float(snippet.duration), 1), "text": text})
    total = float(snippets[-1].start + snippets[-1].duration) if len(snippets) else 0.0
    window = max(1.0, min(end_limit, total) - args.start)
    marks = [t for t, w in words if TAG.search(w)] if words else [l["start"] for l in lines for _ in TAG.findall(l["text"])]
    tags = len(marks)
    bins = {}
    for t in marks:
        bins[int((t - args.start) // 10)] = bins.get(int((t - args.start) // 10), 0) + 1
    music = sum(1 for n in bins.values() if n >= 2) / max(1, int(window // 10))
    talk = sorted(t for t, w in words if not TAG.search(w)) if words else []
    spoken = sum(min(b - a, 3.0) for a, b in zip(talk, talk[1:])) if talk else sum(l["end"] - l["start"] for l in lines if TAG.sub("", l["text"]).strip())
    result = {
        "video_id": vid,
        "title": title_of(vid),
        "language_code": chosen.language_code,
        "auto_generated": bool(chosen.is_generated),
        "available": available,
        "window": {"start": args.start, "end": min(end_limit, total), "video_seconds": round(total)},
        "cut": total > end_limit,
        "speech_share": round(min(1.0, spoken / window), 2),
        "sound_tags": tags,
        "music_share": round(min(1.0, music), 2),
        "lines": lines,
    }
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        cache_file(vid, args.start, args.minutes).write_text(json.dumps({"result": result, "words": words}, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    finish(result, words)


if __name__ == "__main__":
    main()
