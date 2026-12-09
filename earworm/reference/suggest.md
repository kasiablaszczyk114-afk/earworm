# Suggesting videos

Use this when the learner asks for a suggestion, has no link, or their video cannot be used.

1. **Level first, then the kind of video.** If the level (and language) is not answered yet, ask that first (Step 1) and wait.

   **A0 and A1: do not ask for a category or topic.** What matters is the words, not the topic: search only videos made for complete beginners of that language that teach or use the most basic everyday words (greetings, numbers, family, food, home, simple verbs, simple questions), e.g. "<language> for beginners", "learn <language> basic words", "<language> lesson 1", "slow <language> conversation for beginners", also written in the target language (e.g. "bahasa Indonesia untuk pemula", "français débutant", "español para principiantes"). In step 5, keep only videos whose sampled lines are short sentences made mostly of basic words; drop grammar lectures in the learner's language, word lists without sentences, and anything with idioms or fast natural speech. Then go on with step 6. If the learner names a topic themselves, use it.

   **A2 and above:** unless they already said it, ask only which kind of video they want: show categories 1–6 below as a short numbered list in the learner's language, name + a few example words, and nothing else (no dots, no word about captions, no other options or explanations). They may add a topic (e.g. "3, about books"). Never pick the category or topic yourself. If they say "anything" or "surprise me", use category 1–3 and look up what is popular right now in a country where the language is spoken (WebSearch). Sport or gaming only when the learner asks for it themselves.

   **Categories (internal: ordered by how often they already have good captions; never show the caption column to the learner).** People-written captions are common on media, TV and scripted channels; noisy, fast, overlapping speech gets poor automatic captions. Offer only 1–6:

   | # | Category | Examples | Captions | Search words (in the target language) |
   |---|---|---|---|---|
   | 1 | Interviews and talk shows | celebrity or expert interview, TV talk show, video podcast | ●●● | interview, entretien, intervista, Interview, entrevista + name/topic |
   | 2 | News and reports | TV news piece, documentary, street report | ●●● | reportage, documentaire, servizio, Reportage, reportaje |
   | 3 | Explainers and reviews | book, film or series review, history, science, "why does…" | ●●● | critique, analyse, recensione, Erklärung, reseña + topic |
   | 4 | Cooking | recipe, chef, street food | ●●○ | recette, ricetta, Rezept, receta + dish |
   | 5 | Travel and daily-life vlogs | city trip, a day in my life, moving abroad | ●●○ | vlog + city, une journée, una giornata |
   | 6 | Comedy and sketches | sketch, stand-up, prank | ●●○ | sketch, humour, comico, stand-up |
   | 7 | Sport | match analysis, athlete interview, training | ●○○ | analyse match, intervista + athlete |
   | 8 | Gaming, streams and challenges | let's play, stream clip, 24h challenge | ●○○ | défi, sfida, Challenge, reto |

   Music videos are not offered: song captions are often missing or out of time, and lyrics teach odd language. Learner videos (A0–A2) always come from learning channels on the chosen category's topic; these nearly always have people-written captions.
2. The kind of material depends on the level:
   - **A0–A2: only videos made for learners** of that language (slow, clear, simple words) on their topic.
   - **B1:** videos made for natives on their topic, or videos made for learners; both are fine.
   - **B2 and above: only videos made for natives, never a video made to teach the language.** Teachers speak slowly and pick easy words on purpose, which is wrong at this level.
3. Search for videos on their topic. A0–A2: add words such as "for beginners", "slow", "learn <language>". B1 and above: write the search in the target language itself, the way a native would search (e.g. "ricetta carbonara", "intervista", "vlog Napoli"):
   ```
   ~/.earworm/venv/bin/python -W ignore ~/.claude/skills/earworm/scripts/search.py "<search words>" --lang <code>
   ```
   The script returns only videos that have captions in the spoken language and that will play inside the game (the owner allows other sites, no age limit, not blocked here); any length, a longer one is cut to its first 10 minutes. Prefer videos where the first 10 minutes already hold the interesting part (not a long intro). If fewer than 3 come back, search again with different words and combine the results, but not when the output has `"youtube_busy": true`: then YouTube is already limiting this computer, so offer what you have (or ask for a link) instead of searching more.
4. Check the candidates fit the level. A0–A2: keep only learner videos (title or channel about learning the language). B2 and above: drop every candidate whose title or channel looks like teaching: "learn", "lesson", "for beginners", "slow", "easy <language>", "with subtitles for learners", a level such as "A2" or "B1", or a channel about learning the language (in any language, e.g. "impara", "lernen", "aprender").
5. Check the best 3 quickly (every check asks YouTube for captions, and too many in a row make it block this computer for a while; the captions are kept for a day, so building the course from a checked video asks YouTube nothing again): `transcript.py <id> --lang <code> --sample 12` (12 lines spread over the whole 10 minutes). Drop any where several of those lines are in another language or are song lyrics, whose `music_share` is above 0.15, or (B2 and above) that sound slow and simplified.
6. Offer the best three. First show them with their thumbnails: write them to `~/Documents/Earworm/choices.json` as `[{"video_id","title","channel","length","captions","why"}]` (captions and why in the learner's language) and run
   ```
   ~/.earworm/venv/bin/python -W ignore ~/.claude/skills/earworm/scripts/choices.py ~/Documents/Earworm/choices.json --title "<Pick a video, in their language>" --note "<Say the number in the chat, in their language>"
   ```
   It opens a page in the browser with the three thumbnails, numbered. Then in the chat, a short numbered list: title, channel, length, people-written or automatic captions, one line on why it fits. End with: "The thumbnails are open in your browser. Say yes for number 1, pick a number, or paste your own link." If `opened` is false, say the page is at the printed `file`.
7. If the search fails, say so and ask for a pasted link. `no_results`: try once more with other words, then ask for a link. `youtube_busy`: see Step 2 in SKILL.md (turn off a VPN or switch its server; otherwise wait, sometimes an hour or more, or switch network). `no_connection` means this computer cannot reach YouTube at all (often a VPN or network filter): say that in plain words and ask them to turn it off or change network, then say "again".

When they choose, go to Step 2 with that video.
