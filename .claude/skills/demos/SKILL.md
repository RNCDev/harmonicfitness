---
name: demos
description: Build, or re-make, the demo clips on the web app's home page (docs/demos/) - seven invented listeners, each a full workout written and linted, of which about two minutes are rendered on this computer by a stock local coach and stored on the Fly bucket. Use when the maintainer says "build the demos", "make the demo clips", "re-make the demos", "redo the jo demo" or "update the home page demos". Never for a listener's own workout.
---

# Demos: the home page's clips

Seven invented listeners, each with one ask in their own words, built by the engine as any listener's workout is. The whole workout is written and linted; only the two minutes the home page plays are rendered, on this computer, by a stock local coach. Nothing is billed and no key is needed. `docs/demos/index.html` is the plan, `docs/demos/demos.toml` the seven, and `./harmonicfitness demos` the command (its `--help`).

Rules for the whole run:
- **Every command for a demo listener goes through `./harmonicfitness demos run <slug> <command> ...`.** It points the engine at the demo's own folder, `docs/demos/listeners/<slug>/`. Never read, print or copy `me/.env`, and never set `HARMONICFITNESS_HOME` or `HARMONICFITNESS_KEYS` yourself.
- **Write only** in `docs/demos/` (and `web/client/src/demos.json`, through `demos web`); never in `me/`, which is the real listener's. Each demo listener's folder is `docs/demos/listeners/<slug>/`: its profile files, research, briefs, menus and drafts are committed with the plan; what the engine generates there (audio caches, logs, MP3s, build records) is git-ignored. The finished clips go to the Fly bucket (step 3).
- **No `log-session` and no `backup`** for a demo: its log stays empty, so a re-made demo never looks back on the last one. `content log` is fine.
- **Only the clip renders.** The full draft only ever runs with `--lint-only`.

## 1. The three coaches: stock local coaches

Each demo's coach (`coach` in `demos.toml`) is one of the ten stock local coaches in `coaches/`: Tina for the three limits (Jo, Ines, Frank), Chris for strength (Lena, Mo), Zoey for the beginner and the stories (Ben, Ravi). Each speaks with Phonon on this computer, with its own recorded counts and cues and a measured pace, so nothing is installed and nothing is sampled: `./harmonicfitness demos home <slug>` only says so. `./harmonicfitness doctor` shows the local voice ready. To try another coach, play its 45-second sample (`./harmonicfitness coaches sample-file "<coach>"`) and choose by ear, then lint every draft again with it: each voice has its own pace.

The ready-made workouts (`docs/demos/ready.toml`, `ready-*` slugs) are built the same way but keep ElevenLabs's stock voices, named by voice ID in `docs/demos/coaches/<name>.md`: for those, `demos home <slug>` installs the coach and holds it to `eleven_v4`, never `eleven_v4_turbo`, and their build is billed, so say what it will spend and wait for a yes first.

## 2. Each demo, in `order`

Follow the `workout` skill as that listener, with these differences:
- **The request is the demo's `ask`.** Ask no check-in: the answers are its `[demo.check_in]`.
- **Research** as the workout skill does it, for evergreen stories only. The format the clip names (`[demo.clip] story`) must be in the plan, for a topic of theirs.
- **Brief:** `./harmonicfitness demos run <slug> brief <its brief flags> --save docs/demos/listeners/<slug>/workouts/<stem>/<stem>.draft.txt`, the stem `<today>-demo-<slug>`. Re-making from an earlier draft, save today's brief beside that draft: the menu gate takes only today's menu.
- **Plan and write the whole workout** as the workout skill does (`demos run <slug> plan ...` and `demos run <slug> host ...`, its files beside the draft in `docs/demos/listeners/<slug>/`), with `writing_rules` from `demos.toml`. Arrange it so the segments `[demo.clip] segments` describes fall together, add up to about two minutes, and make sense heard alone. Under a one-sided limit (Jo, Frank), the clip starts at segment 1, the opening.
- **Lint the whole draft** until it's clean: `./harmonicfitness demos run <slug> build "<draft>" "Demo <slug>" --lint-only --coach "<coach>" --names --join`.
- **Cut the clip:** `./harmonicfitness demos excerpt "<draft>"` lists the segments, numbered. Then `./harmonicfitness demos excerpt "<draft>" --from <n> --to <m>` writes `<stem>-clip/<stem>-clip.draft.txt` with the menu beside it, and says if it runs outside ninety to a hundred and fifty seconds. Edit the words' file and put it in the full draft again, never the clip's, and cut again.
- **Lint the clip, then build it:** `./harmonicfitness demos run <slug> build "<clip draft>" "Demo <slug> v<version>" --coach "<coach>"`, first with `--lint-only`. The lint warns that the clip repeats sentences from its own full draft: expected, so pass over those. The first build measures the coach's pace in this folder, so lint the full draft again after it, and trim words where a segment now runs long. A take the check stops on (a cue word lost in every take) is reworded, as the build says.
- **Listen together.** Send the clip's MP3 (its `.build.json` says where it is). If it falls flat, rewrite those blocks in the words' file, put it in, lint, cut and build again: only changed paragraphs are rendered again.
- **Stage it:** `./harmonicfitness demos publish <slug> "<clip MP3>"` copies it to `docs/demos/clips/<slug>.mp3` (git-ignored).
- **Record it** in `demos.toml`: `from` and `to`, `moments` (two or three times inside the clip, with labels: by listening, or from the segment times in the build's log, `workouts/.logs/`) and `changed` (one line from the brief's limits, or empty).

## 3. Close

`./harmonicfitness demos upload` sends every staged clip to the bucket named in `demos.toml` (`bucket`) as `demos/v<version>/<slug>.mp3`, publicly readable, with `demos.json` (each demo's ask, coach, card and clip address) beside them. It needs the bucket's keys in the shell (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `BUCKET_NAME`: the app's Fly secrets, from Tigris's dashboard), never printed or written to a file in the repo. Fill in `built` (today) and `engine` (`VERSION`) in `demos.toml`; when re-making the set, raise `version` first. Then `./harmonicfitness demos web` writes `web/client/src/demos.json`, the sign-in page's copy (each demo's request, card and clip address), and refuses a `[demo.request]` the app couldn't write: its `type` from the app's list of workouts, its `place` in the app's words for one of the listener's kits ("at home" for a kit named home, "with my <kit> kit" otherwise, or a preset's words), its `when` "right now" or a time, and its `care` none, easy or off with a body chart area. `./harmonicfitness demos` shows every demo published.
