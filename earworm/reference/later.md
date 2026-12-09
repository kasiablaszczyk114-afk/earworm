# Later requests

Each is a plain request in the same session or a later one.

## The next part of a long video ("/earworm part 2")
A course covers one 10-minute part. Run `transcript.py` with `--start 600` for part 2, `--start 1200` for part 3, and so on, then build a new course exactly as for a new video: its own work folder (`<video_id>-part2`), `title` ending with the part in the learner's language (Polish: "część 2"), and words already taught in earlier parts left out of the new words. The player works out the 10-minute window from the sentence times.

## "Check my writing" / "check lesson N"
The learner pastes sentences they wrote. Say what is right, correct what is wrong, and explain why in their own language. Never call a sentence wrong only because you would have said it differently. Add real mistakes (word or structure, correction) to `mistakes.json` in the work folder.

## "Export to Anki"
Courses with a word list (`items` in course.json): the game's "To Anki" button is the only export. It lists every word and phrase of the video by topic, with the ones already played ticked and an "All" button; the learner unticks what they don't want. Tell them to use that button; do not build a deck with `lesson_tools.py anki`. Older courses (no `items`):
The course's start screen and every game's result screen already have an "Export to Anki" button (one lesson). For the whole video at once: run `lesson_tools.py anki ~/Documents/Earworm/<video_id>` and tell them: double-click `earworm-anki.apkg` (or in Anki: File → Import). It is a ready deck "Earworm::<video title>": every word and sentence in both directions (understand / say it), the word's sentence from the video on its card, and Anki reads the target language aloud with the device's voice. If it stays silent, the device has no voice for that language yet (Windows: Settings → Time & language → Speech → add the voice). Importing again or another lesson's file adds only new cards, never duplicates.

## Fixing a reported mistake
The learner names a lesson and a sentence (or pastes it) and says what they think is wrong. Find the course from the sentence if they give no video.
1. Open `~/Documents/Earworm/<video id>/lesson-<n>.json` (or the newest `<video id>-partN` folder if that lesson exists there) and find the sentence. If they did not say what is wrong, check the sentence, translation, wrong options and any word using it yourself.
2. Fix only what is really wrong (explain in one line in their language; if it was right, say why). Run `LT validate` on the lesson.
3. `LT page <folder>`, then replace the Notion page content (id in `state.json`) with the new `page.md` exactly, so the links carry the fix. Update the word rows you changed.
4. Reply in two lines: what changed, and that the same Notion page now has the fixed lesson.
