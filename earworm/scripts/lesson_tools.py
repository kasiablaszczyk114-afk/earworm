#!/usr/bin/env python3
"""Earworm lesson tools: labels, validate lessons, build the Notion page and word rows, export to Anki. Standard library only.

  lesson_tools.py labels   NATIVE_LANGUAGE
  lesson_tools.py validate FOLDER/lesson-N.json
  lesson_tools.py rows     FOLDER
  lesson_tools.py database FOLDER
  lesson_tools.py page     FOLDER
  lesson_tools.py retime   FOLDER   (exact sentence times from transcript.json)
  lesson_tools.py anki     FOLDER [--out FILE]
"""
import argparse
import base64
import csv
import json
import re
import unicodedata
import sys
import zlib
from pathlib import Path

CONFIG = json.loads((Path(__file__).parent / "config.json").read_text(encoding="utf-8"))
ITEMS_MAX = 100
WORDS_PER_LESSON = {"A0": 8, "A1": 8, "A2": 10, "B1": 15, "B2": 16, "C1": 16, "C2": 16}
MIN_ANSWER_WORDS = {"A0": 3, "A1": 4, "A2": 6, "B1": 8, "B2": 10, "C1": 12, "C2": 14}
CATEGORIES = ["verb", "linking_word", "adjective", "noun", "adverb", "pronoun", "preposition", "question_word", "number", "expression", "other"]


def _marks() -> str:
    """Every combining mark (Hindi vowel signs, Vietnamese tones…) as a regex class body: they belong to the word."""
    import unicodedata
    out, start, prev = [], None, None
    for c in range(0x300, 0x20000):
        if unicodedata.category(chr(c)).startswith("M"):
            if start is None:
                start = c
            prev = c
        elif start is not None:
            out.append(f"\\u{start:04x}" if start == prev else f"\\U{start:08x}-\\U{prev:08x}"); start = None
    return "".join(out)


W = r"[\w" + _marks() + r"]"
WORD = re.compile(W + "+")


def tokens(text: str):
    return WORD.findall(unicodedata.normalize("NFC", text.lower()))


def contains(haystack: str, needle: str) -> bool:
    n = tokens(needle)
    h = tokens(haystack)
    return bool(n) and any(h[i : i + len(n)] == n for i in range(len(h) - len(n) + 1))


def _close(a: str, b: str) -> bool:
    if any(c.isdigit() for c in a + b):
        return False
    n = min(len(a), len(b))
    k = 0
    while k < n and a[k] == b[k]:
        k += 1
    return max(len(a), len(b)) <= 1.8 * max(n, 1) and (k >= 4 or (n >= 3 and k >= 0.6 * n))


def form_only(right: str, wrong: str) -> bool:
    """True when a wrong option differs from the right one only in word forms (person, gender, tense) or tiny words."""
    import difflib
    a, b = tokens(right), tokens(wrong)
    if a == b:
        return False
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op != "replace":
            return False
        left, right_ = a[i1:i2], b[j1:j2]
        pairs = sum(1 for x in left if any(_close(x, y) for y in right_))
        loose = [x for x in left + right_ if len(x) > 3 and not any(_close(x, y) for y in (right_ if x in left else left))]
        if not pairs or len(loose) > 1:
            return False
        only_l = [x for x in left if not any(_close(x, y) for y in right_)]
        only_r = [y for y in right_ if not any(_close(x, y) for x in left)]
        if only_l and only_r and max(len(x) for x in only_l + only_r) >= 3:
            return False
    return True


def load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


NOTION_PREFIXES = ("https://www.notion.so/", "https://notion.so/", "https://app.notion.com/")
BONUS_KINDS = ("place", "emoji", "lie", "song")


def check_bonus(lesson: dict) -> list:
    """The surprises waiting at the bottom of world 2, 3, 4… of a video."""
    out, kinds, badges = [], [], {str((lesson.get("treasure") or {}).get("badge", "")).strip().lower()}
    bonus = lesson.get("bonus") or []
    if not isinstance(bonus, list) or len(bonus) < 3:
        return ["Each lesson needs 'bonus': at least 3 surprises for the deeper worlds (kinds: place, lie, emoji, song)."]
    for n, b in enumerate(bonus, 1):
        k = b.get("kind")
        if k not in BONUS_KINDS:
            out.append(f"Bonus {n}: kind must be one of {', '.join(BONUS_KINDS)}."); continue
        kinds.append(k)
        if not (b.get("emoji") and str(b.get("badge", "")).strip() and len(str(b.get("note", ""))) >= 30):
            out.append(f"Bonus {n}: needs emoji, badge and a note of at least one full sentence.")
        bd = str(b.get("badge", "")).strip().lower()
        if bd in badges:
            out.append(f"Bonus {n}: badge {b.get('badge')!r} is already used; every badge must differ.")
        badges.add(bd)
        opts = b.get("options", [])
        if k != "song" and (not isinstance(opts, list) or len(opts) != 3 or len({str(o).strip().lower() for o in opts}) != 3):
            out.append(f"Bonus {n}: needs exactly 3 different 'options' (the right one first; for 'lie' the made-up statement first).")
        if k == "place":
            la, lo = b.get("lat"), b.get("lng")
            if not (isinstance(la, (int, float)) and isinstance(lo, (int, float)) and -90 <= la <= 90 and -180 <= lo <= 180):
                out.append(f"Bonus {n}: a place needs 'lat' and 'lng' of a famous public spot (numbers).")
            if len(b.get("hints", [])) != 3:
                out.append(f"Bonus {n}: a place needs 3 'hints' in the language being learned, simple, from easy to give-away.")
        if k == "emoji" and not str(b.get("puzzle", "")).strip():
            out.append(f"Bonus {n}: an emoji riddle needs 'puzzle' (2 to 4 emoji).")
        if k == "song" and not str(b.get("search", "")).strip():
            out.append(f"Bonus {n}: a song needs 'search' (artist + title, used for a YouTube search).")
    if len(set(kinds)) < min(3, len(kinds)):
        out.append("Use at least 3 different bonus kinds, so every world feels new.")
    return out


def norm_tok(x: str) -> str:
    return re.sub(r"[^\w]", "", x.lower())


