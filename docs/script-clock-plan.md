# Exact Script Clock Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every timed set, side, rest and countdown lands within a second of its plan, the host writes only talk, and the web app and a listener's computer make scripts the same way.

**Architecture:** A new draft form splits a session into fixed-length blocks (talk, rest, work, change). A pure module, `tools/blocks.py`, decides where each cue, line and quiet goes from clip lengths: predicted ones at the lint, real ones at the render. The old segment path stays beside it, chosen by the draft's own header, until the new one has passed by ear.

**Tech Stack:** Python 3.11 standard library and NumPy (already in the engine), `unittest`, Phonon and Parakeet for local audio, pydantic-ai in `web/webapp`, Claude Code subagents on Opus 5.6 for judging.

**Spec:** `docs/script-clock-design.md`. Read it with this plan.

## Global Constraints

- Work on a branch, `script-clock`. Commit there after each task. **Never push or merge without the maintainer's word:** a push to main deploys the site.
- Nothing personal (a listener's name, limits, log, drafts) in the engine, tests, docs or commits. Real drafts and audio stay in `me/` or `.bench/`, both git-ignored. Never read `me/.env`.
- No paid request (Qwen samples, OpenRouter writing runs) without asking first, with an estimate.
- Block kinds: `talk`, `rest`, `work`, `change`. A rest runs from the start of "rest" to the start of "go"; work from the start of "go" to the start of "rest" or "switch".
- Timed blocks land within 1.0 s of plan as heard. Counted sets are exempt.
- "Three" to "go" is 3.0 s, each word one second apart.
- Least seconds from "rest" to "go", by set: novice 25 to 35, 20, 15; experienced 15 to 25, 12, 10; advanced 10 to 15, 8, 8. A longer planned rest wins. A method's fixed rest is never changed.
- A change between sides is 5 s unless the plan asks for more.
- "Ten seconds" is said in timed work of 30 s or more; "halfway" only at 60 s or more with no story.
- Silence limit: `draft.max_silence(bed)`, 8 s, or 20 with the pulse bed.
- Word limit: 90 percent of what fits at the coach's measured pace.
- A safety or setup line is never dropped, a story is never cut, a timed block never moves.
- Until Task 12 the new path runs only with `HARMONICFITNESS_BLOCKS=1` when a plan is laid out. A draft's header decides how it is built, never the environment.
- After editing a skill: `./harmonicfitness harness sync`. After each task: `./harmonicfitness test changed`.

## Review Focus

- **A block whose real clips run longer than predicted:** cues still land on time; extras and cues give way, then the build stops naming the block. (Task 3)
- **A rest between a right-side-only move and a two-sided one:** "ten each side" is allowed in the second's setup, refused in an unmarked line. (Task 6)
- **An 8 or 10 second rest:** the name and count-in fit, with no overlap or negative quiet. (Task 3)
- **A coach with no recorded counts, or a countdown clip that can't be split:** the build stops with a clear message; it never quietly uses a fast count. (Task 4)
- **An old draft after the change:** it builds and shows in Logs exactly as before. (Tasks 1 and 7)

## Files

| File | Responsibility |
|---|---|
| `tools/blocks.py` (new) | The block model: roles, cues, word limits, placement, fit check. Pure: no audio, no files |
| `tools/draft.py` | Parses both forms; block headers become extra keys on a segment |
| `tools/skeleton.py` | Lays a plan out as blocks |
| `tools/audio.py`, `tools/render.py` | Turn placements into sound; record what was placed |
| `tools/counts.py` | Countdown words on a one-second beat, for every coach |
| `tools/menu.py`, `tools/timeline.py`, `tools/build.py` | Read block drafts |
| `knowledge/host.md` (new) | The one guide for whoever writes the talk |
| `web/webapp/agent/blockwriter.py` (new) | The web app's host for blocks |
| `web/bench/timing.py`, `web/bench/judges/` (new) | Timing an MP3 by ear; the two judges |

---

# Phase 1: the clock

### Task 1: The block draft

**Files:** Create `tools/blocks.py`, `tests/test_blocks.py`. Modify `tools/draft.py` (`HEADER`, `parse`, `paragraphs`, `story_split`).

The form, which later tasks rely on:

```
movements: cat-cow, single-arm-row
clock: blocks

@@ 60 | talk | Welcome
[safety] Sharp pain means stop that movement. [/safety]

@@ 30 | rest cat-cow 1 | Rest
[setup] Down onto hands and knees, hands under your shoulders. [/setup]

@@ 40 | work cat-cow 1 | Cat-cow, 40 seconds
Breathe in, and let the belly drop.
[extra] Slow is good here. [/extra]
```

The second field is `<kind> [movement id] [set number] [left|right|first|second] [reps=N]`. A rest or change names the movement it leads into. Roles are `safety`, `setup`, `after` (about the set just done), `story` and `extra`; an unwrapped paragraph is `cue`.

**Interfaces, produced:**
- `draft.parse(text)`: as today; for a block draft each segment also has `kind: str`, `movement: str`, `set: int`, `side: str`, `reps: int | None` (`""` and `0` where absent), and `label` is the third field only.
- `blocks.is_blocks(text: str) -> bool`
- `blocks.Line(role: str, text: str)`, frozen; `blocks.lines(seg) -> list[Line]`, one per paragraph.

- [ ] **Step 1: Write failing tests** in `tests/test_blocks.py`:
  - `test_a_block_header_is_read`: the sample gives kinds `["talk", "rest", "work"]`; the last segment has `movement == "cat-cow"`, `set == 1`, `label == "Cat-cow, 40 seconds"`.
  - `test_roles`: roles for the work block are `["cue", "extra"]`, and no `Line.text` contains `[`.
  - `test_an_old_draft_parses_as_before`: for `knowledge/smoke-test.draft.txt`, `is_blocks` is false and no segment has `kind`.
  - `test_bad_blocks_are_refused`: an unknown kind, a work block with no movement, an unclosed role, and `[count 3 go]`, `[hold]`, `[fill]` or `[chime]` in a block draft each raise `errors.DraftError` naming the line.
- [ ] **Step 2: Run** `./harmonicfitness test blocks`. Expected: fails, no module `blocks`.
- [ ] **Step 3: Implement.** `[pause Ns]` stays legal. Role tags are stripped wherever story tags are today; `story_split` counts every other role as coaching.
- [ ] **Step 4: Run** `./harmonicfitness test blocks`, then `test changed`. Expected: pass.
- [ ] **Step 5: Commit** `The block draft: kinds, movements and roles`.

### Task 2: Lay a plan out as blocks

**Files:** Modify `tools/skeleton.py`, `tools/sessions.py`, `knowledge/sessions.toml`, `tools/brief.py`, `web/webapp/agent/tools.py` (`PlanPart`). Test `tests/test_blocks.py`.

**Interfaces, produced:**
- `[setup_seconds]` in `sessions.toml`: per level `first = [least, most]`, `second`, `third`, with the values in Global Constraints, marked as the maintainer's rule. Read as `Sessions.setup_seconds: dict[str, dict]`.
- `skeleton.setup_seconds(m: catalog.Movement, level: str, nth: int, limited: bool) -> int`. For a first set, place the word count of `m.setup + " " + m.rep` between the catalog's 10th and 90th percentiles and take the same place in the range, clamped, rounded. Add 5 on a first set when `limited`. Sets past the third use the third's figure.
- `skeleton.lay_out_blocks(plan: dict, menu: dict, cat, seconds: int, in_work: int = 0) -> str`. The level is `menu["request"]["level"]`, novice when unset.
- `PlanPart.fixed: bool = False`: this part's rests are the method's dose.
- `skeleton` lays out blocks when `HARMONICFITNESS_BLOCKS=1`; with `--json`, adds `blocks`: `[{"n","kind","movement","set","side","seconds","story"}]`. `skeleton --coach "<name>"` is new; from Task 3 on it adds `words`, each block's `blocks.word_limit` at that coach's pace.

- [ ] **Step 1: Write failing tests:**
  - `test_setup_follows_level_and_set`: for `air-squat`, `novice > experienced > advanced` on set 1; the third set gives 15, 10 and 8.
  - `test_work_is_never_settled`: with a request 60 s longer than the plan, every work block keeps its planned seconds, and the blocks sum to the request.
  - `test_a_longer_planned_rest_wins`: `rest: 60` before an advanced third set stays at least 60.
  - `test_fixed_rests_keep_the_dose`: a `fixed` part of 20 s work and 10 s rest keeps every rest at 10 and is preceded by one talk block labelled `Learn the moves`, at least as long as its first-set setups together.
  - `test_two_sides_are_equal`: a sided movement gives work, `change` of 5, work, with equal work and `first` then `second`; one the menu allows on the right only gives one work block with side `right` and no `change`.
  - `test_off_menu_is_refused` and `test_too_long_is_refused`: `OffMenu`, `TooLong`.
- [ ] **Step 2: Run** `./harmonicfitness test blocks`. Expected: the new tests fail.
- [ ] **Step 3: Implement.** Settle by talk first (at most half of it), then by lengthening rests that aren't fixed. A story place is an empty `[story] [/story]` in timed work of 30 s or more, or a rest with at least 20 s beyond its setup; in a two-sided set, on one side only. With the switch on, the brief's menu shows each movement's first-set seconds, and the planner's instructions say to count them.
- [ ] **Step 4: Run** `./harmonicfitness test changed`. Expected: pass, the old skeleton tests included.
- [ ] **Step 5: Commit** `A plan laid out as exact blocks`.

### Task 3: Place the talk, the cues and the quiet

**Files:** Modify `tools/blocks.py`. Test `tests/test_blocks.py`.

**Interfaces, produced:**
- `blocks.Item(at: float, seconds: float, kind: str, text: str)`; `kind` is `cue`, `chime`, `count`, `time` or `line`.
- `blocks.Placement(items: list[Item], added: list[Line], dropped: list[Line], over: float, quiet: float)`; `over` is the seconds of talk that don't fit, `quiet` the longest silence.
- `blocks.place(seg, before, after, length: Callable[[str], float], limit: float, nth_time: int = 0) -> Placement`; `before` and `after` are the neighbouring segments or None.
- `blocks.word_limit(seg, before, after, words_per_second: float, length) -> int`
- `blocks.TIME_LEFT` and `blocks.HALFWAY`, tuples of at least three spoken variants, two words or more each, chosen by `nth_time`.

How a block of length L is laid out:
1. At 0: the cue word it starts with ("go", "rest", "switch"), none for the first block. A rest or talk block after work then has the chime.
2. At L-3, L-2 and L-1: "three", "two", "one", when the next block starts with a cue. After counted work there is no count, only the next cue word.
3. At L-10: a time check, in timed work of 30 s or more. At L/2: halfway, by the rule above.
4. Lines in the order written, except that a rest keeps its setup last, ending at the count. Gaps are 0.35 s, or 0.15 when tight.
5. Quiet goes, in order of preference: before the time check (or, in a rest, before the setup), then after the opening cue, then after a story. Each stays under `limit`. None goes between setup lines or inside a story.
6. Too tight: drop cues last first, never the first. Too quiet: add extras in order. What still misses is `over` or `quiet`.

- [ ] **Step 1: Write failing tests** with a fake `length` of 0.4 s a word:
  - `test_cues_are_on_the_beat`: in a 40 s work block followed by a rest, the counts start at 37.0, 38.0 and 39.0, and the time check at 30.0, whatever the lines' lengths.
  - `test_nothing_overlaps`: for blocks of 8, 10, 15, 30, 40 and 60 s with talk filling 0, 50, 90 and 130 percent, no item starts before the one before it ends, unless `over > 0`.
  - `test_short_rest_fits_a_name`: an 8 s rest with the setup "Goblet squats, last set." has `over == 0`.
  - `test_quiet_is_not_spread_evenly`: in a 45 s block half full of four paragraphs, at most two gaps exceed 0.35 s.
  - `test_setup_is_unbroken_and_last`: no gap over 0.35 s between setup lines or between the last one and the count.
  - `test_what_gives_way`: over-full work drops its last cue first and keeps its first cue, story and safety lines; when those alone don't fit, `over > 0` and nothing else is dropped.
  - `test_extras_fill_a_long_quiet`: an extra is used only when the silence would pass `limit`.
- [ ] **Step 2: Run** `./harmonicfitness test blocks`. Expected: fail.
- [ ] **Step 3: Implement** by the six rules above, and add `words` to `skeleton --coach --json`.
- [ ] **Step 4: Run** the same command. Expected: pass.
- [ ] **Step 5: Commit** `Cues on the beat, quiet where a coach would stop`.

### Task 4: A three-second countdown, chosen by ear

**Files:** Modify `tools/counts.py`, `tools/voices.py`. Test `tests/test_counts.py`. Samples go in `.bench/clock/counts/`.

**Interfaces, produced:** `counts.words_pcm(voice: dict, say: Callable[[str], bytes]) -> dict[str, bytes]`: one trimmed clip for each of `three two one go rest switch`, each under 1.0 s. `counts.split_spoken(pcm: bytes, n: int) -> list[bytes]`: raises `errors.CoachError` when it can't find `n` words.

- [ ] **Step 1: Write failing tests:** `split_spoken` cuts four tones separated by 80 ms of quiet into four pieces, and raises on one unbroken tone; `words_pcm` raises, naming the coach, when a word is missing or runs 1.0 s or longer.
- [ ] **Step 2: Run** `./harmonicfitness test counts`. Expected: fail.
- [ ] **Step 3: Implement** two sources: `recorded` (the coach's `cues/` clips) and `spoken` (one take of "Three, two, one, go." split into words).
- [ ] **Step 4: Run** `./harmonicfitness test counts`. Expected: pass.
- [ ] **Step 5: Make samples** for Coach Mike and Coach Amy on Phonon: a setup line, a three-second count each way, then a first cue. Ask before making the same with Qwen, giving the cost.
- [ ] **Step 6: The maintainer picks by ear**, with a link to each file. Set the choice for each voice family as `voices.COUNT_SOURCE`. If neither is right on a voice, stop and say so.
- [ ] **Step 7: Commit** `Countdowns on a one-second beat`.

### Task 5: Record blocks

**Files:** Modify `tools/audio.py`, `tools/render.py`, `tools/build.py`. Test `tests/test_blocks.py`.

**Interfaces, consumed:** `blocks.place`, `counts.words_pcm`. **Produced:**
- `audio.assemble_blocks(segments, clip, words: dict[str, bytes], limit: float) -> tuple[bytes, list[dict]]`; each row is `{"n","kind","label","movement","at","planned","actual"}`, in seconds.
- `<name>.build.json` gains `blocks` (those rows) and keeps `timeline`.

- [ ] **Step 1: Write failing tests** with tone clips:
  - `test_blocks_add_up`: the PCM is the blocks' total to within one sample a block, before the end tone.
  - `test_a_slow_voice_never_moves_a_set`: with clips 10 percent longer than predicted, each `at` equals the sum of the planned seconds before it.
  - `test_talk_that_cannot_fit_stops`: raises `errors.RenderStopped` naming `#<n> <label>` and the seconds to cut.
  - `test_an_extra_is_recorded_only_when_needed`: the clips asked for leave out unused extras; a block that comes out too quiet asks for one extra and is placed again.
- [ ] **Step 2: Run** `./harmonicfitness test blocks`. Expected: fail.
- [ ] **Step 3: Implement.** `render._run` takes this path when segments have `kind`: speak the lines the predicted placement uses, place on real lengths, speak any extra now needed, place again, assemble. Time checks are clips like any line, so each is spoken once for a coach and then cached. An extra passes through the same take check, allowance and cost record as any line. Paragraphs keep today's clip cache, leveling and pulse bed.
- [ ] **Step 4: Run** `./harmonicfitness test changed`. Expected: pass.
- [ ] **Step 5: Commit** `Blocks recorded on the real clip lengths`.

### Task 6: Hold block drafts to the safety rules

**Files:** Modify `tools/menu.py`, `tools/build.py`, `tools/tts_build.py`. Test `tests/test_safety.py`.

**Interfaces, produced:** `blocks.check(segments, voice, bed: bool) -> list[tuple[int, str]]`, the fit and voice-rule issues by block number, including a time said by the host ("ten seconds left", "halfway"). `menu.check` reads `seg["movement"]` for block drafts.

- [ ] **Step 1: Write failing tests.** Run every one-sided case already in `tests/test_safety.py` through a helper, `as_blocks(...)`, and expect the same refusals. Add:
  - after a right-only row, a `[setup]` for a two-sided lunge saying "ten each side" passes; the same words unmarked, or in `[after]`, are refused;
  - a setup for a right-only row saying "then the left" is refused;
  - a work block whose movement is Bulgarian split squat may say "split squats";
  - an off-menu movement in an `[extra]` is refused, though it may never be spoken;
  - an opening without the made-by-AI line is refused.
- [ ] **Step 2: Run** `./harmonicfitness test safety`. Expected: the new cases fail.
- [ ] **Step 3: Implement.** In a rest or change, `setup` lines answer to the block's movement, `after` lines to the movement before, and every other line to both. For blocks, `build` skips `--fill`, `--retime` and the side balancing, keeps `--names` and `--join` (never across roles), and prints each block's words against its limit.
- [ ] **Step 4: Run** `./harmonicfitness test changed`. Expected: pass.
- [ ] **Step 5: Commit** `Side, menu and opening rules for blocks`.

### Task 7: Everything else that reads a draft

**Files:** Modify `tools/draft.py` (`summary`), `tools/timeline.py`, `tools/repeats.py`, `web/webapp/agent/drafttext.py`. Test `tests/test_blocks.py`, `web/webtests/test_agent.py`.

- [ ] **Step 1: Write failing tests:** for a block draft, `summary` counts a two-sided set as one set, puts rests and changes under rests, and totals the request's seconds; `timeline.of` gives a movement step for each work block, from the record's `blocks`; `drafttext.segments_of` returns the label alone. For an old draft each returns what it does today.
- [ ] **Step 2: Run** `./harmonicfitness test blocks` and `./harmonicfitness test web`. Expected: the new tests fail.
- [ ] **Step 3: Implement** by reading `kind` and `movement` where present, else as today.
- [ ] **Step 4: Run** both again. Expected: pass.
- [ ] **Step 5: Commit** `Logs, the Record card and the checks read blocks`.

### Task 8: Prove the clock, then listen

**Files:** Create `web/bench/timing.py`. Modify `web/bench/README.md`.

**Interfaces, produced:** `python web/bench/timing.py <mp3> <build.json>` finds each "go", "rest", "switch" and countdown with the take check's recognizer, and prints planned against heard for each timed block, then `TIMING: pass` or `TIMING: fail (<blocks>)`. Pass is every timed block within 1.0 s and every count within 0.3 s of 3.0 s. A cue it can't hear is listed as unheard, never as a pass. It finishes in about a minute for a 30-minute MP3.

- [ ] **Step 1: Write the tool** and run it on one recent old-style recording. Expected: `TIMING: fail`, with sets more than ten seconds off.
- [ ] **Step 2: Turn one recent 30-minute script into blocks** in `.bench/clock/`, keeping its wording except where a setup can't fit or a time check is now code's. List every changed line.
- [ ] **Step 3: Record both versions** with Coach Mike on this computer (free).
- [ ] **Step 4: Run** `timing.py` on the new one. Expected: `TIMING: pass`. Listen by hand to any cue it didn't hear.
- [ ] **Step 5: Commit** `The bench times a recording by ear`.
- [ ] **GATE 1: the maintainer listens to both**, with a link to each file. Go on only if the new one sounds at least as good.

---

# Phase 2: the host

### Task 9: One host guide

**Files:** Create `knowledge/host.md`. Test `tests/test_examples.py`.

- [ ] **Step 1: Write the guide**, at most 900 words, with these sections in order: Safety, Who you are to them, Only what the notes say, A set, A rest, What a voice can read, The lines you return. It carries over every safety rule in `script.md` and `onewriter.md`, and says how much setup each level and set gets. It has no stock line to copy and no timing arithmetic, and says never to say a time: code does.
- [ ] **Step 2: Add a test**, `test_the_host_guide_keeps_the_safety_rules`: the guide names the made-by-AI line, the stop rule, the heart rule, each limit's side and body part, one-sided movements, and never inventing facts.
- [ ] **Step 3: Check by hand**: list each rule in the old four files as kept, moved to code, or dropped with a reason, for the maintainer to read.
- [ ] **Step 4: Run** `./harmonicfitness test examples`. Expected: pass.
- [ ] **Step 5: Commit** `One guide for the host`.

### Task 10: The web app's host writes blocks

**Files:** Create `web/webapp/agent/blockwriter.py`. Modify `web/webapp/agent/__init__.py`, `web/webapp/agent/writers.py`. Test `web/webtests/test_writers.py`.

**Interfaces, consumed:** `writers.stories`, `writers.sheets`, `writers._ask`, the `blocks` list from Task 2. **Produced:**
- `HostLine(role: Literal["safety","setup","after","cue","story","extra"], text: str)`, `BlockTalk(number: int, lines: list[HostLine])`, `Script(blocks: list[BlockTalk])`.
- `async blockwriter.write(deps, model, usage, path, search=(), name=None, coach=None) -> tuple[str, str]`, the same shape as `writers.write`, which calls it for a block draft.

- [ ] **Step 1: Write failing tests** with a fake model:
  - the host's request holds each block's seconds, word limit, movement, set number and role needs, and no `[hold]` or `[count]`;
  - a block over its limit brings one more host request naming only that block, and never a second;
  - a safety or voice-rule failure goes to the review with only the named blocks;
  - a story in a block with no story place is taken out;
  - a clean script makes exactly one host request and no review.
- [ ] **Step 2: Run** `./harmonicfitness test web`. Expected: fail.
- [ ] **Step 3: Implement.** Research is unchanged: one note for each story place. A recording that stops for length follows today's stopped-recording path (`Deps.stopped`, `agent._reword`).
- [ ] **Step 4: Run** `./harmonicfitness test web`. Expected: pass.
- [ ] **Step 5: Commit** `The web app's host writes talk, not timing`.

### Task 11: The two judges

**Files:** Create `web/bench/judges/trainer.md`, `web/bench/judges/producer.md`. Modify `web/bench/judge.py`, `web/bench/README.md`.

**Interfaces, produced:** `judge.py <baseline> <candidate> --panel trainer|producer --prepare`, then `--tally`. Each `verdict.json` holds `{"first": "hire"|"fire", "second": "hire"|"fire", "preferred": "first"|"second"|"tie", "fixes_first": [3], "fixes_second": [3]}`; each fix has `block`, `quote`, `problem`, `fix` and `safety: bool`.

- [ ] **Step 1: Write the two briefs** from the spec's table. The trainer gets the request, limits, kit, level, plan, script and block lengths. The producer gets the listener's interests, the research notes and the script. Neither is told how the scripts were made. Block headers and `@@` labels are put into one plain form in both scripts, so the format doesn't give an arm away.
- [ ] **Step 2: Extend `judge.py`.** Each pair is read in both orders by separate judges. `--tally` refuses a quote that isn't in the script, and prints hires, fires, preferences and safety faults.
- [ ] **Step 3: Estimate and ask** before the paid runs: eight invented listeners (three levels; strength, conditioning, mobility and balance; four with a limit), each written by today's harness twice and the new one once, about 24 scripts at 13 to 16 cents.
- [ ] **Step 4: Judge** today's against today's first, for the chance variation, then new against today's, with Opus 5.6 subagents.
- [ ] **Step 5: Check each safety fault** in the script by hand. One confirmed fault fails the version.
- [ ] **Step 6: Fix general causes** in the guide or code, and judge again on four listeners not seen before. At most two rounds before going back to the maintainer.
- [ ] **Step 7: Compare writing cost** (`web/bench/tokens.py`). Expected: the new median is no higher than today's.
- [ ] **Step 8: Commit** `A head trainer and a podcast producer judge scripts`.
- [ ] **GATE 2:** neither judge would fire the new scripts, neither prefers today's beyond chance, and the maintainer has listened to three, one of them in Qwen (asked for first), each passing `timing.py`.

---

# Phase 3: one process

### Task 12: The computer uses the same process

**Files:** Modify `.claude/skills/workout/SKILL.md`, `.claude/skills/workout/research.md`, `web/webapp/agent/instructions.md`, `tools/skeleton.py`; run `harness sync`. Test `tests/test_harness.py`, `tests/test_skeleton.py`.

- [ ] **Step 1: Rewrite the skill's steps 4 to 6** as: write the plan as JSON; `./harmonicfitness skeleton <draft> --plan <file> --coach "<coach>" --write --json`; one background research agent returns notes for the story places; write every block once from `knowledge/host.md` and `movements --about`; build. The hand-made clock and the separate coaching, stories and rewrite passes go.
- [ ] **Step 2: Make blocks the default** and remove `HARMONICFITNESS_BLOCKS`.
- [ ] **Step 3: Run** `./harmonicfitness harness sync`, `./harmonicfitness test`, then `sh tools/smoke.sh`. Expected: pass.
- [ ] **Step 4: Make three workouts through the skill** for invented listeners. Expected: `TIMING: pass` on each, and both judges hire them.
- [ ] **Step 5: Commit** `One way to make a script`.
- [ ] **GATE 3:** the maintainer makes one real workout on this computer and one on a local copy of the site.

### Task 13: Remove what's no longer needed

**Files:** Delete `tools/fill.py`, `tools/retime.py`, `tests/test_fill.py`, and `host.md`, `onewriter.md`, `trainer.md` in `web/webapp/agent/`. Modify `tools/build.py`, `tools/tts_build.py`, `writers.py`, `knowledge/script.md`, `knowledge/tts-rules.md`, `CLAUDE.md`, `docs/index.html`, `CHANGELOG.md`, the version files.

- [ ] **Step 1: Search for callers** of each removed name (`fill`, `retime`, `balance`, `side_checks`, `time_checks`, `ONE_WRITER`, `LEAN_QUIET`) and remove or replace each.
- [ ] **Step 2: Keep the old layout** (`draft.layout`, `audio.assemble`) for one more release, so an unrecorded old script still builds, with a changelog note that the next release refuses to build one.
- [ ] **Step 3: Move the smoke test and pace sample** to blocks only if the measured pace stays within 2 percent; otherwise leave them on the old layout and say so in the changelog.
- [ ] **Step 4: Update the docs**: CLAUDE.md's How a workout is built and Audio, the two guides, and the design's status line.
- [ ] **Step 5: Run** `./harmonicfitness test`, `test web`, and in `web/client`: `npx tsc`, `npm run lint`, `npm test`. Expected: pass.
- [ ] **Step 6: Report** lines, prompt words and model requests a script, before and after.
- [ ] **Step 7: Commit**, then propose the minor release. Before any push, check that no workout is being made on the site, and get the maintainer's yes for the version and the push together.
