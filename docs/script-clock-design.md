# Code runs the clock, the host talks

Status: approved and built on the script-clock branch (2026-12-26), not released.

Marks: **[decided]** the maintainer chose it; **[call]** proposed here, open to correction; **[builder]** left to whoever builds it.


> **As built, 2026-12-26: best efforts on the words.** Safety and time are settled in the plan: the screened menu, each
> block's movement and side, the clock. The host writes the session once and nothing goes back to it. The build then
> makes the words ready to record (`tools/mend.py`): a sentence that names a movement off today's menu, or sends a
> one-sided movement to the other side, is taken out; talk too long for its block loses its least needed sentence, and
> again at the recording if the voice runs slow; a welcome short of the AI line, when to stop or a limit is given it;
> figures and symbols are written as words. A long silence is a note, and a talk or a rest shares its spare seconds among its breaks, about two each, rather than leaving one long gap. The one research request also brings four to eight short items (what's on near them, news from their feeds and topics, odd facts), said in the later rounds' rests; one told before is dropped, never asked for again. Where anything below says a script is refused or
> written again for its wording, this replaces it. A plan that's wrong still stops the build.

## Why

A script should keep three promises: the total length, the workout asked for (goals, kit, format, safety), and the clock (a 10-second hold is 10 seconds). Past those it should sound like a person: a coach who knows the subject and the listener. It should be cheap to make, and made the same way on the web app and on a listener's computer.

Today the clock promise isn't kept. In two finished 30-minute recordings (engines 0.106.2 and 0.108.3, Phonon voice), timed with the take check's recognizer:

- The totals were right: 1,794 and 1,800 seconds of 1,800.
- Of 40 sets, or sides of a set, that could be timed, 5 were within a second of their label and 19 were more than ten seconds off. A 40-second warm-up ran 21.
- One session gave 84 percent of its planned work, the other 117.
- "Three" to "go" took 2.1 to 2.4 seconds.

The cause is the unit. A segment holds a set's setup, its work and its changeover, and only the segment has a length. A long setup shortens the set and a long story stretches it. `--fill`, `--retime` and the side balancing work around that, and the writers' prompts carry many timing rules for the same reason.

## Goals

1. Each timed set, side, rest and countdown is within one second of its planned length, as heard. **[decided]**
2. The total stays within five percent; with fixed blocks it should land within one.
3. Menu, kit and limit safety is at least as strict as today.
4. Stories are told whole, and stock phrases stop repeating.
5. One process, one host guide and one set of checks on both platforms. **[decided]**
6. Writing a 30-minute script costs no more than today (13 to 16 cents on the web app).

**Not goals:** changing the research step's sources or searches, the movement library, the voices, the check-in, or the coaches.

**It has failed if** the timing is exact but it sounds worse than today; if quiet is spread evenly between paragraphs (tried by ear on 2026-12-26 and rejected as stilted, with awkward pauses); or if new repair steps replace the old ones.

## Approaches considered

- **A. Tighten today's segments** with a check on each set and rest. Smallest change, but another repair layer and more paid rewrites.
- **B. Code runs the clock, the host talks. Chosen [decided].** Exact by construction, and simpler prompts. It reworks the audio layout.
- **C. One continuous show with cues cut in.** Most like a podcast, but form coaching drifts from its movement, and cues wait for a sentence to end.

## The timeline

A script is a row of blocks, each with a fixed length, a kind, and the movement it belongs to:

    TALK   60  welcome and the rules
    REST   30  "Down onto hands and knees..."    three, two, one, go
    WORK   40  a cue, a story, "ten seconds"     three, two, one, rest
    REST   15  "Same again, a little slower."    three, two, one, go

- **A rest runs from "rest" to the next "go"**, with the coach's reaction, any story, the next setup and the count-in all inside it. **[decided]**
- **Work runs from "go" to "rest"**, count-out included. Both are measured from the start of the cue word, so the blocks add up to the total with no gaps.
- **Two-sided timed sets** are two work blocks of equal length with a five-second changeover between them, from "switch" to "go". **[call]** Five seconds is enough to swap legs; the planner may ask for more.
- **Counted sets** get a block of their reps times the catalog's pace, as now. The coach never says seconds for them. The one-second goal doesn't apply to them, since the listener sets the pace.
- **Welcome, transitions and close** are talk blocks. A talk block before a set ends in its count-in and counts as that set's lead-in.
- **The movement is a field of the block, never read from its label.** A rest names the movement it sets up. The side check reads that field (see Safety).

### Lengths

- **Setup depends on the listener and the set.** The less they know the exercises, the more they're told; a movement's first set gets the most, and an advanced listener's third set almost nothing. **[decided]** The least time from "rest" to "go", count-in included, in seconds **[call]**:

  | Level | First set | Second set | Third set |
  |---|---|---|---|
  | Novice | 25 to 35 | 20 | 15 |
  | Experienced | 15 to 25 | 12 | 10 |
  | Advanced | 10 to 15 | 8 | 8 |

  In a range, a simple move takes the low end and one with several steps (an inchworm) the high end, worked out from the catalog's setup notes. The same table serves warm-up, main work, cool-down and mobility.
- These are the least a setup needs, not the recovery. The plan sets the recovery, and a longer rest in the plan always wins: the time the setup doesn't use goes to the breath, a story or quiet.
- A movement that touches a limit gets its one short reminder at its first set, at every level, with time added for it.
- **A method's own rest is the dose, and is never lengthened or shortened** (Tabata's 10 seconds, a sprint's ratio, a circuit's changeover). Where that is too short for a setup, every movement in the loop is taught in a talk block before the loop starts, and the rests inside it carry only the next movement's name and one cue. **[call]**
- The planner is told each movement's first-set rest before it plans, so a plan isn't refused for it afterwards.
- When a plan misses the requested total, code adjusts talk blocks first, then lengthens rests. It never changes a work block and never shortens a rest below its minimum or below one a method fixes (a sprint's ratio). Past that the plan is refused, as today.

## Who does what inside a block

**Code places** every go, rest, switch, countdown, chime and time check, and all the quiet.

- **Countdowns** put each word one second apart, so "three" to "go" is three seconds. **[decided]** This reverses the 2026-12-05 choice to say short counts at talking pace, and for the Qwen voice the 0.117.2 choice to say them in the breath of the line before. It holds for every coach, a listener's own web coach included, whose count is recorded once and kept, its cost shown with the build's as now. **[call]** If no spaced count sounds right on a voice, that comes back to the maintainer; it isn't quietly dropped. How to make a spaced count sound part of the coach's talk is settled by ear in step 1.
- **Time checks:** sets of 30 seconds or more get one near the end ("ten seconds"). "Halfway" is said only in a set of 60 seconds or more with no story. **[call]** The words come from a small pool in the coach's voice, rotated so none is said twice running, and kept as clips so they cost nothing after the first use.
- **Chime:** once a set, just after "rest", as listeners hear it now. **[call]**

**The host writes** only talk: no holds, no counts, no time checks. It gets a word limit for each block, about 90 percent of what fits at the coach's measured pace. **[call]** A breathing block is the exception: the host writes the breath cues with `[pause]`, as now.

Each line the host writes is one of: safety, setup, cue, story or extra. Extras are the lines code may drop. The notation is the builder's. **[builder]**

### Quiet

Quiet goes where a coach would stop talking: after a finished thought, mostly after the opening cue and before the last time check. It is never spread evenly, never put between a setup's lines or inside a story. The eight-second limit on silence stays (twenty with the pulse bed). A block with too few words to stay inside it is caught before anything is recorded.

### When the talk doesn't fit

Before recording, on predicted lengths: the host is asked once, in one request, to shorten or lengthen only the blocks that miss. The host also writes one or two short extras for each long block, so code has something to drop or to add without another request. **[call]**

After recording, on the real clip lengths, code alone does this, in order:

1. Too long: close up the gaps between paragraphs to the least allowed, then drop extras, last first, then cues, last first, but never the first cue of a set.
2. Too short, leaving more quiet than the limit: add an extra that was held back.
3. Still not fitting: the build stops and names the block, as it does today for a line that lost its cue word. The agent (web app) or the assistant (computer) rewords that block and builds again, through today's path and approval, and only the changed lines are recorded. **[call]** No model runs inside a recording.

The same rules hold for work, rest and talk blocks. No timed block runs over to make room. A safety line or a setup is never dropped, and a story is never cut short. A story that can't be made to fit is replaced whole by coaching when its block is reworded.

## Stories

- A story is told whole: in one long rest, or over a later round's rest, the steady set after it and the next rest. It has room for about 130 words or it isn't asked for.
- Places are chosen by code from the block lengths, as now: steady timed sets and longer rests, never hard efforts or counted sets.
- About half the words stay the aim. The build reports the share; it stops nothing.

## The host guide

One guide in `knowledge/`, read by the web app's host and by the assistant on a computer, replaces `host.md`, `onewriter.md` and the writing parts of `script.md` and `tts-rules.md`. About a page and a half, in this order: safety, who you are to this person, the facts rule (nothing the notes don't say), how a set and a rest feel, what a voice can read.