def validate(lesson: dict) -> dict:
    problems, warnings = [], []
    sentences = lesson.get("sentences", [])
    passage = " ".join(s["text"] for s in sentences)
    level = lesson.get("level", "A1")
    recap = bool(lesson.get("recap"))
    picked = bool(lesson.get("_items"))  # new-style course: the words live in course.json `items`, the learner picks them

    if not lesson.get("_has_labels", True):
        problems.append("No labels in the learner's language yet: run `lesson_tools.py labels <native>` and save the translation where it says.")
    if not sentences:
        problems.append("No sentences: the player needs the lesson's sentences with start and end times.")
    previous = -1.0
    playable = 0
    for n, s in enumerate(sentences, 1):
        if not (isinstance(s.get("start"), (int, float)) and isinstance(s.get("end"), (int, float)) and s["end"] > s["start"] >= previous):
            problems.append(f"Sentence {n} has bad or out-of-order times.")
        else:
            previous = s["start"]
        if not s.get("text") or not s.get("translation"):
            problems.append(f"Sentence {n} is missing its text or translation.")
        else:
            text, tr = s["text"].strip(), s["translation"].strip()
            if len(tokens(text)) >= 2 and tokens(text) == tokens(tr):
                problems.append(f"Sentence {n} was not translated: {text!r}")
            ratio = len(tr) / max(len(text), 1)
            if len(tokens(text)) >= 4 and not 0.35 <= ratio <= 3.0:
                warnings.append(f"Sentence {n}: the translation's length looks off ({len(text)} vs {len(tr)} characters). Check it is complete and faithful.")
            if re.match(r"(?i)^\s*(translation|tłumaczenie|traducci|traduction)\s*[:\-]", tr):
                problems.append(f"Sentence {n}: the translation starts with a label. Give only the translation.")
            wrong = s.get("wrong", [])
            if len(wrong) >= 2:
                playable += 1
                if any(w.strip().lower() == tr.lower() for w in wrong) or len({w.strip().lower() for w in wrong}) < len(wrong):
                    problems.append(f"Sentence {n}: the wrong options must differ from the translation and from each other.")
                for w in wrong:
                    if form_only(tr, w):
                        problems.append(f"Sentence {n}: wrong option {w!r} only changes the person, gender or tense. That is guessable from the video. Change a noun, verb, adjective or number, or add a negation, and keep the person and tense as in the translation.")
                lens = [len(w) for w in wrong]
                if len(tr) >= 20 and (len(tr) > 1.45 * max(lens) or len(tr) < 0.65 * min(lens)):
                    problems.append(f"Sentence {n}: the right translation is much longer or shorter than the wrong options, so its length gives it away. Make all three about the same length.")

    if len([s for s in sentences if len(tokens(s.get("text", ""))) >= 2]) >= 4 and playable < 4:
        problems.append("The game needs near-miss wrong options ('wrong': 2 plausible but wrong translations) on at least 4 sentences. They must be close in wording and clearly wrong in meaning, never the same meaning.")
    if lesson.get("number", 1) > 1 and not picked:
        review = [r for r in lesson.get("review_words", []) if r.get("term") and r.get("translation")]
        if len(review) < 4:
            problems.append("Lessons 2 and 3 need review words: build lesson 1 first (they are taken from the earlier lessons' words automatically).")
    if lesson.get("total") != 3:
        warnings.append("Every video should have exactly 3 lessons ('total': 3): the worm digs a third of the way per lesson.")
    treasure = lesson.get("treasure") or {}
    if not (treasure.get("emoji") and treasure.get("name") and len(str(treasure.get("note", ""))) >= 30):
        problems.append("Each lesson needs a 'treasure' for the game: {emoji, name, note}. A fun surprise from the language or culture (funny saying, slang, wordplay, custom or unwritten rule), not the video's topic, with a note of 2 or 3 short sentences.")
    else:
        import unicodedata
        fold = lambda x: "".join(c for c in unicodedata.normalize("NFKD", str(x).lower()) if not unicodedata.combining(c))
        seen_in_video = " ".join([str(lesson.get("title", ""))] + [str(x.get("text", "")) for x in lesson.get("sentences", []) if isinstance(x, dict)])
        if len(fold(treasure["name"])) >= 4 and fold(treasure["name"]) in fold(seen_in_video):
            problems.append(f"The treasure {treasure['name']!r} comes straight from the video, so it is no surprise. Pick something from the language or culture the video does not mention.")
        if not str(treasure.get("badge", "")).strip():
            problems.append("The treasure needs a 'badge': the object the learner collects, a noun in the learner's language that matches the emoji (for example 'Królik' for 🐰).")
        problems.extend(check_bonus(lesson))
        if len(str(treasure["name"])) > 120:
            problems.append("The treasure name is longer than 120 characters: shorten it.")
    if not lesson.get("language_tag"):
        warnings.append("No 'language_tag' (for example id-ID): the pronunciation game will be skipped.")

    words = lesson.get("words", [])
    target = WORDS_PER_LESSON.get(str(lesson.get("level", "")).upper()[:2], 10)
    if picked and words:
        problems.append("This course has `items` in course.json: the lesson files hold no `words` (leave \"words\": []); every word and phrase goes into `items`.")
    if not recap and not picked and not target - 3 <= len(words) <= target + 2:
        warnings.append(f"{len(words)} new words; {target} is the target at this level (fewer only if the video has no more useful ones).")
    if len(words) > 16:
        problems.append(f"{len(words)} words; the game holds at most 16 per lesson (the rest would never be practised). Keep the best 16; put others in course.json `more_words`.")
    for w in words:
        if not w.get("translation") or not w.get("term"):
            problems.append(f"Word '{w.get('term')}' needs a term and a translation.")
        sit = str(w.get("situation", "")).strip()
        if not sit:
            warnings.append(f"Word '{w.get('term')}' has no 'situation': the player skips the situation round for it.")
        elif any(x and x.lower() in sit.lower() for x in (str(w.get("term", "")).strip(), str(w.get("translation", "")).strip())):
            problems.append(f"Word '{w.get('term')}': the 'situation' must not contain the phrase or its translation (it gives the answer away).")
        if len(str(w.get("note", "")).strip()) < 12:
            problems.append(f"Word '{w['term']}' needs a 'note': one or two sentences on what it really means and how it is used, beyond the direct translation.")
        elif w.get("frequency") not in ("high", "medium", "low"):
            problems.append(f"Word '{w['term']}' needs 'frequency': high, medium or low (how common it is in everyday speech).")
        elif w.get("category") not in CATEGORIES:
            problems.append(f"Word '{w['term']}' has category '{w.get('category')}'; use one of {CATEGORIES}.")
        if w.get("example") and not contains(passage, w["example"]):
            problems.append(f"Example for '{w['term']}' is not word for word in this lesson's sentences: {w['example']!r}")
        if w.get("term") and w.get("example") and not contains(w["example"], w["term"]):
            problems.append(f"Example for '{w['term']}' does not contain the word.")
    phrases = [w for w in words if len(tokens(w.get("term", ""))) >= 2]
    level = str(lesson.get("level", "")).upper()[:2]
    if words and level in ("B1", "B2", "C1", "C2") and len(phrases) * 2 < len(words):
        problems.append(f"Level {level}: only {len(phrases)} of {len(words)} words are phrases. At B1 and up at least half should be useful chunks from the video (2 to 4 words, category 'expression', exactly as spoken).")
    if level in ("B1", "B2", "C1", "C2"):
        basic = [w["term"] for w in words if len(tokens(w.get("term", ""))) == 1 and str(w.get("frequency", "")).lower() == "high"]
        if basic:
            problems.append(f"Level {level}: {', '.join(basic)} are very common single words a {level} learner already knows. Drop them, or teach the useful chunk around them instead.")
    if words and level in ("A0", "A1", "A2"):
        most = {"A0": 2, "A1": len(words) // 3, "A2": len(words) // 2}[level]
        if len(phrases) > most:
            problems.append(f"Level {level}: {len(phrases)} phrases ({', '.join(w['term'] for w in phrases)}); at most {most}. A beginner first learns the basic single words (see the A0–A2 rule in SKILL.md); keep only short, transparent fixed phrases.")
        try:
            lang = str(lesson.get("language_tag", "")).split("-")[0].lower()
            rk = _ranks(lang) if lang else {}
        except Exception:
            rk = {}
        if rk:
            hi = BAND[level][1]
            rare = [w["term"] for w in words if any((_rank_of(rk, x)[0] if _rank_of(rk, x)[0] is not None else 10 ** 6) >= hi * 2 for x in tokens(w.get("term", "")))]
            if rare:
                warnings.append(f"Level {level}: {', '.join(rare)} not among the ~{hi * 2} most common words of the language. Prefer common everyday words from `LT vocab` (a rare word only if it is the heart of the video).")
        long = [w["term"] for w in phrases if len(tokens(w["term"])) > 3]
        if long:
            problems.append(f"Level {level}: {', '.join(long)} too long for a beginner; at most 3 words per phrase.")
    for w in words:
        if w.get("term") and not w.get("example"):
            problems.append(f"Word '{w['term']}' needs its 'example' sentence from this lesson: words are always learned in context.")
    seen = [w["term"].lower() for w in words if w.get("term")]
    if len(seen) != len(set(seen)):
        problems.append("A word is listed twice.")

    compose = lesson.get("compose")
    if not isinstance(compose, dict) or not compose.get("examples"):
        warnings.append("No `compose`: the learner gets no 'make your own sentence' task after the third game (see SKILL.md, Compose).")
    else:
        ex = [e for e in compose["examples"] if isinstance(e, dict) and e.get("text") and e.get("translation")]
        if len(ex) != 3:
            problems.append("`compose.examples` needs exactly 3 items, each with text and translation.")
        beginner = str(level).upper()[:2] in ("A0", "A1", "A2")
        if not beginner and not compose.get("task"):
            problems.append("B1 and up: `compose.task` is the sentence to say, in the learner's language; examples[0] is its answer.")
        if beginner and compose.get("task"):
            problems.append("A0–A2: leave `compose.task` empty; the learner makes a free sentence from the lesson's words.")
        known = {norm_tok(x) for t in [passage] + [w.get("term", "") for w in lesson.get("words", [])] for x in tokens(t)}
        for e in ex:
            tk = [norm_tok(x) for x in tokens(e["text"])]
            new = [x for x in tk if x and x not in known]
            if tk and len(new) / len(tk) > 0.2:
                warnings.append(f"compose example uses words not in this lesson: {', '.join(new)} ({e['text']!r}); keep at least 80% from the lesson.")
    return {"ok": not problems, "problems": problems, "warnings": warnings}


def esc(text: str) -> str:
    out = str(text).replace("\\", "\\\\")
    for char in "*_<>|$`":
        out = out.replace(char, "\\" + char)
    return out


HERE = Path(__file__).parent
HOME = Path.home() / "Documents" / "Earworm"
UI_EN = json.loads((HERE / "ui_en.json").read_text(encoding="utf-8"))
# p_bookmark is shown only from the label packs built into the player (English otherwise), so it never adds to the link
PLAYER_KEYS = ["lesson", "word_direct", "word_really"] + [k for k in UI_EN if k.startswith(("p_", "h_")) and k != "p_bookmark"]
COURSE_KEYS = ["language", "native", "level", "video_id", "title", "language_tag", "native_label", "language_label", "total", "treasure", "bonus", "words_db_url"]


def slug(native: str) -> str:
    return re.sub(r"[^a-z]+", "-", str(native).strip().lower()).strip("-") or "english"


def label_file(native: str):
    """The learner's own saved labels win over the ones shipped with the skill."""
    for path in (HOME / f"ui-{slug(native)}.json", HERE / "ui" / f"{slug(native)}.json"):
        if path.exists():
            return path
    return None


def labels_for(native: str, explicit=None) -> dict:
    merged = dict(UI_EN)
    shipped = HERE / "ui" / f"{slug(native)}.json"
    if shipped.exists():
        merged.update({k: v for k, v in json.loads(shipped.read_text(encoding="utf-8")).items() if k in UI_EN and isinstance(v, str) and v.strip()})
    source = explicit
    if not source and slug(native) != "english":
        path = label_file(native)
        source = json.loads(path.read_text(encoding="utf-8")) if path else {}
    merged.update({k: v for k, v in (source or {}).items() if k in UI_EN and isinstance(v, str) and v.strip()})
    if shipped.exists():  # shipped wording is kept up to date, so it wins over a copy saved in an old lesson
        merged.update({k: v for k, v in json.loads(shipped.read_text(encoding="utf-8")).items() if k in UI_EN and isinstance(v, str) and v.strip()})
    return merged


def has_labels(native: str, explicit=None) -> bool:
    return slug(native) == "english" or bool(explicit) or label_file(native) is not None


def ui_for(lesson: dict) -> dict:
    return lesson["ui"] if isinstance(lesson.get("ui"), dict) and len(lesson["ui"]) >= len(UI_EN) else labels_for(lesson.get("native", ""), lesson.get("ui"))


def validate_items(folder) -> dict:
    """The video's word list (course.json `items`): the learner picks 12, then 8 per lesson, from it."""
    folder = Path(folder)
    course, problems, warnings = load_course(folder), [], []
    items, topics = course.get("items", []), [str(x).strip() for x in course.get("topics", []) if str(x).strip()]
    level = str(course.get("level", "")).upper()[:2]
    sents = {}
    for p in lesson_files(folder):
        for x in json.loads(p.read_text(encoding="utf-8")).get("sentences", []):
            sents[x.get("text", "").strip()] = x.get("translation", "")
    if not isinstance(items, list) or not items:
        return {"ok": False, "problems": ["course.json has no `items`: the list of the video's words and phrases the learner picks from."], "warnings": []}
    if len(items) > ITEMS_MAX:
        problems.append(f"{len(items)} items; at most {ITEMS_MAX}. Keep the most common and useful ones.")
    if len(items) < 50:
        warnings.append(f"Only {len(items)} items; aim for at least 50 (3 lessons use 28, every extra lesson 8 more). Look through the whole transcript again for phrases and constructions. Keep fewer only if the video truly has no more at this level; then add the short-list line to the final message.")
    if not 2 <= len(topics) <= 8 or (len(items) >= 30 and len(topics) < 4):
        problems.append(f"{len(topics)} topics; give 4 to 8 (2 or 3 only for a very short list), named after what this video is about, in the learner's language.")
    used, seen = set(), set()
    for w in items:
        term = str(w.get("term", "")).strip()
        if not term or not str(w.get("translation", "")).strip():
            problems.append(f"Item {term or w!r} needs a term and a translation."); continue
        if term.lower() in seen:
            problems.append(f"'{term}' is listed twice.")
        seen.add(term.lower())
        if w.get("topic") not in topics:
            problems.append(f"'{term}': topic {w.get('topic')!r} is not one of `topics`.")
        else:
            used.add(w["topic"])
        if len(str(w.get("note", "")).strip()) < 12:
            problems.append(f"'{term}' needs a 'note': one or two sentences on what it really means and how it is used.")
        if w.get("category") not in CATEGORIES:
            problems.append(f"'{term}' has category {w.get('category')!r}; use one of {CATEGORIES}.")
        if w.get("frequency") not in ("high", "medium", "low"):
            problems.append(f"'{term}' needs 'frequency': high, medium or low.")
        ex = str(w.get("example", "")).strip()
        if not ex or ex not in sents:
            problems.append(f"'{term}': the example must be one sentence of the lessons, word for word: {ex!r}")
        elif not contains(ex, term):
            problems.append(f"'{term}': its example does not contain it.")
        elif str(w.get("example_translation", "")).strip() != str(sents[ex]).strip():
            problems.append(f"'{term}': example_translation must equal that sentence's translation in the lesson.")
        n = len(tokens(term))
        if n == 1 and w.get("category") in ("preposition", "linking_word"):
            problems.append(f"'{term}' is a little word on its own. Little words are only learned inside a phrase of the video (e.g. 'di kantor', 'pergi ke'): drop it or teach the phrase.")
        if n > 4:
            warnings.append(f"'{term}' has {n} words: the fill-the-gap round takes at most 4, so it is only practised by meaning.")
    for x in topics:
        if x not in used:
            problems.append(f"Topic {x!r} has no items: drop it.")
    good = [w for w in items if str(w.get("term", "")).strip()]
    phrases = [w for w in good if len(tokens(w["term"])) >= 2]
    if level in ("B1", "B2", "C1", "C2"):
        if len(phrases) * 2 < len(good):
            problems.append(f"Level {level}: only {len(phrases)} of {len(good)} items are phrases. At B1 and up about 70% are chunks and constructions from the video (see SKILL.md).")
        basic = [w["term"] for w in good if len(tokens(w["term"])) == 1 and w.get("frequency") == "high"]
        if basic:
            problems.append(f"Level {level}: {', '.join(basic[:12])} are very common single words a {level} learner already knows. Drop them, or teach the chunk around them.")
    if level in ("A0", "A1", "A2"):
        most = {"A0": max(2, len(good) // 6), "A1": len(good) // 3, "A2": len(good) // 2}[level]
        if len(phrases) > most:
            warnings.append(f"Level {level}: {len(phrases)} phrases of {len(good)} items; about {most} at most. A beginner first learns basic single words; keep short, clear everyday phrases.")
        long = [w["term"] for w in phrases if len(tokens(w["term"])) > 3]
        if long:
            problems.append(f"Level {level}: {', '.join(long)} too long for a beginner; at most 3 words per phrase.")
    return {"ok": not problems, "items": len(good), "phrases": len(phrases), "topics": len(topics), "problems": problems, "warnings": warnings}

def lesson_files(folder) -> list:
    return sorted(Path(folder).glob("lesson-*.json"), key=lambda p: int(re.sub(r"\D", "", p.stem) or 0))


def load_course(folder) -> dict:
    path = Path(folder) / "course.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def load_lesson(path) -> dict:
    """A lesson file holds only its own content; the course file and the scripts fill in the rest."""
    path = Path(path)
    lesson = json.loads(path.read_text(encoding="utf-8"))
    course = load_course(path.parent)
    for key in COURSE_KEYS:
        if lesson.get(key) in (None, "", {}) and course.get(key) not in (None, ""):
            lesson[key] = course[key]
    lesson.setdefault("total", 3)
    if not lesson.get("number"):
        lesson["number"] = int(re.sub(r"\D", "", path.stem) or 1)
    if not lesson.get("notion_url") and lesson.get("words_db_url"):
        lesson["notion_url"] = lesson["words_db_url"]
    state = path.parent / "state.json"
    if not lesson.get("course_url") and state.exists():
        lesson["course_url"] = json.loads(state.read_text(encoding="utf-8")).get("course_page_url", "")
    explicit = lesson.get("ui") or course.get("ui")
    pack = label_file(lesson.get("native", "")) if not explicit else None
    lesson["_pack"] = slug(lesson.get("native", "")) if pack and pack.parent == HERE / "ui" else ""
    lesson["_has_labels"] = has_labels(lesson.get("native", ""), explicit)
    lesson["ui"] = labels_for(lesson.get("native", ""), explicit)
    lesson["_more"] = [w for w in course.get("more_words", []) if isinstance(w, dict) and w.get("term") and w.get("translation")]
    # new-style course: one list of the video's words and phrases; the learner picks what to play
    lesson["_topics"] = [str(x).strip() for x in course.get("topics", []) if str(x).strip()][:8]
    lesson["_items"] = [w for w in course.get("items", []) if isinstance(w, dict) and w.get("term") and w.get("translation")][:ITEMS_MAX]
    lesson["_others"] = [x for p in lesson_files(path.parent) if p != path for x in json.loads(p.read_text(encoding="utf-8")).get("sentences", [])]
    if lesson["number"] > 1 and not lesson["_items"]:
        lesson["review_words"] = review_from(path.parent, lesson["number"])
    return lesson


def review_from(folder, number: int) -> list:
    """Spaced repetition: up to 15 of the most common words from the earlier lessons, taken in turns."""
    rank = {"high": 0, "medium": 1, "low": 2}
    pools = []
    for p in lesson_files(folder):
        n = int(re.sub(r"\D", "", p.stem) or 0)
        if n < number:
            words = json.loads(p.read_text(encoding="utf-8")).get("words", [])
            pools.append(sorted(words, key=lambda w: rank.get(w.get("frequency"), 1)))
    out = []
    while len(out) < 15 and any(pools):
        for pool in pools:
            if pool and len(out) < 15:
                w = pool.pop(0)
                out.append({"term": w.get("term", ""), "translation": w.get("translation", ""), "example": w.get("example", ""), "situation": w.get("situation", "")})
    return out


def fmt(template: str, **values) -> str:
    for key, value in values.items():
        template = template.replace("{" + key + "}", str(value))
    return template


def lesson_data(lesson: dict, mode: str = "") -> dict:
    ui = ui_for(lesson)
    ordered = sorted(lesson["sentences"], key=lambda s: s["start"])[:200]
    rows = [[s["text"], s["translation"], round(s["start"], 1), round(s["end"], 1), s.get("wrong", [])[:2]] for s in ordered]
    words = [[w["term"], w["translation"], w.get("example", ""), w.get("category", "other"), w.get("frequency", "medium"), w.get("note", ""), w.get("situation", "")] for w in lesson.get("words", [])[:16]]
    data = {"v": lesson["video_id"], "t": lesson.get("title", ""), "n": lesson["number"], "s": rows, "w": words, "L": lesson.get("language_tag", "")}
    if lesson.get("_pack"):
        data["l"] = lesson["_pack"]
    elif (HERE / "ui" / f"{slug(lesson.get('native', ''))}.json").exists():
        data["l"] = slug(lesson["native"])  # the player ships these labels, so the link only names the pack
    elif slug(lesson.get("native", "")) != "english":
        data["u"] = {k: ui[k] for k in PLAYER_KEYS}
    data["o"] = lesson.get("total", 3)
    others = sorted(lesson.get("_others", []), key=lambda s: s["start"])[:400]
    if others:
        data["X"] = [[s["text"], s["translation"], round(s["start"], 1), round(s["end"], 1)] for s in others]
    review = [[r["term"], r["translation"]] + ([r["situation"]] if r.get("situation") else []) for r in lesson.get("review_words", [])[:15] if r.get("term") and r.get("translation")]
    if review:
        data["R"] = review
    notion = lesson.get("notion_url", "")
    if isinstance(notion, str) and notion.startswith(NOTION_PREFIXES):
        data["N"] = notion
    course_url = lesson.get("course_url", "")
    if isinstance(course_url, str) and course_url.startswith(NOTION_PREFIXES):
        data["C"] = course_url
    treasure = lesson.get("treasure")
    if treasure:
        data["T"] = [treasure.get("emoji", ""), treasure.get("name", ""), treasure.get("note", ""), treasure.get("badge", "")]
    bonus = [b for b in lesson.get("bonus", []) if isinstance(b, dict) and b.get("kind") in BONUS_KINDS]
    if bonus:
        data["B"] = [{k: v for k, v in {"k": b["kind"], "e": b.get("emoji", ""), "b": b.get("badge", ""), "n": b.get("name", ""), "t": b.get("note", ""),
                      "o": b.get("options", [])[:3], "h": b.get("hints", [])[:3], "p": b.get("puzzle", ""), "q": b.get("search", ""),
                      "la": b.get("lat"), "lo": b.get("lng")}.items() if v not in ("", [], None)} for b in bonus[:6]]
    compose = lesson.get("compose")
    if isinstance(compose, dict):
        ex = [[e["text"], e["translation"]] for e in compose.get("examples", [])[:3] if isinstance(e, dict) and e.get("text") and e.get("translation")]
        if ex:
            data["Y"] = [compose.get("task", "") or "", ex]
    if mode:
        data["m"] = mode
    return data


def pack(data: dict) -> str:
    """The data travels after the '#' of the player link, which browsers never send to a server."""
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    deflate = zlib.compressobj(9, zlib.DEFLATED, -15)
    return base64.urlsafe_b64encode(deflate.compress(raw) + deflate.flush()).decode().rstrip("=")


def encode(lesson: dict, mode: str = "") -> str:
    return pack(lesson_data(lesson, mode))


def encode_course(lessons: list, mode: str = "") -> str:
    """One link for the whole video: every sentence once, and per lesson only its range, words and review."""
    data = lesson_data(lessons[0], mode)
    rows, seen = [], {}
    for l in lessons:
        for s in sorted(l["sentences"], key=lambda s: s["start"]):
            key = (round(s["start"], 1), s["text"])
            if key not in seen:
                seen[key] = len(rows)
                rows.append([s["text"], s["translation"], round(s["start"], 1), round(s["end"], 1), s.get("wrong", [])[:2]])
    order = sorted(range(len(rows)), key=lambda j: rows[j][2])
    remap = {old: new for new, old in enumerate(order)}
    rows = [rows[j] for j in order]
    course = []
    for l in lessons:
        d = lesson_data(l, mode)
        ix = sorted(remap[seen[(round(s["start"], 1), s["text"])]] for s in l["sentences"])
        rng = [ix[0], ix[-1] + 1] if ix and ix == list(range(ix[0], ix[-1] + 1)) and len(ix) > 1 else ix
        entry = {"n": d["n"], "i": rng, "w": d["w"]}
        if d.get("R"):
            entry["R"] = d["R"]
        if d.get("Y"):
            entry["Y"] = d["Y"]
        course.append(entry)
        if d.get("T") and not data.get("T"):
            data["T"] = d["T"]
    for k in ("s", "X", "w", "R", "n", "Y"):
        data.pop(k, None)
    data["s"], data["K"] = rows[:800], course
    # the video's other words of this level (not in the games): word, meaning, index of its sentence in "s"
    taught = {w["term"].lower() for l in lessons for w in l.get("words", [])}
    where = {r[0]: j for j, r in enumerate(data["s"])}
    items, topics = lessons[0].get("_items", []), lessons[0].get("_topics", [])
    if items:
        # new-style course: the whole list (word, meaning, sentence index, topic, category, note); the learner picks from it. No situations: they made the link too long.
        tix = {x: k for k, x in enumerate(topics)}
        data["P"] = [[w["term"], w["translation"], where.get(w.get("example", ""), -1), tix.get(w.get("topic"), 0), w.get("category", "other"), w.get("note", "")] for w in items[:ITEMS_MAX]]
        data["G"] = topics
        return pack(data)
    more = [[w["term"], w["translation"], where.get(w.get("example", ""), -1)] for w in lessons[0].get("_more", []) if w["term"].lower() not in taught][:120]
    if more:
        data["M"] = more
    return pack(data)


def player_link(lesson: dict, player_url: str) -> str:
    return player_url.rstrip("/") + "/#" + encode(lesson)


def cover(player_url: str) -> str:
    return CONFIG.get("assets_url", player_url).rstrip("/") + "/cover.png"


def more_option(folder) -> str:
    """The word-list group for the video's extra words (none when the course has no more_words)."""
    course = load_course(folder)
    if not course.get("more_words") or not lesson_files(folder):
        return ""
    T = ui_for(load_lesson(lesson_files(folder)[0]))
    return option(f"{short_title(course.get('title', ''))} · {T.get('db_more', UI_EN.get('db_more', 'More words from this video'))}")


def topic_option(course: dict, topic: str) -> str:
    """The word-list group for one topic of a new-style course, named after its video."""
    return option(f"{short_title(course.get('title', ''))} · {topic}")


def option(text: str) -> str:
    """Notion select options cannot hold commas."""
    return re.sub(r"\s+", " ", text.replace(",", "")).strip()[:100].strip()


def short_title(title: str, n: int = 70) -> str:
    title = re.sub(r"\s+", " ", title.replace(",", "")).strip()
    return title if len(title) <= n else title[:n].rsplit(" ", 1)[0] + "…"


def lesson_option(lesson: dict) -> str:
    """One word-list group per lesson, named after its video, so the words of each video stay together in the list."""
    T = ui_for(lesson)
    headline = lesson.get("headline") or (lesson["sentences"][0]["text"] if lesson.get("sentences") else "")
    base = f"{short_title(lesson.get('title', ''))} · {fmt(T['overview_day'], n=lesson['number'])}"
    full = f"{base} · {headline}"
    return option(full if len(option(full)) == len(re.sub(r"\s+", " ", full.replace(",", "")).strip()) else base)




def start_html(link: str, label: str, player_url: str, hint: str = "") -> str:
    """A local start file: the big start button with the course link inside (a way back into the course without retyping the link)."""
    import html
    return ("<!doctype html><html><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<style>html,body{margin:0;height:100%}body{display:flex;flex-direction:column;gap:18px;align-items:center;justify-content:center;"
            "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:linear-gradient(135deg,#fff4e8,#eef0ff)}"
            "a{padding:18px 36px;border-radius:18px;background:#1f3bff;color:#fff;font-size:22px;font-weight:700;"
            "text-decoration:none;box-shadow:0 10px 28px rgba(31,59,255,.28)}a:hover{background:#1530d8}p{margin:0 24px;color:#5b5f73;font-size:15px;text-align:center}</style></head><body>"
            f"<a href=\"{html.escape(link)}\" target=\"_blank\" rel=\"noopener\">&#9654; {html.escape(label)} &rarr;</a>"
            + (f"<p>{html.escape(hint)}</p>" if hint else "")
            + "</body></html>")


def page(folder, player_url: str) -> dict:
    """One Notion page per video: only the words and phrases (a view is added under it). The course itself opens in the browser."""
    lessons = [load_lesson(p) for p in lesson_files(folder)]
    if not lessons:
        raise SystemExit("No lesson-N.json files in " + str(folder))
    first, T = lessons[0], ui_for(lessons[0])
    ll = first.get("language_label") or first["language"]
    links = {str(l["number"]): player_link(l, player_url) for l in lessons}
    links["course"] = player_url.rstrip("/") + "/#" + encode_course(lessons)
    parts = []
    times = [x for l in lessons for s in l["sentences"] for x in (s["start"], s["end"])]
    minutes = max(1, round((max(times) - min(times)) / 60)) if times else 10
    parts += [f"### {esc(fmt(T['words_heading'], m=minutes))}", f"<span color=\"gray\">{esc(T['words_order'])}</span>"]
    return {"title": f"Earworm · {first.get('title', '')}"[:120], "markdown": "\n\n".join(parts),
            "start_html": start_html(links["course"], T["page_start"], player_url, T.get("page_start_hint") or UI_EN.get("page_start_hint", "")),
            "cover": cover(player_url), "links": links, "lesson_options": page_options(folder, lessons), "language_label": ll}


def page_options(folder, lessons) -> list:
    course = load_course(folder)
    if course.get("items"):
        return [topic_option(course, x) for x in course.get("topics", []) if any(w.get("topic") == x for w in course["items"])]
    return [lesson_option(l) for l in lessons] + ([more_option(folder)] if more_option(folder) else [])


def db_columns(T: dict) -> dict:
    keys = ["word", "meaning", "really", "example", "example_tr", "lesson", "known", "order"]
    return {k: T["db_" + k] for k in keys}


def database(folder) -> dict:
    """The one word list per language that every video adds to."""
    first = load_lesson(lesson_files(folder)[0])
    T = ui_for(first)
    c = db_columns(T)
    schema = (f'CREATE TABLE ("{c["word"]}" TITLE, "{c["meaning"]}" RICH_TEXT, "{c["really"]}" RICH_TEXT, "{c["example"]}" RICH_TEXT, '
              f'"{c["example_tr"]}" RICH_TEXT, "{c["lesson"]}" SELECT(), "{c["known"]}" CHECKBOX, "{c["order"]}" NUMBER)')
    ll = first.get("language_label") or first["language"]
    return {"title": fmt(T["db_title"], language=ll), "schema": schema, "columns": c,
            "views": {"all": T["db_view_all"], "learning": T["db_view_new"]}}


def rows(folder) -> dict:
    """Database rows for every word of every lesson of this video, keyed by the translated column names."""
    out, options, seen = [], [], set()
    c = None
    for p in lesson_files(folder):
        lesson = load_lesson(p)
        c = db_columns(ui_for(lesson))
        opt = lesson_option(lesson)
        options.append(opt)
        # words in the order they are heard in the film (by their example sentence)
        start = {x["text"]: x.get("start", 0) for x in lesson.get("sentences", [])}
        words = sorted(lesson.get("words", []), key=lambda w: start.get(w.get("example", ""), 1e9))
        for w in words:
            if w["term"].lower() in seen:
                continue
            seen.add(w["term"].lower())
            out.append({c["word"]: w["term"], c["meaning"]: w.get("translation", ""), c["really"]: w.get("note", ""),
                        c["example"]: w.get("example", ""), c["example_tr"]: w.get("example_translation", ""), c["lesson"]: opt, c["known"]: "__NO__", c["order"]: len(out) + 1})
    course = load_course(folder)
    if c and course.get("items"):
        # new-style course: one group per topic of the video, words in film order
        out, options, seen = [], [], set()
        start = {x["text"]: x.get("start", 0) for p in lesson_files(folder) for x in json.loads(p.read_text(encoding="utf-8")).get("sentences", [])}
        for topic in course.get("topics", []):
            opt = topic_option(course, topic)
            ws = sorted([w for w in course["items"] if w.get("topic") == topic], key=lambda w: start.get(w.get("example", ""), 1e9))
            for w in ws:
                if not w.get("term") or w["term"].lower() in seen:
                    continue
                seen.add(w["term"].lower())
                out.append({c["word"]: w["term"], c["meaning"]: w.get("translation", ""), c["really"]: w.get("note", ""),
                            c["example"]: w.get("example", ""), c["example_tr"]: w.get("example_translation", ""), c["lesson"]: opt, c["known"]: "__NO__", c["order"]: len(out) + 1})
            if ws and opt not in options:
                options.append(opt)
        return {"lesson_column": c["lesson"], "word_column": c["word"], "order_column": c["order"], "lesson_options": options, "rows": out}
    # more useful words of the video that the game does not teach: only in the word list
    more = course.get("more_words", []) if c else []
    if more:
        opt = more_option(folder)
        added = False
        for w in more:
            if not w.get("term") or w["term"].lower() in seen:
                continue
            seen.add(w["term"].lower()); added = True
            out.append({c["word"]: w["term"], c["meaning"]: w.get("translation", ""), c["really"]: w.get("note", ""),
                        c["example"]: w.get("example", ""), c["example_tr"]: w.get("example_translation", ""), c["lesson"]: opt, c["known"]: "__NO__", c["order"]: len(out) + 1})
        if added:
            options.append(opt)
    return {"lesson_column": c["lesson"], "word_column": c["word"], "order_column": c["order"], "lesson_options": options, "rows": out}


def _h32(text: str) -> int:
    """FNV-1a over code points, the same as the player, so both exports give the same deck, note type and notes."""
    x = 2166136261
    for ch in text:
        x = ((x ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    return x


def _b36(n: int) -> str:
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    while True:
        n, r = divmod(n, 36)
        out = digits[r] + out
        if not n:
            return out


def _anki_id(text: str) -> int:
    return 1000000000000 + _h32(text) % 900000000000


def anki_model(lang: str, ui: dict, deck_id: int, now: int) -> dict:
    """Note type with two cards (understand / say it); Anki reads the target language aloud with the device's voice. Mirrors ankiDeck() in the player."""
    tts = lang.replace("-", "_")
    say = (lambda f: f"{{{{tts {tts}:{f}}}}}") if tts else (lambda f: "")
    ex = '{{#Example}}<div class="ex"><div class="exw">{{Example}}</div><div class="exm">{{ExampleMeaning}}</div></div>{{/Example}}'
    note = '{{#Note}}<div class="n">{{Note}}</div>{{/Note}}'
    tmpl = lambda name, ord_, q, a: {"name": name, "ord": ord_, "qfmt": q, "afmt": a, "did": None, "bqfmt": "", "bafmt": "", "bfont": "", "bsize": 0}
    return {
        "id": _anki_id("earworm-model-v1-" + tts), "name": "Earworm " + lang, "type": 0, "mod": now, "usn": -1, "sortf": 0, "did": deck_id, "tags": [], "vers": [], "latexsvg": False,
        "latexPre": "\\documentclass[12pt]{article}\n\\special{papersize=3in,5in}\n\\usepackage[utf8]{inputenc}\n\\usepackage{amssymb,amsmath}\n\\pagestyle{empty}\n\\setlength{\\parindent}{0in}\n\\begin{document}\n", "latexPost": "\\end{document}",
        "flds": [{"name": n, "ord": i, "sticky": False, "rtl": False, "font": "Arial", "size": 20, "media": []} for i, n in enumerate(["Word", "Meaning", "Note", "Example", "ExampleMeaning"])],
        "tmpls": [tmpl(ui["p_anki_c1"], 0, f'<div class="w">{{{{Word}}}}</div>{say("Word")}', f'{{{{FrontSide}}}}<hr id="answer"><div class="m">{{{{Meaning}}}}</div>{note}{ex}'),
                  tmpl(ui["p_anki_c2"], 1, f'<div class="m">{{{{Meaning}}}}</div><div class="ask">{ui["p_anki_ask"]}</div>', f'{{{{FrontSide}}}}<hr id="answer"><div class="w">{{{{Word}}}}</div>{say("Word")}{note}{ex}')],
        "css": ".card{font-family:-apple-system,\"Segoe UI\",Roboto,Arial,sans-serif;font-size:20px;line-height:1.4;text-align:center;color:#17173a;background:#faf9f6;padding:28px 18px}.w{font-size:36px;font-weight:700;letter-spacing:-.01em;line-height:1.25;max-width:640px;margin:0 auto}.m{font-size:23px;font-weight:600;color:#2f3ee0;max-width:620px;margin:0 auto}.ask{margin-top:12px;font-size:15px;color:#8b8ba3}hr#answer{width:56px;border:0;border-top:2px solid #e3e1ee;margin:22px auto}.n{margin:14px auto 0;max-width:560px;font-size:16px;color:#5d5d78}.ex{margin:22px auto 0;max-width:560px;padding:14px 18px;border-radius:14px;background:#efeefa;font-size:18px}.exm{margin-top:6px;font-size:15px;color:#6e6e8c}.replay-button{display:inline-block;margin:10px 0 0;vertical-align:middle}.replay-button svg{width:30px;height:30px}.replay-button svg circle{fill:#2f3ee0;stroke:none}.replay-button svg path{fill:#fff;stroke:none}.card.nightMode,.nightMode .card{background:#1c1c25;color:#f1f1f6}.nightMode .m{color:#a7b0ff}.nightMode .ask,.nightMode .exm{color:#9a9ab3}.nightMode .n{color:#b9b9cc}.nightMode .ex{background:#272736}.nightMode hr#answer{border-top-color:#33334a}.nightMode .replay-button svg circle{fill:#a7b0ff}.nightMode .replay-button svg path{fill:#1c1c25}",
        "req": [[0, "any", [0]], [1, "any", [1]]],
    }


def _easy_first(notes: list) -> list:
    """Each next card brings in as few new words as possible, so words come before the sentences they build (same as the game page)."""
    wt = lambda x: list(dict.fromkeys(y for y in re.findall(r"[^\W_]+", x.lower()) if not y.isdigit()))
    rest = [(i, f, tags, wt(f[0]), sent) for i, (f, tags, sent) in enumerate(notes)]
    known, out = set(), []
    while rest:
        def key(r):
            c = sum(1 for x in r[3] if x not in known)
            return (1 if c else 0, c, 1 if r[4] else 0, len(r[3]), r[0])
        r = min(rest, key=key)
        rest.remove(r)
        known.update(r[3])
        out.append((r[1], r[2]))
    return out


def anki(folder: str, out_file: str) -> dict:
    """The whole video as one Anki deck (.apkg): every word and sentence, both directions, read aloud by Anki."""
    import html
    import os
    import sqlite3
    import tempfile
    import time
    import zipfile
    clean = lambda x: html.escape(re.sub(r"[\t\r\n\x1f]+", " ", str(x or "")).strip(), quote=False)
    lessons = [load_lesson(p) for p in lesson_files(folder)]
    if not lessons:
        raise SystemExit("No lessons in " + folder)
    first, now_ms = lessons[0], int(time.time() * 1000)
    now, vid = now_ms // 1000, first["video_id"]
    title = re.sub(r"\s+", " ", str(first.get("title") or vid).replace("::", ":")).strip()[:80]
    deck_name = "Earworm::" + title
    deck_id = _anki_id("earworm-deck-" + deck_name)
    model = anki_model(first.get("language_tag", ""), first["ui"], deck_id, now)
    notes, seen = [], set()
    for lesson in lessons:
        tags = ["earworm", re.sub(r"[^\w-]", "", vid), f"lesson-{lesson['number']}"]
        by_text = {s["text"]: s.get("translation", "") for s in lesson["sentences"] + lesson["_others"]}
        for w in lesson.get("words", []):
            if w["term"].lower() not in seen:
                seen.add(w["term"].lower())
                notes.append(([w["term"], w["translation"], w.get("note", ""), w.get("example", ""), w.get("example_translation") or by_text.get(w.get("example", ""), "")], tags, False))
        if lesson is lessons[-1]:
            for w in lesson.get("_more", []):
                if w["term"].lower() not in seen:
                    seen.add(w["term"].lower())
                    notes.append(([w["term"], w["translation"], w.get("note", ""), w.get("example", ""), w.get("example_translation") or by_text.get(w.get("example", ""), "")], ["earworm", re.sub(r"[^\w-]", "", vid), "more-words"], False))
        for s_ in lesson["sentences"]:
            if len(tokens(s_["text"])) >= 2 and s_.get("translation") and s_["text"].lower() not in seen:
                seen.add(s_["text"].lower())
                notes.append(([s_["text"], s_["translation"], "", "", ""], tags, True))
    notes = _easy_first(notes)
    deck = lambda i, name: {"id": i, "name": name, "collapsed": False, "browserCollapsed": False, "conf": 1, "desc": "", "dyn": 0, "extendNew": 0, "extendRev": 50, "mod": now, "usn": -1, "lrnToday": [0, 0], "newToday": [0, 0], "revToday": [0, 0], "timeToday": [0, 0]}
    dconf = {"1": {"id": 1, "name": "Default", "autoplay": True, "replayq": True, "timer": 0, "maxTaken": 60, "mod": 0, "usn": 0, "dyn": False,
                   "new": {"bury": True, "delays": [1, 10], "initialFactor": 2500, "ints": [1, 4, 7], "order": 1, "perDay": 20, "separate": True},
                   "lapse": {"delays": [10], "leechAction": 0, "leechFails": 8, "minInt": 1, "mult": 0},
                   "rev": {"bury": True, "ease4": 1.3, "fuzz": 0.05, "ivlFct": 1, "maxIvl": 36500, "minSpace": 1, "perDay": 200}}}
    conf = {"activeDecks": [1], "curDeck": 1, "newSpread": 0, "collapseTime": 1200, "timeLim": 0, "estTimes": True, "dueCounts": True, "curModel": str(model["id"]), "nextPos": 1, "sortType": "noteFld", "sortBackwards": False, "addToCur": True}
    with tempfile.TemporaryDirectory() as tmp:
        db_path = os.path.join(tmp, "collection.anki2")
        db = sqlite3.connect(db_path)
        db.executescript("""
CREATE TABLE col (id integer primary key, crt integer not null, mod integer not null, scm integer not null, ver integer not null, dty integer not null, usn integer not null, ls integer not null, conf text not null, models text not null, decks text not null, dconf text not null, tags text not null);
CREATE TABLE notes (id integer primary key, guid text not null, mid integer not null, mod integer not null, usn integer not null, tags text not null, flds text not null, sfld integer not null, csum integer not null, flags integer not null, data text not null);
CREATE TABLE cards (id integer primary key, nid integer not null, did integer not null, ord integer not null, mod integer not null, usn integer not null, type integer not null, queue integer not null, due integer not null, ivl integer not null, factor integer not null, reps integer not null, lapses integer not null, left integer not null, odue integer not null, odid integer not null, flags integer not null, data text not null);
CREATE TABLE revlog (id integer primary key, cid integer not null, usn integer not null, ease integer not null, ivl integer not null, lastIvl integer not null, factor integer not null, time integer not null, type integer not null);
CREATE TABLE graves (usn integer not null, oid integer not null, type integer not null);""")
        db.execute("INSERT INTO col VALUES (1,?,?,?,11,0,0,0,?,?,?,?,'{}')", (now - 86400, now_ms, now_ms, json.dumps(conf), json.dumps({str(model["id"]): model}), json.dumps({"1": deck(1, "Default"), str(deck_id): deck(deck_id, deck_name)}), json.dumps(dconf)))
        nid = cid = now_ms
        for due, (fields, tags) in enumerate(notes, 1):
            f = [clean(x) for x in fields]
            nid += 1
            guid = "ew" + _b36(_h32(str(vid) + "|" + fields[0])) + _b36(_h32(fields[0] + "|" + str(vid)))
            db.execute("INSERT INTO notes VALUES (?,?,?,?,-1,?,?,?,0,0,'')", (nid, guid, model["id"], now, " " + " ".join(tags) + " ", "\x1f".join(f), f[0]))
            for ord_ in (0, 1):
                cid += 1
                db.execute("INSERT INTO cards VALUES (?,?,?,?,?,-1,0,0,?,0,0,0,0,0,0,0,0,'')", (cid, nid, deck_id, ord_, now, due))
        db.commit()
        db.close()
        with zipfile.ZipFile(out_file, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(db_path, "collection.anki2")
            z.writestr("media", "{}")
    return {"file": out_file, "notes": len(notes), "cards": 2 * len(notes), "deck": deck_name}


def labels(native: str) -> dict:
    path = label_file(native)
    if slug(native) == "english" or path:
        have = json.loads(path.read_text(encoding="utf-8")) if path else UI_EN
        missing = {k: v for k, v in UI_EN.items() if k not in have}
        if missing and path and path.parent == HOME:
            return {"ok": False, "add_to": str(path), "translate": missing}
        return {"ok": True, "file": str(path) if path else "built in"}
    return {"ok": False, "save_to": str(HOME / f"ui-{slug(native)}.json"), "translate": UI_EN}


TAG = re.compile(r"\[[^\]]*\]|♪")


def _stream(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFC", text.lower()) if ch.isalnum() or unicodedata.category(ch).startswith("M"))


def _align(sents_norm, chars, times, last_end):
    """Per sentence: (start, end, share of its letters found, time its last letter is spoken) on one timeline of letters."""
    import difflib
    tstr = "".join(chars)
    joined, offs, pos = "".join(sents_norm), [], 0
    for n in sents_norm:
        offs.append(pos); pos += len(n)
    sm = difflib.SequenceMatcher(None, joined, tstr, autojunk=False)
    mapping = {}
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            mapping[blk.a + k] = blk.b + k
    def at(i, lim):
        for d in range(0, 40):
            if i + d < lim and i + d in mapping: return times[mapping[i + d]]
        return None
    def after(i, lo):
        for d in range(0, 40):
            if i - d >= lo and i - d in mapping:
                j = mapping[i - d] + 1
                return min(times[j] if j < len(times) else last_end, times[j - 1] + 0.5)
        return None
    def spoken(i, lo):
        for d in range(0, 40):
            if i - d >= lo and i - d in mapping:
                return times[mapping[i - d]] + 0.15
        return None
    out = []
    for o, n in zip(offs, sents_norm):
        if not n:
            out.append((None, None, 0.0, None)); continue
        cover = sum(1 for i in range(o, o + len(n)) if i in mapping) / len(n)
        out.append((at(o, o + len(n)), after(o + len(n) - 1, o), cover, spoken(o + len(n) - 1, o)))
    return out, set(mapping.values()), tstr


def retime(folder) -> dict:
    """Give every sentence the time its own first letter is spoken: from the word times of the automatic captions
    where they hold the sentence, else from the caption lines (their time spread over their letters)."""
    folder = Path(folder)
    if not (folder / "transcript.json").exists():
        return {"ok": False, "error": "no transcript.json in this folder; run transcript.py and save its output there first"}
    lines = json.loads((folder / "transcript.json").read_text(encoding="utf-8"))["lines"]
    words = []
    if (folder / "words.json").exists():
        words = [w for w in json.loads((folder / "words.json").read_text(encoding="utf-8")).get("words", []) if not TAG.search(w[1]) and (not lines or w[0] <= lines[-1]["end"] + 1)]
    lc, lt = [], []
    for ln in lines:
        c = _stream(TAG.sub(" ", ln["text"]))
        for k, ch in enumerate(c):
            lc.append(ch); lt.append(ln["start"] + (ln["end"] - ln["start"]) * k / max(1, len(c)))
    line_end = lines[-1]["end"] if lines else 0
    wc, wt = [], []
    for i, (t, w) in enumerate(words):
        c = _stream(w)
        nxt = words[i + 1][0] if i + 1 < len(words) else t + 1.0
        dur = max(0.05, min(nxt - t, 0.12 * len(c) + 0.3))
        for k, ch in enumerate(c):
            wc.append(ch); wt.append(t + dur * k / max(1, len(c)))
    word_end = words[-1][0] + 1.0 if words else 0
    if not lc and not wc:
        return {"ok": False, "error": "transcript has no text"}
    last_end = max(line_end, word_end)
    files = [f for f in [folder / "corrected.json"] + lesson_files(folder) if f.exists()]
    done, fell_back = {}, 0
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        sents = data.get("sentences", [])
        norm = [_stream(x.get("text", "")) for x in sents]
        by_lines, used_l, tstr_l = _align(norm, lc, lt, line_end) if lc else ([(None, None, 0.0, None)] * len(norm), set(), "")
        if wc:
            by_words, used_w, tstr_w = _align(norm, wc, wt, word_end)
            # the automatic captions sometimes miss a stretch of speech: there the caption lines are surer
            pick = []
            for bw, bl in zip(by_words, by_lines):
                if bw[2] >= 0.6 or bl[2] < 0.6 or bw[0] is None and bl[0] is None:
                    pick.append(bw)
                else:
                    pick.append(bl); fell_back += f.name == "corrected.json"
        else:
            pick = by_lines
        starts = [p[0] for p in pick]
        ends = [p[1] for p in pick]
        said = [p[3] for p in pick]
        moved, prev_said = 0, None
        for k, x in enumerate(sents):
            st = starts[k]
            if st is None:
                continue
            nxt = next((v for v in starts[k + 1:] if v is not None), None)
            own = ends[k] if ends[k] is not None and ends[k] > st else None
            if own is not None:
                # end on the sentence's own last word, so words left out of the course are not heard
                endv = min(own, nxt) if nxt is not None and nxt > st else own
            elif nxt is None or nxt - st > 25:
                endv = max(x.get("end", st + 4), st + 1.0)
            else:
                endv = nxt
            # the padding never reaches into the next or the previous sentence (the player adds 0.25 s after the end)
            if nxt is None or nxt <= st:
                cap = endv + 0.35
            else:
                # word times run a little late, and the player stops a moment after the end: stop well before the next sentence
                spoken_end = said[k] if said[k] is not None and said[k] > st else endv
                cap = max(nxt - 0.7, min(nxt - 0.35, spoken_end + 0.1), st + 0.5)
            # caption word times mark a word a little late: start up to 0.4 s early, but not inside the previous sentence's last word
            lead = st - 0.4 if prev_said is None else min(st, max(prev_said, st - 0.4))
            new_s, new_e = int(max(0.0, lead) * 10) / 10, round(min(last_end + 1, endv + 0.35, cap), 1)  # start rounded down, never later
            prev_said = said[k] if said[k] is not None and said[k] > st else endv
            if abs(new_s - x.get("start", -9)) > 0.25 or abs(new_e - x.get("end", -9)) > 0.25:
                moved += 1
            x["start"], x["end"] = new_s, new_e
        f.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        done[f.name] = moved
        if f.name == "corrected.json":
            # what the course keeps of the captions people read (the caption lines)
            used, tstr, times = (used_l, tstr_l, lt) if lc else (used_w, tstr_w, wt)
            kept = round(len(used) / max(1, len(tstr)), 2)
            gaps, run = [], None
            for j in range(len(tstr)):
                if j not in used:
                    run = run or [j, j]; run[1] = j
                else:
                    if run and run[1] - run[0] >= 120:
                        gaps.append([round(times[run[0]]), round(times[run[1]])])
                    run = None
            if run and run[1] - run[0] >= 120:
                gaps.append([round(times[run[0]]), round(times[run[1]])])
    result = {"ok": True, "moved": done, "word_times": bool(words), "from_caption_lines": fell_back}
    if "corrected.json" in done:
        result["kept"] = kept
        result["left_out"] = gaps
    return result


BAND = {"A0": (0, 3000), "A1": (0, 5000), "A2": (1500, 8000), "B1": (3000, 15000), "B2": (5000, 30000), "C1": (8000, 80000), "C2": (8000, 80000)}


def _ranks(lang: str) -> dict:
    import wordfreq
    return {w: k for k, w in enumerate(wordfreq.top_n_list(lang, 80000))}


def _rank_of(rank: dict, w: str):
    """(rank, base): the word's own rank, or for a form with endings (Korean 이름은, Turkish sinemaya) the rank of its stem."""
    if w in rank:
        return rank[w], w
    least = 1 if any("\uac00" <= c <= "\ud7a3" for c in w) else 4
    for n in range(len(w) - 1, max(least, len(w) - 5) - 1, -1):
        if w[:n] in rank:
            return rank[w[:n]], w[:n]
    return None, w


def vocab(folder, level: str = "") -> dict:
    """Words and repeated phrases of this video that fit the level, most common in the language first, so the lessons
    teach the words a learner of this level needs most. Frequencies: wordfreq (written and spoken sources, ~40 languages)."""
    folder = Path(folder)
    try:
        import wordfreq
    except ImportError:
        return {"ok": False, "error": "wordfreq is missing: run `sh ~/.claude/skills/earworm/scripts/setup.sh` once, then try again"}
    course = load_course(folder)
    level = (level or course.get("level") or "A1").upper()[:2]
    lang = ""
    if (folder / "transcript.json").exists():
        lang = json.loads((folder / "transcript.json").read_text(encoding="utf-8")).get("language_code", "")
    lang = (lang or course.get("language_tag", "")).split("-")[0].lower()
    if lang not in wordfreq.available_languages():
        return {"ok": False, "error": f"no word frequencies for '{lang}'; choose the words by judgment alone"}
    src = folder / "corrected.json"
    if not src.exists():
        return {"ok": False, "error": "no corrected.json yet (Step 3)"}
    sents = json.loads(src.read_text(encoding="utf-8")).get("sentences", [])
    where = {}
    for f in lesson_files(folder):
        n = int(re.sub(r"\D", "", f.stem) or 0)
        for x in json.loads(f.read_text(encoding="utf-8")).get("sentences", []):
            where.setdefault(x.get("text", ""), n)
    taught = set()
    root = folder.parent
    for other in root.iterdir() if root.exists() else []:
        if other == folder or not (other / "course.json").exists():
            continue
        if load_course(other).get("language") != course.get("language"):
            continue
        for f in lesson_files(other):
            for w in json.loads(f.read_text(encoding="utf-8")).get("words", []):
                taught.add(str(w.get("term", "")).lower())
    rank = _ranks(lang)
    lo, hi = BAND.get(level, BAND["A1"])
    seen, count, caps, toks_by_sent = {}, {}, {}, []
    for i, x in enumerate(sents):
        raw = re.findall(W + "+(?:['’-]" + W + "+)*", unicodedata.normalize("NFC", x.get("text", "")))
        low = [t.lower() for t in raw]
        toks_by_sent.append(low)
        for k, (t, l) in enumerate(zip(raw, low)):
            if l.isdigit() or len(l) < 2:
                continue
            count[l] = count.get(l, 0) + 1
            seen.setdefault(l, i)
            caps.setdefault(l, []).append(t[:1].isupper() and k > 0)
            if not t[:1].isupper():
                caps[l].append(None)
    def is_name(l):
        c = caps.get(l, [])
        return any(v is True for v in c) and None not in c
    words = []
    for l, i in seen.items():
        r, base = _rank_of(rank, l)
        if is_name(l) or l in taught or base in taught:
            continue
        if r is None or not (lo <= r < hi):
            continue
        x = sents[i]
        words.append({"word": l if base == l else f"{l} ({base})", "rank": r + 1, "times": count[l], "lesson": where.get(x.get("text", ""))})
    words.sort(key=lambda w: (w["rank"], -w["times"]))
    chosen = {str(w.get("term", "")).lower() for f in lesson_files(folder) for w in json.loads(f.read_text(encoding="utf-8")).get("words", [])}
    grams = {}
    for i, low in enumerate(toks_by_sent):
        for n in (2, 3):
            for k in range(len(low) - n + 1):
                g = low[k:k + n]
                if any(t.isdigit() or is_name(t) for t in g):
                    continue
                if level in ("A0", "A1", "A2") and any(rank.get(t, 10 ** 6) >= hi for t in g):
                    continue
                key = " ".join(g)
                grams.setdefault(key, [0, i])[0] += 1
    phrases = [{"phrase": k, "times": v[0], "lesson": where.get(sents[v[1]].get("text", "")), "sentence": sents[v[1]].get("text", "")}
               for k, v in grams.items() if v[0] >= 2 and k not in taught]
    phrases.sort(key=lambda p: -p["times"])
    return {"ok": True, "language": lang, "level": level, "band": [lo + 1, hi], "taught_before": len(taught),
            "words": [f"{w['word']} · #{w['rank']} · {w['times']}x · L{w['lesson'] or '?'}" + (" · chosen" if w["word"].split(" (")[0] in chosen else "") for w in words[:160]],
            "repeated_phrases": [f"{x['phrase']} · {x['times']}x · L{x['lesson'] or '?'}" + (" · chosen" if x["phrase"] in chosen else "") for x in phrases[:30]],
            "how": "word · #rank in the language (1 = most common) · times in this video · lesson; only the level's frequency band; names and words taught in earlier courses of this language left out"}


REPO = "https://github.com/kasiablaszczyk114-afk/earworm"
UPDATE_CMD = ('T=$(mktemp -d) && git clone -q --depth 1 ' + REPO + '.git "$T" && rm -rf ~/.claude/skills/earworm '
              '&& cp -R "$T/earworm" ~/.claude/skills/ && sh ~/.claude/skills/earworm/scripts/setup.sh')


def update_check() -> dict:
    """Compares this install's VERSION with the one on GitHub, at most once a day; stays quiet when offline."""
    import time, urllib.request
    local = (Path(__file__).resolve().parent.parent / "VERSION")
    local = local.read_text().strip() if local.exists() else "0"
    stamp = Path.home() / ".earworm" / "last_update_check"
    if stamp.exists() and time.time() - stamp.stat().st_mtime < 86400:
        return {"update": False, "local": local, "checked": "today already"}
    try:
        raw = REPO.replace("github.com", "raw.githubusercontent.com") + "/main/earworm/VERSION"
        latest = urllib.request.urlopen(raw, timeout=4).read().decode().strip()
    except Exception:
        return {"update": False, "local": local, "checked": "offline"}
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.touch()
    return {"update": latest > local, "local": local, "latest": latest, "update_command": UPDATE_CMD}


# Most common words of the learners' own languages: enough to tell which language a block of text is in.
COMMON = {  # only words that are typical of one language, so short shared ones (i, to, a, de, la) do not blur it
    "english": "the and you is of it that my for with what this was are not have",
    "polish": "nie się na że jest jak tak ale mi czy już być jestem żeby",
    "spanish": "el los es por con una para las del pero muy está",
    "french": "le et les des est je pas une pour qui tu ne avec",
    "german": "der die und das ist ich nicht zu ein es mit sie den auf",
    "italian": "il di che non è per una sono ho gli anche questo",
    "portuguese": "não um uma você os do da em com isso muito",
}
LINK_WARN = 28000


def text_language(text: str) -> str:
    """The learner language a text is most likely in, or "" when it is too short or unclear."""
    toks = re.findall(r"\w+", text.lower())
    if len(toks) < 30:
        return ""
    score = {k: sum(t in set(v.split()) for t in toks) for k, v in COMMON.items()}
    best = sorted(score.items(), key=lambda x: -x[1])
    return best[0][0] if best[0][1] >= 5 and best[0][1] >= 1.5 * best[1][1] else ""


def check_course(folder, player_url: str = "") -> dict:
    """The last check before the link: the whole course at once, not one file at a time."""
    folder, problems, warnings = Path(folder), [], []
    course, files = load_course(folder), lesson_files(folder)
    if not files:
        return {"ok": False, "problems": ["No lesson-N.json files."], "warnings": []}
    native = slug(course.get("native", ""))
    raw = [json.loads(p.read_text(encoding="utf-8")) for p in files]
    for p, r in zip(files, raw):
        res = validate(load_lesson(p))
        problems += [f"{p.name}: {x}" for x in res.get("problems", [])]
        if r.get("native") and slug(r["native"]) != native:
            problems.append(f"{p.name} says native {r['native']!r}, course.json says {course.get('native')!r}: one language for the whole course.")
        if course.get("items") and not (r.get("compose") or {}).get("examples"):
            problems.append(f"{p.name} has no `compose` (the sentence task at the end of the lesson).")
    items = [w for w in course.get("items", []) if isinstance(w, dict)]
    if items:
        res = validate_items(folder)
        problems += res.get("problems", [])
        warnings += res.get("warnings", [])
    blocks = {f"sentence translations of {p.name}": " ".join(s.get("translation", "") + " " + " ".join(s.get("wrong", [])) for s in r.get("sentences", [])) for p, r in zip(files, raw)}
    blocks.update({
        "word list (translations and notes)": " ".join(w.get("translation", "") + " " + w.get("note", "") for w in items),
        "sentence tasks": " ".join((r.get("compose") or {}).get("task", "") + " " + " ".join(x.get("translation", "") for x in (r.get("compose") or {}).get("examples", [])) for r in raw),
        "topics": " ".join(course.get("topics", [])),
    })
    if native in COMMON:
        for name, text in blocks.items():
            lang = text_language(text)
            if lang and lang != native:
                problems.append(f"The {name} look like {lang.title()}, but the learner's language is {course.get('native')}: write them in {course.get('native')}.")
    link = 0
    try:
        link = len(page(folder, player_url or CONFIG["player_url"])["links"]["course"])
    except Exception as e:
        problems.append(f"The course link could not be built: {e}")
    if link > LINK_WARN:
        warnings.append(f"The course link is {link:,} characters (aim for under {LINK_WARN:,}): drop the least useful items first.")
    return {"ok": not problems, "link_length": link, "items": len(items), "problems": problems, "warnings": warnings}


def main() -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate"); v.add_argument("lesson")
    vi = sub.add_parser("validate-items"); vi.add_argument("folder")
    ck = sub.add_parser("check"); ck.add_argument("folder"); ck.add_argument("--player-url", default=CONFIG["player_url"])
    lb = sub.add_parser("labels"); lb.add_argument("native")
    pg = sub.add_parser("page"); pg.add_argument("folder"); pg.add_argument("--player-url", default=CONFIG["player_url"])
    a = sub.add_parser("anki"); a.add_argument("folder"); a.add_argument("--out")
    d = sub.add_parser("database"); d.add_argument("folder")
    w = sub.add_parser("rows"); w.add_argument("folder")
    rt = sub.add_parser("retime"); rt.add_argument("folder")
    vc = sub.add_parser("vocab"); vc.add_argument("folder"); vc.add_argument("--level", default="")
    op = sub.add_parser("open"); op.add_argument("folder"); op.add_argument("--player-url", default=CONFIG["player_url"])
    sub.add_parser("update-check")
    args = p.parse_args()

    if args.cmd == "update-check":
        print(json.dumps(update_check(), ensure_ascii=False, indent=1))
        return

    if args.cmd == "validate":
        result = validate(load_lesson(args.lesson))
        print(json.dumps(result, ensure_ascii=False, indent=1))
        sys.exit(0 if result["ok"] else 2)
    if args.cmd == "validate-items":
        result = validate_items(args.folder)
        print(json.dumps(result, ensure_ascii=False, indent=1))
        sys.exit(0 if result["ok"] else 2)
    if args.cmd == "check":
        result = check_course(args.folder, args.player_url)
        print(json.dumps(result, ensure_ascii=False, indent=1))
        sys.exit(0 if result["ok"] else 2)
    if args.cmd == "labels":
        print(json.dumps(labels(args.native), ensure_ascii=False, indent=1))
    if args.cmd == "page":
        folder = Path(args.folder)
        result = page(folder, args.player_url)
        (folder / "page.md").write_text(result["markdown"], encoding="utf-8")
        (folder / "start.html").write_text(result["start_html"], encoding="utf-8")
        (folder / "links.json").write_text(json.dumps(result["links"], ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({"title": result["title"], "markdown_file": str(folder / "page.md"), "start_file": str(folder / "start.html"),
                          "cover": result["cover"],
                          "lesson_options": result["lesson_options"], "link_lengths": {k: len(v) for k, v in result["links"].items()}}, ensure_ascii=False))
    if args.cmd == "vocab":
        print(json.dumps(vocab(args.folder, args.level), ensure_ascii=False, indent=1))
    if args.cmd == "database":
        print(json.dumps(database(args.folder), ensure_ascii=False, indent=1))
    if args.cmd == "rows":
        print(json.dumps(rows(args.folder), ensure_ascii=False, indent=1))
    if args.cmd == "open":
        folder = Path(args.folder)
        links_file = folder / "links.json"
        if not links_file.exists():
            result = page(folder, args.player_url)
            (folder / "start.html").write_text(result["start_html"], encoding="utf-8")
            links_file.write_text(json.dumps(result["links"], ensure_ascii=False, indent=1), encoding="utf-8")
        link = json.loads(links_file.read_text(encoding="utf-8"))["course"]
        import webbrowser
        try:
            opened = webbrowser.open(link)
        except Exception:
            opened = False
        print(json.dumps({"ok": True, "opened": opened, "start_file": str((folder / "start.html").resolve()), "link_length": len(link)}))
    if args.cmd == "retime":
        print(json.dumps(retime(args.folder), ensure_ascii=False))
    if args.cmd == "anki":
        print(json.dumps(anki(args.folder, args.out or str(Path(args.folder) / "earworm-anki.apkg")), ensure_ascii=False))


if __name__ == "__main__":
    main()
