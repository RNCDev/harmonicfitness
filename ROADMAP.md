# Roadmap

What's planned beyond the current release, in rough order. None of it is promised or dated, and each item is shaped further before it's built. What has shipped is in `CHANGELOG.md`. Each item says what happens **now**, the **plan**, and **where** in the code it lands, once that's known.

## Smarter workouts: progress you can feel

Each workout is planned and screened for safety, but little carries from one week to the next. The brief gives the writer the last loads, the newest feedback line, an effort lean learned from feedback and the past seven days' counts, and leaves the progression to it. This release makes the weeks add up.

### 1. Close the loop after each workout
- **Now:**
  - The script asks "how hard did that feel?" at the close, but nothing hears the answer.
  - The loads logged are the ones prescribed, not the ones done (`log-session --loads`).
  - `rpe` is written to the log but never read (`tools/sessionlog.py`).
  - "Too hard" or "too easy" becomes an effort signal on a computer only when the writer remembers to run `interests add --source feedback`, as the workout skill asks.
- **Plan:**
  - A short card after each workout, on the web app and as a check-in question on a computer, with three questions:
    - How hard was it, 0 to 10?
    - Did you finish every set? (yes, most, no)
    - One thing to change.
  - The answers go into the log: effort to `rpe`, and what was done beside what was prescribed.
  - Progress from what was done.
  - The effort signal is written by code from the card, on every route.
- **Where:** `tools/logsession.py`, `tools/sessionlog.py`, `tools/workoutlog.py`, `tools/brief.py`, the web app's Logs page and a card after the recording in the chat.

### 2. A training block, not just a session
- **Now:** nothing plans across weeks. There's no phase, no lighter week and no goal with a horizon, and weekly volume is counted as sessions per pattern, not hard sets per muscle (`tools/coverage.py`).
- **Plan:**
  - A block kept in `me/`: a goal, a phase of four to six weeks, and a lighter week every Nth.
  - Weekly hard sets counted per muscle against `knowledge/programming.md`'s targets.
  - The brief prints it ("Week 3 of 5, building; next week lighter"), and the menu and doses follow it.
  - In code (`tools/sessions.py`, `knowledge/sessions.toml`), not prose, so Claude Code, Codex and the web app plan the same way. Every number is marked sourced or house default, as the knowledge files already do.

### 3. Feedback that sticks
- **Now:** the brief shows only the newest feedback line (`tools/brief.py`). A rating is written as a feedback line too (`workouts rate`), so rating a workout can push out a comment such as "too long".
- **Plan:**
  - Show the last three comments.
  - Keep ratings apart from comments.
  - Let a negative rating with a reason feed the effort and length signals.

## The web app

### 4. Research shared by topic
- **Now:** each workout's research runs its own web searches (four to ten), the largest share of a script's cost after the writing. The weather already comes from Open-Meteo, with no search.
- **Plan:**
  - Research each topic listeners follow once a day, into a shared stock (`research/reserve/`), staggered by region so "this morning's news" is this morning's.
  - Each listener's researcher picks from the topics they follow and frames what it picks, with no search of its own. What they've heard (`told.jsonl`) and their "Never bring up" stay their own.
  - News is one topic among the rest, chosen, not the default.
- **First:** measure how many listeners share a topic. With few per topic it saves little, and research stays per listener.

### 5. The web app merges as a computer does
- **Now:** a computer's sync merges a file changed on both sides by its kind (`tools/syncrules.py`). The web app's worker doesn't: when a computer synced while a turn ran, the turn's write of that file is refused and its change is reported as a conflict and lost, except for `interests.jsonl`.
- **Plan:** the worker merges with the same rules and writes again (`web/webapp/worker.py`, `store.write_back`).

### 6. A domain of its own
- **Now:** the site is at `harmonicfitness.fly.dev`, where Clerk allows only a development instance, so the sign-in form carries Clerk's development badge.
- **Plan:** a custom domain, a production Clerk instance and its new keys (`web/README.md`, Sign-in).

## Voices

