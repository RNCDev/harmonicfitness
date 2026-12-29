---
name: workout
description: Build a narrated workout script and MP3. Use whenever the user asks for a workout, session, or audio training in any words ("I'd like a workout", "build me a 25 minute workout", "hotel workout, just go").
---

# Workout: request to MP3

The check-in is the only time the user is needed: they answer it in the first minute and step away, and research, design, script, render and the copy to their delivery folder all run unattended. `./harmonicfitness brief` supplies the ingredients; you design the session and write it.

Rules that always hold:
- Every movement in the script, warm-up and cool-down included, comes from the brief's safe menu; nothing from memory. The build checks the draft's `movements:` line and its text against the menu and stops on anything else.
- A red flag (`./harmonicfitness get limits` lists them) stops the session: say so in chat and suggest a clinician.
- `me/health.md` is edited only at the check-in, which asks the user's permission.
- After the check-in, don't ask anything (except step 2's coach question when the coach can't speak here, and step 3's one equipment question) or wait on the user. Take the defaults, run commands exactly as written (no leading `cd`, no absolute paths; they're allow-listed), and write only inside `me/`.

<!-- web: skip -->
## 1. Read just enough to ask (one message, in parallel)

<!-- web: skip -->
First, on its own: `./harmonicfitness sync --if-linked`. On a computer linked to the web app it brings in what changed there (another computer's workout, a limit added on the web), so the check-in reads today's health and log; elsewhere it does nothing and says nothing. A line it prints (it couldn't reach the web app) is said once, and the workout goes on. A health.md it reports waiting is settled at the check-in, before the brief.
<!-- web: end -->

This step reads only what the check-in's questions need.
- `date "+%Y-%m-%d %A %H:%M"`: morning previews the day, evening recaps.
- `./harmonicfitness check`: a `me/health.md` issue (a malformed `[[limits]]` row applies no limit; a prose injury with no row gets no rule) is fixed at the check-in, then checked again. Notes are fine; with no experience level the default is novice until set, so offer to set it.
- `./harmonicfitness content plan`: the content plan (topics due, a serial or not, the stock).
- `./harmonicfitness get limits`: loosening signs; red flags.
- `./harmonicfitness get coach`: who's coaching (the coach used last, else their own web coach, else a stand-in that works here); the check-in's Coach question offers them first. Exit 1 (that coach is archived): ask the Coach question with `./harmonicfitness coaches`' list.
- Read `me/profile.md`, `me/training.md`, `me/health.md` and `me/log.md` (not `me/content.md`: research reads that). No `me/profile.md` means this copy isn't set up: run the `setup` skill. On Claude Code on the web (`./harmonicfitness doctor` says so), only web coaches speak and the MP3 arrives as a web copy (step 7). A tool that says the context folder is in an older format: run `./harmonicfitness migrate`, then rerun; one from before 0.12.0 can't be brought up, and the tool's message says how to start again from the template.

Feeds, knowledge files and the brief come after the check-in.
<!-- web: end -->

## 2. Check-in, with research launched first (one message)

<!-- web: skip -->
1. **Research**, in the background, from the templates in `research.md` beside this file: today's research always (it runs the feeds and the plan itself); the video agent when it says. The stock agent waits for step 6.
<!-- web: end -->
2. **Check-in** (AskUserQuestion): up to four questions, only about what the request doesn't settle, in this order (past four, drop Coach, then Length):

| Slot | Settled by | Options when asked |
|---|---|---|
| Limits | "ankle feels better", "my legs are sore" | "Anything sore or off today?", one multi-select: an option per health.md limit worded "<area>: same / better / worse", "Sore somewhere else (say where)" when there's room, and "Nothing new" (Recommended). Without limits, just the last two. |
| Goal | "strength", "bike intervals", "mobility", "balance" | Strength (Recommended), General fitness, Conditioning, Mobility and breathing; targeted work, skill and balance (steadiness and falls) through Other |
| Length | "25 minute", "quick" (15) | 25 min (Recommended, training.md's default), 15, 30, 45 |
| Kit | "hotel", a kit's name | training.md's `[[kits]]`, the first Recommended; a preset (bodyweight, hotel-room, hotel-gym, full-gym) through Other |
| Coach | a coach's name, "another coach", "a new coach" | Asked whenever there's room: the coach used last (`./harmonicfitness get coach`, Recommended) and the others `./harmonicfitness coaches` lists (all when `get coach` stopped on an archived coach). Name each as the listener does, never by service. Last, with a voice key set: "A new coach of your own" (the `coach` skill's quick coach first) |

- "Just go" means ask nothing: profile defaults, normal readiness (unless feedback says otherwise), limits unchanged, assumptions in one line.
- Never ask how they're coming in today. When they say ("slept badly", "feeling strong", "last one was too easy"), it changes the plan by the brief's Readiness rule (`knowledge/programming.md`); otherwise readiness is normal. Soreness from training isn't a limit: that muscle group goes lighter today. Pain in a joint is: `--limit <area>=delicate` for today. Feedback on the last workout ("too long"): `./harmonicfitness workouts feedback 1 "<what they said>"`, then what it teaches: `./harmonicfitness interests add --source feedback` (its `--help`). Pain in feedback: ask at the check-in.
- A change for today only becomes `--limit area=level[:side]` (level `off-limits` or `delicate`). A lasting change, or a new problem, goes into `me/health.md` (a `[[limits]]` row, the prose, the clinician rules); an injury outside the catalog's areas is written "- Unlisted: <what>", with an `Avoid: <movements, kinds or flags>` line under `## Clinician rules`. Only the listener's report loosens a limit, by its `get limits` sign ("mostly" means not yet); clearing one adds `cleared = <YYYY-MM-DD>` to its row.
- **health.md waiting after a sync** (`check`, the brief or the build says "health.md changed on this computer and on the web app"): show the listener what differs between `me/health.md` and the web app's copy the message names (the limits, in plain words), ask which hold, write `me/health.md` to that with their permission, then run `./harmonicfitness sync --settled-health`. No brief until then.
- Lasting changes: kits, likes and dislikes in `me/training.md`; topics (lines under `## Topics`) and taste in `me/content.md`.
- **Photos of the kit** settle the Kit slot: the `setup` skill's Kits from photos (its readback is the Kit question).

<!-- web: skip -->
**Can the coach speak here?** Once it's answered, run `./harmonicfitness get route --coach "<coach>"`. It prints `local` or the web coach's service: go on. Exit 1, "is a local coach, and local voices don't run here": offer, in one AskUserQuestion, the web coaches that can speak here (pass one with `--coach`), then "A new coach of your own" (the `coach` skill); with no key, adding one (the `setup` skill's Keys). Exit 4 (from `get coach` or `get route`): a key holds a stray character; `./harmonicfitness keys` names which, the listener re-pastes it (`./harmonicfitness keys open`), then rerun. Exit 64 means a web coach's service has no key here (the message says how to add one): offer, in one AskUserQuestion, the coaches that can speak here (`./harmonicfitness coaches`: a web coach whose service `./harmonicfitness keys` shows set, or a local coach where local voices run), or adding the key (the `setup` skill's Keys). A coach marked "(made the first time it's used)" is a stand-in with no voice yet: say in a line, before the build, that the build first designs its voice and saves it in their account (about $0.01 on Fish Audio or Gemini; Inworld doesn't publish its design cost; on ElevenLabs it takes one of the account's voice slots).

**The privacy line, before the first web build.** When the route is a web service, `./harmonicfitness get web-builds` counts the builds that sent a script to one. At 0, say the privacy line (the `setup` skill's Audio) in the plan message before the build, for any web coach, a stand-in or their own.

If research was launched before the length was known, SendMessage it the length. Then run `./harmonicfitness content plan --minutes <N>`, and, if `me/workouts/research/daily/<date>-feeds.md` isn't there yet, `./harmonicfitness feeds`: the coach's page takes the weather from it. (The rest of that sheet is outside text, left to research.)
<!-- web: end -->

## 3. Brief

```
./harmonicfitness brief --goal <goal> --minutes <N> (--kit "<kit>" | --preset <preset> | --equipment <ids>) --coach "<coach>" [--limit area=level[:side]]... [--avoid <movements-kinds-or-flags>] [--target <patterns-or-muscles>] --save me/workouts/<stem>/<stem>.draft.txt
```

Each workout has its own folder, named for the draft's stem, `<YYYY-MM-DD>-<goal>-<minutes>` (such as `2026-10-25-strength-25`). If that folder exists from an earlier workout today, add `-2` (then `-3`), so its menu isn't replaced.

- It applies health.md's limits and the clinician's `Avoid:` lines itself; `--avoid` is for anything else to leave out today: a whole kind by its plural ("no squats" or "swap the squats" is `--avoid squats`, every kind of squat), one movement by its id. `--target` focuses a targeted session; the level comes from the profile. `--coach` is the check-in's coach, so the brief quotes how they talk and their pace.
- `--save` writes the brief and the menu beside the draft's path; the build needs that menu.
<!-- web: skip -->
- Add `--quiet` here: the page you plan from comes in step 4, with fewer movements on it.
<!-- web: end -->
- Exit 1: a `[[limits]]` row can't be read; run `./harmonicfitness check`, fix the row, rerun. Exit 64: a flag was wrong.
- When it lists "Would open up" equipment, ask once whether one is on hand. Unanswered means no; yes means rerun the same command with `--add <item>` (the kit stays, so its weights still print).

## 4. Design, and post the plan

**Make each workout different from the last ones.** Use the full depth of the menu, not just the best-known exercises. Before choosing, note the movements of the last four logged sessions (the menu tags them "in the last session" or "in 2 of the last 4 sessions"). Leave them out of today's workout, warm-up and cool-down included, and choose untagged ones that train the same thing. Repeat one only if:
- the listener asked for it, in today's request or in feedback on a past workout;
- it's one of at most two main lifts kept from the last two sessions so they can progress; or
- the menu has no other suitable choice.

A positive rating means they liked the workout, not that they want the same exercises again.

Design the session from the brief: a format (one it lists, or a mix that keeps to the doses), the movements, their order, the doses (within the guide's ranges, progressing from the last loads, with only the weights on hand), adding up to the request. Fit the listener: their level, likes, the week so far, the latest feedback, and how often they'd have to get up and down. A limit on one area doesn't lower the level for the rest of the body. Apply today's readiness from the check-in. Post a short plan table (block, movements, dose, seconds), the format's name, the equipment, and one line on any major muscle group left out and why; don't wait for approval.

<!-- web: skip -->
You choose the training; code deals the menu, checks the plan and keeps the clock, the same way it does on the web app:
1. `./harmonicfitness plan "<draft>" --asked "<what they asked for, in their words, with the check-in's answers>"` prints the page to plan from: how to plan, today's movements (a few of each kind, dealt afresh, and all they named or like), the programming guide and the shape of the plan's file. Plan from that page alone. When they're changing the session at that draft rather than asking for a new one, add `--changing`.
2. Write the plan to `me/workouts/<stem>/<stem>.plan.json`, then `./harmonicfitness plan "<draft>" --check "<that file>"`. Exit 1 says what to change: change that and check again. It sends a plan back for a weight they don't own, a movement not on the page, one too like the last few sessions, a full body with a part missing, too little work, or the wrong length. `--keep` takes it past the likeness and the amount of work only, for someone tired or sore, or where the change would break what they asked for.
3. Once it's laid out, read it against what they asked for, as it says, and post the plan table from the blocks it prints.
<!-- web: end -->

## 5. Write

The script is `me/workouts/<stem>/<stem>.draft.txt`. `knowledge/script.md` holds the one hard rule (safety) and the aims; `knowledge/tts-rules.md` the draft's format and what a voice can read; `./harmonicfitness movements --about <ids, comma separated>` any movement's coaching notes.

<!-- web: skip -->
Code says go, rest, switch, the counts and the time left, and places every quiet. You are the host: you write only what the coach says, from one page that already holds what you need from all three.
1. **When research reports,** `./harmonicfitness host "<draft>" --coach "<coach>" --asked "<their words>" --material "me/workouts/research/daily/<date>.material.json"` (a video's file too, as a second `--material`, given first) prints the page: how to host, the listener, the movements' notes, the stories, and the running order with how much to write for each block. An agent still searching once the plan is posted: SendMessage it to write what it has verified. With no material, leave `--material` out: no stories, and never one from memory.
2. **Write every block's words** to `me/workouts/<stem>/<stem>.words.md`, in the form the page ends with, in one go and as one person talking. Write to each block's length.
3. `./harmonicfitness host "<draft>" --coach "<coach>" --words "<that file>"` puts them into the draft, and prints the lines to log for the stories told (step 7).
4. **Check:** `./harmonicfitness build "<draft>" "<name>" --lint-only --coach "<coach>" --names --join`. Code mends what it can by itself. Where it says a block has more quiet than suits it, or a sentence was said in an earlier workout, change that block in the words' file, put it in again, and check once more. A warning is advice, not a stop: one round is enough.
<!-- web: end -->

## 6. Build

```
./harmonicfitness build "me/workouts/<stem>/<stem>.draft.txt" "Workout <YYYY-MM-DD> <Focus> <N> min" --coach "<coach>" --names --join
```

`--join` has a lone one-sentence paragraph spoken with the paragraph beside it, across a plain paragraph break only, since a local coach reads one alone too fast; it changes no word and rewrites the draft. `--names` says a movement's name in full where a short one could be taken for another.

<!-- web: skip -->
Run it with `run_in_background: true`, always with the coach. **While it renders:** when the plan has a Restock section, launch the stock agent (`research.md`) in the background.
<!-- web: end -->

By exit code:
- 1: a lint or menu issue, or a line that lost a cue word in every take (reword it); a menu from another day or from before `me/health.md` changed (rerun the brief with `--save`, then check the plan again); or a web script over `cloud_max_chars` (shorten it, or tell the listener). Then rerun.
- 2: over five percent off plan, but the MP3 is made: hand it over as it is. Don't rebuild.
<!-- web: skip -->
- 3: a local coach not measured on this route: run the smoke test the message names.
<!-- web: end -->
- 4 (a voice service refused the key, payment or quota) or 70 (an engine bug, never the draft's): tell the listener in a line what it said, and stop.
- 64: the command was wrong; or a web coach can't speak here: offer the coaches that can, as in step 2.

<!-- web: skip -->
A web build prints its cost before sending. A warning that a segment "holds N s of silence as rendered" isn't a stop: mention it when delivering. The MP3 goes to the profile's `deliver_to` folder (`<name>.build.json` says where); on Claude Code on the web the build makes the web copy (`<name>.player.html`, `<name>.web-1.mp3`...) in the workout's folder.
<!-- web: end -->

## 7. Deliver, log, back up

<!-- web: skip -->
- Chat: the plan table, equipment, coach, route, runtime, the path to `me/workouts/<stem>/<name>.txt`, and where the MP3 went. Send the MP3 with SendUserFile (`status: "proactive"`) if available; else, if it stayed here, `./harmonicfitness show "<the MP3>"` opens its folder.
- **On Claude Code on the web:** publish the player page with the Artifact tool, as made: `file_path` the `.player.html`, `files` mapping each part's file name to its path, `icon` "audio", a description naming the workout. Give the listener the link: they open it on their phone and press play. Without the Artifact tool, the parts reach their private repo with the backup below; send the first with SendUserFile if available. A one-time session (doctor says the folder isn't kept) says so once.
<!-- web: end -->
- Log it with one command, never by hand:
  ```
  ./harmonicfitness log-session --draft "<draft>" --coach "<coach>" --format "<method name>" --topics "<topics>" --loads "<movement> = <load and tempo>; <movement> = <load and tempo>"
  ```
  The draft gives the movements (its `movements:` line) and its menu the date, length and kit; it must be built as it stands, and is logged once. Topics start with the serial, `serial: video, <channel>, <title>` (plus `, part <n> of <total>` for a series) or `serial: news, <story>`. The log line's `format: <method name>` is the method you chose (one of `knowledge/sessions.toml`'s, the closest for a mix), so the next session rotates away from it. Loads give each loaded or timed movement its weight and tempo in words. No `|`, no injury details; if it refuses a field, fix it and rerun.
- Record every researched item told, one `--item` each: `./harmonicfitness content log --date <YYYY-MM-DD> --draft "<draft>" --item "<topic> | <format> | <title> | <source> | <stock slug> | | <who> | <what happened> | <when>"` (source and slug may be empty; who: the full names it's about, parted by `;`, a person before a team; what happened: one sentence with its outcome, so the same story is known when it turns up again; the topic as the plan names it, or `-`; the format's id). A refused `--item` exits 64 naming why. On a computer, `host --words` printed these lines ready to use.
- Threads: `./harmonicfitness content thread --date <YYYY-MM-DD> --draft "<draft>" --close <id>` for each one the script brought back, and `--open "<topic> | <kind> | <what>"` for anything left for next time (kind serial, quiz, follow-up, take or promise).
- A redo that replaces a workout already logged: first `./harmonicfitness workouts delete <its number> --files`, so its stories and threads come back. "Delete that workout" too.
- After a video series part, `./harmonicfitness youtube done <id>`.
- Feedback (too long, a topic they loved): `./harmonicfitness workouts feedback 1 "<what they said>"`.
<!-- web: skip -->
- Then `./harmonicfitness sync --if-linked`, which sends the workout, its log line and its MP3 to the web app and the listener's other computers (nothing on a computer that isn't linked).
- Last, `./harmonicfitness backup -m "Workout <YYYY-MM-DD> <Focus> <N> min"` (on the web it also carries the web copy's parts to the private repo). If it couldn't confirm the remote is private, ask once (AskUserQuestion) whether it is, and on yes rerun with `--unverified` (remembered on this computer). If `me/` isn't its own repo, or the push fails, say so in one line and don't retry; run it again after any later change to `me/`. On a computer that shares the repo with others and no web account, it first brings in and merges what they pushed; if it says health.md changed here and on another computer, nothing was pushed: settle it at the next check-in (as for a sync), then `./harmonicfitness backup --settled-health`.
<!-- web: end -->
