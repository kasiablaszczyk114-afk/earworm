#!/usr/bin/env python3
"""Show the suggested videos with their thumbnails in the browser, so the learner can see them before choosing.

  choices.py <choices.json> [--title "Pick a video"] [--note "Say the number in the chat."]

choices.json: [{"video_id", "title", "channel", "length", "captions", "why"}, ...] (at most 6).
Writes ~/Documents/Earworm/choices.html and opens it. Prints {"ok": true, "file": ...}.
"""
import argparse
import html
import json
import re
import webbrowser
from pathlib import Path

ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
PAGE = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src https://i.ytimg.com; style-src 'unsafe-inline'">
<title>Earworm</title><style>
body{{margin:0;font-family:-apple-system,Segoe UI,Roboto,sans-serif;background:#f7f5f1;color:#1d1b19}}
main{{max-width:1040px;margin:0 auto;padding:32px 16px}} h1{{font-size:1.5rem;margin:0 0 6px}} .note{{color:#6b645c;margin:0 0 24px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:18px}}
.card{{background:#fff;border-radius:18px;overflow:hidden;box-shadow:0 2px 10px rgba(0,0,0,.07);text-decoration:none;color:inherit;display:block}}
.thumb{{position:relative}} .thumb img{{width:100%;aspect-ratio:16/9;object-fit:cover;display:block;background:#ddd}}
.num{{position:absolute;top:10px;left:10px;background:#2b4cff;color:#fff;font-weight:800;border-radius:12px;padding:4px 12px;font-size:1.2rem}}
.len{{position:absolute;bottom:8px;right:8px;background:rgba(0,0,0,.75);color:#fff;border-radius:6px;padding:2px 6px;font-size:.8rem}}
.body{{padding:14px 16px 18px}} .t{{font-weight:700;margin:0 0 4px}} .c{{color:#6b645c;font-size:.9rem;margin:0 0 8px}}
.why{{margin:0 0 8px;font-size:.95rem}} .cap{{display:inline-block;font-size:.8rem;background:#eef1ff;color:#2b4cff;border-radius:8px;padding:2px 8px}}
</style></head><body><main><h1>{title}</h1><p class="note">{note}</p><div class="grid">{cards}</div></main></body></html>"""
CARD = """<a class="card" href="https://www.youtube.com/watch?v={vid}" target="_blank" rel="noopener noreferrer">
<div class="thumb"><img src="https://i.ytimg.com/vi/{vid}/mqdefault.jpg" alt=""><span class="num">{n}</span><span class="len">{length}</span></div>
<div class="body"><p class="t">{t}</p><p class="c">{channel}</p><p class="why">{why}</p><span class="cap">{captions}</span></div></a>"""


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("file")
    p.add_argument("--title", default="Pick a video")
    p.add_argument("--note", default="Say the number in the chat.")
    args = p.parse_args()
    items = json.loads(Path(args.file).read_text(encoding="utf-8"))
    e = lambda x: html.escape(str(x or ""))[:300]
    cards = []
    for n, it in enumerate(items[:6], 1):
        vid = str(it.get("video_id", ""))
        if not ID.match(vid):
            continue
        cards.append(CARD.format(vid=vid, n=n, length=e(it.get("length")), t=e(it.get("title")), channel=e(it.get("channel")),
                                 why=e(it.get("why")), captions=e(it.get("captions"))))
    out = Path.home() / "Documents" / "Earworm" / "choices.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PAGE.format(title=e(args.title), note=e(args.note), cards="".join(cards)), encoding="utf-8")
    opened = False
    try:
        opened = webbrowser.open(out.as_uri())
    except Exception:
        pass
    print(json.dumps({"ok": True, "file": str(out), "opened": opened, "shown": len(cards)}))


if __name__ == "__main__":
    main()
