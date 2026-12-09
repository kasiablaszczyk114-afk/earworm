---
name: earworm
argument-hint: "[YouTube link, optional]"
description: Turn a YouTube video (its first 10 minutes) into 3 short daily lessons with a game, one treasure per video, that opens straight in the browser, plus (optional) one Notion page with the words and phrases (one growing word list per language). Use when someone wants to learn a language from a YouTube video, pastes a YouTube link to study, says "make me a lesson", "check my writing", or "export to Anki", or types /earworm.
---

# Earworm

Earworm turns one short YouTube video into 3 daily lessons. When the course is ready the skill asks, and on "open" a script opens it in the learner's browser (the course link is never typed or shown). With Notion they also get **one Notion page** per video with only the words and phrases (no start button, no transcript or translation of the whole video: that lives in the game). That single course link holds all 3 lessons; the player opens the lesson they were on and switches lessons itself (lesson buttons on its home screen, "Go to lesson 2" after the last game), where they either watch the video or play the game; the player links back to their word list in Notion. Never download audio or video: the player uses YouTube's own player.

Method (shape everything around it): understand first (comprehensible input, Krashen), repeat a lot, low pressure. Every sentence gets a natural translation, every word gets what it really means.

Everything must work for any learner, language and video. Do not hardcode a language, level, account or page. If you fix by hand something the scripts should have caught, say so.

## Files and commands

- Scripts: `~/.claude/skills/earworm/scripts/`. Python: `~/.earworm/venv/bin/python -W ignore`. If the venv is missing, run `sh ~/.claude/skills/earworm/scripts/setup.sh` once and say so in one line.
- `LT` below means `~/.earworm/venv/bin/python -W ignore ~/.claude/skills/earworm/scripts/lesson_tools.py`.
- Learner profile: `~/Documents/Earworm/profile.json` = `{"native": "Polish", "levels": {"French": "A1"}}`. Read it first and save the answers there. The level is asked for every new course (Step 1); the own language only when missing.
- Work folder per video: `~/Documents/Earworm/<video_id>/` with `transcript.json`, `corrected.json`, `course.json`, `lesson-1.json` … `lesson-3.json`, `state.json` (`{"done": true}` plus the Notion page id and url when there is one).
- Rarely needed parts are in `reference/`: `suggest.md` (suggesting videos) and `later.md` (part 2 of a long video, checking writing, Anki export). Read them only when needed.

## How it starts

The learner types `/earworm`, with or without a link.

**Updates:** first run `LT update-check` (quiet, at most once a day). If it prints `"update": true`, start your first message with one line in the learner's language: "A new version of Earworm is out. Want me to update it? (your courses stay)". If they say yes, run its `update_command`, say in one line it is updated and the new version starts in the next chat, then carry on with this one. If they say no or ignore it, carry on and do not ask again in this chat. Never start working on an old course, and never suggest videos, unless the learner chooses that.
- **"Fix lesson N" / a sentence the learner says is wrong**: see `reference/later.md`, "Fixing a reported mistake".
- **A link came with `/earworm`:** that is a new course. Go to Step 1 (ask the level there if it is missing).
- **No link, and course folders already exist** in `~/Documents/Earworm/` (any with `course.json`): your first message asks one question only. List up to 3 latest courses (title, language; mark one "not finished" when `state.json` is missing or not `done`) and offer:
  > 1. Continue a course (say which) · 2. A new course from another YouTube video

  Always offer both, also when only one course exists. Continue a finished course: run `LT open <folder>` (they asked for it, so open it straight away) and say in one line that it opened in a new tab of their browser, then stop. Continue an unfinished one: say in one line you are finishing it, do the missing steps (Step 4 if lessons are missing, then Step 5) and end with the final message. New course: Step 1.
- **No link, no courses yet:** Step 1.
From then on work on your own; stop only for "When to stop and ask".

## Step 1: The link and the level

