# What a voice can read

The coach's voice reads the script exactly as written: a local one (Phonon on this computer) or a web one (the coach's own voice service), through `tools/render.py`. Nothing expands numbers or abbreviations first, and a symbol can come out as noise or a wrong word, so write exactly what should be heard. The build's lint (`tools/tts_build.py`) checks most of the mechanical points below (not every punctuation mark: keep to the guide where the lint lets something pass). How the script should sound is `knowledge/script.md`'s, not a rule here.

## The draft

- The first line is `movements: <every movement the script uses, by its name in the brief's menu, comma separated>`. It is never spoken.
- Then come the `@@ <seconds> | <label>` segments, adding up to exactly the session's seconds. You choose them: a segment can be one set, a round, an interval block or the whole warm-up, as long as it holds the time its work, rest and talk need.
- The lint predicts each segment's spoken length. A segment with time to spare ends a little early, one that runs long is paid back by the next ones (never by a segment with a bare `[hold]`, which keeps its full length), and only the total is held to plan: within five percent once rendered, so the lint asks for four and a half (four with an estimated pace), leaving room for the voice.

## Characters

- Letters, spaces, and blank lines between paragraphs.
- Periods, commas, question marks, exclamation points (one or two a session; they can make the voice shout), apostrophes, quotation marks, hyphens inside words (single-leg), and em dashes, sparingly.
- The markers below.
- Nothing else: no digits, headings, bullets, bold, links, emojis, symbols or other brackets. No ellipsis either: a voice tested in 2026 read "Three... two... one... and rest." and lost "and rest" in three takes of five.

## Numbers and abbreviations

| Instead of | Write |
|---|---|
| 3 sets of 10 | three sets of ten |
| 25 lbs | twenty-five pounds |
| 0:45 or 45 sec | forty-five seconds |
| 8-10 reps | eight to ten reps |
| 45/15 | forty-five seconds on, fifteen off |
| 4.25% | four and a quarter percent |
| $2.1B | two point one billion dollars |
| 1st, 2nd | first, second |
| RPE 7 | about a seven out of ten effort |
| S&P 500 | the S and P five hundred |
| Q3 | the third quarter |
| 76ers | the Sixers |
| No. 1 | number one |

Write years as spoken ("twenty twenty-six") and decades in words ("the nineteen sixties"). Spell out abbreviations ("for example", "Doctor", "Saint", "kilograms"). Use company names, not tickers. Acronyms said as words or letters (NASA, NHL) can stay; if one comes out wrong, write it with spaces (N H L) or rephrase.

## Markers

