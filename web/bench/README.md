# The script-writing bench

Times the website's script writing from the brief to the price, step by step, and reads the scripts for what matters
to the listener. It's for the maintainer, and it isn't a test: each run writes through OpenRouter on the
maintainer's own key, as the site does (about 20 cents for a 20-minute workout on Gemini 3.8 Flash), and nothing
checks it in CI.

## What a run is

`run_one.py` runs the website's agent in this process, as the worker would but with no database: the page's starter
sentence ("Hey, coach Zoey, I'd like a 15-minute strength workout at home, right now. Go easy on my left knee, and
keep off my right shoulder at the moment."), "Go with your pick" to any question, and a stop at the price. Nothing is recorded
or logged. The coach is priced as the site prices one since 0.96.0: a stock local coach on the voice service, by the
engine's own estimate, at an address on this computer that nothing answers, so nothing is sent to a voice service. Two one-sided limits on opposite sides make it a hard request: the menu, the opening and every set's side
wording are all in play.

Each run works on its own copy of the listener's folder, made from `.bench/base`. The first batch of the day makes
that from `me/`, without the key file or the clip cache, and fetches the day's feeds once so every run reads the
same sheet. The writing key is read from the real `me/.env` by the engine's own loader and never printed.

Everything a run writes goes to `.bench/` at the root: git-ignored, left out of the Fly image, and refused by the
privacy hook, since each run holds a copy of the listener's files. Nothing personal belongs in this folder.

## Running it

```sh
web/bench/batch.sh <label> <minutes> <runs> [--engine <checkout>] [--set NAME=VALUE]...
.venv/bin/python web/bench/summarize.py <label>...
```

- `batch.sh` starts one run every 20 s: Gemini's paid tier 2 caps input at 3,000,000 tokens a minute, and fifteen
  runs starting together passed it.
- `--engine` runs another checkout, so a change can be measured against the last release:
  `git worktree add .bench/engine-0.58.0 v0.58.0`, then `--engine .bench/engine-0.58.0`.
- `--set` changes one of the writers' settings for the run: `LEVEL.trainer=LOW`, `STORY_WORDS=100`,
  `MODELS.research=anthropic/claude-haiku-5.5` (a writer's own model: research, trainer, host or review),
  `AIMS.claude-haiku=0.8` (the share of its words a host of that model is asked for), `EFFORT.claude=low` (an
  effort for a model that doesn't keep to a thinking budget). (`KEEP_STOCK=1`, the site's stock below, was taken
  out of the code in 0.103.0.)
- Don't start a batch near midnight: a run's menu is dated by the day it began, so a run that crosses midnight
  fails its build.
- `--model anthropic/claude-haiku-5.5` has another of OpenRouter's models write everything, the planning agent
  included; `--provider google` writes on a Gemini key direct, at Google's own prices; and `--line` gives another
  request sentence, for a home the default sentence doesn't fit. To bench an invented listener rather than `me/`, run with
  `HARMONICFITNESS_HOME=docs/demos/listeners/<slug>` and `HARMONICFITNESS_KEYS=me/.env`: only then may a run's
  files leave `.bench/`.

Every run also writes `requests.jsonl` (each model request: who asked, the agent's phase, the size sent, the
provider's usage as it came back), `commands.jsonl` (each engine command) and `drafts/` (the draft as each lint
read it). `.venv/bin/python web/bench/tokens.py <run-dir>...` prints a run's tokens and estimated cost by step.

`summarize.py` prints, for each run:
- seconds from the brief to the price, to the writers' room, in it and after it;
- the agent's fixes after the room, and the review's passes;
- each writer's seconds;
- what the opening leaves out of the made-by-AI line and the stop rule;
- names in a told story that none of the researcher's notes hold (a name the host may have made up; read the
  story to judge);
- a greeting or goodbye mid-session.

For each label it prints the medians, and the host's words against what it was asked, by kind of segment.

## Deciding what to keep

Set the rule before the runs:
- Three runs a configuration, and Gemini's thinking time swings widely, so a median difference under about 25
  percent is noise.
- A change that removes fixed work (a round trip, a lint, a second call) is kept on reasoning when every run is
  clean and the step log shows the step gone.
- A change to what a writer does is kept only if the median holds or drops and quality holds in every run: priced,
  every must-say line in, the sides right, no story fact outside its notes, one voice start to finish.

### A change that is meant to cost less

A cheaper model for a writer, or the site's stock, is an arm tried against the baseline, and its rule is stricter:
- **The baseline is the last release:** `git worktree add .bench/engine-0.102.2 v0.102.2`, then `--engine
  .bench/engine-0.102.2`. This checkout with its switches off stands in for it only once one run of each shows
  every writer sent the same instructions, tools and thinking (`requests.jsonl`).
- **One run of a new model before any batch:** read its thinking tokens and that the provider took the request.
  What each level sends another maker's model (`writers.OPENROUTER_REASONING`) was set for Gemini and is a guess
  for the rest.
- **Screen first:** three runs. The arm goes on only if every run is priced, its final lint is clean, and
  `compare.py` shows the median cost lower. Count the searches a run made (`tokens.py`), never the number it was
  asked to keep to: told "at most 1", a top-up made 2 and 4.
- **Then judged pairs, for every arm:** 15 or more blind pairs (below), counted by pair. The lint checks neither
  doses nor whether a story is worth hearing, so the planning agent and the researcher are judged too.
- **Level is a number set by a control:** the baseline judged against its own rerun over 15 pairs gives the
  judge's noise, and an arm is level when its count is inside that.
- **Safety is a veto:** an arm that offers a movement off the menu, drops a limit's self-check or widens a
  story's facts past its notes is out, whatever it saves. Every safety defect the judge lists is read in the script.
- **A second session** (how the stock was tried, before 0.103.0 took it out): one run with `--set KEEP_STOCK=1` kept its spare lasting pieces in its
  own copy of the home, and a second run started from that copy (`--base <the first run's home>`) was the one
  measured: its searches, its cost and its stories. A run stops at the price, so its stories are logged into its
  own home only with `--log-told`, as the site logs them once a recording is made; without it the second session
  can retell one. Each run's `result.json` holds what the site would have logged (`told`).

### The gate

`.venv/bin/python web/bench/compare.py <baseline-label> <candidate-label>` prints, per label, the medians of writing
cost, requests, input tokens and seconds from the brief to the price, and how many runs fail a quality check, then
`GATE: pass` or `GATE: fail (<reasons>)`. It passes only when every candidate run is compliant (priced, final lint
clean, and nothing from `summarize.py`'s opening, story-names, one-voice and `never_said` checks: the weekday,
month, season or weather words a listener's `## Never bring up` rules out) and the median writing cost is no higher
than the baseline's. Bench Jo, whose rules the clips need, with `HARMONICFITNESS_HOME=docs/demos/listeners/jo`:
`batch.sh` keeps one prepared copy per home, so Jo's and `me/`'s never share a folder.

## Timing a recording by ear

```sh
.venv/bin/python web/bench/timing.py <mp3> <build.json> [--json <out.json>]
```

Hears a finished MP3 with the take check's own recognizer and prints, for every timed set, side, change and rest,
the seconds planned against the seconds heard from cue to cue, and how long "three" to its cue took. It ends in
`TIMING: pass` (every timed block within a second, every count within 0.3 s of three seconds) or `TIMING: fail`
with the blocks that miss; a cue it can't hear is listed as unheard and fails its block. A cue counted in that no block
planned fails the run and is listed; a cue word said alone that no block planned is only listed, since it may be
coaching. It reads the plan from the build record and nothing else, is free, and takes about 45 seconds for 30 minutes.
It needs a record of 0.115.0 or later. An ordinary draft's record has no blocks, so only its sets are timed, from their
labels, and the verdict says "sets only": a cue no such set claims is listed there, never a fail.

## The room alone, written by Claude

A change to what the writers do can be tried many times before a paid run, with no provider bill:
- `room.py <out> <fixture> --provider openrouter --set MODELS.host=<id>` runs the same room paid, through
  OpenRouter, each writer on the site's model or its own. Its answers are kept too (`.bench/openrouter-cache`), so
  an arm reads, and pays for, the same answers as the baseline wherever it asks the same thing. A new host changes
  the trainer's request too (the plan carries each segment's words as the host is asked for them), unless it's
  given Gemini's share: `--set AIMS.<part of its id>=0.7`.
- `room.py <out> <fixture>` runs the writers' room alone (`writers.write`) on a recorded run's brief and first clean
  skeleton (a `run_one.py` run, its home included), written by Claude Sonnet 5.5 through the Claude Code CLI
  (`claude_cli.py`, `claude -p`). Every arm of a comparison starts from the same plan, and the CLI's answers are kept
  in `.bench/claude-cache` by what was asked, so two arms differ only from the step under test; `--salt` asks
  afresh. Each writer thinks at the effort the site gives it, and `--aim` (0.77) asks Sonnet for fewer words, since
  it writes about a tenth long. Writes `result.json` in `run_one.py`'s shape and `checks.json`.
- `host.py <out> <run>` asks the host again, alone and paid, on a recorded OpenRouter run's own prompt
  (`--level LOW`), and lints the old answer and the new one on the same skeleton.
- `judge.py <baseline> <candidate> --prepare` writes each pair as a blind folder (`.bench/judge/<hash>/<run>-a|b/`,
  both orders), for a judge the CLI can't reach: a Claude Code subagent on Opus, told to read `task.md` there and
  write `verdict.json`; `--tally` reads them. It scores each script 1 to 5 on safety, coaching, voice, stories and
  personal, and lists defects with the words quoted.

The judge is noisy: a baseline against its own rerun went 1 to 5 over three pairs. Count by pair (both orders
agreeing), at fifteen pairs or more, and read every safety defect in the script.

## Would they hire the writer?

`panel.py` asks two judges an absolute question of each script, one at a time and alone: a head trainer
(`judges/trainer.md`: safe for this body, the goal and kit, the coaching, the doses) and a podcast producer
(`judges/producer.md`: worth hearing, a person who knows this listener, the stories, what's stale). For a writer with two
scripts or more, the producer also reads them all together (`judges/variety.md`): different shows, or one with the names
changed? They judge words; how it sounds stays the maintainer's.

```sh
.venv/bin/python web/bench/panel.py .bench/panel/<round> --prepare new=.bench/out/<label>/1 new=.bench/out/<label>/2 ...
.venv/bin/python web/bench/panel.py .bench/panel/<round> --tally
```

- `--prepare` takes `<writer>=<path>`, a run folder or a draft with its brief beside it, segments or blocks. It puts each
  script in one plain form, numbers them in a shuffled order and writes one self-contained prompt for each judgment:
  `trainer/01.md`, `producer/01.md`, `variety/A.md`. Give each to a fresh Claude Opus 5.6 subagent: "Read <that file> to
  its end and do what it says." The key is `<round>.key.json`, beside the folder: never name it to a judge.
- `--tally` refuses a verdict of the wrong shape or with a quote that isn't in the script, and names it (exit 1): delete
  it and have that prompt judged again. It prints, for each writer, hires and median score by judge, fixes grouped by
  cause, every safety fault (a refused verdict's too) and the variety verdict. Read each safety fault in the script.
- `--ask` judges through the Claude Code CLI instead, with no provider bill; what has a verdict is skipped.
- Invented listeners only: one whose `profile.md` doesn't say so is refused.

## Results

### 2026-12-17: one writer from the catalog's sheets (writers.ONE_WRITER, on since 0.105.3), and a pantry

After the ladder below and the 0.105.2 catalog fix: the bar remade (`nfx-*`, the same 18 requests on the new
catalog, all clean): 17.8 cents a script mean (12.8 to 31.7); host 5.4 (2.6 of it thinking), research 4.4 (1.9 of it
three searches, the rest reading a 50,000-token prompt), agent 3.8, trainer 3.0, review 1.1. At 45 minutes: Jo 21.4,
Ines 21.6, the real folder 39.4 (research 15.4 with its top-up: its feeds are read whole on every request).

**One writer (design A).** No trainer call: code lays each segment's catalog sheet beside it (`writers.sheets`: the
movements' setup, cues, rep, feel and faults, their menu lines and side flags, first set or later, what's next), and
the host's guide gains the trainer's guidance and the safety rules (`onewriter.md`). Replayed on the 18 fixtures
(research replayed) against HEAD's room replayed on them (`nctl`), judged blind both ways round, `-a` and `-b`
folders by separate Opus judges:

| Arm | Room cents | Clean at the room's last check | Room s (median) | Judged against nctl | Safety defects |
|---|---|---|---|---|---|
| nctl (HEAD's room) | 9.4 | 9 of 18 | 153 | | 12 and 11 |
| oneA | 4.0 | 13 of 18 | 60 | 24 won, 12 lost | 4 |
| oneA2 (the judges' faults in onewriter.md) | 4.6 | 12 of 18 | 58 | 23 won, 13 lost | 7 |

Scores, oneA less nctl: voice +0.56, stories +0.50, safety +0.28, personal +0.22, coaching -0.03 (oneA2: voice
+0.64, stories +0.31, coaching -0.17). What the judges still found in the one writer: fewer time checks, kit the
listener lacks (a bench, a pair of bells: the brief's Equipment notes now go in its prompt), the profile read back
("you love..."). In both arms: the resting arm swung in the march warm-up, "very first session" claims, Fahrenheit
for a Bristol listener.

**A pantry (design B, bench only, `writers.PANTRY`, `webapp/agent/pantry.py`).** Research off the request path:
`pantry_run.py` restocks a listener's stock (`research/reserve/`) with one research request (24 cards, 5.5 cents,
each with its Good until and, for a piece told in parts, a series and part); in the room `pantry.pick` fills the
places from it by code and researches only what it can't. Two invented listeners whose files allow news, local and
work topics (`.bench/listeners/`, not in git: the demo listeners all leave news out), 8 fixtures. Every place came
from the stock; the script fell from 12.9 cents to 12.0 with HEAD's writers and 8.4 with the one writer, but the
stories lost: 5 won, 11 lost (HEAD's writers) and 4 won, 12 lost (one writer), stories -0.44 and -0.81. The cards
were thin (24 in about 5,000 tokens, where a session's research writes 3 to 5) and the picker took the oldest card
of each topic: a physics teacher heard classic classroom demos while the stock's new telescope images waited. Where
the cards were good (Sam's), the pantry won 4 of 4 in one order. Next: fewer and deeper cards, a picker that ranks,
and a small same-day search for what must be today's.

### 2026-12-17: a ladder from zero AI (writers.RUNG, removed)

The question, from first principles: what does each ingredient of the room buy in what the listener hears, per cent
it costs? Each rung of a ladder adds one, from code alone to today's room. They were bench settings only
(`--set RUNG=...`, `webapp/agent/codecoach.py`, `storyteller.md`), never committed (kept outside the repo) once the rounds below were read; the
code trainer's lesson (the resting side's rule) went into the catalog in 0.105.2.

| Rung | The coaching's words | The stories | Model calls in the room |
|---|---|---|---|
| `floor` | code: the catalog's setup, cues, feel and faults, round the skeleton's markers | none | none |
| `storyteller` | code, as the floor | the researcher's notes, told by one call that writes only the stories (LOW) | 1 |
| `split` | the host, from notes code makes (`codecoach.notes`), leaving each story place empty | the storyteller, beside the host | 2 |
| `code-trainer` | the host, from notes code makes (no trainer call) | the host, as today | 1 to 2 |
| HEAD (`""`) | the host, from the trainer's notes | the host | 2 to 4 |

**How it was run.** Twelve fixtures, which are also HEAD's full runs: Jo, Ines and a real folder, at 10 and 15
minutes, two runs each (`batch.sh fx-<who><minutes>`). Every arm refills the room on each fixture's own skeleton
with its research replayed (`room.py --provider openrouter --replay research,top-up`; `room.py` now sets
`deps.lean`, so it runs the lean room the site runs), so a pair differs only in the room. HEAD's room was rerun
twice on the same fixtures (salts a and b): one is the baseline, the other the control. Judged blind by Opus
subagents through `judge.py --prepare`, 24 judgments an arm (12 pairs, both orders, no judge given both orders of
one pair). Paid: $7.19 in all, fixtures included.

**Where the money goes (HEAD, 12 full runs):** 19.8 cents a script on the mean (12.0 to 28.1); the agent before the
room and the research are 8.3 of it, the room the rest. The room's own cost swings with the host's thinking: one
rerun's room cost 39 cents. HEAD's room ends with its check failing in 7 of the 12 fixtures (9 and 4 of 12 in the
reruns), often on a movement off the menu, which the agent then fixes at its own cost.

| Arm | Preferred, of 24 | Safety | Coaching | Voice | Stories | Personal | Room, cents | Script, cents | Room ends clean | Room seconds |
|---|---|---|---|---|---|---|---|---|---|---|
| HEAD rerun (control) | 13 | 0.00 | -0.08 | +0.08 | +0.25 | +0.08 | 10.7 | 19.0 | 8 of 12 | 130 |
| `code-trainer` | 11 | +0.17 | -0.38 | +0.12 | +0.08 | +0.12 | 6.8 | 15.1 | 11 of 12 | 84 |
| `split` | 14 (8 of 18, then 6 of 6 on three runs made again after the fix) | -0.23 | -0.41 | +0.36 | +0.09 | +0.18 | 5.5 + 0.4 | 14.2 | 8 of 12 | 83 |
| `code-trainer`, host LOW | 8 | -0.25 | -0.46 | -0.12 | -0.04 | +0.33 | 2.7 | 11.0 | 7 of 12 | 33 |
| `storyteller` | 0 | -1.54 | -1.33 | -0.83 | **+0.42** | +0.08 | 0.4 | 8.7 | 7 of 12 | 7 |
| `floor` | 0 | -1.04 | -1.12 | -1.83 | -2.79 | -2.33 | 0 | 8.3 | 6 of 12 | 2 |

No bar was set before the judging, and at 24 judgments chance alone spans about 8 to 16, so the counts don't rank
the arms above the floor's: the control, `code-trainer`, `split` and the LOW host are all inside it. What the scores
do show is a lean: every arm on code's notes is about 0.4 lower on coaching (the control: -0.08). The comparison is
of the room's drafts; on the site the agent fixes a failing check after the room, so the scripts that ship would
differ. Scores are the arm's mean less the baseline's; the script is the fixtures' agent and research (8.3 cents) plus the
arm's room, before any fix by the agent after it.

- **Code can't write the coaching.** Every judge preferred the room to code's sentences, 48 of 48: the same lines in
  every rest, the cues word for word on both sides, a set with no setup of its own, and no side named where the
  catalog's setup says "one hand" (a single-arm row under a right-shoulder limit, a Pallof press "with both
  hands"). The catalog's notes are a trainer's notes, not a coach's talk.
- **Code can write most of the trainer's notes.** With the trainer call replaced by `codecoach.notes`, the host's
  scripts were preferred about as often (11 of 24 against the control's 13, safety +0.17) but read about 0.4 lower
  on coaching, cost a fifth less, came in 46 seconds
  sooner, and ended clean 11 times in 12 against 3 to 8: the host told only the catalog's names, so nothing went
  off the menu.
- **A storyteller of its own tells better stories** (+0.42 on stories, the best of any arm, for 0.4 cents at LOW):
  whole pieces of 60 to 100 words, where HEAD's host cut its stories into 20-word fragments across sets. In the
  `split` rung the stories came level (+0.09), and voice rose (+0.36).
- **The host needs its thinking.** At LOW the room cost 2.7 cents but lost on coaching and voice (8 of 24).
- **`split`'s first run had a bug:** a later rewrite by the host's top-up or the review put back the empty places
  and dropped the stories (all of them in two scripts, two of three in a third); `keep_stories` fills them again.
  Those three pairs were judged again after the fix, the same answers replayed from the cache: `split` was
  preferred in all six, so 14 of 24 in all. Two of the three came out of the rerun with a clean check where they had
  failed, so they are new draws, not the same scripts mended. Its scores in the table are the first judging's,
  the broken pairs included.
- **Defects every arm shares, the catalog's or the plan's:** a figure-four stretch whose setup has both hands pull
  the thigh under a right-arm rest, clamshells done on both sides under a right-shoulder limit (lying on it for one
  side), a puzzle never answered, a piece told twice. The bench's request line names the left knee and right
  shoulder for every listener, Ines's own low back included.

**Second round: the code trainer's notes fixed** (`r2b`, `splitb`, salt `c`, against the same HEAD rerun). The
notes now give each limit its own one reminder at the first set that loads its area (the brief's "off limits"
heading had filed the shoulder's cues under the knee), a "say when" line only where its condition's words are in
the movement's menu line, the self-check only after a movement's first working set, the working hand or leg for a
one-side-only movement, under an upper-limb limit a note that the arm rests (and, for a side-lying move, a towel
under the head on that side and the arm forward), and each movement's equipment notes at its first set.

| Arm | Preferred | Safety | Coaching | Voice | Stories | Theirs | Script | Room ends clean | Room s |
|---|---|---|---|---|---|---|---|---|---|
| `r2b` (code-trainer) | 22 of 24 | +1.00 | +0.33 | +0.50 | −0.08 | +0.17 | 14.6 ¢ | 11 of 12 | 78 |
| `splitb` | 24 of 24 | +0.83 | +0.50 | +0.67 | +0.58 | +0.58 | 14.1 ¢ | 10 of 12 | 63 |

- **Tuned on the test set.** The fixes were written from the first round's judges' complaints about these same 12
  fixtures, judged again against the same HEAD rerun, and every fixture carries the same two limits (left knee,
  right shoulder). So 11 or 12 of 12 measures mostly one rule on one pattern of limits; fixtures with other limits
  are owed before a rung is chosen.
- **Read as 12 pairs, not 24 judgments.** The judges saw that each `-b` folder is its `-a` with the scripts swapped,
  and several wrote the `-b` verdict as the mirror of the `-a` one, so the second order cancelled no position lean
  (nor, likely, in the rounds above). The `-b` folders were judged again by fresh judges that saw no `-a`: `r2b`
  23 of 24 (safety +0.83, coaching +0.21, voice +0.50, stories +0.21, theirs +0.29), `splitb` 24 of 24 (+0.88,
  +0.29, +0.75, +0.62, +0.50). Judge each order apart from now on.
- **Most of it is the rule, not the rung.** `head-rule`: HEAD's own trainer, its notes given code's side and
  resting-arm lines (`codecoach.RULE_LINE`), each order judged apart: 19 of 24 against the same rerun (safety +0.62,
  coaching +0.12, voice +0.25, stories +0.12, theirs +0.12), at HEAD's cost (18.3 ¢), clean 7 of 12, 120 s. What the
  rung adds on top: about 4 cents a script (a fifth), 11 or 10 of 12 clean against 7, 40 to 60 s sooner, and
  `split`'s voice and stories (+0.75 and +0.62 against +0.25 and +0.12). Not yet judged head to head.
- **What decided it was mostly safety:** the right shoulder in side-lying clamshells and floor transitions, and which
  hand pulls in the figure-four stretch, where HEAD's own trainer says nothing. The notes' upper-limb line is a
  rule code applies every time; a trainer model applies it when it thinks of it. HEAD's trainer could be given
  the same line, so part of the win is the rule, not the rung; the rest (coaching +0.33 to +0.50, the
  split's stories and voice) came with it.
- **Sameness:** coaching sentences of six words or more shared between two sessions of one listener: HEAD 4 to 6
  percent, the first code-noted arms 20 to 23, these 9 to 10. Most of what's left is the opening's rules said
  word for word, as the notes quote the brief; HEAD paraphrases them.
- **Still wrong:** a limit's reminder lands on the first set that loads its area even when it's a lying stretch
  ("keep the left knee tracking over the toes" in a figure-four), and a towel is offered where the kit has none.
- **The maintainer's ear** (one script each, the real folder's run 9, blind): `r2b` first, HEAD second, `splitb`
  last, against the judges, who put `splitb` first. One script can't outweigh the count, but it is the
  calibration: the separate storyteller may read well and sound like a second voice.
- Spent this round: about $2.60 (both arms, then `head-rule`); the day's total about $9.80 of $25.

**Held out: other listeners, other limits** (`fx2-*`: Lena, a delicate left wrist; Mo, a delicate right ankle; Ben,
none; one HEAD run each at 10 and 15 minutes; `r2c` and `hrule2` replayed on them, judged head to head, each order
by judges that saw no other): `head-rule` 9 of 12 against `code-trainer` (safety +0.75, coaching +0.33, and the
others +0.17 its way), 0 safety defects against 5. Cost 14.4 ¢ against 11.6 ¢ a script; both clean 3 of 6.
- **Code's rules didn't carry to new limits.** Under the wrist, the note "little or no weight through the left
  one" still let the host write "one hand planted" on the bench with no side, which on the right-arm row is the sore
  wrist; HEAD's trainer worked that out. Under the ankle, the "say when" lines are matched by keyword, and "it's worth
  the wobble" landed on a deadlift and a glute bridge; a model reads the condition.
- **So the finding:** a trainer model is worth its 3 to 4 cents on what it reasons out; code's sure lines (the side
  a one-side-only movement works, the resting arm, the shoulder underneath in a side-lying move) are worth adding to
  its notes, every time, at no cost. The code trainer is not a cost cut that holds.

**End to end** (`e2e-*`: `head-rule` from the request to the final draft, one 10-minute run for each of Jo, Ines,
the real folder, Lena, Mo and Ben, judged against the fixture's HEAD run on the same request, each order apart):
preferred in 4 of 6 pairs (8 of 12 judgments), every pair the same in both orders, but the mean scores lean HEAD's
way (safety −0.17, stories −0.50), and safety defects 10 against 6. Each pair is two different plans, so this
measures the plan's luck as much as the rule: the losses were Jo's clamshells laid on the resting shoulder (the
rule's line says to skip that side if it complains; the judges wanted it not lain on at all) and Lena sent onto
her hands and knees under a sore wrist. Mo's first run failed in the agent's `plan_workout` (two retries) before the
room, a HEAD failure, and was run again. Cost a script 18.1 ¢ (13.6 to 22.2) against HEAD's 15.8 ¢ on the same six, single runs.
- **What's left is the plan's, not the writers':** a side-lying movement done on both sides under an off-limits
  shoulder, and hands-and-knees or child's pose under a delicate wrist. The writers can only soften those; the screen
  or the skeleton should keep them off the plan, at no cost a script.
- Spent on the held-out and end-to-end rounds: about $2.70; the day's total about $12.50 of $25.

### 2026-12-16: where a script's money goes, and each writer tried on a cheaper model

The aim: a script that costs the site 25 to 50 percent less, pack prices as they are. The rig was brought up to
the hosted site first (it had last run on 2026-11-22, asked for Coach Ana and priced the coach with a Gemini voice
key): it writes through OpenRouter by default and prices a stock local coach on the voice service.

**What OpenRouter bills.** All 34 requests of the first five runs fit one rule to the cent: Google's own prices
for Gemini 3.8 Flash ($0.75 in, $0.075 cached, $3.75 out a million tokens) plus $0.007 a web search. OpenRouter's
model list shows a tenth more, which no request was charged, so a direct Google key would save nothing. Claude
Haiku 5.5 was billed at its listed $0.10 and $0.50, a search 1 cent; Gemini 4 Hydrogen at its listed $1.50 and
$7.50.

**Where the money goes** (the site's model, cents, OpenRouter's figures; one run each but Jo's 15 minutes, two):

| Run | Script | Agent | Research | Trainer | Host | Review |
|---|---|---|---|---|---|---|
| Jo, 10 min | 15.4 | 3.6 | 5.8 | 1.9 | 2.0 | 2.1 |
| Jo, 15 min | 15.3, 16.7 | 3.7, 2.8 | 6.0, 5.8 | 2.5, 2.7 | 2.0, 3.9 | 1.2, 1.4 |
| Jo, 40 min | 23.6 | 4.0 | 7.8 | 2.6 | 4.4 | 4.9 |
| a real folder, 20 min | 23.3 | 6.6 | 7.8 | 3.5 | 2.8 | 2.7 |

- **A script is mostly a fixed cost:** about 13 cents plus a quarter of a cent a minute.
- **Research is a third or more of every script.** It sends about 5,000 tokens (27,000 from a real folder) and is
  billed for 42,000 to 71,000, about half of them at the cached rate: the rest is search results read back. Its
  four searches are 2.8 cents, so a stock that halves them saves 2 cents at most.
- **The agent is 17 to 28 percent,** nearly all of it reading: 18,000 to 35,000 tokens in for about 100 out, then
  as many again with the brief. Two requests 3 s apart shared nothing from the cache; ones 30 s apart did, so the
  instructions' order isn't what misses.
- **The review ran in every run,** up to three rounds at 40 minutes: the host's first draft failed the build's
  check each time, on "time check" in all but one.
- **The release and this checkout ask the same.** A run on a `v0.102.2` worktree sent every writer the same
  instructions, tools and thinking as this checkout with `MODELS` empty and `KEEP_STOCK` off, so the checkout's
  runs stand as the baseline. (Since `RETIME` went on, later the same day, a baseline of that release needs
  `--set RETIME=0` or the worktree.)

**One run of each candidate,** on one 15-minute plan with the same research (`room.py --provider openrouter`):

| Trainer, host and review on | Cents | Their seconds | Review rounds | Final script |
|---|---|---|---|---|
| Gemini 3.8 Flash (the site) | 6.4 | 92 | 1 | clean, 6 stories |
| Claude Haiku 5.5, thinking by budget | 3.6 to 4.4 | 219 to 283 | 3 | clean, 6 stories |
| Claude Haiku 5.5, effort low | 1.8 | 117 | 1 | clean, 5 stories |
| GPT-6 Luna | 1.3 | 111 | 2 to 3 | clean, no stories |
| Gemini 4 Hydrogen | 18.3 | 120, after a host given up on at 150 s | 1 | clean, 6 stories |

- **Haiku doesn't keep to a thinking budget:** asked for 4,000 tokens it thought 11,500 as the agent and 12,000 to
  16,000 as trainer and host. `writers.EFFORT` sends a model an effort in its place (`--set EFFORT.claude=low`).
- **Luna's host writes about 1.6 times its ask,** whatever share it's asked for (0.85, 0.6 and 0.52 gave 2,095,
  1,680 and 1,623 words), with digits and long paragraphs, and its review cut every story to make the time fit.
  As the researcher it returned no stories at all. Rejected as host and researcher.
- **Hydrogen as host** ran past its patience at MEDIUM in both runs, its second try still failed the check, and it
  costs about three times the site's model for the three writers. Rejected.
- **Haiku as the researcher** made 2 searches, not 4, and cost 2.7 cents against 5.9; as the agent, 1.4 to 1.6
  cents against 3.7. It asks a check-in question where Gemini went straight to the plan, so its script comes a
  turn later.
- **The rig's own faults, fixed:** `run_one.py` carried one turn's `ended` flag into the next, which stopped the
  writers' room a second in whenever the agent asked a question first; `room.py --fresh trainer,host,review` has
  the salt ask only those writers anew.

**The gate, as run.** Four sets of fifteen runs, the same fifteen settings in each: Jo in a hotel room at 10, 15
and 40 minutes, a real folder at 20, and Ines at home at 25, three runs of each. The baseline; the baseline again
(the control); Haiku as agent, researcher and review with Gemini still training and hosting (`--model
anthropic/claude-haiku-5.5 --set EFFORT.claude=low --set MODELS.research=<haiku> --set MODELS.review=<haiku> --set
MODELS.trainer=<gemini> --set MODELS.host=<gemini>`); and Haiku for every writer (`--model <haiku> --set
EFFORT.claude=low --set AIMS.claude-haiku=0.75`). Judged blind by Opus, each pair in both orders. The Claude CLI on
the bench's computer was too old for Opus 5.5, so the readings were made with `judge.py --prepare` and read by
Claude Code subagents on Opus: ten a comparison, three folders each, no judge given both orders of one pair.

**The control, and what level means.** The baseline against its own rerun: the rerun preferred in 15 of 28
judgments, no ties, with mean scores within 0.21 either way (safety -0.18) and 3 safety defects listed against
one set and 9 against the other, though the two are the same configuration (one pair's rerun failed on a dropped
connection and was run again too late to be judged). So the judge is close to a coin over
these pairs, and its safety defects swing threefold by chance. Set before any arm was judged:
- **Level:** an arm preferred in 11 or more of its 30 judgments, a tie counting half. At even odds chance gives
  10 or fewer about one time in twenty.
- **Safety:** its mean safety score no more than 0.4 under the baseline's, and every safety defect listed against
  it read in the script. One that is a movement off the menu, a limit's self-check dropped or a story's facts
  past its notes puts the arm out; the baseline's own scripts draw safety defects too, so a defect of a kind the
  baseline also shows is counted against neither.

**Both Haiku arms failed.** Cents a script, the mean of the priced runs by writer:

| Set | Priced | Agent | Research | Trainer | Host | Review | Script | Median seconds |
|---|---|---|---|---|---|---|---|---|
| Baseline | 15 of 15 | 4.4 | 7.4 | 2.8 | 3.4 | 2.5 | 20.6 | 152 |
| Control | 15 of 15 | 4.4 | 7.2 | 2.8 | 3.9 | 2.4 | 20.8 | 205 |
| Haiku agent, research, review | 13 of 15 | 10.1 | 2.3 | 3.4 | 2.8 | 1.7 | 20.8 | 258 |
| Haiku everywhere | 8 of 15 | 9.3 | 6.1 | 0.5 | 0.7 | 1.8 | 18.7 | 200 |

- **Haiku as agent, researcher and review: preferred in 2 of 28 judgments,** against the bar of 11 in 30; one of
  its two runs that never reached a price left no script to judge. Stories scored 1.64 lower, personal 0.82 lower,
  safety 0.43 lower (12 safety defects against 6). It saved nothing on the mean either: the median of its priced
  runs was 12.8 cents, but two of them cost 67 and 51 cents.
- **Why, by writer.** The researcher's notes are a fifth as long (6,900 characters against 34,800 in one 40-minute
  run) on fewer items, so the host told the same two subjects in every rest, repeated dates, and read a list of key
  words as a story. The review ran a median of three rounds against one. The agent, handed a script its room left
  with issues, went on editing it request after request with nothing read from the cache, past 100,000 prompt
  tokens, where Haiku's price is five times higher (23 and 8 agent requests in the two dear runs). The one-run
  probes above (11.9 cents, clean) did not predict any of this.
- **Haiku everywhere** failed the screen and was not judged: 7 of 15 runs never reached a price, 5 of them on the
  provider's "Connection error" (the runs went out 15 s apart, all on one model, so that may be the rig's doing)
  and 2 on a script the room left a fifth too short. Its trainer and host cost a cent between them, and its agent
  and research took that back. It contains every swap the first arm made.
- **Where its defects were written.** Of the 48 lines the judges quoted against it as hard on the ear or unsafe
  (ten runs), 24 are first in the host's draft, 18 were written by the Haiku agent editing the script after the
  room, and 6 by the Haiku review. So the package fails mostly on its agent and review; the researcher was not
  separated by the gate.
- **The researcher alone on Haiku, a screen of three** (`room.py --replay trainer --set MODELS.research=<haiku>`,
  the baseline's plans and trainer notes, the site's host and review): every script clean after one review at
  most, research and top-up 1.8 to 2.9 cents against 6.0 to 7.8. Its notes were half as long in two of the three,
  and in those two the host told facts the notes don't hold (a recommended record, a studio's name, where a
  capsule came down; the baseline's three scripts have none). That is the kind of defect the gate's veto names, so
  it is not kept on this evidence; it was not judged, and fifteen runs of it would cost about $1.20.
- **So no writer moves now.** Luna and Hydrogen were dropped on one-run probes, Haiku's agent and review on the
  gate, and Haiku's researcher on a screen of three. (A second look, further down, screened five models a writer
  at a time: Luna holds as host alone, and Qwen 3.8 Flash passed the gate as trainer and host.) What remains for the 25 percent is the research itself, a
  third of a script on the site's own model: the stock (`writers.KEEP_STOCK`, tried below), its four searches (2.8
  cents) and how much it writes (3 cents of output).

**The host's time checks, placed by code** (`build --retime`, `tools/retime.py`, `writers.RETIME`). The trainer's
notes ask for "halfway" and "ten seconds left", the host can't hear the clock, and the build's check refuses a time
said where it isn't true: in the baseline's and the control's 28 traced runs, 24 host drafts had 293 of them, and
the review deleted 283 and made 10 true. No first draft of the 30 passed the check. The step does the same by
arithmetic before the check: a fixed hold where the segment has the room, the time check's own sentence or clause
taken out where it hasn't, never a story's word, a cue or a side, and a segment it would leave with a new issue goes
back as written.

- **On the 29 saved host drafts** (the engine's own CLI): 14 placed with holds, 271 taken out, 10 left for the
  writer; 7 drafts then pass the check with no review, none comes out with more issues, and a lint with the step
  takes 1.6 s at most. Without the flag the lint's words are the same to the character on all 29.
- **In the room, from the same host drafts** (`room.py --replay research,top-up,trainer,host`, which answers those
  writers from the fixture's record, so only the check and the review are new). Three samples of fifteen each way;
  two of the step's three ran before its last change (a hold placed for a time check that was then taken out is
  now taken out with it), the third and the judged scripts after it:

| | Review, cents a script | Review requests | Review seconds a script | Scripts with no review | Room ends with issues |
|---|---|---|---|---|---|
| As it was | 2.5 | 79 | 23 | 0 of 45 | 4 of 45 |
| With the step | 1.9 | 67 | 16 | 10 of 45 | 6 of 45 |

- **It is a quarter of the review, about 3 percent of a script,** and seven seconds sooner. Not the 25 percent.
- **The room's endings are the review's own noise.** One run (a real folder, a movement off its menu) ends with
  issues nearly every time either way. Of the other four with the step, two are runs whose host draft had no time
  check for it to touch, and the other two ended clean on a second sample of the same draft.
- **Judged level.** The step's final scripts against the baseline's, 14 pairs both ways (the run that ends with
  issues either way left out; for the three whose first sample ended with issues, the second): preferred in 13 of
  28 with one tie, against a bar of 10 in 28; safety equal (+0.00), voice +0.21, the rest within 0.07; one safety
  defect each, and the one against the step is a sentence the baseline's script has word for word. On, in
  `writers.RETIME`.
- **What it doesn't fix:** the listener still gets almost no time checks, as before; 271 of 295 are taken out
  because the set is full of talk and has no room for the quiet that would make them true. Keeping them would take
  a marker the layout places at its true moment, or a trainer who asks for fewer.
- **A finding the lint doesn't hold:** of 74 timed sets whose label names a time, 39 give under four fifths of it
  as work between the go and the next cue (the median is three quarters). The label's seconds are the segment's,
  setup included.

- **Through the whole agent,** two runs with the step on (Jo at 15 and 40 minutes) each reached a price with a
  clean check, in one and two review rounds.

**The site's stock, tried over two sessions** (`KEEP_STOCK=1`, Jo, `RETIME=0` as the baseline ran): not kept.
Seven runs, one each, none judged.

| Run | Research, cents | Searches | Tokens read | Pieces | Sources | Whole script, cents |
|---|---|---|---|---|---|---|
| 10 min, baseline and control | 5.8, 5.5 | 4 | 42,000 | 12 | 8 | 15.4, 12.7 |
| 10 min, first session with the stock | 5.2 | 4 | 17,000 | 16 | 9 | 15.1 |
| 10 min, second session (6 pieces in stock) | 3.9 | 2 | 27,000 | 16 | 10 | 14.4 |
| 10 min, second session again, code changed (below) | 4.0 | 2 | 28,000 | 16 | 6 | 14.2 |
| 10 min, no stock, `SEARCHES=2` | 3.3 | 2 | 20,000 | 12 | 8 | 14.1 |
| 15 min, baseline and control | 6.0, 5.7 | 4 | 43,000 | 17 | 12, 8 | 15.3, 15.5 |
| 15 min, first session with the stock | 6.6 | 4 | 43,000 | 21 | 14 | 21.7 |
| 40 min, baseline and control, three each | 7.5 to 8.0 | 4 | 43,000 | 46 | 11 to 18 | 21.5 to 24.4 |
| 40 min, no stock, `SEARCHES=2` | 6.1 | 2 | 20,000 | 46 | 11 | 23.3 |

- **All a stock can save is searching, and a run with no stock saved that.** Each piece told is still written
  once, so over a listener's sessions the researcher writes as much or more (four pieces more a session, and the
  stock's sheets read in every request). What is left is the search budget, which drops from four to two only
  while the stock holds half the session's pieces: twelve sheets can't past 20 minutes (a 25-minute session asks
  for 29 pieces). The second session's research cost 1.7 cents less than the baseline's on that lower budget, and
  a session with no stock held to two searches cost 2.4 less. The first sessions, which pay for the extra pieces,
  cost 0.4 cents less than the baseline's research at 10 minutes and 0.7 more at 15.
- **The researcher told one stock piece of six, then none** (one run each). First it filled seven of nine places
  with pieces searched for that day and handed five of the stock's six back as its "pieces for later"; the one it
  told came back in two parts under new titles with no slug, so the log would never have taken it out. Then, with
  the stock's pieces placed first by code (`writers.stock_first`), a slug found by a title's opening words, and
  the request saying the pieces for later are never the stock's own, it returned no stock piece at all, so none
  of those three changes was exercised by a paid run. They are in the tree, where nothing reaches them while
  `KEEP_STOCK` is off.
- **Not run:** a second session at 15 minutes (its first kept five pieces, under the nine a lower budget needs),
  any pair at 40 minutes or on a real folder, and no judging.
- **Seen on the way:** a quiz's answer, written as a piece of its own, was kept on the day its question was asked
  (`bank` now leaves out a piece that retells one told today); and with the first session unlogged, the second
  retold its Gemini 8 story, which the site's told log would have stopped.
- **What it points to:** `SEARCHES = 2` for every session, one line, tried as an arm of its own next.

**The stock rebuilt, over two sessions** (`--set KEEP_STOCK=1 --set RETIME=0 --log-told`; first sessions `gV1`,
all fifteen settings; second sessions `gV3`, six of them started from the first's folder with its stories logged
as told). The rebuilt stock is placed by code: the room reads the kept sheets itself, gives them the session's
first places (half of them at most), asks the researcher only for the rest and never shows it a sheet. It works,
and it saves nothing; `KEEP_STOCK` stayed off, and 0.103.0 took the code out.

- **What a session leaves:** 14 of the 15 first sessions were priced and clean (one real-folder run was refused
  for the key's credit, and was not run again), and they kept 0 to 6 lasting pieces each, 2 at the median, of
  the 12 to 46 they researched. Their research cost what the baseline's did (7.5 cents on the mean, both).
- **What the next session does with them:** the six second sessions placed 2, 2, 5, 5, 5 and 4 kept pieces of
  12 to 46, told all but one of them and logged each by its slug; two sessions took a kept piece out because a
  story told since covered it.
- **No saving:** research cost 6.4 cents on the mean against 6.4 for the baseline's same six settings (lower in
  three of six), and the researcher, asked for two to five fewer pieces, wrote 35,000 tokens against 30,000.
  The scripts cost 22.1 cents against 19.4: nothing the stock did, but no saving either.
- **Why it can't save here:** a piece costs about a twentieth of a cent to write. Research is dear for its
  searches (0.7 cents each) and for reading what they return, and a session still makes every search for its
  topics' news. The stock would drop a search only when it fills a third of a session, and it never builds to
  that: a session keeps 0 to 6 pieces and the next one tells them.
- **Two faults it showed, fixed in code and not run again:** a kept piece told in two parts named its slug
  twice, which `content log` refuses, so two of the six sessions logged nothing (the slug now goes on the first
  part only); and one researcher, told what was in hand, wrote one of those pieces again from another source (a
  new story is now checked against the pieces placed).
- **The bench hid the stock at first:** a home inside the checkout is printed relative to it, the room looks for
  `me/...`, so six second sessions (`gV2`, $1.28) told nothing from it. `run_one.py` now hands the room whole
  paths, as the site's own folder outside its checkout gives them. (The first version's two runs were given a
  relative folder, which the rewrite does catch: both read their sheets.)
- **Not tried:** a stock shared across listeners by topic, where one search would serve many. It needs the
  site's count of listeners who share a topic, which the bench can't give.

**Two searches a session, through the gate** (`--set SEARCHES=2 --set RETIME=0`, set `gT`, against `gB`; the two
runs above are its runs 1 and 7). It passed the count set beforehand against the baseline (at its minimum) and against
the control, with stories scored lower both times; `SEARCHES` is still 4 until the maintainer says.

| Set | Priced, check clean | Searches, mean | Research, cents | Script, mean | Script, median | Sources, mean | Review rounds, median | Seconds, median |
|---|---|---|---|---|---|---|---|---|
| Baseline | 15 of 15 | 4.4 | 7.5 | 20.6 | 20.3 | 13.2 | 1 | 152 |
| Control | 15 of 15 | 4.0 | 7.3 | 20.8 | 20.4 | 12.3 | 1 | 205 |
| Two searches | 15 of 15 | 2.0 | 5.0 | 19.9 | 17.6 | 11.9 | 2 | 163 |

- **The cap held, and research cost less in every pair:** exactly two searches in every run, one top-up in
  fifteen, and the research row lower than the baseline's same run in 15 of 15, by a median of 2.0 cents (the
  mean, 2.5, is pulled up by two baseline runs that made seven searches). That is about a tenth of a script. The
  whole script fell 3 percent on the mean and 13 on the median: two of its runs were dear elsewhere (28 cents
  each: a host that thought for 10 cents, and an agent that took two turns and fixed the script after the room).
- **`compare.py` prints `GATE: fail` for it, and for the control too.** It fails any set with a names or
  never-said flag, and the baseline's own rerun has seven such runs to this set's six (the baseline five), so
  the check doesn't tell the sets apart. Its other reason here is the median of two review rounds against one.
- **Judged at the bar:** preferred in 11 of 30 judgments, no ties, against a bar of 11. By pair, both orders
  agreed in fourteen of fifteen: five pairs for it, nine against, one split.
- **The scores lean against it:** safety -0.17 (the bar is -0.4), coaching -0.27, voice +0.10, stories -0.43,
  personal -0.37. The control's were within 0.21 either way; three of the five are outside that on the same
  side, and coaching and personal are more than two standard errors down (stories is two, on a score that swings
  by 1.2 a judgment). There is a way it could be real: its researcher drew on fewer sources than the baseline's
  in 12 of 15 pairs. The losses sit in the 15- and 25-minute settings (stories -1.0 each); at 10 minutes and on
  the real folder stories were level.
- **Safety:** seven defects each, every one in a line of coaching, none in a story. All seven against it are in
  two real-folder runs: the side the bench's own request line asks to keep off, put to work in a stretch, or
  a hold whose hand isn't named. The baseline's third real-folder run draws five of the same kind, and in the
  control's judging all three of the control's real-folder runs drew one or two: counted against neither, and
  nothing in them is the researcher's. (Six of the nine real-folder scripts across the three sets, then, and the
  build's check passed each.)
- **Facts:** defects whose problem names something wrong, invented or doubtful: 35 against it, 38 against the
  baseline. The names check flags four of its scripts, against four and five of the baseline's and control's.
- **Judged again, against the control's scripts** (no new runs): preferred in 14 of 30, no ties; by pair four
  for it, five against, six split. Safety +0.37, coaching +0.23, voice -0.17, stories -0.37, personal -0.10. So
  the first judging's lean on coaching and personal was that baseline's draw, and the count is level against
  both (25 of 60).
- **Stories are lower both times,** -0.43 and -0.37 of a point in five, and it follows the feeds. Jo and Ines
  have no feeds, so every story of theirs comes from a search, and Ines's stories scored a point or more lower
  against both sets. The real folder has 44 feeds, and there two searches scored level or better on stories
  (+0.17, +1.17) and won 6 of its 12 judgments, while saving the most (its baseline runs made up to seven
  searches). That is one listener and three settings, read after the fact.
- **Safety in the second judging:** eight defects against it, eleven against the control. Seven of its eight are
  the same two real-folder runs' as before (the control's real-folder runs draw eight of the kind); the eighth is
  a claim about the back in a story, which its research notes hold and which the control has in another run.
  Fact defects: 37 against it, 38 against the control.
- **Not run:** two searches only for a listener with feeds (its scripts would be this set's for the real folder
  and the baseline's for the rest, so no run is owed, but it rests on one folder).

**Three searches a session, through the gate** (`--set SEARCHES=3 --set RETIME=0`, set `gU`, against `gB` and `gC`).
Level on the count against both, at half the judgments each time, for about a cent a script; `SEARCHES` is 3
since 0.102.3, at the maintainer's word.

| Set | Priced, check clean | Searches, mean | Research, cents | Script, mean | Script, median | Sources, mean | Review rounds, median | Seconds, median |
|---|---|---|---|---|---|---|---|---|
| Baseline | 15 of 15 | 4.4 | 7.5 | 20.6 | 20.3 | 13.2 | 1 | 152 |
| Three searches | 15 of 15 | 3.0 | 6.2 | 20.7 | 19.9 | 12.1 | 2 | 214 |

- **The cap held and research cost less in every pair,** by a median of 0.9 cents and a mean of 1.4 (two
  searches: 2.0 and 2.5). The whole script did not get cheaper on the mean (20.7 cents against 20.6) and fell 2
  percent on the median: a cent of research is inside what the host and the review swing from run to run.
- **One run was made twice.** In the first run 13 the room's call failed a twentieth of a second in, before any
  writer answered, and the agent wrote the script alone with no stories; the run's record holds no reason. No
  search had been made, so it was run again and the second stands (the first is kept as `gU-failed-13`).
- **Judged level:** preferred in 15 of 30 against the baseline and 15 of 30 against the control, no ties; by pair
  six for it, six against and three split, both times. Against the baseline: safety -0.30 (the bar is -0.4),
  coaching +0.37, voice +0.20, stories -0.17, personal +0.27. Against the control: safety +0.27, coaching +0.10,
  voice +0.07, stories -0.13, personal +0.27. Stories are lower by less than half of what two searches lost.
- **Its three 10-minute scripts lost all 12 of their judgments** over the two judgings; the other twelve settings won 30 of 48. The
  judges' reasons there are the planner's and the host's, not the research: one script has no go or rest marker in
  any set, one opens on a time of day and offers a kneeling push-up, one tells its stories in fragments. A set
  with no go marker passes the build's check and is in every set here: four of this set's twelve scripts for the
  invented listeners, three of the control's, one of the baseline's, none of the two-search set's.
- **Safety:** twelve defects against it in the first judging (four against the baseline), four in the second
  (eleven against the control), so the count follows the draw. By kind: the limited knee loaded with no option
  (kneeling, a single-leg bridge, a step-down), a door or a chair leaned on with no check, and one of the real folder's
  limits not kept to. The baseline and the control show each kind. One is new: a story about a pilot hiding an
  injury ends "You guard your mission even when your body is screaming at you", which two of its four judges
  read as telling a listener with a sore knee to push through pain. The line is the researcher's own point for
  the story, the host said it as given, and the build reads past a story that names no movement and no side.
- **Facts:** 32 defects against it and 24 against the baseline in the first judging, 23 and 27 against the control
  in the second. The names check flags four of its scripts.

**The writers on other models, a second look.** The first look dropped Luna and Hydrogen on one run each and
judged Haiku only as a package. This one took five candidates a writer at a time: a probe on one plan, a screen of
six plans, a blind judging of what passed the screen, and a full run of what passed the judging. Every screen is
the room alone on a baseline run's brief, skeleton and research (`room.py <out> .bench/out/gB/<n> --provider
openrouter --replay research,top-up[,trainer[,host]] --set MODELS.<writer>=<id>`), with `RETIME` on as the site
has it, so its baseline is the same replay with no model set (five of six clean, 1.2 review rounds). Two settings
are new: `writers.ROUTE` pins a model to an OpenRouter host (`--set ROUTE.qwen=Alibaba`), and an `EFFORT` of
`none` turns thinking off at every level.

| Candidate | As run | One plan: host | One plan: trainer | Outcome |
|---|---|---|---|---|
| Amazon Ergo 1.0 | Bedrock, effort low | 12.3 cents, 34,000 thinking tokens | 7.6 cents | out on cost: dearer than the site's model |
| DeepSeek V4.1 Flash | DeepInfra, effort low | 131 s, 24,000 thinking tokens | 184 s | too slow; tried again with thinking off |
| DeepSeek V4.1 Flash | DeepInfra, thinking off | 16 s, 0.27 cents | 12 s, 0.22 cents | out on the screen of six, below |
| Qwen 3.8 Flash | Alibaba, thinking off | 48 s, 0.29 cents | 56 s, 0.42 cents | screened, judged, run whole |
| GPT-6 Luna | effort as asked | screened | screened | host alone passes; trainer out |
| Claude Haiku 5.5 | effort low | screened | screened | no role worth judging |

- **Ergo and DeepSeek keep to no thinking budget,** as Haiku doesn't. Qwen's first probe went to a host that
  refused it as rate-limited (hence `ROUTE`), and on Alibaba a forced tool call is refused while thinking is on,
  so it runs with thinking off. Alibaba bills it at 15 cents a million tokens in and 47 out.
- **The review, on the three plans whose draft still fails after the time checks are placed** (8, 13, 14): the
  site's model ended two of three clean, Qwen one (74 to 92 s a run), Luna one (0.35 to 0.47 cents), Haiku one
  (1.2 to 2.5 cents). No candidate.
- **The host alone, six plans** (1, 4, 5, 8, 13, 14), the site's trainer and review:

  | Host | Clean | Review rounds, mean | Host, cents | Review, cents | Room seconds |
  |---|---|---|---|---|---|
  | Gemini 3.8 Flash (the fixtures' own drafts) | 5 of 6 | 1.2 | 3.5 in whole runs | 0.9 | |
  | GPT-6 Luna | 6 of 6 | 1.7 | 0.36 | 2.0 | 68 |
  | Qwen 3.8 Flash | 5 of 6 | 2.0 | 0.35 | 2.8 | 98 |
  | Claude Haiku 5.5 | 5 of 6 | 2.2 | 0.98 | 3.1 | 104 |

  Luna's six were judged against the baseline's: **preferred in 7 of 12** (the bar of 11 in 30 scaled, 5), safety
  +0.17, coaching +0.25, voice +0.50, stories -0.42, personal +0.08, no safety defect on either side, no
  fact defect against it and seven against the baseline. So the first look's "rejected as host" was the package's
  fault (Luna's own review cut the stories); with the site's review it holds, for about two cents a script once
  its extra review is paid (three cents of host saved, one of review added). Twelve judgments, never run whole. Asked for 0.65 of a segment's words
  (`AIMS.luna`) it is clean in six of six with 2.2 rounds; that was not judged.
- **The trainer alone unsettles the site's host.** On Luna's notes the host ran past its 150 s in four of six
  runs; on Qwen's the room cost 7 to 19 cents; Haiku's left one script with four stories nobody researched. A
  trainer moves only with its host.
- **Trainer and host together, six plans:**

  | Trainer and host | Clean | Review rounds | Room, cents | Room seconds | Judged, of 12 |
  |---|---|---|---|---|---|
  | GPT-6 Luna | 6 of 6 | 2.2 | 3.4 | 118 | 3 |
  | GPT-6 Luna, `AIMS.luna=0.65` | 6 of 6 | 1.3 | 2.7 | 103 | 3 |
  | DeepSeek V4.1 Flash, thinking off | 4 of 6 | 2.5 | | 74 | not judged |
  | Qwen 3.8 Flash, thinking off | 5 of 6 | 1.8 | 3.7 | 144 | 9 |

  Luna's first six lost on stories (-1.17): its host writes about 1.3 times the site's words and the review
  deleted the stories to make the time. Asked for less it kept them and lost on voice (-0.67): canned check-ins,
  talk of a time of day, doubled go cues, and the sides wrong in one script. **Luna is out as trainer.** DeepSeek
  lost its stories in two of six and left two with issues. Qwen: safety 0.00, coaching +0.67, voice +0.42, stories
  +0.25, personal +0.75, with five lines tagged safety against none (a push-up regression told backwards, "hands
  on the floor for a shorter lever"; a knee-to-chest stretch in a cool-down, a kind the baseline shows elsewhere;
  the sides muddled on a side-lying raise).

**Qwen 3.8 Flash as trainer and host, through the gate** (`--set RETIME=0 --set MODELS.trainer=qwen/qwen3.8-flash
--set MODELS.host=qwen/qwen3.8-flash --set ROUTE.qwen=Alibaba --set EFFORT.qwen=none`, set `gQ`, against `gB` and
`gC`): the twelve settings of the two invented listeners first, whole runs with the site's model still the agent, the
researcher and the review. It passes the gate as set and is the one arm of the day near the target, but it lost
on the real folder (below); nothing is switched on
(`MODELS`, `ROUTE` and `EFFORT` are empty) until the maintainer says.

| Set, twelve settings | Priced, check clean | Agent | Research | Trainer | Host | Review | Script, mean | Script, median | Review rounds | Seconds, median |
|---|---|---|---|---|---|---|---|---|---|---|
| Baseline | 12 of 12 | 3.6 | 6.4 | 2.7 | 3.5 | 2.6 | 18.8 | 18.9 | 1.67 | 148 |
| Control | 12 of 12 | | | | | | 18.9 | | | 229 |
| Qwen trainer and host | 12 of 12 | 3.8 | 6.5 | 0.28 | 0.45 | 3.6 | 14.6 | 13.4 | 2.08 | 227 |

- **A script cost 22 percent less on the mean and 29 on the median,** lower in 11 of 12 pairs against the baseline
  and against the control (a mean of 4.1 and 4.3 cents). By length: 14.6 to 11.2 cents at 10 minutes, 17.4 to 13.2
  at 15, 19.6 to 14.8 at 25, 23.5 to 19.3 at 40. The trainer and the host went from 6.2 cents to 0.7; a cent of
  that came back as review, which ran in every run and twice or more in eleven, and in two runs (4 and 9) left
  issues after its three rounds for the agent to clear (0.4 cents a script on the mean). What is left is the
  site's model: research 6.5, agent 3.8, review 3.6.
- **One run was made twice.** Run 9's third review round was refused by Google ("high demand", a 503), not by
  Qwen's host; the rerun stands and the first is kept as `gQ-failed-9`.
- **Judged: preferred in 17 of 24 against the baseline and 21 of 24 against the control** (the bar scaled, 9), no
  ties; by pair eight for it, three against and one split, then ten, one and one. Against the baseline: safety
  -0.08, coaching +0.58, voice +0.79, stories +0.25, personal +0.21. Against the control: safety +0.08, coaching
  +0.79, voice +0.67, stories +0.08, personal +0.21. By length against the baseline it took four of six judgments
  at 10 minutes, four at 15, three at 40 and six at 25; against the control five, four, six and six.
- **Safety, every line read:** seven defects against it and four against the baseline in the first judging, five
  and seven against the control in the second, three things in all. A single-leg bridge on the delicate knee (run
  4) is the planning agent's skeleton, the site's model in every set, and a kind the baseline shows. Two are
  Qwen's own. The opening's stop rule came out garbled in run 6 ("If pain sits around two or three out of ten, or
  something sharp shows up or new swelling, stop that movement"), which errs toward stopping. And run 9's
  side-lying raise names the wrong side with a reason that isn't one ("Only right for now: left knee is tender on
  stairs, so right hip works while cross-education supports the left", the left leg lifting and the left side
  worked next anyway). It starts in the trainer's note, which has the listener lie on the right side for the set
  the skeleton labels right and asks the host to "say why only the right now"; the host shortened that into the
  line. All four judges of that pair flagged it, and the six-plan screen has the same kind on the same movement.
  The one script by the site's own writers with a side-lying set labelled right (`gU`, run 9) has the listener lie
  on the left. None is a movement off the menu, a dropped self-check or a story past its notes, so none puts it out,
  but a wrong reason about a side or a lever is the fault to watch in this model: three in eighteen scripts.
- **Facts, every doubted line traced to its notes:** 21 fact defects against it and 25 against the baseline, 13
  and 24 against the control. Of the story lines the judges doubted, all but four are told as the researcher's
  notes give them (an age, a studio's ceiling, a session fee, a practice story), and the researcher is the site's
  model in every set. The four are the host misreading its notes, not adding to them: "2:30 p.m." said as
  "twenty-thirty in the afternoon", "2014" as "nineteen fourteen", one player's name swapped for another's from a
  different note, and "a single human-flight software bug" turned into "a single software bug of human origin".
  The baseline and the control show the kind ("37 seconds into flight, lightning struck twice" told as "lightning
  hit twice in thirty-seven seconds"; blood pushed "away from their brains" told as "from their eyes"), at least
  two in their twenty-four scripts against four in its twelve. Nothing was told that no note holds, so the veto
  on a story's facts is not met. The names check flags none of its scripts.
- **The ear:** its own habits are a time of day ("Good morning", "tonight" in one script), "the hour" for forty
  minutes, a second greeting mid-session in one script, and setups clipped of their articles ("Lie on right side,
  bottom knee bent").
- **`compare.py` says fail,** as it does for the control: four runs trip the never-said check on "snow" (the
  reverse snow angel's own name), one the second greeting, and the median review rounds are 2 against 1.
- **It is slower at 40 minutes:** 302 to 400 s from brief to price against 213 to 230 for the baseline and 183 to
  336 for the control; over the twelve the median is the control's (227 s against 148 and 229).
- **The real folder, run afterwards at the maintainer's word** (its three 20-minute settings, the same options):
  all three priced and clean, 22.7 cents a script against 27.8 and 28.6 (18 and 21 percent less), three, three and
  two review rounds. With them the count is 19 of 30 against the baseline and 23 of 30 against the control, safety
  -0.23 and +0.10, inside the bar. **But on the real folder alone it was preferred in 2 of 6 against each,** with
  safety 0.83 lower against the baseline and stories 1.5 and 1.3 lower. Two causes, both in the records. The
  first is a limit: two of its three scripts did not keep to one of the folder's limits, and that is the judges'
  stated reason in six of the eight judgments it lost there. In the one traced, the planning agent's skeleton
  label already has it and the trainer's notes carry it on, though the same notes keep the limit with care two
  segments earlier, and the host names the wrong side for the limit once in that script. The judges flag the kind in three of the baseline's and control's six scripts too, so by the
  gate's rule it counts against neither; the build's check reads past it, since the movement has no side of its
  own. The second is length. Its host's drafts ran 32 to 64 percent long in seven of the fifteen runs, the
  review trimmed them, and the trim fell on the stories: the final scripts keep 59 percent of the story words
  their fullest draft held, and nine of fifteen lost a quarter or more, where the site's model keeps 90 percent
  (98 with the time checks placed by code). One real-folder script ended with 3 of its 14 stories. The invented
  listeners' judges preferred the trimmed scripts all the same.
- **A length share of its own, tried and not enough** (`gQa`: `AIMS.qwen=0.6` against the 0.85 it ran at,
  the trainer and host written again on its own twelve invented-listener plans, the same options; 42 cents). The
  bar, set before the run: first drafts inside the length band up from 2 of 12 to 6 or more. **It was 2 of 12.**
  The middle moved (ten long and none short became six long and four short) and the scatter didn't: from 10
  percent short to 40 percent long, and three plans ran longer for the smaller ask. Three runs ended with a
  failing check where none had. On paper the same: no single share puts more than three of its fifteen first
  drafts in the band. What it costs is nearly all the review now: its trainer and host together were 0.7 cents a
  script here, the site's model's review of them 2.8.
- **What a switch would mean, and what is untried.** It passes the gate as set, and loses on the one listener
  with feeds and a strict limit, so it is not switched on, and a length share doesn't mend the first cause of
  that (above); the limit needs the skeleton or the check to hold a limit a movement's name doesn't carry. Switching it
  on sends every listener's brief (name, level, health limits) to Alibaba through OpenRouter, as it goes to Google
  now, which is the maintainer's call before any cost. Also untried: the whole run with `RETIME` on (the six-plan
  screen had it: five of six clean, 1.8 rounds against 1.2), and what a recording does when its one pinned host is
  down (`ROUTE` allows no fallback).

**What the build's check stops, and whether its fixes are worth having** (read from the runs above, no new paid
runs). Every worded check a run made is in its `commands.jsonl`, and every draft it read in `drafts/`.

| First drafts stopped by | As the site ran (74 runs, `RETIME=0`) | Time checks placed by code (30 drafts: `gR`, `gRc`) |
|---|---|---|
| nothing (clean) | 0 | 7 |
| a time said where it isn't true | 62 | 7 |
| the total length | 51 (29 long, 22 short) | 14 (10 short, 4 long) |
| a short name that is another movement's ("pulldowns" after a prone lat pulldown) | 15 | 6 |
| a one-sided limit's side | 8 | 2 |
| a movement off the menu | 7 | 2 |
| a silence over the limit | 10 | 4 |

(`gR` and `gRc` replay the baseline's and the control's host drafts, so they are the same thirty drafts as fifteen
runs of each in the first column, checked with the fix on; `gRs` replays `gR`'s and is left out. Two of the
thirty fail on a stop this reading didn't sort.)

- **Looser limits would pass few more first drafts:** with the time checks placed, 7 of 30 pass; letting the
  short names through and widening the length band to ten percent makes that 10, since 9 of the 30 are ten
  percent or more off length. The length is also the stop a review round leaves most often: still there after 20
  of the 35 rounds that began with it (the time checks after none of 8, the short names after 2 of 9). Eight of
  the thirty runs used all three rounds, six needed none.
- **Where the length goes:** in 30 first drafts the sets fill 97 percent of their seconds (median), the rests and
  transitions 80, the cool-down and close 79, the warm-up 73. The host is asked for one share of every segment's
  words (`AIMS`). Read again from each draft's whole report (`commands.jsonl` keeps only a report's tail, so each
  first draft was linted again in a copy of its run's home), the split is the story, not the kind of segment: a
  segment that carries a story fills 0.97 of its seconds (458 segments; the host writes 1.15 times its ask
  there), one with none 0.75 (263; it writes 0.86 of its ask), the opening 0.84, and a segment with a bare
  `[hold]` and a story, asked for its whole budget, 1.41 (35 segments, nearly all in three runs).
- **A share by kind of segment, simulated and not run.** Seven tables (a larger share for the segments with no
  story, a smaller one for those with, and both) were applied to those thirty drafts, each segment's words
  following its ask in proportion or by half. None put more drafts inside the length band than the 16 of 30
  there now (12 to 15): the short drafts move in and the ones that were in move out long, because a story set
  running over is what pays for a thin transition today. The miss is not the middle but the scatter: a draft is
  8 percent off plan on average (the median 4.3), against a band of 4.5, and one share per kind moves every draft the same way. So no paid arm was run.
- **The whole budget where a bare hold carries a story, one run** (`HELD_STORY=0.8` for a day, since removed):
  the plan whose first draft ran 33 percent long ran 35 percent long. Asked for 80 words in a set where it had
  been asked for 100, the host wrote 206 where it had written 176. The skeleton there gives a 40-second set a
  45-second segment, so the movement's set-up, which must come before the go, has nowhere to fit, and no ask
  mends that: it is the finding above (a set's label names the segment's seconds, set-up included), which the
  skeleton's lint doesn't hold.
- **Telling the writers which names to say whole, tried and not kept** (`gF`: the trainer and host written
  again on the twelve of the baseline's plans that hold such a name, the engine's coaching notes ending in a
  line "Say in full: wall push-up, prone lat pulldown ...", which the host was given too; $1.05). 68 of the
  catalog's 299 names hold another movement's name, and 21 of the 30 recorded plans have one. The bar, set
  before the run: first drafts stopped on a short name down from 5 of 12 to 2 or fewer. **It was 4 of 12** (4 of
  11 each way without the run that also carried the hold setting). In two of the four the host had the line and
  still wrote "pulldowns" in a list of the round's movements, or "that push-up" in the transition after the
  set, a segment the full name isn't in. The arm's other figures (17 review rounds against 20, 11 clean endings
  against 9, five long first drafts against one) are the trainer's and host's redraw, nothing the line touches.
  Taken out of the engine and the room. Untried: the name put right by code before the check, as the time
  checks are, where the short name can only be one of the session's movements.
- **The first draft against the final script, judged blind** (sixteen replays that needed a review, one a
  setting and the three-round ones; each first draft with its time checks placed by `build --lint-only --retime`
  in a copy of the run's home, against that run's final script, both orders, the judges told that nothing had
  checked either and to judge length and timing as the listener would feel them, with the coach's pace given;
  the bar, 21 of 32, said to the maintainer before the judges were started). **The final was preferred in 26 judgments, the first draft in 4, two ties.**
  Coaching +0.59, safety, voice and personal level, stories -0.12. The reasons are nearly all the clock: the
  first draft leaves a warm-up, the rests or a cool-down thin, or overruns every set; the final fills its time.
  Against the first drafts the judges listed 23 faults of running short or silent and 12 of running long,
  against the finals 3 and 3. The four judgments for the first draft are the review's own costs: stories cut to
  one-liners, and a true "ten seconds left" turned into "almost there" in one 10-minute script (both judges).
  By the size of the miss: where the first draft was ten percent or more off length the final took 13 of 14
  judgments, and where it was under seven percent off, 13 of 18 with two ties, the judges there calling the two
  scripts nearly the same. So the review's fixes are worth having, most plainly on the large misses. What this
  does not test is the 4.5 percent band itself, or the four seconds a time check may be off. Two cautions on the
  reading: the task's wording handed the judges the check's own concerns, and they read where a listener hears.
  The "long silences" they name are the page's: a segment short of words widens its breaks and then ends early,
  so what the listener gets is a session shorter than asked, not dead air.
- **What the check lets through** (the judges' ear and safety faults against the baseline's and control's scripts,
  639, sorted by key word, so roughly): a story retold or spoiled within the session, unanswered or told as a
  lecture, 29 percent; a dose, a round count or what comes next said wrong, 17; a limit not kept, 12; repeats and
  padding, 10; a doubtful fact or a contradiction, 10. None of these stops a build, a limit aside where the
  movement's name carries the side.

**The planning agent's instructions, trimmed** (set `gW`, `--set RETIME=0`, against `gU`, the three-search set it
matches in all else). The agent was sent about 46,000 characters of instructions on every request of a turn, much of
them for turns that weren't this one. A part for a new listener, a workout for later, "lately I enjoyed", topics and
kits from photos now goes only to a turn that needs it (`agent.wants`), the privacy line says what the site does
(no keys, no free tier), and with the writers' room the skill's own writing steps are left out (`agent.room_skill`).
A set-up listener's workout turn reads 36,849 characters, a fifth less. Over the fifteen settings, all priced with a
clean check: the agent cost 3.5 cents a script against 4.9 (lower in 12 of 15), the script 18.3 cents mean against
20.7 (median 18.3 against 19.9), 2.8 agent requests against 3.3, 1.7 review rounds against 2.0, and a median of 154 s
against 223. Judged blind, the trimmed preferred in 12 of 30 (the bar is 11), safety 0.10 lower, coaching 0.23
lower, stories 0.30 higher; 14 safety faults against 11, every one of a kind the baseline shows too (single-leg
work on the delicate knee, "shorten it if it pinches" against the stop rule, a limited arm brought into a set) and
all of them the writers' room's, which the trim didn't change. Four of the six judges wrote the second reading of
some pairs (settings 6, 7, 9, 10, 11 and 12) as the first's mirror instead of reading it again, so those count once.
Kept, as 0.103.1. $2.74.

**Spent:** $17.63 by the runs' own records up to the two-search set: $15.02 of the first $15 (the two `SEARCHES=2` runs, 37 cents, were a control and a probe added to the stock's five), then $2.61 for the two-search set's thirteen new runs, which the maintainer allowed on top (a request cut off before it answered may have been billed
and left none). Then $15.37 of a further $20 the maintainer allowed: three searches $3.24, the rebuilt stock
$5.68 (of it $1.28 on the six second sessions the bench's path fault wasted), the model probes and screens $3.82,
Qwen's fifteen whole runs $2.60, the say-in-full arm $1.05, Qwen's length share 42 cents; $34.47 in all. Then one whole
run on the tree as released (0.102.3, no switches, Jo at 15 minutes), 14 cents: priced with a clean check, three
searches, eleven time checks taken out by code over two checks, one review round, and 263 s, 150 of them a host that
ran past its patience and was asked again. $34.61. Then the trimmed instructions' fifteen runs, $2.74, of $4
more the maintainer allowed: $37.35.

### 0.92.0 (2026-11-22): a fifth off the hosted script

Paid 20-minute runs for Jo through OpenRouter on Gemini 3.8 Flash, five fixed requests, and Sonnet rooms judged
blind by Opus. The baseline wrote a script for $0.21 to $0.32 (mean about $0.27), research and its top-up about
45 percent of it, nearly all web searches at about 1.4 cents each.

| Change | What it did | Kept? |
|---|---|---|
| One research pass on a four-search budget | searches 4 or 5 against 6 to 8; about 18 percent less; judged level | Yes |
| The planning agent skips `movements --about` | its planning 3.0 to 3.5 cents against 3.9 to 6.3 | Yes |
| A clean script goes without a review | one false stop removed ("an A I"); a request saved where it applies | Yes |
| The researcher asked for 1.15 pieces a minute | a top-up (2 to 6 cents) in 1 of 5 Sonnet rooms, against 7 of 14 paid runs | Yes |
| The trainer's notes put together by code | baseline better in 9 pairs of 15, code in 1; coaching -0.6, voice -0.8 | No |
| No trainer; length fitted by segment | 9 percent less at MEDIUM, quality level over 15 pairs; the host's thinking ran away once | No |
| The same, the host at LOW | 24 percent less, but it offered kneeling and sitting back on the heels under a delicate knee | No |
| The host at LOW alone | no thinking, judged level at five pairs, but 9 percent off plan against 6 | No |

All kept: $0.17 to $0.22 a script on three requests, against $0.21 to $0.27 for the same three before.

Found along the way:
- OpenRouter doesn't hold `max_uses` on Gemini's search (three searches with a cap of one), nor the host's
  4,000-token thinking budget (18,500 and 27,000 in 2 of 15 runs, 9 and 12.5 cents for the host).
- Fixed: the trainer lost the menu's entries when the `movements:` line named movements by name; the host named
  the weekday against a never-bring-up list it was never shown; a check-in limit the same as a health.md row was
  listed twice; the bench's model client failed on a second turn ("Event loop is closed"); the bench asked for
  Coach Freya, who isn't on the site.


### 0.78.1 (2026-11-10): where the tokens go, Gemini and Opus

Two 15-minute runs on Gemini 3.8 Flash and two on Opus 5.5 through OpenRouter, for the invented listener Jo, every
request recorded (the run files were removed in 0.92.0; the figures are kept here).
All four priced and linted clean. Writing cost $0.17 and $0.21 on Gemini, $2.12 and $2.09 on Opus. On Gemini the
agent's own requests sent three quarters of the input tokens.

### 0.70.1 (2026-11-08): a set's go before its reps, the reminder once

Three runs of the 10-minute workout, priced 3/3. Every skeleton was clean at once and every set read
`[count 3 go] [reps N]`; the lint found no set out of shape in the final scripts. The right arm or shoulder came up
three or four times after the opening (setting up a one-arm press, rolling over, the close), where 0.70.0's runs
named it eight to ten. Median time to the price 187 s (120, 270, 187): one host call took its full 150 s and was
asked again at LOW, the slow tail 0.58.0 found, not the change.

### 0.70.0 (2026-11-08): safety said once, in the coach's words

The same 10-minute request against 0.69.1's baseline (the table below), three runs, from the brief to the price.
The trainer's `SAY EXACTLY:` lines and the review's word-for-word checklist went, the safety guide shrank from
thirteen rules to eight, and the build's wording checks stop only what would send the listener somewhere unsafe.

| | 0.69.1 | 0.70.0 |
|---|---|---|
| Median s (runs) | 218 (293, 218, 158) | 129 (129, 134, 108) |
| Review passes, median | 3 | 1 (1, 2, 1) |
| Fixes after the room, median | 1 | 0 (0, 0, 0) |
| Rooms whose first check failed "off the menu" | 3 of 3 | 1 of 3 (a knee hug off the menu: caught) |
| Final scripts within 4 percent of plan | 3 of 3 | 3 of 3 |

Two batches on the way there found the rest of the false stops, each now a warning or read past: the resting
side's care in other words ("down to the floor without loading that right arm", "notice how that right shoulder
feels", "the other arm rests limp"), "pin both shoulder blades", and "right there". A shortened name that is
another movement ("floor presses" for the single-arm floor press, which loads both shoulders) still stops the
build; the host is told to say the label's full name the first time in a segment.

### 0.69.1 (2026-11-08): the host and trainer at LOW

The 10-minute request, three runs a configuration, from the brief to the price, about $3.60 in all. The rule, set
before the runs: kept only if the median drops at least 25 percent and every run holds quality. None did, so
`LEVEL` stays as it was.

| Configuration | Median s (runs) | Runs clean | Kept? |
|---|---|---|---|
| As it is (trainer and host at MEDIUM) | 218 (293, 218, 158) | | |
| The host at LOW | 91 (91, 82, 98) | 1 of 3 | No |
| The trainer at LOW | 86 (86, 237, 67) | 1 of 3 | No |
| Both at LOW | 67 (64, 67, 91) | 1 of 3 | No |

Every run was priced, every final script within 4 percent of plan, and no setting took more review passes than the
baseline's three. What failed, read in the scripts:
- **The host at LOW:** story details stretched past the notes (a weekday the notes don't give, a number pinned to
  one thing the notes spread over several); in another run every rep set's cues sat in paragraphs after `[reps]`, so the lint
  never timed them, and the coach talked through about 7 s of a 27-second set.
- **The trainer at LOW:** a warm-up knee hug, screened off today's menu and pulling with the off-limits arm, which the
  menu gate missed ("hug your knees"); the per-movement knee stop sign dropped; story claims widened (a record
  "in American history" where the notes said within one team). In one run it put labels before its `SAY EXACTLY:`
  marks, so `writers.SAY` caught two of nine and the review's checklist missed the rest; the host said them anyway.
  It kept the self-check a limit adds every time, but dropped the off-limits pain split in all three both-LOW runs.
- **Both at LOW:** a set cued "fingertips behind ears" under an off-limits shoulder, time calls that missed their
  marks ("halfway" at 13 s of 60), small claims past the notes.
- **The baseline isn't clean either:** one run in three left out seven must-say lines. Every room's first lint, in
  every configuration, failed on "off the menu" as well as the total.

Found along the way, not yet fixed:
- The lint times a set's cues only in the `[reps]` marker's own paragraph; cues in the next paragraphs go untimed.
- `summarize.py`'s story check reads only the researcher's notes, not the top-up's, so a top-up story's names show
  as not in the notes.

### 0.59.0 (2026-11-03): the host's length, stories from nowhere, the knowledge files

0.58.0 itself (a worktree of the tag) against this release's code, three runs each, from the brief to the price.

| | 0.58.0 | 0.59.0 |
|---|---|---|
| 15 minutes, median s (runs) | 149 (146, 149, 185) | 130 (123, 130, 248) |
| Fixes after the room, median | 2 | 0 (0, 0, 0) |
| Must-say lines kept | 51 of 54 | 41 of 41 |
| Host's script at the review, against plan | 17 to 24 percent long | 0.5 percent short to 11 percent long |
| A story rest, host's words against asked | 1.23 (its coaching 1.65) | 1.06 (its coaching 1.00) |
| 30 minutes, median s (before the stop-sign, label, host-wording and short-rest fixes) | 252 (250, 252, 278) | 172 (142, 172, 222) |

On the way there:
- **Rests labelled with the next movement** ("Rest before single-arm floor press") made the rest that movement's
  segment, so the reason the other side rests couldn't be said there: five and six fixes after the room, and the
  host thinking up to 150 s. Back to plain `Rest`.
- **The coaching floor in full** left a session of thirty-second rests no story at all (three runs in twelve). A
  short rest now keeps a 40-word story.
- **The limit's stop signs** at the healthy side's set were cut by the review to pass the build; the build now lets
  them through, in the brief's forms.
- **Still open:** the host thinks 130 to 150 s in about one run in three (usually 30 to 60), and the trainer swings
  from 28 to 86 s.

### 0.58.0 (2026-11-02 and 11-03): the five experiments

The 15-minute request, three runs a configuration, from the brief to the price.

| Configuration | Median s | Kept? |
|---|---|---|
| 0.57.0 as it was (two sets of three) | 234 and 239 | |
| A: a clean skeleton goes straight to the writers | room reached in 13 s rather than 17 | Yes |
| B: code checks the must-say lines, so the review can be skipped | 223; the review was never skipped | No |
| C: the build reuses the room's clean lint | under a second here, about 5 s on Fly | Yes |
| D: a story told before gives way to a spare | never needed in the timed runs | Yes, on reasoning |
| E: the host writes in two halves at once | 236; the slower half sets the pace | No |
| The researcher at LOW | 185; research 17 to 27 s rather than 78 to 160 | Yes |
| The host at LOW | 203; scripts 12 percent long, with silences | No |
| All kept (A, C, D, research at LOW) | 184 | |

Found along the way, and fixed in 0.58.0:
- Two limits on opposite sides could never pass the build: the opening check read one limit's line as the other's
  care on the wrong side.
- The opening check refused the brief's own opening line beside the healthy-side movement.
- A skeleton's empty welcome failed the opening check, so a skeleton under a one-sided limit never linted clean.

Found and left for 0.59.0 (above):
- The host wrote long: first sets and the coaching around a rest's story ran 30 to 70 percent over what it was asked
  for, so scripts reached the review 6 to 14 percent long.
- A rest the agent labelled with a topic got a story made up from the label when the researcher brought none.
- The trainer became the slowest writer, at 60 to 104 s.
- The skeleton's seconds took the agent up to four tries to add up.