Ask in this order, one short message each:
1. **Level first** (with the language they want to learn, if not known yet):
   > Which language do you want to learn, and what is your level? A0 almost nothing · A1 some words, simple things about myself · A2 simple everyday situations · B1 slow clear speech, simple opinions · B2 most videos for natives, with effort · C1/C2 nearly everything. Already have a YouTube video in mind? Paste the link too.

   **Languages not supported yet:** written without spaces between words (Chinese, Japanese, Thai, Lao, Khmer, Burmese, Tibetan) right to left (Arabic, Hebrew, Persian, Urdu, Yiddish, Pashto), or in an Indian script (Hindi, Bengali, Tamil, Telugu, Gujarati, Punjabi, Marathi, Kannada, Malayalam, Nepali, Sinhala). As soon as the learner names one, say in one kind line, in their language, that Earworm cannot teach it yet, and ask whether they want another language; do not ask the level or search videos for it. The scripts also stop with `unsupported_language`.

   Always ask the level for every new course, also when the profile holds one (show it: "last time French: A1, still right?"). Ask their own language here too only if the profile does not hold it. Save the answers in the profile.
2. **Then, if there is no link yet, what they like to watch** (kind of video and topic; at A0–A1 do not ask this: pick beginner videos with basic words), and find videos: `reference/suggest.md`.

Any length is fine: a longer video is cut to its first 10 minutes (the rest can become part 2 later). The game only carries those 10 minutes, so a long video does not make the page heavier or slower.

"Suggest one", a topic, or no link: follow `reference/suggest.md`. The scripts already get around most VPNs on their own. If a script still returns `no_connection`, tell the learner in plain words that this computer cannot reach YouTube (often a VPN or network filter), ask them to turn it off or change network and say "again"; do not offer videos you cannot check. A video that cannot be used (no captions, private, blocked, `not_embeddable` = it cannot play inside the game (its owner allows it only on YouTube, an age limit, blocked in this country, or private), a language without spaces between words, a language written right to left such as Arabic, Hebrew, Persian or Urdu, or in an Indian script such as Hindi: not supported yet): say why in one line and suggest videos instead. Never leave the learner at a dead end.

Check the Notion tools are available (load them with ToolSearch if deferred). Notion is optional. If it is not connected and the profile does not hold `"notion": "skip"`, add one choice to the Step 1b message, in the learner's language:
Keep working while they answer; the answer is needed only at Step 5 (if none came by then, ask once and wait).
> Do you want your words in Notion? 1. Yes: connect Notion (a free account) and you get a list of all the words and phrases from your videos, growing with every video · 2. No, skip it and go straight to the lesson

- **2 / skip**: save `"notion": "skip"` in the profile and never ask again (they can still say "connect Notion" later). The course opens in the browser as always.
- **1 / connect**: tell them how in plain words: Claude's settings → Connectors → Notion → Connect, sign in and allow access, then say "done". Meanwhile carry on with the captions and lessons (do not wait). When they say "done", check the Notion tools again; if they still do not show (a new connection often appears only in a new chat), say so in one line, finish this course without Notion, and say the next course will use it.

## Step 1b: What you found (one short message)

After fetching the captions (Step 2), say in one line what you found (title, language, length), then continue without waiting unless something is missing. Ask here only what is still missing: the level (when the link came with `/earworm`, or the learner skipped it) and their own language (translations and labels are in it). Never assume a level. If they are unsure, show 5 sentences from the video and ask how many they understand.

## Step 2: Captions (first 10 minutes)