It gives no stock lines to copy. Today's prompts ask for "halfway" and the last ten seconds in every longer set and give "Ready." as a sample; one 30-minute script said them 24, 20 and 18 times. It keeps the current style, short coaching in whole spoken sentences, which the maintainer preferred by ear to a rewrite in long flowing prose.

## Safety

Unchanged: the screen, today's menu, the re-screen at build, the opening's rules and the made-by-AI line. Two things need care:

- **One-sided movements.** The side check now reads a segment and those after it until another movement is named. A rest will hold the end of one movement and the setup of the next, so the check goes line by line: a setup line answers to the movement it sets up, a line about the set just done to that movement, and a line that isn't marked as either to both. **[call]** A setup for a two-sided lunge may then say "ten each side" after a right-side-only row. It must refuse everything it refuses today; the existing side tests are carried over to blocks before the old layout goes.
- **Dropped lines.** Code never drops a safety line, and the menu gate runs again on the text as finally recorded.

## One process

    request -> brief -> plan -> timeline (code) -> research notes -> host writes -> check -> record -> lay out

| | Web app | A computer |
|---|---|---|
| Plan, timeline, check, layout | the engine | the same engine commands |
| Research | one model call | one background agent, returning the same notes for the same places |
| Host | one model call | the assistant itself, from the same guide and sheets |