- **Paragraph breaks.** A blank line gives at least a third of a second of quiet, and the render spreads a segment's spare time over its breaks (up to about one and a half seconds more each). Keep a paragraph under about fifty words: the lint refuses one over twenty-two seconds spoken.
- **`[pause 3s]`** is exactly that much silence (also `[pause 500ms]`; at most ten seconds). Use it where the listener needs real time, such as getting into position or a breath. Box breathing, for example: "Breathe in through your nose. [pause 2s] Hold it there. [pause 3s] Out through your mouth. [pause 2s] And hold. [pause 3s]"
- **`[chime]`** rings the bell. A chime already opens every segment after the first; inside a segment, ring one at each change of an interval, and say the cue too ("At the bell, go. [chime] Push.").
- **`[hold 5s]`** is that much silence between two cues of timed work. A bare `[hold]` takes the segment's spare time and keeps the segment its full length; without one, a segment ends early when its words run out. Never use a hold to pad a story or a rest.
<!-- web: skip -->
- **`[fill]`** is the build's own quiet (`build --fill`), never a writer's: placed where a coach would stop talking, it holds a segment short of words to its seconds and gives back time the segments before it ran over. Leave one where it is when editing; never write one.
<!-- web: end -->
- **A time said is a time true.** "Ten seconds left", "twenty seconds down" and "halfway" are the listener's only clock, so each must be true where the render puts it: after "N seconds left", only short cues and fixed holds up to the next cue or count, about N seconds in all ("Ten seconds left. [hold 4s] [count 5 rest]"); the segment's bare `[hold]` goes before the time check, never after it; and two time checks never sit back to back. The lint lays the segment out as the render will and warns of a time check more than four seconds off (or three tenths of it, for a longer one); `--retime` places it with a hold or takes its sentence out. A story's own clock ("ten seconds left in the final") isn't checked. Where the time can't be placed, say no number ("keep it going").
- **`[reps 10]`** says where a set's reps start, right after its "go", in the same segment (the lint refuses a `[reps]` with no go or switch before it there, a skeleton's too): the lint times the rest of that paragraph against ten reps of the movement the segment names (its seconds a rep, as the brief's menu shows them), so a skeleton's set gets the words its cues need and no more. Never spoken, no sound. After it come short cues with `[hold 3s]` between them, about half talk and half quiet; once written, the lint says how many seconds to add or cut when they miss the reps' time. Count both sides as one number (`[reps 20]` for ten a side), or put a marker after each side's go. A timed movement takes `[hold 5s]`s, not reps; a bare `[hold]` doesn't go after `[reps]`.
- **No silence over eight seconds**, counting holds, pauses and the breaks around them. The lint refuses it. With the pulse bed on (`bed = "pulse"` in the listener's settings: a soft tick each second through any quiet of two seconds or more), the limit is twenty seconds. The render checks the silences again as laid out, and warns about any the voice left longer than predicted.
- **`[story]` and `[/story]`** wrap the listener's content (a result, a quiz, a serial beat). Never spoken and timed as nothing; they tell the build which words are a story, not coaching (`knowledge/script.md`, Keeping them engaged). Only `[pause]` may sit inside one. One pair may span several paragraphs (each still under the clip limit): a story told in three paragraphs is one `[story]` ... `[/story]`, not three, which the build warns are stories stacked in a row. In a skeleton, an empty pair after a steady timed set's go marks where a piece will be told during the work; a story's words after a `[reps N]` count in that set's time, so the lint asks to cut them.
- **Counts and cues.** Write every countdown as a marker, never in words: `[count 5]` (five down to one, a second apart), `[count 3 go]` (then the cue; the cues are go, rest, switch, switch sides, stop and hold; a local coach says go as "Go." with a full stop, and rest and hold with a comma, "Rest," and "Hold,", each a lone clip), or `[cue rest]` for one cue alone. A coach with recorded counts plays a longer countdown and a cue alone recorded, on the beat, and says a short count into a cue (`[count 3 go]`, `[count 2 rest]`) in its own voice, carrying on from the line before it; a coach without recorded counts says every one in words. The brief's Counts line says which. With recorded counts, the lint refuses a countdown in words.
- **No one-word clips.** A word alone between markers or paragraph breaks ("Go.", "Hold.") is the line a local voice garbles most, and the lint refuses it. Use two words or more ("And go.", "Hold it there."). A one-word sentence inside a longer line is fine.

## Local and web voices

<!-- web: skip -->
- **A local coach speaks in short pieces.** Phonon is built on Pocket TTS, which was trained on single sentences (first tested on Pocket, 2026-10-29, and the advice kept). It speaks a paragraph in chunks of a sentence or a few (about fifty tokens), and each chunk starts fresh from the coach's voice. So a run of two-word sentences ("Brace. Lower slow. Push.") comes out clipped, like a machine, and can lose its last words. Fuller sentences come out like a person. Join short cues with commas and "and" ("Hands under the shoulders, and brace. Lower slow, and push."). Keep a cue the listener must catch (go, rest, switch, left, right) and every limit cue clear and whole, never buried mid-sentence. (Tested on 2026-10-29: "Last few. Keep the shape." lost its last sentence, and longer chunks looped or dropped words, so this has to be fixed in the writing; `knowledge/voices.md`, Local coaches.)
- **A local take is checked by a speech recognizer** as it renders. One that drops a cue word is rendered again. If four takes all drop it, the build stops and names the line, so reword it.
<!-- web: end -->
- **A web coach** reads a whole paragraph at once (ElevenLabs and Inworld with its neighbors for context too), so short cues sound fine. The brief says which kind of coach you're writing for.

## Words that trip a voice

- **Effort is said out of ten, every time:** "an eight out of ten", never "an eight" alone, which one voice said as "innate" (2026-12-26).
- Homographs: "lead", "live", "read", "close", "row", "tear", "wind", "wound", "bow", "minute", "present", "content". A voice picks one reading and often picks wrong, so rephrase when the meaning is unclear ("rowing machine", not "the row"; "twist the band tight", not "wind it up"; "a breeze off the lake", not "the wind").
- Exercise names with symbols: "90/90 hip switch" becomes "ninety-ninety hip switch".
- Names likely to be mangled: write around them ("the Flyers' captain") rather than spelling them out phonetically.
- Quotes: paraphrase. A short one gets an introduction ("as he put it,").
