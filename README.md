![Earworm: a lesson from a YouTube video, a word game and the treasure](assets/demo.gif)

# Earworm

**Learn a language the way you actually acquire it: by understanding real videos.** Earworm is a free skill for Claude Code, built on Stephen Krashen's comprehensible input theory. It finds a YouTube video at your level, turns its first 10 minutes into a **mini language course** of 3 short lessons, and opens it in your browser: the video with corrected captions and a translation of every sentence, the words worth learning, and a game that makes them stick.

## The idea: comprehensible input

Linguist Stephen Krashen showed that we don't acquire a language by memorising rules, but by **understanding messages in it**: lots of listening and reading that is just a little above our level. Grammar and vocabulary then come on their own. **Earworm lets you do just that** with videos you actually enjoy: understand first, then repeat a lot, with no pressure.

## Why I built this

This is how I learn languages, and it took me to real conversations in 5 of them. But a video on its own goes in one ear and out the other: I understood it while watching and forgot the words the next day. Preparing it by hand (finding a video at my level, fixing the captions, writing down the words, making flashcards) took hours. Earworm does all of that for me in about 10 minutes. 

## How it works

1. **It finds a video at your level.** Tell Claude your level and what you like to watch (a vlog, an interview, a book review…), and it suggests three YouTube videos that fit, made for learners or for natives depending on your level. Or paste your own link.
2. **You watch and understand.** You get the video with corrected captions and every sentence translated into your language, so you can follow along. Click any sentence to hear it again, or slow the video down.
3. **It lists every word and phrase of the video at your level, and you pick what to learn.** Usually 50 to 100, grouped by topic, chosen for your level (from first words at A0 to idioms and grammar constructions at C2), and always in context: each comes with its sentence from the video and a short note on how people really use it. Little words like "in" or "to" are never learned alone, only inside a phrase from the video. You pick 12 for your first lesson (or let it suggest them), then 8 new ones for each lesson after.
4. **You practise them in a game.** The game is built around the words you picked. Each lesson has 3 games, from easy to hard, with different kinds of exercises: flashcards, matching, picking the meaning, filling in the missing word, spelling, building a sentence from what you hear, and catching the wrong word in the subtitle. Every right answer brings a worm one step closer to a treasure buried underground.
5. **Your word library grows.** If you connect Notion, every word and phrase you learn goes into one word list per language, with its sentence and translation, growing with every video.
6. **You keep reviewing in Anki.** Choose the words you want (the ones you played are already ticked, or take them all) and get a ready Anki deck: every word as a flashcard both ways (understand it, then say it), read aloud by Anki, with its example sentence from the video.

## See it in action


https://github.com/user-attachments/assets/5c88a384-5498-458a-b347-4cabe7fb5a66


## What you get

For every video:

- **3 lessons, one a day.** Watch the video, pick your words, then play. Lesson 1: 12 new words. Lessons 2 and 3: 8 new words plus 4 you played before, the ones you missed first.
- **3 games per lesson, from easy to hard:**
  1. **Meet and recognise:** flashcards with the new words, then matching and picking the meaning.
  2. **Remember:** say which word fits, type the missing word.
  3. **Use:** spell the word, build a sentence from what you hear, catch the one wrong word in the subtitle, and a final "boss" sentence.
- **Words you get wrong come back** later in the same game and first in the next lesson. New words only get easy exercises; the harder ones come when a word is repeated. Already know a word? Tap "I already know this" and it leaves the game.
- **At the end of every lesson:** a lightning round with every word you have played so far, a summary of what you learned (✓ known, ↺ practise again), and your own sentence with the new words. From B1 up, you translate a sentence from your language instead; then you see good answers and can have Claude check yours.
- **A treasure at the bottom.** When the worm reaches it, you find a surprise from the language and its culture: a funny saying, slang, a custom. After the treasure you can keep playing, 8 new words per lesson, until you know every word of the video. When no new words are left, review lessons bring back the words you missed first, then the ones you saw longest ago. Keep digging and you reach new worlds, with secret mini-games along the way.
- **Optional extras:** flashcards for Anki, a check of something you write with the new words, and the next 10 minutes of a longer video.

## What you need