The workout skill stops laying out seconds by hand and stops the separate coaching, stories and rewrite passes. Rendering ahead (`--follow`) stays for local coaches.

## What goes, what stays

- **Expected to go:** `tools/fill.py`, `tools/retime.py`, the side balancing, the lint's untrue-time and unequal-side warnings, `[hold]` and `[fill]` in new drafts, and the prompts' timing rules.
- **Stays:** the menu gate, `--names`, the voice rules in the lint, the take check, and `--join` for Phonon.
- **The review call** stays for safety and voice-rule failures only. Length is the host's one request before recording.
- Nothing is deleted until step 3, once the new path has been approved by ear. The old layout then stays for one more release, so a script written but not yet recorded can still be. After that an old draft opens and shows in Logs, but building it is refused with a line saying to ask for the workout again. **[call]**

## What else reads a draft

The Record card's plan, the Logs page's scrubber and exercise list (`tools/timeline.py`), `log-session`, the repeat check, the demos and ready-made workouts, and the smoke test and pace sample. Old workouts must still open and show in Logs. The smoke test and pace sample keep measuring a voice. Already recorded demos and ready-made workouts aren't re-recorded.

A new draft format makes this a minor release. `me/` needs no migration. How blocks are written in the draft file is the builder's, as long as old drafts can still be read. **[builder]**