```
~/.earworm/venv/bin/python -W ignore ~/.claude/skills/earworm/scripts/transcript.py "<url>" [--lang xx] [--minutes 10] [--start SECONDS]
```
- `need_language`: decide the spoken language from `likely_spoken`, the title and the lines; rerun with `--lang`. Ask only if truly unclear.
- `youtube_busy` (from any script): YouTube stopped giving captions to this computer for a while (too many requests). Say so in plain words. If they may have a VPN on, ask them first to turn it off or switch its server (many people share a VPN's address, so YouTube blocks it for long and waiting does not help); otherwise ask them to wait (sometimes an hour or more) or switch network (a phone hotspot works). Then they say "again"; do not try other videos meanwhile (they fail the same way).
- `error`: explain in plain words; offer another video or a pasted transcript with timestamps. `no_connection`: see Step 1 (VPN or network filter), not the video's fault.
- `cut: true`: say in one line that only the first 10 minutes are used, and that they can ask for part 2 later.
- `auto_generated: true`: add one line to the Step 1b message: automatic captions have more mistakes; they can say "suggest one" for a video with human captions. Never stop only for this.
- Put every one-line note (cut, automatic captions) into the Step 1b message, not separate messages.
- Save the output as `transcript.json` (leave out nothing). The script also saves `words.json` itself (when each word is spoken), which `retime` uses.
- `music_share` above 0.15 means much of the window is singing or music. Before going on, tell the learner in one line that a large part of these 10 minutes is a song (or music), so the lessons would skip it, and offer: another part of the video (`--start`), another video, or go on anyway. Do the same when, reading the lines, a large part is in another language.

## Step 3: Correct the transcript

Write `corrected.json`: `{"sentences": [{"start", "end", "text"}], "changes": [{"before", "after"}], "uncertain": [...]}`.
- One sentence per entry with proper punctuation. `start`/`end` may be rough (first caption line, next sentence's start): after saving, run `LT retime <folder>`, which sets the exact time each sentence is spoken (caption lines often hold the end of one sentence and the start of the next). Run it again after writing the lessons.
- Keep every sentence a person says in the target language that you can understand, also short, casual or off-camera talk (a parent with a child, people in a car). Remove only: song lyrics, lines in another language, sound tags, repeated rolling captions, speech you cannot understand, and an obvious intro or sponsor segment.
- `retime` reports `kept` (share of the captions used) and `left_out` (stretches in seconds with no sentence). Read the captions of every `left_out` stretch again and put back each sentence that is plain speech; run `retime` again. If `kept` is still below 0.6, tell the learner in one line why (e.g. "about a third is a song"), and offer another part or another video before writing lessons.
- Fix a word only when context makes it clear. Never add or remove content; keep slang as spoken. You cannot hear the audio: put doubts in `uncertain` and do not build lessons on them.
- Tell the learner in one line how many small fixes you made, with one example.

## Step 3b: Course file and labels

1. Labels: run `LT labels <Native language in English, e.g. Polish>`.
   - `"ok": true`: nothing to do. Ready-made labels exist (Polish, English, Spanish, German, French, Italian, Portuguese) or were saved before.
   - `"ok": false` with `add_to`: new labels came with an update; translate the values of `translate` and add them to that file. `p_nth` stays "" unless the language needs ordinal words in `p_congrats` (`{nth}`): then the forms for lesson 1 to 6 joined by `|`.
   - `"ok": false` with `save_to`: translate every value of `translate` into the learner's language and save the JSON at `save_to`. Short, warm, gender-neutral, never longer than the English. Keep `{n}`, `{total}` and `**bold**` as they are. `p_locale` = the language code; `p_steps` = the word "step" in the four plural forms one|few|many|other; `p_layers` = 3 ground layers (soil|clay|rock). This happens once per language, ever.
2. Write `course.json` (small, once):
```json
{"video_id": "…", "title": "video title", "language": "Indonesian", "native": "Polish", "level": "A1",
 "language_tag": "id-ID", "language_label": "indonezyjski", "native_label": "polski", "total": 3,
 "treasure": {"emoji": "🐊", "badge": "Krokodyl", "name": "buaya darat", "note": "Dosłownie „krokodyl lądowy”. Tak Indonezyjczycy nazywają podrywacza, który flirtuje z każdą dziewczyną."},
 "bonus": [{"kind": "place", "emoji": "…", "badge": "…", "name": "…", "hints": ["…", "…", "…"], "options": ["right", "…", "…"], "lat": 0.0, "lng": 0.0, "note": "…"},
           {"kind": "lie", "emoji": "…", "badge": "…", "options": ["made-up", "true", "true"], "note": "…"},
           {"kind": "emoji", "emoji": "…", "badge": "…", "puzzle": "…", "name": "…", "options": ["right", "…", "…"], "note": "…"},
           {"kind": "song", "emoji": "…", "badge": "…", "name": "Artist – Title", "search": "Artist Title", "note": "…"}]}
```
- `language_tag`: BCP-47 with region. `*_label`: the language names in the learner's language, dictionary form.
- Treasure: a fun surprise from the language and its culture, **never the video's topic** (a cooking video does not get a dish). Pick one kind, different from the treasures of the learner's earlier videos in this language (read `treasure` in `~/Documents/Earworm/*/lesson-1.json`): a funny saying or idiom, slang people really use, wordplay or a joke, a custom or an unwritten rule. No tongue twisters (the learner can't practise the pronunciation here). `name` = the phrase itself in the language (or the custom), at most 120 characters. `badge` = the object the learner collects for it, one or two words in the learner's language, shown by `emoji` (a saying with a rabbit → 🐰 "Królik"; a custom → its typical object). Each badge differs from the earlier ones.
- Bonus (in `course.json` next to `treasure`, copied into every lesson): the surprises at the bottom of world 2, 3, 4… of this video, **at least 3, at least 3 different kinds**, each with its own `emoji` + `badge` (all badges different) and a `note` in the learner's language. Never the video's topic. Kinds:
  - `place` (secret game „where am I?”): `name` = a famous public place in a country of the language, `hints` = 3 very simple clues **in the language being learned** (from vague to give-away), `options` = 3 places, the right one first, `lat`/`lng` = the exact spot in front of it (Street View opens there; only places you know precisely), `note` = one surprising true fact.
  - `lie` (secret game „two truths, one lie”): `options` = 3 short statements about life in that country in the learner's language, **the made-up one first**; `note` says which was false and tells the truth behind the other two.
  - `emoji` (secret game „which saying?”): `puzzle` = 2–4 emoji, `options` = 3 sayings in the language, the right one first, `name` = the saying, `note` = literal meaning + use.
  - `song`: an old, very well-known hit only. `name` = „Artist – Title”, `search` = artist + title (a YouTube search, never a video link), `note` = why it's loved, in one or two sentences.
  The player opens no other links than Street View and a YouTube search. `note` in the learner's language, 2 or 3 short sentences: the literal meaning, what it really means, when people say it (or what makes it surprising). Light and fun, and only what you are sure is true.
3. Plan: split the corrected sentences into exactly **3 lessons** at sentence boundaries, balanced by words.

## Step 4: Write the 3 lessons

**First, the word candidates:** run `LT vocab <folder>` (after `corrected.json`). It lists the video's words that fit the level's frequency band, most common in the language first (`#rank`), with how often each is said and in which lesson, plus phrases said more than once; words taught in the learner's earlier courses of this language are left out. Choose each lesson's items mainly from this list: words that are common in the language **and** said in the video (several times is best), useful in everyday life, and in that lesson's sentences. Skip pure grammar particles a learner cannot use alone. If it prints an error about wordfreq, run `setup.sh` once; for a language it does not know, choose by judgment.

Write `lesson-1.json`, `lesson-2.json`, `lesson-3.json` in order. **Only this, nothing else** (the scripts add the course details, labels, treasure and review words):

```json
{"number": 1, "headline": "short lesson name",
 "sentences": [{"text": "…", "translation": "…", "wrong": ["near-miss 1", "near-miss 2"], "start": 36.0, "end": 39.0}],
 "words": [{"term": "kaget", "category": "adjective", "frequency": "high", "translation": "zaskoczony", "note": "what it really means and how it is used", "situation": "Twój kolega pyta, czy idziesz pobiegać, a tobie nic się nie chce.", "example": "sentence from this lesson", "example_translation": "…"}],
 "compose": {"task": "", "examples": [{"text": "Aku masih ingat kamu.", "translation": "Jeszcze cię pamiętam."}]}}
```

- **Translations are the main job.** Natural spoken language in the speaker's register, by meaning, never word for word. Keep gender, number and politeness consistent; leave names unchanged. Then reread every pair as a native speaker would and fix anything stiff, incomplete or invented.
- **`wrong`**: for every sentence of 2+ words, 2 translations close in wording but clearly different in meaning. Change what you can only catch by understanding the words: another noun, verb, adjective, number or a negation. Keep who speaks, to whom, and the tense exactly as in the right answer: a change of person, gender or tense alone is guessable from the video and teaches nothing. Never the same meaning.
- **Words live in context, phrases first.** Teach the chunk the speaker actually uses ("tu auras besoin de", "j'avoue que", "en tout cas"), category `expression`, 2 to 4 words (a grammar construction up to 6), exactly as in the sentence. **About 70% of the items are phrases from B1 up**; a single word only when it is worth it on its own. A0–A2 follow the beginner rule below instead. **Only what people really say**: everyday chunks a learner will hear and use again; skip niche words tied to the video's topic (a kitchen "whisk", "paper towel", "to put in the oven") unless the learner asked for that topic. Every item keeps its `example` sentence: the game always shows and plays it.
- **A0–A2, in every language: only the first words a beginner needs.** Pick from what a course book teaches in its first lessons: greetings and polite words, pronouns (I, you, we), question words, numbers, days and times of day, family, food and drink, home, everyday verbs (to be, have, want, eat, drink, go, come, make, like, can, know), basic adjectives (good, big, hot, tasty, tired), yes/no/not, already/not yet, very, a little. A0: every item is one of the roughly 500 most common words of the language; mostly single words, plus at most 2 short fixed phrases (2–3 words, every word itself basic, meaning clear from its words, e.g. "thank you", "good morning", "not yet"). A1: the ~1000 most common words, up to a third short phrases of that kind. A2: the ~2000 most common words, up to half short everyday phrases. **Set phrases stay whole:** when a word appears in the video inside a fixed greeting or everyday formula whose meaning is the whole phrase (Indonesian "apa kabar?" = how are you?, "terima kasih", German "wie geht's?", Spanish "¿qué tal?"), teach the whole phrase with the meaning of the whole phrase, never the word alone with its dictionary meaning (not "kabar" = news); these formulas do not count toward the phrase limits above. Never at A0–A2: idioms, figurative or slang phrases, words with a prefix or ending a beginner cannot yet take apart, colloquial contractions in place of the basic word (teach the basic word and mention the casual form in the `note`), niche topic words. The test for each item: would a course book for this language teach it in its first weeks? If not, leave it out, even if the video says it often. Prefer example sentences that are short (up to about 8 words) and mostly made of basic words. If the video has too few such words, give fewer items, never harder ones.
- **B1 and above, in every language: teach the grammar the sentence is built on, not just the word.** The examples below are only samples; find the same kind of constructions in whatever language is being learned (German verb + preposition and word order after weil/dass, Spanish subjunctive after ojalá/aunque, Italian ci/ne verbs, Indonesian ber-/me- verb frames, and so on). Look first for the constructions that make the sentence advanced and take them as the item, with a slot where the varying part goes: "comme s'il fallait + infinitive", "s'accorder sur le fait que + indicative", "avoir beau + infinitive", "à moins que + subjunctive", "ne… que", "se mettre à", "à force de", "fare a meno di", "es ist nicht so, dass…". Good finds: verb + fixed preposition, a conjunction that changes the mood (subjunctive, conditional), set structures with a slot (si… que, plus… plus), fixed impersonal frames (il s'agit de, il suffit de, encore faut-il que), idioms, register markers (spoken vs written), and verb tenses or moods a learner of that level still mixes up. `term` = the construction as written in the sentence (the slot part is in the `note`, e.g. "comme s'il fallait" + note "comme si + imparfait (here: fallait); the verb after it stays in the infinitive"); `note` = the rule in one or two plain sentences (what follows, which mood or tense, when to use it, how it differs from the simple way to say it). **B2 and above: at least half of the items are such constructions**, the rest strong chunks or precise words a B2 learner does not know yet; no single common word, nothing a B1 learner already uses.
- **Languages that glue endings onto words** (Korean, Turkish, Finnish, Hungarian): the game finds a word only as it is written between spaces, so `term` is the form exactly as said in the example (Korean 이름은, Turkish sinemaya), never the dictionary form; give the dictionary form and what the ending does in the `note`. `LT vocab` shows such forms with their stem in brackets, ranked by the stem.
- **All the other words of the video (not in the game):** after the lessons, put **every** word and repeated phrase that `LT vocab` lists (it already keeps only the learner's level band and leaves out names and words taught in earlier courses of this language) and that the lessons do not teach into `course.json` as `"more_words": [{"term", "translation", "note", "example", "example_translation"}]`, at most 120, most common first (same rules as lesson words; `example` is a sentence of the video, word for word; `note` one short line). Leave out only what a learner of this level surely knows already (e.g. "dan"/"and" at A1 and above is still kept at A0). They go to the Notion word list in their own group (`LT rows`; the learner ticks the "known" column for words they already know), to the Anki deck (`LT anki`), and into the course link as word + meaning only, so the game's "Export to Anki" has them too; the games still teach only the lesson words.
- **Words per lesson by level**: A0–A1 8 · A2 10 · B1 15 · B2–C2 16 (the game holds at most 16). Fewer only when the video has no more useful ones; never pad with weak words. Each word is new at the learner's level (never words they must already know: at A2 skip A1 basics; at B1 and up skip everyday A1–A2 words such as "besoin", "tellement", "très"; a common single word at B1+ only inside a useful chunk), lower case as spoken, no near-duplicates, not repeated from an earlier lesson. `translation` 1 to 3 words as used in the video; `note` one or two plain sentences on real use (a grammar hint goes here too); `situation` one short everyday moment in the learner's language where you would say this phrase (for the "What would you say here?" round): concrete, about 8–18 words, never containing the phrase or its translation, and only this phrase fits it, not the other words of the lesson; `frequency` high/medium/low; categories: verb, linking_word, adjective, noun, adverb, pronoun, preposition, question_word, number, expression, other. `example` is a sentence of this lesson, word for word, containing the term, that teaches something (not mostly names); `example_translation` equals that sentence's translation.
- **The words of a lesson must build sentences together.** Besides the content words, include what is needed to join them (at A0–A2 a pronoun such as I/you, a basic verb, a question word or "not" when the video has them), so the learner can make a sentence of their own from this lesson's words alone.
- **`compose`: the learner's own sentence after the third game.** Exactly 3 `examples`, each short and natural, with its `translation`, written almost only (at least 80%, aim for all) from this lesson's words and the words of its sentences; together they show different ways to combine the lesson's words. **A0–A2:** `task` stays `""`: the learner writes any sentence with the new words, then sees the 3 examples. **B1 and up:** `task` is one specific, richer sentence to say, written in the learner's language (a real thing someone would say, using several of the lesson's constructions); `examples[0]` is its answer, `examples[1–2]` two other good ways to say it or close variants. Words outside the lesson only when the sentence cannot be natural without them, and then few.
- Validate each lesson right after writing it and fix every problem (at most 3 rounds):
```
LT validate ~/Documents/Earworm/<video_id>/lesson-N.json
```
- One short progress line per lesson ("Lesson 2 of 3 ready"). **No links and no file paths while you build.**
- **One re-check pass, only where mistakes hide:** after lesson 3, reread just the idioms, slang, expressions and anything listed in `uncertain`, in all 3 lessons, as a native speaker of the learner's language. A0–A2: also put every item through the beginner test above and replace any that fails with a basic word from the same lesson. Fix what is off, validate again. Do not reread the rest.

## Step 5: Notion

Without Notion: run only `LT page <folder>`, set `{"done": true}` in `state.json`, and go to the final message.

### 5a. The word list (one per language pair, grows with every video)
Its address is in `~/Documents/Earworm/word-lists.json`, key `"<language_label>|<native_label>"`, value `{"url", "data_source_id"}`.
- **Find it**: if the key exists, fetch the url to check it still exists.
- **Create it if missing**: `LT database <folder>` prints `title` and `schema`; `notion-create-database` with them (private, no parent, do not ask where). Rename the default view to `views.all`, `GROUP BY` the lesson column, `SORT BY` the order column ascending (words in film order, never alphabetical), and show only word, meaning, sentence, its translation and known (`HIDE` the rest; they stay on each word's page); wrap cells. Add a second view `views.learning` filtered to the known checkbox = false, also grouped by lesson and sorted by the order column, same five columns. Save url and data source id in `word-lists.json`.
- **Rows**: `LT rows <folder>` prints `lesson_column`, `word_column`, `order_column`, `lesson_options` and all rows of the video, in film order. If the list has no order column yet (older lists), `ADD COLUMN "<order column>" NUMBER` first and sort its views by it. First `notion-update-data-source` with `ALTER COLUMN "<lesson column>" SET SELECT(...)` listing every existing option in its current order, then the new ones at the end (options left out are deleted). Each option starts with the video title, so the list shows one video's words together, videos in the order they were learned. Query the list for the word column and skip words already in it. Add the rest with `notion-create-pages` (parent = data source id), up to 15 per call, sending the calls in parallel.
- Put the list's url into `course.json` as `words_db_url`.

### 5b. The one page
- `LT page <folder>` writes `page.md` and prints `title`, `cover` and `lesson_options`.
- Check the cover loads (`curl -sI <cover> | head -1` says 200); if not, create the page without it.
- `notion-create-pages`: one private page (no parent, do not ask where) with the title, the cover as external image, **no icon**, and no content yet. Save its id and url in `state.json` as `course_page_id` and `course_page_url` (the lesson links carry this url for the "Go to lesson N" button).
- Run `LT page <folder>` again (now the lessons know the page url). It writes `page.md` (only the words heading) and `links.json`. **Never type the course link yourself** (it is 15 000+ random characters).
- `notion-update-page` `replace_content` with `page.md`, copied as written.
- `notion-create-view` on that page: data source = the word list, table, `show_data_source_title` false, filter the lesson column to this video's `lesson_options` (any of them), `GROUP BY` the lesson column, `SORT BY` the order column ascending, show only word, meaning, sentence, its translation and known (`HIDE` the rest); wrap cells. It lands under the words heading.
- Set `"done": true` in `state.json`.

## The final message (very short)

Never open the course by yourself at the end of a build: the learner may be looking elsewhere and miss the new tab. The last message of a build asks first, exactly this, in the learner's language, and nothing more:

> Ready! Your course is ready. Say "open" and I will open it in your browser.

Polish:

> Gotowe! Twój kurs czeka. Napisz „otwórz”, a otworzę go w przeglądarce.

When they answer (any yes: "open", "ok", "tak"…), run `LT open <folder>`, then send exactly this (with Notion add the third line):

> Your course is open in a new tab of your browser. One lesson a day: watch the video, then play.
> Tomorrow: open it from your bookmarks, or type /earworm to continue it or to start a new course from another video.
> Your words: [<page title>](<page url>)

Polish:

> Kurs jest otwarty w nowej karcie przeglądarki. Jedna lekcja dziennie: obejrzyj film, potem zagraj.
> Jutro: otwórz go z zakładek albo wpisz /earworm, żeby go kontynuować lub zacząć nowy kurs z innego filmu.
> Twoje słówka: [<tytuł>](<link>)

If they say they cannot see it, run `LT open <folder>` again. If `LT open` printed `"opened": false`, replace the first sentence with: open `<start_file>` (full path; double-click it). Never show the long course link.

If the build stopped before the page was made (an error or a usage limit), say in one line what is missing and that `/earworm` carries on from there. Give no other link.

## When to stop and ask

Only: the link (or a choice of suggested videos), the level and own language; "open" at the end (the final message); a truly unclear spoken language; or something blocking (no usable captions, a lesson that cannot pass validation). A missing Notion connection is never a reason to stop. Everything else is automatic.

## Always

- Be honest: the lessons are AI-made and can contain mistakes.
- Only the first 10 minutes (or the chosen part) are used.
- The lessons are private study notes. Never publish them or share the transcript.
- Never ask for or store an API key. Nothing here needs one.