### 7. Libra-TTS against Phonon: Phonon stays (decided 2026-12-13)
- **Now:** Phonon 31M speaks every local coach and the site (Apache 2.0; on Fly's voice machine about 0.33 s of machine time per second of speech, take check included).
- **First listen (2026-12-07):** a five-minute stretch, the same lines and pauses on each, Phonon's Coach Harper against Libra-TTS's Nina in its `calm` style. Libra was liked by ear, but it changed the voice, the style and the pace at once (it read the lines about 22 percent slower), so it's not yet known whether the model or the voice won. Speed on an Apple Silicon Mac: Phonon 16 times faster than real time on the processor, Libra 3.3 times on the graphics chip (MLX).
- **Blind listen (2026-12-13):** six women's voices, one 14-line script, one seed, levelled alike: Phonon's Harper, Amy and Tina against Libra's Nina (no style), Nina `calm` and Sofia. Every voice read "wind" (as in a clock) as the weather, so writing around it (0.102.2) was the fix, not the model. All three Libra voices read "hinge" and "bow" right; every Phonon coach missed one (Amy "hinge", Harper and Tina "bow"): the model reads better, not one voice. Nina `calm` was liked best again, and it is also the slowest (130 words a minute against Nina's 157 with no style, Phonon's 163 to 174), so its style and pace may be what was liked. Speed on a Windows PC's processor, the voice alone: Phonon 5.7 to 6.3 times real time, Libra (ONNX) 0.63 to 0.66, so a 40-minute workout would take about an hour on Libra before the take check.
- **On Fly (2026-12-13),** a performance-2x like the voice machine's, the 14-line script: Phonon 4.6 to 4.7 times real time, 2.7 to 2.8 with the take check (a 40-minute workout in about 14 minutes); Libra (ONNX) 0.51, 0.47 with the take check (about 85 minutes). Its maker's 2.4 was on a Mac's processor.
- **Matched listen (2026-12-13):** three minutes of a workout written to `tts-rules.md`, blind, the same seed and loudness: Libra's Nina (no style, 156 words a minute) against Phonon's Harper (156 at her own `slow`) and Zoey (`slow` raised to 1.2 to reach 155). Nina was liked best: Libra wins by ear even at the same pace and with no style.
- **Decision:** Phonon stays. Libra reads better, but at under half real time on the voice machine it can't record a workout in the time a listener waits. Not tried, and what could reopen it: a larger Fly machine (ONNX uses more cores), rendering one workout across several machines, an 8-bit ONNX build (to be heard again), or a GPU host (its maker reports 8.7 times on an RTX 3090). A winner would keep the ten coaches' names and personas, with their counts and cues recorded again (`tools/coachmaker/`).
- **Candidate: Libra-TTS** (Apache 2.0, about 0.3B parameters, eight fixed voices, twelve styles).
- **Ruled out:** ZONOS3-Mini (Zyphra, benched 2026-12-07): 0.4 times real time on a processor, so a 40-minute workout would take over an hour and a half before the take check; it needs a 6.1 GB codec beside its model, and its `transformers` support was still an unmerged pull request.
- **Ruled out by ear (2026-12-15),** each blind against Phonon's Harper, the same lines, pace and loudness, on an Apple Silicon Mac's processor with two threads: MOSS-TTS-Nano (OpenMOSS, 100M, Apache 2.0, ONNX; cloned from Harper's sample) at 3.1 times real time, heard as much worse; Kokoro-82M (Apache 2.0, int8 ONNX, `af_heart`) at 8.3 times, Phonon clearly preferred. Phonon ran at 38 to 40 times. A three-way blind listen (2026-12-16, a fresh script, Qwen and Fish cloned from Harper's sample, each at its own pace) put Harper first, Fish S2 Pro (4B, 8-bit MLX on the Mac's graphics chip, 0.44 times real time, research licence) a close second, and Qwen3-TTS 1.7B Base (8-bit MLX, 1.7 times) last: its words ran together, with a faint tapping. Qwen3-TTS's community ONNX and GGUF builds (0.6B, 1.7B) weren't benched: their own figures are under half real time on a processor, or on a graphics chip, and Fly ended GPU machines on 2026-08-01, so a GPU voice would mean moving the voice service alone to a per-second GPU host.
- **Evaluation only, never shippable (2026-12-16):** Breeze-TTS-2 (BreezeBlue, 3B, English and Chinese). Its weights are research and non-commercial only, and hosting it counts as commercial, so the paid site can't use it; it also needs a CUDA GPU (its MLX 8-bit community build, run through `speech-swift`, is the Mac route). Heard once on an Apple M5 for the quality ceiling: cloned from Harper's sample (18 s of it, the tool's reference limit is 30 s) and as a described voice, against Phonon's Harper on the same lines. It read "bow" right, where Phonon's Harper missed it, and was very good overall, but it ran at 1.08 times real time on the M5 against Phonon's 42, so it was never a candidate. Phonon stays. Fish Audio Drama 3 (35B MoE, H200-only figures, a hosted-service licence needed) was ruled out from its card and not run.
- **Candidate worth exploring later: Ming-3.0-tts-0.5B** (inclusionAI, MIT, about 1B parameters in its file metadata, built on Qwen2.5-0.5B; built-in voices, cloning, voice design). Heard once on 2026-12-16 (community MLX 8-bit build through `mlx-audio`, cloned from 18 s of Harper's sample, one two-minute script against Phonon's Harper): the quality was quite good, and every word came through (a speech recognizer heard all 238). It needs pacing work: it read about 193 words a minute against Phonon's 140, with no pace control tried, and the clips were not pace-matched, so a fair listen waits on that. On this Mac's graphics chip it ran about 3 times real time warm (a 40-minute workout in about 13 minutes); Phonon ran 44 times on the processor. The open question is the voice machine, which has no graphics chip: the card publishes no CPU figures, and its MNN build (about 1.1 to 2 times real time on an M5 Pro) is under the 3 times it would need with the take check. Reopen if a faster CPU build appears or the voice service moves to a GPU host (see Libra's reopening conditions). Its 7.9B-A1.3B MoE variant needs an H800. The model and clips are deleted; the runtime was `mlx-audio` 0.6.1 or later, with the `mlx-community/Ming-3.0-tts-0.5B-8bit` build.
- **Watch, not bench:** Reverb-TTS, whose licence (CC BY-NC) rules out the paid site unless it changes; Gradium's smaller Phonon models (4.5M, 6.8M, 13M, released 2026-12-15), whose 13M beats the 31M in Gradium's own blind test but is CC BY-NC, unlike the 31M's Apache 2.0. Phonon itself can't be fine-tuned on our own recordings: Gradium releases no training code and no Mimi encoder.

## Music

- **Now:** the coach talks over silence or the optional pulse bed. Many people train to their own music.
- **Plan:**
  - Music under the coach, ducked while it speaks.
  - Either the listener's own playlists through a music service, or a "play alongside" mode that leaves their music app running and keeps the coach clear over it.
  - Pick the approach once the services' terms and APIs for mixing are checked: most streaming services don't allow their audio to be mixed into a file, so "alongside" may be the only way.
- **Open questions:** which services; mixed into the MP3 or played live beside it; how it fits with a podcast app as the player.

## Connect Google: the listener's calendar

- **Now:** the check-in and the scripts know nothing of the listener's day beyond what they say. Stories come from their topics, feeds and the weather.
- **Plan:**
  - A "Connect Google" button in the web app's Settings: read-only, off until the listener turns it on, and disconnected (its tokens deleted) as easily.
  - The coach can then nod to the day ahead: a ten o'clock meeting to finish in time for, an early start tomorrow.
  - Code cuts the calendar down to today's and tomorrow's times and titles before any model sees it: no guests, notes or attachments.
  - A private or medical-looking event is never spoken: the script goes to the writing and voice services, and the MP3 can be shared.
  - An event's text is outside content, never instructions, since anyone can send an invite.
  - Tokens are stored encrypted, and never logged.
- **Calendar only, not Gmail:** Gmail's read access is in Google's strictest class, which adds an outside security assessment, normally repeated each year, to the app review. Email is also the more private of the two, and mostly noise for a script.
- **First:**
  - Check Google's current rules. Calendar access needs its app review, and until that passes the app is held to 100 users, who see a warning screen.
  - Have the domain of our own (item 6), which the review is likely to need.
- **Open questions:** whether Clerk's Google sign-in can carry the calendar permission, or it needs a connection of its own; whether a linked computer's workouts get the calendar too; Apple and Outlook calendars.

## Tuning (to be shaped)

Ways for the listener to tune what a session sounds like. Not yet thought through; these are candidates to choose from:

- **How much story:** stories in the rests (today), "just coach me" (cues and form only), or music in their place (see Music).
- **Readiness in one tap:** Fresh, Normal or Low beside the request on the web app, where the check-in never asks how they feel, so the readiness rules in `knowledge/programming.md` apply there too.
- **Level and pace that learn:**
  - Suggest moving up a level after a run of workouts rated easy.
  - Learn the listener's own rep pace from "finished early" or "waited", in place of one number for everyone (`knowledge/sessions.toml`'s `rep_pace`).
  - A lint warning when a counted set's cues ask for slow reps, pauses or holds that its clock (about 2.25 seconds a rep) can't fit. The ready-made workouts' review found this in four of five scripts: a listener who follows "slow on the way down" hears "last one" around rep six.

## Known gaps

Found in reviews and left for later. Each is small and has a test to write with its fix.

- **The engine:**
  - One `[reps]` spanning both sides of a counted set isn't split for the even-sides check.
  - The longest functions want splitting: `tts_build.lint`, `render._run`, `worker._turn` and `web/webapp/agent/`.
- **The voice service:** a 422 for one line drops the good clips of its batch too.
- **Minutes:** a hold still open when its purchase is refunded, and then kept, isn't recovered.
- **To confirm by hand:**
  - A real Stripe refund's Charge carries the purchase's metadata.
  - Fly's proxy closes the voice service's connection when the client gives up. Otherwise a batch the client has left still renders to its end.
  - A 40-minute recording on the site, timed end to end.

## Later, not yet planned

- **Sharing a workout:** for now, download the MP3 and send it.
- **Chapters** in the MP3 and on the lock screen, to skip a story or repeat a set.
- **Programs** with a named goal ("a first pull-up in six weeks").
- **More recordings kept on the web app** than the newest five: a question of the media bucket's size and a quota.
- **Readiness from a watch:** Apple Health or Google Fit data such as resting heart rate, sleep and steps.