## Order of work

Each step ends with a comparison by ear against today's audio, and stops if it sounds worse.

1. **The clock.** Blocks, countdowns and layout from real clip lengths, tried on one recent 30-minute workout with its wording kept as close as possible. Both versions are spoken by the same current coach on this computer, which is free. Countdown samples in the Qwen voice cost a few cents and are asked for first.
2. **The host.** The new guide and whole stories, on the web app's path, behind a switch. Both judges review its scripts for several invented listeners, across levels, goals and limits, before the maintainer listens.
3. **One process.** The workout skill moves over, both judges review scripts written on a computer as well, the switch goes, and the old prompts and repair steps are deleted. The old layout follows one release later.

## The two judges

Two AI judges review the scripts the new process writes. **[decided]** They are part of the maintainer's bench, never a step in a listener's workout, so they add nothing to its cost or wait.

| | The head trainer | The podcast producer |
|---|---|---|
| Who | An expert trainer and clinician who hires and fires trainers at the world's best gyms | Hires and fires podcast entertainers |
| Asks | Is it safe for this body? Does it deliver the goal, format and kit? Is the coaching right, and right for this level and set? Are the doses and rests sound? | Would I keep listening? Does the host sound like a person who knows me? Do the stories land, whole and well placed? What is stale, repeated or robotic? |
| Is given | The request, limits, kit, level, plan, script, and each block's length | The listener's interests, the research notes and the script |

Both run on Opus 5.6 (the maintainer named it for the trainer; the same for the producer is a **[call]**). How they work **[call]**:

- Each reads alone, without the other's verdict or this design.
- Each gets a new script and today's script for the same request, unlabelled. A fresh judge reads the pair in the other order, since order can sway a verdict.
- Each answers hire or fire for both scripts, which one it prefers, and the three things that most need fixing, each with the line quoted.
- They first judge pairs of today's scripts against each other, to show how much their verdicts vary by chance.
- **The trainer has a veto:** a safety fault, once confirmed in the script, fails the version whatever the scores.
- A version passes when neither judge would fire it and, across the set, neither prefers today's scripts by more than that chance variation.

They read words and can't hear. The recognizer measures the timing, and how it sounds stays the maintainer's to judge by ear. Fixes go into the guide or the code as general rules, never tuned to one script, and the last check uses listeners not seen before.

## Who plans, researches and writes

Decided 2026-12-27, for a 30-minute script at about 20 cents or less. All of it happens inside the brief's own call, about two minutes in all:

- **What they asked for** becomes a checklist, from their words and their last feedback (Muse Ember).
- **The plan** (Ember) comes from a menu code has sorted by what each movement trains. Code refuses a weight they don't own and a plan that moves them too little, then a fresh read checks it against the checklist, twice at most.
- **The research** (Ember) runs beside it, sent back when a story is thin, has no ending, or misses what they asked to hear. If Ember is busy, the site's own model does it.
- **The words** are Gemini Helium's by default, Claude Sonnet's with `HARMONICFITNESS_WRITER=sonnet`. The one steps in when the other doesn't answer.

Four whole runs on invented listeners cost 10 to 11 cents with Helium and 20 with Sonnet. Sonnet's scripts were the more engaging in the reviews; the maintainer chose to live with Helium first.

## How we'll know

- The layout knows where it put every cue, so the build record lists each block's planned and actual length, and a build with a timed block more than a second off stops as a fault (counted sets aside).
- Three finished recordings, on Phonon and on Qwen, are timed from the MP3 with the recognizer, as the two above were.
- Tests cover the rules that protect the listener: work blocks never move, safety and setup lines are never dropped, each line of a shared rest answers to the right movement's side limit, and an unmarked line to both, and a billed line is re-sent at most once.
- Writing cost is read from the site's own cost records for the same request before and after.