- **[Claude Code](https://claude.com/claude-code)**: the Code tab of the Claude desktop app, or Claude Code in the terminal. It needs a paid Claude plan; Earworm itself costs nothing and needs no API key.
- **A Mac or Linux computer** with Python 3. Macs usually have it already. On Windows, Earworm has not been tested (it may work through WSL).
- **Optional: a free [Notion](https://www.notion.so) account** if you want your word list there.

## Install

**The easy way:** open Claude Code and paste this:

```text
Install the Claude skill from https://github.com/kasiablaszczyk114-afk/earworm: copy its "earworm" folder into ~/.claude/skills/ and run earworm/scripts/setup.sh once.
```

**By hand:**

1. Click the green **Code** button on this page, then **Download ZIP**, and unzip it.
2. Move the `earworm` folder into `~/.claude/skills/` (create the folder if it doesn't exist; on a Mac, press Cmd+Shift+. in Finder to see hidden folders).
3. Start a new Claude Code session. The first time you use Earworm, it sets itself up (about a minute).

**With the terminal:**

```bash
git clone https://github.com/kasiablaszczyk114-afk/earworm.git && cp -R earworm/earworm ~/.claude/skills/ && sh ~/.claude/skills/earworm/scripts/setup.sh
```

## How to use it

Type `/earworm` in Claude Code, with or without a link:

```text
/earworm https://www.youtube.com/watch?v=...
```

Claude asks which language you want to learn, your level and your own language (only the first time). Then it gets the captions, fixes them, writes the 3 lessons, checks the whole course for mistakes (fixing any before you see it) and asks if it should open your course. That's it.

**No video in mind?** Type `/earworm` and say "suggest one". Claude finds three videos that fit your level and shows them with thumbnails.

**Coming back:** bookmark the course page, or type `/earworm` again and choose "continue a course". Your progress is saved in your browser.

Other things you can say:

| Say | What happens |
|---|---|
| "suggest one" | three videos for your level |
| "part 2" | the next 10 minutes of a long video |
| "check my writing" | Claude corrects something you wrote with the new words |
| "export to Anki" | a ready Anki deck: words and sentences both ways, read aloud by Anki |
| "fix lesson 2" | tell Claude what looks wrong and it corrects the lesson |

## Languages

Earworm works for languages written with spaces between words, from left to right, in any of these alphabets: Latin, Cyrillic, Greek or Korean. That includes English, Spanish, French, German, Italian, Portuguese, Dutch, Swedish, Polish, Czech, Russian, Ukrainian, Greek, Turkish, Indonesian, Vietnamese, Korean, Finnish and many more.

The buttons and instructions of the game appear in your own language: English, Polish, Spanish, German, French, Italian and Portuguese are built in, and Claude translates them once for any other language.

**Not supported yet:** languages written without spaces (Chinese, Japanese, Thai), right to left (Arabic, Hebrew, Persian, Urdu) or in an Indian script (Hindi, Bengali, Tamil and others). Earworm tells you right away if you ask for one.

## Good to know

- **Only videos with captions work.** Captions written by people are best; automatic ones have more mistakes, which Claude fixes where it's sure.
- **The first 10 minutes** of a video make one course. Say "part 2" for the next 10.
- **Some videos can't be used:** when the owner allows playing them only on YouTube itself, or when they have an age limit. Earworm checks this and suggests other videos.
- **If YouTube stops giving captions for a while** (it happens after very many requests in a short time, or on a VPN, whose address many people share), Claude tells you. Earworm keeps a video's captions for a day and checks as few videos as it can, so this is rare. If a VPN is on, turn it off or switch its server: waiting does not help there. Otherwise wait a while, sometimes an hour, or switch network (a phone hotspot works). Courses you already have keep working.
- **If a video can't load in the game,** you still play, without sound.

## Updating

Earworm checks for a new version once a day. When there is one, Claude asks whether to update it, and your courses stay as they are.

## Privacy

- Your lessons live **inside the course link itself** (the part after `#`). Your browser never sends that part to any server, so nobody else sees your lessons.
- The game page is a plain web page with no accounts and no ads. It counts visits with [Umami](https://umami.is), which uses no cookies and stores no personal data; the lesson part of the link (after `#`) is never sent to it. Your progress is saved only in your own browser. Videos play in YouTube's own player, which follows YouTube's privacy rules.
- The skill talks only to YouTube (to find videos and read captions), to GitHub once a day (to check for a new version of Earworm; it sends nothing about you) and, if you connect it, to your own Notion.

## Make it your own

Earworm is free to use, change and share under the [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) license: keep my name on it and link back here, and don't sell it or any version of it. The skill lives in the `earworm` folder: `SKILL.md` is what Claude follows, and the `scripts` folder does the work (captions, timing, word lists, checking the lessons). Ideas and fixes are welcome as issues or pull requests.

## Support

If Earworm helps you learn, give it a ⭐ at the top of this page: it helps other learners find it.
