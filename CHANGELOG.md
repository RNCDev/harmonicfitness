# Changelog

All notable changes to HarmonicFitness (called sweatcast through 0.19.0). The format follows [Keep a Changelog](https://keepachangelog.com), and versions follow [Semantic Versioning](https://semver.org).

## [Unreleased]

## [0.127.0] - 2026-12-30

On the web app, a story is less likely to lose a sentence it depends on, the best of what was found is told, and one told before is caught more often. A small decision model (Jev, by TypeSafe, through OpenRouter) answers three narrow questions for about a fortieth of a cent a script; code decides what to do with the answers. A script costs what it did, about 8 cents.

### Changed
- **When a story runs over its time, the sentence taken out is the one it needs least.** Before, code went by where a sentence stood, and often took the one naming who the story was about: it broke 22 of 51 test passages chosen to have a harmless cut, against 8 now. In whole scripts the gain is smaller, since a block often has only one sentence long enough to help: over 24, about 5 stories still lose something they need, against 7. A sentence the story is lost without goes only when the smaller ones together don't make room.
- **The researcher brings up to five stories instead of three, from the same three searches,** and the best are told. A list with enough good ones is no longer sent back for the weak ones.
- **A story told before is checked by the same small model,** one pair at a time. Of 96 test pairs it missed 1 of 17 repeats and dropped no new story; the check before it, run three times, missed 2 to 4 and dropped up to 2. That check still runs when the new one doesn't answer.

### For forks
- Nothing to migrate. `HARMONICFITNESS_JUDGE=0` turns the decision model off; the site then works as before, but for the five stories. Its requests carry `data_collection: deny` and `zdr`, so they go only to a host that keeps nothing: the stories found and as told, the ones told before, and the subjects they asked to hear about, never their request itself, which can name an injury. A computer's workouts don't use it.

## [0.126.1] - 2026-12-29

### Fixed
- **The web app's story research makes at most three web searches a request, however the workout was planned.** When code planned the session it was already held to three. When the agent planned it, the limit was still eight, at about 0.7 cents a search.

## [0.126.0] - 2026-12-29

HarmonicFitness no longer keeps your folder on GitHub: a linked computer syncs with the web app before and after each workout, and that's the only way `me/` travels.

### Removed
- **`./harmonicfitness backup`,** and `merge-file`, the git merge driver it set up. The workout skill ends with `sync --if-linked`, and setup no longer offers a private repo.

### For forks
- **A `me/` that is its own git repo keeps its history,** and nothing here touches it, commits to it or pushes it any more. To keep computers in step, link each one: in the web app, Settings > Account > Computers, then say "link this computer".
- **If `backup` left a `health.md` waiting to be settled** and the computer isn't linked, make `me/health.md` right, then delete `me/web/health-conflict.json`.
- **On Claude Code on the web,** nothing written in a session is kept when it ends. Use your own computer or the web app.

## [0.125.0] - 2026-12-29

A sore rib now rules out what it should, and a workout made on a computer is planned and written by the same code, guides and checks as one made on the web app.

### Fixed
- **An off-limits rib leaves out pushing, pulling, twisting, lifting, hanging, carrying and lying on the sore side,** as its own rules always said. The catalog had rated few movements for ribs, so 184 that load them were still allowed: rows, presses, push-ups, carries, twists. 137 movements remain: legs, balance, easy mobility and breathing. With delicate ribs, 25 more are left out (fast arm work and heavy twists).
- **A weight handed to the resting side is caught.** With a limit on one side, "switch the weight to your left arm" or "pick it up with your left hand" could pass the check that already stopped "switch arms". The sentence is now taken out, on the web app and on a computer.
- A short item told in slightly different words ("Russian" for Russia) is logged as told, so it doesn't come back.

### Changed
- **A computer's workouts use the web app's process.** The plan is made from a few movements of each kind, dealt afresh each time, instead of the whole library. Code checks it (a weight not owned, a movement not offered, too like the last sessions, a part of a full body left out, too little work) and keeps the clock: go, rest, switch, counts and the time left are spoken on their second. The coach's words are then written once, from one page, with whole stories that have endings.
- The web app runs the same shared code, moved into the engine. Its workouts are made as before, but for the fixes above.

### Added
- `./harmonicfitness plan` and `./harmonicfitness host`, the two steps above, and `brief --quiet`, which saves the brief without printing it.

### For forks
- Nothing in `me/` to migrate, and drafts written before still build.
- `./harmonicfitness skeleton` now lays a plan out in blocks unless `HARMONICFITNESS_BLOCKS=0`. `build --follow` is refused for a block draft, so the workout skill no longer renders ahead.
- A fork's own catalog entries need rib answers that fit the stricter rule: `./harmonicfitness check` and the catalog's tests say which. `web/webapp/agent/find.md` is now `knowledge/find.md`.

## [0.124.0] - 2026-12-29

64 more movements, most of them for bodyweight and dumbbells, and a planner on the web app that uses the whole library instead of the same few lifts.

### Changed
- **The web app's plans differ from one another.** Over 30 separate plans for a full-body dumbbell or free-weight session (three invented listeners, no history), the goblet squat was in 25, and any two of one listener's plans shared 45 to 49 percent of their main movements. Now code deals each plan a few movements of each kind at random, keeping any the listener asked for by name or marked as liked, and up to two from recent sessions to progress. Over 30 more plans they share 6 to 21 percent (the most for a novice, whose menu is smallest), and use 62 different main movements where they used 27.
- **A full body trains all of it:** a squat or lunge, a hinge, a push, a pull and trunk work. Code sends back a plan that leaves one out when the menu has it.
- **A main movement in two of the last four sessions rests,** where another trains the same thing and the listener didn't ask for it. A workout built on a computer reads the same rule in its brief.

### Added
- **64 movements** (346 to 410), where bodyweight and dumbbells had the fewest. With dumbbells, a mat, a chair and a towel, rotation goes from 1 to 13, vertical push from 5 to 11, horizontal pull from 9 to 15, horizontal push from 12 to 20, carries from 4 to 9 and arms from 13 to 19. Vertical pull gains only one: there are few honest ones without a bar.
  - Rotation: seated and standing torso rotations, a dumbbell woodchop and its half-kneeling lift, a half get-up, a Russian twist and others.
  - Pushes: a push-up from the knees, which the catalog had only with handles, five harder push-ups, a push press, a see-saw press, a Z press.
  - Pulls: gorilla, dead-stop, rear-delt and bird dog rows, and two towel holds that need no weight.
  - Carries on the spot, for a small room: suitcase, farmer, goblet and overhead marches.
  - Legs, hips and arms: suitcase, front and skater squats, a curtsy lunge, bridges and reverse planks, four curls, a side-lying external rotation.
- Existing movements they connect to gained easier and harder links to them; nothing else about the older movements changed.
- Their safety answers are worked out from their joint ratings, none by hand. The sources, and what was left out, are in `knowledge/research/2026-12-29-movement-library-3.md`: exercise libraries and trainers' pages rather than trials.

### Fixed
- The web app's planner read the menu in the catalog's order, so the movements recent sessions hadn't used no longer came first (since 0.118.0).

### For forks
- Nothing to migrate. The saved menu's movements now also carry `patterns` and `used`. A fork's own catalog entries must not take the new names or aliases (the catalog's check says which).

## [0.123.1] - 2026-12-27

### Changed
- **The web app fits a phone better.** In Settings, the tabs are one row that slides sideways, and each pack of minutes is one short row, so all three show at once. The first screen's text is closer together.
- **The header's buttons are no longer squeezed on a phone or a tablet.** In a conversation on a phone, New workout is a plus and the short H mark stands in for the name.

### Fixed
- On a narrow screen, a line of your request no longer starts with a comma, and a long limitation that wraps starts at the left.
- On the Coaches page on a phone, "Your coach" no longer runs into the name below it.
- With reduced motion turned on, the request's words show at once.

## [0.123.0] - 2026-12-27

### Changed
- **Buttons, boxes and cards on the web app are easier to see.** Their outlines are lighter, and so is the ring around whatever the keyboard is on.
- **A question before something is deleted or turned off says what will happen, above its buttons.** Revoking a computer, for example, now says its key stops working at once.
- **The page a sign-in link opens is in the site's colours,** and a link that has expired says how to get another, with a button to the site.
- **The first page loads faster:** Logs, Coaches and Admin load when you open them.
- The arrow keys now move along the cards you choose from, such as your level; Space or Enter chooses one.

### Fixed
- **Pressing Record, Schedule or Cancel shows that it's starting,** on the card itself, until the server answers. A second press does nothing.
- **A keyboard or screen reader keeps its place.** A button that was waiting on the server lost it, and so did the message box after you sent a message.
- **The sign-in page says when it can't reach the site** and offers to try again.
- A screen reader no longer reads out a turn's running clock.

### For forks
- Nothing in `me/` needs changing. The rest matters only if you've changed the web client (`web/client/`).
- `styles/phone.css` is gone: each part's phone rules are at its own foot, and the shared pieces have parts of their own (`styles/ui-*.css`, `styles/motion.css`), listed in order in `theme.css`.
- `Button` has the variants `close` and `card`, and no `icon`. A busy button is `aria-disabled`, not `disabled`, so a style or test that looks for `:disabled` misses it.
- Small print is `<Note>`, in place of `.hint`, `.cx-s` and each page's own note class. Controls take their outline from `--border-control`. `--lead-wash`, `--current-wash`, `--mark-left` and `--badge` are gone.
- The server's shapes are in `lib/apiTypes.ts` (still exported by `lib/api.ts`), `useJob` and `waitForJob` are in `lib/useJob.ts`, and `lib/breakpoints.ts` is gone.

## [0.122.0] - 2026-12-27

### Changed
- **The web app's Coaches page is now the coaches' names, written large.** Two lines of names fill the page. Tap a name to hear that coach: its letters fill with their voice as they speak, and a line under the name shows how far along the sample is. Tap it again to pause. Your own coach's name is filled in. How the coach talks, the player and the button that makes them your coach sit under the names.

### Fixed
- **A new workout under a deleted workout's name is charged as a new one.** The web app gives one free second recording of a script you've already paid for, and knew the script by its workout's name. After you deleted a workout, the next one given the same name recorded free. Deleting a workout, on the Logs page or by a sync, now ends that.
- **The site's cost check no longer reports rounding.** `python -m webapp.costaudit check` listed workouts whose items and total differed by a millionth or two of a dollar, because each item is stored rounded. It now allows for that and still reports a real difference.

### For forks
- Nothing to migrate. If you remake a site coach's sample, run `tools/coachmaker/levels.py` after `upload_samples.py`: it measures how loud each sample is into `web/webapp/levels.json`, which the Coaches page fills the letters by. A sample it hasn't measured still plays, and its name fills plainly.
- `coaches list --json` now gives a local coach's `gender` (`"f"` or `"m"`, from its persona), where it was null.

## [0.121.1] - 2026-12-27

### Fixed
- **A web app page left open names the voice the coaches speak with now.** It kept the old name until it was reloaded; it now checks each time you come back to it.

## [0.121.0] - 2026-12-27

### Added
- **Two new coaches, ten in all.** Coach Paige is cheerful and lively; Coach Ollie is bright and quick, with a dry sense of humor. On your own computer they speak with the voices Jess and Jake had.

### Changed
- **The web app's coaches have new voices,** from HeyGen, chosen by ear. Zoey and Ollie are English there; the others are American. The Coaches page plays each one. A 30-minute workout costs the site about 8 cents to speak, up from about 3.
- **If HeyGen can't record a workout, Qwen's voices do,** the whole workout over, so it never changes voice partway. It takes no more of your minutes.
- Before your first recording in these voices, the page says where your script goes: to HeyGen through OpenRouter, or to Alibaba Cloud when HeyGen isn't answering. Requests go only to services that say they don't train on them.

### For forks
- `HARMONICFITNESS_SITE_VOICE` now takes `heygen`, `qwen` or `phonon`, and `fly.toml` sets `heygen`. A Fly secret of that name wins: remove one you set before, or keep it to stay on that voice.
- A coach's `[site]` table is now one table a voice, `[site.heygen]` and `[site.qwen]`, and `site_voice` in `coaches/roster.toml` is now `heygen` and `qwen`. `site_samples` in `coaches/samples.json` is listed by voice. Nothing in `me/` needs changing.

## [0.120.0] - 2026-12-27

### Changed
- **The web app knows a story by who it's about, what happened and when,** in place of the words it used. A story is skipped only when it's the same article, the same title, or the same happening: another story about the same person, team or place is new, and so is one the check is unsure of. Stories you've already heard are filled in over your next few workouts.
- **Gemini Helium writes the web app's scripts,** for less than half of what Claude Sonnet cost, with instructions to talk the way people talk, and code says "we are" as "we're" where it doesn't. Sonnet steps in when it doesn't answer.
- **The research no longer brings the same kind of story over and over:** no two of one shape in a session, and a team you follow means that team.

### Fixed
- **A story keeps its opening line** (web app). When a short rest was too full, the line that named the person could be cut and the story went on about "she".
- **A short item cut from a script is no longer recorded as told,** so it can come up another day.

### Added
- `./harmonicfitness content log --item` takes three more optional fields: who, what happened and when.

### For forks
- To keep Claude Sonnet as the writer, set `HARMONICFITNESS_WRITER=sonnet`. Nothing in `me/` needs changing.

## [0.119.1] - 2026-12-27

### Fixed
- **A new show at a venue you've heard about before is no longer dropped as a repeat** (web app). What's-on items are now compared by who or what is on, never by the venue or the calendar page they were found on. The same act told in the last few days is still skipped.

## [0.119.0] - 2026-12-27

On the web app, workouts hold more work and better company, and Claude Sonnet writes them. The first workout on 0.118.0 had 11 minutes of main work in 25, no story for eight minutes, and "smooth" eighteen times.

### Changed
- **Claude Sonnet 5.6 writes the web app's scripts.** Gemini Helium writes with `HARMONICFITNESS_WRITER=helium`, and steps in when Sonnet doesn't answer. Four 25-minute trial scripts cost 15 to 18 cents each before the voice, against 9 cents for Helium's one on the site.
- **More of the session is main work.** Code measures the main sets apart from the warm-up and the stretches, and sends back a plan that holds too few. The trials had 12 to 12.5 minutes in 25.
- **Reps fill their set.** Where a timed set's reps would be done well before its time, code raises them by up to a third. Never for a beginner, or for a movement that touches a limit.
- **A story in the warm-up,** where the first would come after four minutes. The last one is told in the cool-down, in fewer pieces.
- **Stories worth retelling.** A contract, a trade or a round-up of reviews is sent back for a better one, and told last if none is found.
- The coach no longer pads with lines that fit any exercise, or reads your own words back to you.

### Fixed
- A script could lose every story when the researcher left out the line saying how each ended. It's now taken from the story itself.

### For forks
- To keep Gemini Helium as the writer, set `HARMONICFITNESS_WRITER=helium`. Nothing in `me/` changes.

## [0.118.0] - 2026-12-27

On the web app, code now runs the clock and the coach only talks: every go, rest, count and time check lands where it should, and scripts cost about half as much to write.

### Added
- **A new way to write a workout** on the web app (`docs/script-clock-design.md`). A script is a row of blocks of a fixed length. Code places every cue, countdown, side change and quiet moment, and the coach's words go between them. A rest is counted from "rest" to the next "go", with the set-up inside it.
- **The plan is made and checked by code's side** as soon as today's safe moves are known. A small model lists what you asked for and plans from a sorted menu. Code refuses a weight you don't own and a plan that moves you too little, and a second read checks it against your request.
- **More to listen to in the rests:** news, what's on near you and odd facts, with whole stories that always have their ending. What you ask to hear about is looked for first.
- **The coach remembers last time:** a movement you did before is set beside what you did then.
- **Coaching that suits your level.** Experienced listeners get the name, the weight, the reps and one cue, and move for more of the session.
- `web/dev.sh` starts the voice service too, so a workout can be recorded on your own computer.

- **Every movement now stores its own safety answer.** For each of the 13 body areas, sore or off limits, the catalog says yes, the healthy side only, or no, and the menu reads that. The answers were written from the old rules and give the same menus: 4,078 combinations of limits were compared. The tests refuse an answer looser than a movement's joint loads allow. `./harmonicfitness movements --limit knee=delicate:left` lists them.
- **"No squats" means every squat.** Movements carry the kinds a listener would call them (squat, lunge, push-up, plank and 14 more). `--avoid`, a clinician's `Avoid:` line and a dislike take a kind. Before, "squats" left out the air squat alone, and a box squat could take its place.
- **Movements say whether they can be the main work** of a strength or conditioning session. Overhead presses, and bike and rower intervals, now count.

### Changed
- The web app's scripts are planned and researched by Muse Ember 1.1 and written by Gemini Helium, all through OpenRouter. Claude Sonnet 5.6 can write instead (`HARMONICFITNESS_WRITER=sonnet`), and steps in when Helium doesn't answer. A 30-minute script came to 10 or 11 cents in three trial runs with Helium, and 20 in one with Sonnet.
- Writers' requests go only to hosts that don't keep or train on them.
- Safety is said once in the opening, in the coach's own words. Code adds any part of it the writer missed.
- Asking to change a workout ("swap the squats", "make it shorter") starts from the one you have.
- The check-in no longer asks how you're coming in today when your request already says.
- A countdown is spoken in one go, on a one-second beat, in place of separately recorded words.
- The saved menu holds each movement's labels and the weights on hand, so the web app's planner and writer no longer pick them out of the brief's text.
- A plan with an impossible number (a set of 30,000 seconds) is refused at once.
- The price of a script includes a tenth more characters, for lines a slower voice makes the recording say again.

### Removed
- The writing bench and its judges (`web/bench/`). They're in git at v0.117.3.

### For forks
- Nothing to migrate. Scripts written before this still record as they did.
- The movement catalog's format is 4 (`limits`, `kinds`, `main`). Movements of your own in `me/movements.toml` work as they are: with no `limits`, their joint loads decide, as before.
- An `Avoid:` line or a dislike that names a kind now leaves out more than it did: "Avoid: deadlift" is every deadlift. To leave out one movement only, name a more specific one, such as "romanian deadlift".
- The new writing is switched on in `fly.toml` (`HARMONICFITNESS_BLOCKS = "1"`). A Fly secret of the same name set to `0` goes back to the older writers' room.
- Workouts made on a computer with Claude Code or Codex are written as before.

## [0.117.3] - 2026-12-27

A movement you repeat or like keeps its injury notes on the web app.

### Fixed
- On the web app, a movement the menu marks as liked, or as used in a recent session, reaches the writers with its menu line again: its "light only" mark, the one side it may work, and its place in today's limits. The marked lines weren't read, so a repeated movement was written without them. The day's limits themselves, and the build's check of every movement against them, were never affected.

### For forks
- Nothing to migrate.

## [0.117.2] - 2026-12-26

The countdown into a set sounds like part of what the coach was saying.

### Changed
- With the web app's Qwen voice, "Three, two, one, go." is spoken in the same breath as the words before it. It was sent to the voice on its own, and sounded like another recording. The script, its pauses and every other line are sent as before, and a coach on a listener's own computer sounds the same.
- Coaches give effort as "an eight out of ten", never "an eight" alone, which Coach Mike's web voice said as "innate".

### For forks
- Nothing to migrate.

## [0.117.1] - 2026-12-26

New games are told as news again, and a plan a few seconds long is no longer planned twice.

### Changed
- A plan that still runs up to 15 seconds over the request once code has settled it (at most one percent of the request) is laid out and built as it is, where it was refused and planned again. On the web app those seconds never come out of the rests, and never cost a minute more.
- On the web app, the worker's log says how many seconds over or short a plan refused for its length was, before and after settling.

### Fixed
- On the web app, news of a new game is no longer dropped as a repeat of the last one. The repeat check matched any news told in the last three days by its words alone, so the Sixers' Christmas win counted as an older loss to Houston, and the researcher was paid to write another piece. The researcher now gives the day a news event happened, and an event later than the day an older story was told is a new story unless the two share nearly all their facts. The same article or the same title is still a repeat, and news with no day given is matched by its words as before.

### For forks
- Nothing to migrate.

## [0.117.0] - 2026-12-25

On the web app, scheduling a workout from the first screen no longer waits for the coach.

### Added
- **Pick a time on the first screen, press the button, and Schedule it appears at once,** under a line that repeats the plan and what the coach will go easy on. The page has already filled in every blank, so the site answers from those picks, with no background job and no model (`webapp/frompage.py`, `docs/schedule-from-page-design.md`). Schedule it, Cancel and changing the plan by typing work as before.
- The coach still takes the request whenever there may be something to ask: a new listener or a quick setup, no recording made on the site yet, a `health.md` with something wrong in it, or feedback from the last 14 days that mentions pain. Typed requests and workouts for right now always go to the coach.

### Changed
- **On the web app, scheduling a workout and starting one are quicker for a listener who records without asking.** Every turn loaded their kept voice clips first, up to 400 MB and 14 to 17 seconds on the site. Now they load beside the writing, once a recording is coming, and the recording waits until they're all there. A turn that only schedules a workout never loads them.
- A check-in for a later workout ends in code on the plan the agent gave with `schedule_workout`, saving a model request (about 2.5 seconds). The model still writes the closing for a new listener, or before their first script goes to the voice service.

### Fixed
- On the web app, `get web-builds` never counted a recording made on the site's own voice service, so every recording looked like a listener's first: the Record card said so each time, and the coach repeated where the script goes. On a computer the count is as it was, and leaves out builds the site made.
- The first screen no longer shows a limit that has been cleared in `health.md`.
- A limit on both sides reads "low back", not "both low back", in the first screen's sentence, and the body chart holds it as the least care for the day.

### For forks
- Nothing to migrate. `POST /api/conversations` takes an optional `picks`, and answers with `job_id` null and the `conversation` when it planned the workout itself.

## [0.116.0] - 2026-12-25

The ten stock coaches are now eight, and the web app can speak them with Qwen's voices.

### Added
- **The web app can speak through Qwen-Audio 3.1 TTS Flash** (Alibaba Cloud, on the site's OpenRouter key) in place of its Phonon voice service: `HARMONICFITNESS_SITE_VOICE=qwen`, off until set. Each coach stays the same person and has a Qwen voice of their own (`[site]` in their persona, `site_voice` in `coaches/roster.toml`; Russell's, Eric, is British). A coach on a listener's own computer is always Phonon.
- The Coaches page, the first screen and the Record card name the voice that is really speaking and where the script goes, so they say Qwen from the moment the setting does.

### Changed
- **Coach Jake and Coach Jess are retired,** on computers and on the web app. Eight local coaches remain: Amy, Zoey, Tina and Harper; Danny, Chris, Mike and Russell. The old names still work: Jake (and Theo) finds Coach Danny, and Jess (and Maya) finds Coach Amy. A listener's own coach called Jess or Jake is untouched.
- On the web app, a listener who had chosen one of them moves to the same match (migration 034, `hosted.RETIRED`).

### Fixed
- On the web app, a web voice service that's down, out of credit or refusing the key is told as an outage, never handed to the writer as a line to reword.
- OpenRouter's "in-flight requests" credit refusal is retried after about five seconds, not after the wait it asks for.

### For forks
- Nothing to do in `me/`: a log or a last coach naming a retired coach finds its match by name or folder name. Migration 034 runs when the site starts.

## [0.115.0] - 2026-12-25

On the web app's Logs page, a workout opens laid out by exercise, along the scrubber.

### Added
- **The scrubber shows the workout.** Its shape rises for each set and drops for each rest, with the exercise playing now named above it. Point anywhere along it to see what's there. The shape is drawn from the workout's plan, not from its sound.
- **The exercises are listed by part** (warm-up, main work, cool-down) in place of the pills, each with a mark for every set that fills as it plays, and the time it starts. Pick one to play from there. A workout whose recording is no longer kept shows the list without the player.
- A build records when each segment starts in the MP3 (`timeline` in `<name>.build.json`), and `./harmonicfitness workouts --json` gives each workout a `timeline`.

### Changed
- The feedback box is always open in a workout's card, under "How was it?", instead of behind a link.
- The script and MP3 downloads sit together at the foot of the card.

### Not done
- A workout made before this release has its times estimated from its script's planned seconds, so a jump can land a little early or late. One whose script was changed after it was built, or isn't kept, shows the plain player and its movements' names.

### For forks
- Nothing to migrate: drafts, coaches, commands, exit codes and `me/` are as they were. `audio.assemble` takes an optional `starts` list, and `AudioPlayer` an optional layout of its own (`children`).

## [0.114.0] - 2026-12-25

On the web app, the agent that plans a workout no longer carries web search, so its instructions can be read from the cache.

### Changed
- A workout conversation's agent has no web search of its own. It was already told to leave searching to the researcher, which keeps its search, so the stories are found as before. A conversation that sets a listener up, touches their topics or tells what they enjoyed keeps it, as does one that never asks for a workout.

### Fixed
- The agent's instructions are now cached in a workout conversation. 0.112.0 sent the cache mark, but OpenRouter ignores it on a Gemini request that carries web search, so the planner's first requests still paid full price.

### Measured
- The agent's own request (about 8,500 tokens, an invented listener) sent twice on OpenRouter, two runs each way. With web search: nothing cached on the first send, $0.0065, then $0.0019. Without it: nearly all cached on both, $0.0010, then $0.0006. That should save about a cent a workout.

### Not done
- Not yet measured on a real workout on the site.
- Asked in a workout conversation to look something up (a workout from an article, say), the agent can't.

### For forks
- Nothing to migrate: drafts, coaches, commands, exit codes and `me/` are as they were.
- `agent.planner_search` decides whether a turn's agent carries web search. A fork whose planner relies on it in a workout returns `native_tools(model)` there.

## [0.113.1] - 2026-12-25

The site's log says why a workout's plan was refused.

### Changed
- On the web app, a plan the engine won't lay out is logged with its reason: `plan refused: OffMenu`, `TooManySets`, `TooShort` or `TooLong`. A refused plan is planned again and paid for twice, and the log only said that it had failed. The message itself is never logged, since a movement off the menu can hint at a listener's injuries. The planner still reads it in full.

### For forks
- Nothing to migrate. `skeleton.Refused` has a subclass for each of those reasons, so code that catches `Refused` works as before.

## [0.113.0] - 2026-12-25

More variety from workout to workout. The planner had the rule deep in the brief, but nothing where it chooses the movements, and it kept coming back to the same well-known ones.

### Changed
- **The workout skill's design step opens with the rule, for the web app and a computer alike:** use the full depth of the menu, and leave out the movements of the last four logged sessions, warm-up and cool-down included. A movement comes back only when the listener asked for it (today or in feedback), when it's one of at most two main lifts kept from the last two sessions to progress, or when the menu has no other suitable choice. A positive rating isn't a request for the same movements.
- The web app's planning instructions point to that rule where the plan is made. `knowledge/programming.md` (Variety) and the brief's variety line say the same.

### Measured
- Chains of three workouts planned on the site's model, each logged before the next, two chains a side (before 0.112.0's changes were merged in): 5 of 71 movements repeated from the last four sessions, against 12 of 80 before; five of the six workouts repeated none, against one of six. On this release as it stands, three chains of two: none of 73. A small sample, one kit and thirty minutes.

### Not done
- It's an instruction, not a check: one of the first six workouts still reused five warm-up and cool-down movements.
- A deleted workout still leaves the log, so its movements count as unused.

## [0.112.0] - 2026-12-22

A workout's script costs the web app less to write: the agent's instructions are marked for the cache, and it plans once.

### Changed
- On the web app, the agent is told how many timed sets its plan needs for the stories (six for a thirty-minute session, from `knowledge/content.toml`). The skeleton's check already held the plan to that number, but the agent never saw it, so a plan with too few was sent back and paid for twice.

### Fixed
- The web agent's instructions are sent with their cache mark. They were made by functions, and pydantic-ai leaves the mark off a Gemini request with any instruction made that way, so every request paid full price for them. They now go to each run as one fixed string (`agent.instructions`), and the date and time open the listener's message instead (`agent.clock`).

### For forks
- Nothing to migrate: drafts, coaches, commands, exit codes and `me/` are as they were.
- `agent.AGENT` no longer carries its own instructions. Code that runs it directly passes `instructions=agent.instructions(deps)`, and opens the message with `agent.clock(deps)`, as `agent.run_turn` does.

## [0.111.3] - 2026-12-22

A recording that stops on one line is mended there, not written again from the start.

### Changed
- On the web app, when a recording stops partway (a line lost its cue word in every take), the agent may only edit the segments the stop names, or that the checks after it name. A new brief, plan or script is refused for the rest of that turn. The clips already made are kept, so only the reworded line is spoken again. Before, the agent could plan and write the whole workout a second time: one 30-minute workout took eight minutes and $0.14 more for it.
- A build stopped by the take check names each line's segment (`#7 Goblet squat`), on the web app and on a computer.
- The site asks the voice service to load the coach again while a stopped recording's line is reworded, in case its machine has stopped since.
- The worker's log says which segments a fix may edit, never their words.

### Fixed
- The take check's advice for a lost cue suggested a cue alone in its own sentence and a countdown written out in words, which the lint can refuse. It now suggests a fuller sentence, and leaves a countdown as its `[count]` marker.
- After a Record press whose recording stopped, the mended script's new offer keeps the session's log and the stories told, so both are still logged once it's recorded.

### For forks
- `workouts.KINDS` and `workouts.KIND_LINE` moved to `webapp/engine.py`, beside the new `engine.split_kind`.

## [0.111.2] - 2026-12-21

The worker's loop, heartbeat and upkeep each have a module of their own.

### For forks
- `webapp/worker.py` is now only the loop: the lanes, their connections and the shutdown, with `python -m webapp.worker` starting it as before.
  - One job's run (`run_one`, `HANDLERS`) is `webapp/jobrun.py`. `worker` still re-exports `run_one` and `HANDLERS`.
  - The heartbeat is `webapp/heartbeat.py`: the `Heartbeat` class (was `_Heartbeat`), with `HEARTBEAT_EVERY`, `HEARTBEAT_TRIES`, `HEARTBEAT_RETRY_WAIT`, `DRAIN_SECONDS`, `STOP_POLL`, `CONNECT_TIMEOUT` and `JOIN_SLACK`.
  - The sweeps are `webapp/upkeep.py`: `upkeep.run`, and `upkeep.due`, which was `worker._sweep_due`.
- A fork's test that patches one of those settings on `worker` patches it on its new module instead. The code itself moved unchanged.

### Not done
- The throttles still live in the web process's memory, which only works with the one web machine `fly.toml` runs.

## [0.111.1] - 2026-12-21

Three things 0.111.0 left for later: the conversation's history in its own column, the old second copies of MP3s cleared, and the turn's long function split in three.

### For forks
- Migration 033 runs at start. It clears `media.body` wherever the MP3 is kept in chunks. A row from before 0.77.0, kept whole, keeps its body, since that's its only copy.
- `conversations.HISTORY_APART` is on: a save writes the model's history to `conversations.history` and leaves it out of the body. A row still in the old form is read as it is and moves over the next time it's saved. A fork that reads the sealed body directly for the history reads the column too, as `conversations._open` does.
- `handlers/turn.py`'s `_turn` is now `_prepare` (returns `TurnInputs`), `_run` (the model's turn) and `_persist` (what the turn leaves). Each piece moved as it was.

### Changed
- Opening the chat no longer decrypts the model's history, once a conversation has been saved since this release.
- The database no longer holds a second copy of each MP3 saved between 0.77.0 and 0.110.0. Autovacuum hands the space back for reuse.

### Not done
- The throttles still live in the web process's memory, which only works with the one web machine `fly.toml` runs.
- The worker's loop, heartbeat and upkeep are still one module, with no shared unit-of-work helper.

## [0.111.0] - 2026-12-21

The web server after a back-end audit: one refusal shape with a code on every refusal, the rules a route held moved into services, the worker split by job kind, an MP3 stored once, and log lines that follow one recording from the request to the voice.

### For forks
- Migrations 031 and 032 run at start. 031 adds `minute_ledger.released`, marks the holds already handed back, rebuilds `minute_ledger_open` on it and adds two time indexes (`jobs_user_kind_created`, `minute_ledger_kind_at`). 032 adds `conversations.history`, which stays empty for now (see Not done).
- Every refusal's body has a top-level `code` now, the status's when the route gave none. The codes and `error_body` live in `webapp/refusals.py`, and `api.py` re-exports them. A route raises `refusals.Refusal(status, words, code)`. A service raises `refusals.NotFound` (answered 404) or `QueueFull` (answered 429 `queue_full`), never an `HTTPException`. `web/client/src/lib/api.ts`'s `ErrorCode` lists every code, and `webtests/test_contract.py` holds the two in step.
- `webapp/edge.py` holds `Throttle`, `address`, `origin` and `secure`, out of `api.py` and `routes/state.py`. `routes/state.MAX_QUEUED` is now `jobs.MAX_QUEUED`, and every route that queues a job goes through `jobs.reserve_slot`.
- New services: `webapp/accounts.py` (the profile, sign-in's account, deleting an account, `forget`), `webapp/later.py` (scheduling a workout) and `minutes.apply_stripe_event`. A fork's own routes call them in place of the code they replace.
- The worker is `worker.py` (the loop), `handlers/brief.py`, `handlers/enrich.py` and `handlers/turn.py` (a module per job kind) and `jobctx.py` (`Ctx`, `JobFailed`, the stop words, the model and its costs). `worker.HANDLERS`, `worker.Ctx` and `worker.JobFailed` still work. A fork's own job kind is a module in `handlers/`, added to `HANDLERS`. The agent's pure text and clock functions are in `agent/drafttext.py`, and `agent.tools` re-exports them.
- `media.body` is written as null: an MP3 is kept only in `media_chunks`. Reading it is unchanged.
- The server's own log lines are JSON (uvicorn's access and start lines aren't), one object per line: `ts`, `level`, `svc` (web, worker or voice), `msg` (the line as it read before) and, when known, `req` and `job`. Every response carries `X-Request-ID`. The voice image sets `HARMONICFITNESS_ROLE=voice`. A fork that parses the old free-text lines reads `msg`.
- The engine prints a last stderr line `kind: <class>` when `HARMONICFITNESS_KINDS` is set; the web app sets it and reads that line, no longer the wording. `errors.NotFound` (a `UsageError`, exit 64, or 1 where it says) is a workout or script that isn't there.
- `POST /api/workouts/{ref}/feedback` answers with `queued` (false when the enrich queue is full). A failed job's `GET /api/jobs/{id}` no longer returns its `result`. The brief job route checks `minutes` (10 to 60), the goal and the preset against the engine's lists, and caps every text's length.

### Changed
- One cap on queued jobs, checked in one place (`jobs.reserve_slot`), where three routes counted three ways.
- An MP3 a computer syncs up is counted as it streams and refused at the limit, no longer held in memory first, and stored once (it had been stored twice: as a whole and in chunks).
- A minutes hold handed back is marked released, so the sweep of holds left by dead turns reads only open ones. The jobs list and the admin's minutes views read by time on an index.
- A conversation's saved history can live in a sealed column of its own: reading it works either way now, a save keeps the form it read, and the page's list of conversations no longer opens every history.
- Sign-in through Clerk keeps working when Clerk's key list can't be fetched. The keys already held are trusted for a day, and an unknown key is asked for once a minute, by one request at a time.
- Deleting an account checks the password with no transaction open, then deletes in one transaction with Clerk's own delete inside it. A sign-in in between is caught, and the account is never left half gone.
- A failed engine command reaches the page as `engine_failed` (502), and a workout that isn't there as a 404, read from the engine's kind line.
- `./harmonicfitness pull` and `sync` take any 2xx answer as success.

### Added
- `webtests/test_contract.py`: every code the server sends is one the client knows, and the sync routes keep their statuses, keys and response models.
- Request ids. A request's id is bound for its log lines and sent back, the request that queues a job logs both, the worker binds the job while it runs, and the engine hands the voice service `X-Request-ID: job-<id>`. One recording reads as one trail across the web process, the worker and the voice service. The voice service's lines, which went nowhere before, now print, and an error it didn't expect is answered `{"error": "internal"}` and logged by type and frames, never with a traceback holding a line it was given.

### Not done
- The conversation history's own column is written only once `conversations.HISTORY_APART` is switched on, a release from now. Turning it on now would leave the conversations a 0.110.0 worker still draining saves unreadable to it.
- The rows saved before this release still hold their second copy in `media.body`. Nothing has read it since 0.77.0, and a row expires on its own, but the space comes back sooner with `update media set body = null where chunk_bytes is not null` and a vacuum. That runs by hand at a quiet moment, not in a migration that every deploy waits on.
- The throttles stay in the web process's memory, so they hold for the one web machine `fly.toml` runs. A second web machine needs them in Postgres first (`edge.py` says so, and `accounts.forget` is the one place a listener's cached state is cleared).
- `_turn` is still one long function. Splitting it into prepare, run and persist steps, and giving the worker a unit-of-work helper, waits for a change that needs it. This release only moved the code.
- The 0.111.0 site hasn't yet been watched making a real recording end to end.

## [0.110.0] - 2026-12-21

The web client after a front-end audit: one look for a chosen or pressed control, forms that say what's wrong where it's wrong, text that follows the browser's font size, and outlines that stay in high contrast mode.

### For forks
- Type sizes and the large headline clamps in `tokens.css` are now `rem`, and line widths use the new measure tokens (`--measure-note`, `--measure-line`, `--measure`, `--measure-wide`, `--task`, `--pitch`). A fork's own CSS uses those tokens; `theme.test.ts` refuses a width over 20 em or rem written out.
- A chosen or pressed control is drawn in `primitives.css` alone, from the new roles `--on` (a pressed `.outlined` tile) and `--chosen` (a checked `role="radio"`); `theme.test.ts` refuses a pressed or checked `box-shadow` anywhere else. The Settings background picker is a radio group now, and coach tiles and demo chips are `variant="tile"`.
- `useChecked(refused?)` returns `{ tried, check, submit, reset }`: `submit(event, send)` runs `send` and, when a field is invalid, moves focus to the first one. A form checks its rules before it calls its action, and its submit button stays enabled. `Field`'s error is no longer `role="alert"`; it describes the field.
- `ApiError` takes a fifth argument, `written`; a 422 shows the server's own sentence only when it wrote one.
- `useResource` returns `pending`, and `Loadable` takes it: old content stays, faded (`.stale`), while it reloads. Write no `Loading` line of your own outside `App.tsx` (`layers.test.ts`).
- Settings mounts each section the first time it's opened (`lib/sections.ts`); `Account` no longer takes `open`. `CoachesPage` takes only `onClose` and reads the coaches from the start context. The admin page moved to `zones/admin/` in five files.

### Changed
- The pressed and chosen rings, once written five ways across five style sheets, are one rule each. Focus rings no longer round their corners.
- Every form says what's missing beside the field, and focus goes there: sign-in, the password form, naming a computer's key, feedback and deleting the account.
- The admin page fades what it shows while it reloads, shows "…" in its headline figures until their rows arrive, and its health box can be tried again after an error.
- In forced-colors (high contrast) mode, buttons, tiles, fields and switches keep an outline, and the pressed, checked and current tab are marked with the system highlight.
- `lib/cx.ts` joins class names for the shared pieces; the starter's picks are one reducer.

### Not done
- A `color-scheme` per theme and repainting the Sky background when the theme changes: there is still only one theme.

## [0.109.0] - 2026-12-20

The movement catalog grows from 299 to 346, filling the gaps a literature review found, and a session can now be a balance session.

### For forks
- Nothing to migrate. `knowledge/sessions.toml` has a seventh goal, `balance`, and a `balance` method; a fork with its own `brief.GOAL_DOSES` or `RULES_FOR` adds `balance` to them, and a fork's own catalog entries must not take the 47 new names or aliases (the catalog's check says which).

### Added
- 47 movements, every field filled (`knowledge/research/2026-12-20-movement-library-2.md` lists the sources opened; as before, the joint loads follow the catalog's own rules, rated up where unsure, and several of the coaching notes rest on clinical how-to pages rather than trials):
  - Balance and walking drills, after the Otago programme: heel-to-toe stance and walk, backward walk, sideways walking, heel and toe walks, figure-of-eight walk, single-leg clock reach. A wall or counter stays within reach in every setup.
  - Core: the McGill curl-up, bear plank, side plank hip dip, suitcase deadlift, pelvic tilt, long-lever plank, a calf raise hold, and four Pilates mat moves (the hundred, single-leg stretch, swimming, leg circles). Their coaching claims endurance and control, never a treatment for back pain.
  - Yoga, tai chi and joint mobility: downward dog, cobra stretch, warrior two, tree pose, a supported deep squat hold, a tai chi weight shift, couch and frog stretches, controlled hip circles, a band pass-through, wrist mobility.
  - Strength gaps: an eccentric push-up between the incline and full push-up, a decline push-up, a floor fly, a single-leg box squat (advanced), wrist curls both ways (an elbow limit screens them out today), a chin tuck and neck isometrics, and a pelvic floor squeeze.
  - Cardio and drills: a skater step with no hop and fast feet for small rooms, a standing cross crunch, A-skips, carioca and strides outdoors, and pogo hops. Cyclic sighing joins the breathing.
  - Easier and harder links run both ways between the new entries and the ones they sit beside. Names that ordinary coaching says ("long strides", "a pelvic tilt", "tandem stance" for the pad version) match nothing: the new entries are "running strides", "lying pelvic tilt" and "heel-to-toe stance".
- A balance goal (`brief --goal balance`; "falls", "stability" and "steadiness" read as it) with a `balance` method: timed stations alternating balance and walking drills with leg strength, each round a little harder, after the Cochrane falls review (balance and functional exercise cut falls by about a quarter). `programming.md` gains a Balance training rule: support always within reach, eyes open on a fixed point, and a clinician's word for someone just home from hospital. The workout skill and the site's agent know the word; the site's request picker doesn't offer it yet.

### Not added
- An isometric blood-pressure method (four two-minute wall sits) and Norwegian four-by-four intervals: both need doses past today's sixty-second limits, and four minutes of hard effort on short cues sits badly with the silence rule. A box drop landing and any bone-density claim for hopping, for a listener with no one watching.

## [0.108.7] - 2026-12-20

A coaching line that is one sentence alone is spoken with the line beside it, so it no longer comes out rushed.

### Changed
- Phonon reads a clip of one short sentence fast. Of 1,341 local takes, 15% of one-sentence clips ran under 85% of their predicted length, against 6.5% of clips of three sentences or more. Retakes don't help (every seed of a rushed line came out about as fast), and neither does a higher `slow`. Spoken after another sentence in the same clip, the same line comes out at an even pace, judged better by ear on Coach Mike and Coach Jake.
- `build --join` (`tools/rejoin.py`), after `--fill` and before the lint, joins each paragraph of one sentence to the paragraph before it (or, opening its segment, the one after), up to four sentences a clip and under `MAX_CLIP`. It joins only across a plain paragraph break: never next to a marker (`[hold]`, `[pause]`, a count or cue), into a `[reps]` set, across a story's edge, or in an unheld segment whose breaks take its spare time. No word changes. A segment the lint likes less joined goes back as written, and the report says how many were left alone. A web coach's draft is left as written.
- On in the site's writing step and build (`writers.JOIN`) and in the workout skill's lint and build lines. On the 2026-12-20 30-minute draft, one-sentence clips drop from 184 to 94; the rest sit beside a hold or count on purpose. A bench draft's predicted total moved from +0.4% to +0.1% of plan, with the same warnings, and a second pass leaves the draft unchanged.
- Joined lines render as new clips once, on the voice service too.

### Tests
- A join changes no word, never crosses a marker, a story or a counted set, and leaves a web coach's draft alone.

## [0.108.6] - 2026-12-20

Coach Jake and Coach Danny speak a little slower.

### Changed
- Jake and Danny were the fastest of the ten local coaches, at about 181 and 177 words a minute, where the others speak at 150 to 165. Their `[local] slow` is now 2.0, up from the others' 0.4 (`coaches/roster.toml`), chosen by ear. That's the most the voice service takes: the setting slows them less and less the higher it goes (Jake 186 words a minute at 0.4, 176 at 1.2 and 170 at 2.0, on 40 lines of a workout). Their paces were measured again (about 11% slower) and their 45-second samples remade and uploaded.
- Their clips render afresh once, since a coach's pace is part of every clip's cache key. Their recorded counts and cues are unchanged.

## [0.108.5] - 2026-12-20

The site records a workout's voice about twice as fast: a 30-minute workout's voice in about four and a half minutes instead of nine.

### Changed
- The voice service speaks a batch's clips two at a time, on two Phonon models, while two take checkers hear the takes spoken before (`voiceservice/app.py` `SPEAKERS`, `HEARERS`). Each clip still goes through `render.best_take` with the same seeds, cues, check and four takes, so only how many run at once changed. Phonon runs on one thread a stream (`RAYON_NUM_THREADS=1`). The voice machine is now a performance-4x with 8 GB (`fly.voice.toml`).
- Benched on Fly on the 2026-12-20 30-minute workout (245 clips, sent in the client's 13 batches): 267 s of voice-machine time against 530 s, with the same take check results (16 lines spoken again against 15 to 17, 9 kept unclear against 9 to 10, no missed cue). Of 40 clips compared, those spoken one at a time and five at once came out byte for byte the same.
- The cost estimates follow: `VOICE_USD_PER_SECOND` is twice the performance-2x price, and `VOICE_BUSY_SHARE` is 0.21. A recording's voice costs about the same; Fly's idle minutes before it stops the machine cost about a cent more.
- `engines.listener` takes an optional thread count. It isn't part of `verify.checker_id`, so cached verdicts stay valid.

### Tests
- A batch spoken several clips at once answers each line with its own take, in order; the voice service still loads its models once, a warm loads what a batch uses, and a client that leaves stops what hasn't started.

## [0.108.4] - 2026-12-20

A workout deleted on the Logs page takes its MP3 with it.

### Fixed
- Delete on the Logs page took the workout's files back but left the MP3 the site keeps. That MP3 still played in the conversation that made it, kept one of the listener's five places (`media.WORKOUTS`), and `./harmonicfitness sync` reported it as a workout with no build record. A delete now removes the MP3s of the builds it took back (`workouts.deleted_builds`, `media.forget_builds`), in the same transaction as the files, and the conversation shows that recording as no longer kept.

### Tests
- A deleted workout's MP3 goes with it, and another workout's stays.

## [0.108.3] - 2026-12-20

The take checker hears again on the site's voice machine, and on any x86 processor without VNNI.

### Fixed
- On an x86 processor with AVX2 and no VNNI, such as Fly's voice machine, onnxruntime's int8 matmul saturates, and the int8 checker (0.107.1) heard gibberish: "Strofstorm of." for a clean opening, and "It." for a recorded "eight". It failed 69 of the bench's 168 good takes at 80% word errors, so the site's first recording on it (2026-12-20) stopped three times on lines that were fine. The agent then rewrote them until they passed: $1.02 and 54 minutes for a 30-minute workout, against $0.22 and 12 the day before. The checker now loads with `session.x64quantprecision` (`voices.CHECK_SESSION`), which has it multiply exactly on x86. On the voice machine it then failed none of the 168 good takes and caught all 18 that dropped a cue word, at 0.74% word errors and about 5% slower; on Apple Silicon nothing changed (0.70%). Intel Macs and Windows x64 computers without VNNI had the same fault and get the same fix.
- A verdict's key (`verify.checker_id`) now holds the checker's quantization and session options, so the verdicts the faulty checker cached are heard again rather than trusted.

### Tests
- The take checker loads with its session options, and a verdict made without them is heard again.

## [0.108.2] - 2026-12-19

A feed's tracking parameters no longer hide its stories from the told check, and a feed listed twice is fetched once.

### Fixed
- A feed's links lose their tracking parameters (`utm_source` and the like, `feeds.web_link`). Any query string made a link name no article to the told check (`writers.article`), so a story told from a feed that tags its links (PhillyVoice, Vulture) could only be caught by its words; the check now also reads a link told with them as the same article.
- A feed listed twice in `[[feeds]]` (the same address, with or without https, "www." or a trailing slash) is fetched once, the first (`context.feed_sources`), where its items went to the researcher twice; `check` notes the repeat, and `topics add --feed` (`context.add_feed`) refuses an address already there in any of those forms.

## [0.108.1] - 2026-12-19

A Record press runs the approved build in code, with no model request, and starts recording at once.

### Changed
- On a Record press the site runs the build the offer approved (its draft, name and coach) itself (`agent.pressed_record`, `agent.record_in_code`), and writes the turn into the history as the agent would have: the listener's line, the build called and its result. The request it saves only repeated that command, reading the whole conversation again, cold minutes after the price (about two cents a workout, and seconds before the recording began). A recording that's logged then ends the turn in code, as 0.108.0 made it, so a Record press makes no model request at all; one that fails, or whose log is refused, goes to the model from the build's result, to explain or fix. A Record press no longer starts the day's feeds, which only writing reads.

### Tests
- A Record press records, logs and ends with no model request, and its history goes on.

## [0.108.0] - 2026-12-19

Three cuts to what the site pays to write a workout, about a fifth of it on a workout like the one they were found on ($0.21 of writing, 2026-12-19), with nothing the listener hears changed.

### For forks
- Nothing to migrate. A recorded turn on the site now ends in code (`agent.recorded_done`, `agent.recorded_reply`), so a model given a recording's result is no longer asked to reply when the site has logged it; `Deps` gains `record_code`, `record_coach`, `record_table` and `log_trouble`. The researcher's second pass is itemized as `research again` in `cost_items`.

### Changed
- A turn that recorded the workout and logged it ends in code, with the plan's table where no Record card showed it, then that it's ready, with the coach. The request it saves read the whole turn again, cold after the render, for one line, which came back empty ($0.023). A new listener's first workout, and a turn whose log the site couldn't make, still end with the model.
- The lean step 1 trims the content plan to its topics due, and the log to its last five sessions, on every turn of a set-up listener. Only a request read as a workout was trimmed, and one that named its kit or an injury ("with my hotel kit") read as a task, so the whole plan, about 11,000 tokens, went with each of the turn's requests.
- The researcher's second pass, for a story told before, shows in the cost audit as `research again`, and the worker's log says when a writer was asked again for its answer's shape, so a researcher's two requests say which they were.

### Tests
- A recorded and logged turn sends no request after the recording.

## [0.107.1] - 2026-12-19

The take checker is Parakeet's int8 export, a quarter of the download and half the memory, and local voices run on `ptts` 0.10.0. On a bench of 42 lines from a real script, spoken by two coaches (2026-12-19), the int8 checker caught all 18 takes that dropped a cue word and flagged none of 168 good ones, as the full-size one did; it loads in 0.6 s against 3.1 and peaks at 1.3 GB against 2.8 (measured on onnxruntime 1.32; the lock keeps 1.31.1). `ptts` 0.10.0 rendered the same lines about 5% faster in 12% less memory, at the same length.

### For forks
- Nothing to migrate. The next build or `./harmonicfitness setup` fetches the int8 checker (about 0.67 GB) into `models/parakeet-tdt-0.6b-v3-onnx-int8/`; the old `models/parakeet-tdt-0.6b-v3-onnx/` (2.5 GB) is no longer used, and `./harmonicfitness models` says so. Every clip is rendered once more (the clip cache's key holds the runtime) and every take checked once more (the checker's pin is in its verdicts' key).

### Changed
- The take checker: `istupakov/parakeet-tdt-0.6b-v3-onnx` at 12905fe, its five int8 files each pinned by SHA-256 (`voices.CHECK_FILES`) and fetched as Phonon's are, with the standard library and no login, streamed to disk (`fileio.atomic_stream`) and checked as they come; a damaged one is fetched again, and the voice service refuses to start on one. `huggingface_hub` is no longer installed (`onnx-asr[cpu]` 0.13.0).
- `ptts` 0.10.0.
- `./harmonicfitness models` names any folder in `models/` that nothing uses now.

### Fixed
- macOS's false matmul warnings (Accelerate under numpy 2) no longer print for every take checked.

## [0.107.0] - 2026-12-19

A set's setup is never broken by quiet, a movement's later sets carry the stories and its first set the lesson, and the listener chooses how many sets of each movement a session plans. From a listened 30-minute workout: the listener couldn't always tell whether to start or wait, and the third set taught the movement again.

### For forks
- Nothing to migrate. `training.md` takes an optional `max_sets` (1 to 3; unset is 3, as before), `./harmonicfitness set` takes `max_sets` beside `experience`, and a brief saves the listener's cap in its menu's request, which the skeleton reads. `PUT /api/level` takes `{"max_sets": n}` in place of `{"level": ...}`, and `GET /api/level` returns `max_sets` and `most_sets`.

### Fixed
- **No quiet between a set's setup and its go** (`tools/fill.py`). `--fill` could hold a short set with quiet after any paragraph, the setup's included: the listener heard the setup, a silence of up to seven seconds, more setup, then the count, and couldn't tell whether to start. In 7 of a 30-minute script's 15 sets. Quiet now goes only after the go, as `draft.spread_breaks` already kept it.
- **A new setting lands among the settings** (`tools/context.py`). A line added to a settings block went at its end, which in `training.md` is inside the last `[[kits]]` table, where it would be read as one of the kit's.

- **The take checker downloads again** (`tools/voices.py`). Its model's repo on Hugging Face rewrote its history for a new export, and the pinned commit was gone: setup with local voices, and the voice service's image, couldn't fetch it. It's pinned now to the commit the repo's `onnx-asr-v0.13` tag keeps, whose six files are byte for byte the ones the old pin fetched, so the checker hears as before; take verdicts cached under the old pin are checked again once.

### Changed
- **Stories ride a movement's later sets** (`tools/skeleton.py`). Story places went to every other steady set in order, so a movement's first set often carried one (squeezing its lesson to a line before the go) and some third sets none (whose time the host filled by teaching the movement again). Places now go to the latest sets first, every other one within a round, and a first set only when the plan's In the work can't be met without it; as many places as before.
- **The setup says what's coming** (`web/webapp/agent/onewriter.md`, `knowledge/script.md`). The writer sets a movement up as what they'll do on the go, never as an order they'd start on before the count, and ends the setup on a get-ready line; a later set gets the one point ("Remember: ribs down"), and with no story, the pace, the breath and the time, not a second lesson.
- **Sets of each movement, the listener's choice** (`tools/context.py`, `tools/brief.py`, `tools/skeleton.py`). `max_sets` in `training.md` caps one movement's working sets at 1, 2 or 3: the brief tells the planner (one set each and more movements, two and never a third, or three as before) and saves the cap in the menu, and the skeleton refuses a plan past it. The setup skill says how to change it.
- **Settings: Level is now Program** (`web/client/src/zones/settings/LevelBox.tsx`). The tab holds the level cards and, under them, Sets of each movement: Once, Twice or Three times, saved at once and put back if refused.

### Tests
- **No quiet before the go** (`tests/test_fill.py`), **the listener's cap on sets** (`tests/test_skeleton.py`), **`set max_sets` writes training.md and refuses what's out of range** (`tests/test_tools.py`), **the sets choice in Settings** (`web/client/src/zones/settings/Settings.test.tsx`).

## [0.106.2] - 2026-12-18

A kit photo can be pasted into the chat, and photos waiting to go sit in the message box.

### Changed
- **Paste a photo of your kit** (`web/client/src/zones/chat/Chat.tsx`). The message box took photos only from the camera button's picker; an image pasted in now goes the same way (at most three, shrunk and re-saved without its metadata before it's sent). Pasted text stays text.
- **Waiting photos in the box** (`web/client/src/styles/chat.css`). They were a row under the box, between it and the asks below; now they're a row of smaller squares at the top of the box, each with its remove button, above the words they go with. The note under the box is one line: "Read by the AI that writes your workouts, then deleted."

## [0.106.1] - 2026-12-17

The admin screen leads with what a workout costs, and a release rebuilds only the voice service's code.

### Changed
- **What a workout costs, on the admin screen** (`web/client/src/zones/Admin.tsx`, `web/webapp/costaudit.py`). The page leads with four figures: what a workout costs (writing and voice), what a minute costs to make, the margin on a minute against what it sells for after Stripe, and the profit. Under them, a line per recorded workout from the cost audit (minutes, writing, voice, total, a minute, requests and searches), each itemized on a click by step (tokens, the share read from cache, searches, seconds, cost) and the voice's renders, with the audit's check said in a line: every cost adds up, or what doesn't. The cost audit's rows now carry the workout's recorded minutes and its searches.
- **An empty month costs nothing** (`web/webapp/books.py`). The books counted a cost as tracked from its first row, so a range with no workouts, or the rows cleared, read "Not tracked" and called the profit incomplete. Costs now count from the day the books began counting them (`books.TRACKED_FROM`, 2026-11-22): after it a day with no rows cost nothing, and only days before it are said to be untracked.
- **Plainer cost lines.** The profit and loss names writing, voice (the voice machine's busy time, no longer OpenRouter's), OpenRouter's spend no workout claimed, and Fly's machines.
- **A release rebuilds only the voice service's code** (`Dockerfile.voice`). Its packages were installed from `pyproject.toml` and `uv.lock` as they stand, so every release's version bump installed them again and rebuilt, exported and pushed every layer under them, the models included: about ten minutes of each deploy that changed the engine. The packages now install from copies with the project's own version blanked, and the models go in first. A trial release's build took 6 seconds against about 10 minutes.

## [0.106.0] - 2026-12-17

The told check knows what a story was, not just its words, so news of a new event is no retelling, and the researcher pays for one request a script. With 0.105.3 to 0.105.11 it closes a rework of the site's writing: one writer from the catalog's sheets, code that fixes names, time checks and length, a build that stops only for safety and what the ear would catch, and research that pays once for each story it keeps.

### For forks
- Nothing to migrate: no draft, command, exit code or `me/` format changed. Told records written from now on carry more fields; older ones read as before.

### Changed
- **Told records say what they were** (`tools/content.py`, `web/webapp/agent/writers.py`). The content plan's checked told items now carry their date, format, source and whether the format is news, and the room's told check (`writers.ToldIndex`) reads them.
- **The same article is the same story** (`writers.retold`). A story whose source is the very article told before is a retelling, whatever its title.
- **News is matched only while it's news** (`writers.fresh`, `NEWS_FRESH = 3`). A news story, or a told news item, counts against another only within three days. Before, a new game, show or roster matched last month's by its team or venue words and was dropped, and another search was paid for; on a real folder five or six of each run's stories were dropped this way.
- **Series words don't make a match** (`writers.SERIES`). "Part", "beat", "question", "answer", "episode" and "chapter" are left out of a title's key words, so the next beat of a thread isn't its last one.
- **The never-again list is what still counts** (`writers.still_told`): every lasting piece of the last year and the news of the last few days.
- **A thread is answered by two shared words** (`tools/content.py`). One distinctive word on the same topic closed threads that hadn't been told.
- **A short name missing a middle word** (`tools/shortnames.py`). "Single-arm rows" in a session of single-arm dumbbell rows stopped the build at the menu gate; `--names` now says it in full where its words come in order with the same last word.
- **Warnings aren't failures in the room's log** (`writers.issue_kinds`): a check that failed is no longer said to have failed on a time check or uneven sides, which only warn.

On the bench, every run made one research request. On a real folder a 30-minute script cost 12.4 to 15.9 cents, the first of the day, and 16.6 the same day (18 to 32 before); invented listeners 8.2 and 12.4.

### Tests
- **News of a new event is no retelling** (`web/webtests/test_writers.py`), **a name missing a middle word** (`tests/test_shortnames.py`), **a thread needs two shared words** (`tests/test_content.py`).

## [0.105.11] - 2026-12-17

The content plan stops offering stories already told, and the site's researcher gets the told list once.

### Fixed
- **A stock piece told by its file leaves the stock** (`tools/content.py`). A told item marks a stock piece used by its slug, and the site's writers name the piece's file as the source and leave the slug out, so a piece the site told stayed in the stock and was offered again (one told on 2026-11-03 still six weeks on). The researcher picked it, the told check dropped it, and another search was paid for. A source naming a stock piece's file now counts as its slug, in records already written too, and a new record carries the slug.
- **A thread told in a later session is offered no more** (`tools/content.py`). The site's writers tell an open thread's next part but never close it, so the plan offered it again each session and each retelling was dropped. A thread counts as answered once a later session told an item sharing a distinctive word with it on its topic, or two on any.

### Changed
- **The told list once** (`web/webapp/agent/writers.py`). The researcher's prompt carried the content plan's told list and the never-again list, title for title: two thirds of the plan on a year of stories (24,000 of 36,000 characters), sent again with each web search. The plan's copy is left out.

On a 30-minute session on a real folder, the researcher's prompt fell from 114,000 characters to 85,000 and the stories found told before from five or six to two.

### Tests
- **Stock told by its file, threads told later** (`tests/test_content.py`).

## [0.105.10] - 2026-12-17

The build stops only for the listener's safety and what the ear would clearly catch; the rest code fixes, or warns of.

### Changed
- **Uneven sides and time checks warn, never stop** (`tools/tts_build.py`, `tools/fill.py`, `tools/retime.py`). The lint's sides check and time check now go to a row's `soft` list: shown as warnings, never counted as issues. `--fill` still evens sides with fixed holds and `--retime` still places time checks; what code can't fix ships as it is. A build stops for the menu gate and the opening's rules, the total off plan, a silence past the limit, and what a voice can't read. On the real folder a dead bug's "and switch sides" (an alternating movement, said every rep) read as a one-time switch, stopped the build, and sent the script back to the host for words, paid, that didn't fix it.
- **The host is asked again only for length** (`web/webapp/agent/writers.py`). The lean room's top-up asked the host for words whenever the check failed and fill had wanted words somewhere; it now asks only when the check fails on the total or a silence, and a check failing on anything else goes to the review.
- **Three working sets a movement** (`tools/skeleton.py`, `web/webapp/agent/instructions.md`). The skeleton refused any movement in more than two working sets, while the brief offers loops of three rounds and strength doses of three or four sets, so a plain three-round circuit was refused and planned again, paid (both of the real folder's 30-minute runs). Three is now allowed; a fourth round of the same movement is still refused.
- **A short name settled by its segment** (`tools/shortnames.py`). "Deadlifts" in a session with both a kettlebell deadlift and a sumo deadlift was left for the menu gate, which stopped the build; `--names` now says it in full as the movement the segment's label names, and leaves it only when the label doesn't settle it either.
- **The room's instructions read from cache** (`web/webapp/agent/writers.py`, `web/webapp/agent/__init__.py`). Through OpenRouter, Gemini honours one cache mark, the last. The agent marked the conversation's last message, which moves with every request, so nothing was read back; the writers marked nothing. Every Gemini request now marks its instructions alone (`writers.cache_settings`), and each writer's request reads them from cache, its first included. The agent's own requests still read from cache only when Gemini's implicit caching catches them: its instructions come in parts, and a mark on them was sent but not honoured.

On ten bench scripts the room's cost was level within the noise (about 9.7 cents against 10.0); the change removes specific paid calls (a host top-up for a check words couldn't fix, a plan refused for three rounds, a short name that stopped the build), while the researcher and the host's thinking swing more than they save.

### Tests
- **Sides and time checks warn** (`tests/test_script_checks.py`, `tests/test_fill.py`): still found, never counted; uneven sides never stop a build.
- **A top-up only for length** (`web/webtests/test_agent.py`).
- **Three sets, not four** (`tests/test_skeleton.py`), and **a short name settled by its segment's label** (`tests/test_shortnames.py`).

## [0.105.9] - 2026-12-17

The site's agent plans with smaller instructions.

### Changed
- **The writing rules only when there's writing to fix** (`web/webapp/agent/__init__.py`). In the lean harness the agent plans the session and the writers' room writes it, yet every request of the agent's carried `script.md` and `tts-rules.md`, about 11,000 characters (2,700 tokens) of a 37,000-character prompt. They're now left out of a lean turn's instructions; when the room hands a draft back to fix, they come with its result, so the instructions (and the prefix the provider caches) never change within a turn. A turn on a draft already made, such as a wording change before Record, carries them from its start.

On four full sessions, every one priced and clean, each planning request was 2,700 tokens smaller: about 0.4 cents a script.

### Tests
- **The rules come with a fix** (`web/webtests/test_agent.py`): a lean plan goes without them, a draft handed back to fix and a later turn on a draft get them.

## [0.105.8] - 2026-12-17

Fill no longer pushes a script that's running late further past its plan.

### Fixed
- **Fixed holds in a late segment** (`tools/fill.py`). A segment that ends early pays back what the segments before it ran over. Where it had too few paragraph breaks for its spare time, `--fill` gave it fixed holds, which keep a segment its full length however late it starts, so that lateness went to the total (a close ending 43 seconds early, held to its 90, took one script from on plan to 5 percent long). Fill's guard against running past the plan undid only held sets; it now undoes fixed holds first, and a segment let go asks for no more words.

Replayed on 50 host first drafts, scripts too long fell from 12 to 8 and clean drafts rose from 22 to 25; none ran longer. Quiet only: no word changes.

### Tests
- **A late close** (`tests/test_fill.py`): fill never carries a script past where it was, or its plan.

## [0.105.7] - 2026-12-17

A set that says the same time check on each side has both placed true by code.

### Fixed
- **Each side's own time check** (`tools/retime.py`, `tools/tts_build.py`). A timed set that switches often says "ten seconds left" once a side. The lint measured each saying, but `--retime` could only find the first, so the second side's stayed untrue and went to the review. Each saying is now counted in order and placed (or its sentence taken out) on its own side, latest first. A sentence that says only "on this side" or "for that leg" besides the time is taken out whole; one naming the side ("on the right side") is kept and left to the review. When placing holds would push the total off, retime tries again taking sentences out only.

On the bench (18 scripts, the same research), reviews fell from 0.72 to 0.33 a script and the room from 6.03 to 5.78 cents; replayed on 50 host first drafts, untrue time checks fell from 14 to 1.

### Tests
- **Two sides, two time checks** (`tests/test_script_checks.py`): both are retimed, and a sentence naming its side is kept.

## [0.105.6] - 2026-12-17

Two of the host's commonest slips are fixed by code in the room's check, so they cost no review.

### Added
- **`build --names`** (`tools/shortnames.py`). A writer's short name for a movement ("push-ups" in a session of incline push-ups, "deadlifts" for its kettlebell deadlifts) is a movement of its own, so the menu gate refused it, and the review often failed to fix it (6 of 32 bench scripts still named one when the room was done). The build now says it in full where it ends the name of exactly one movement on the draft's `movements:` line; never inside a story, after a negation ("no push-ups today"), or where two declared movements could be meant, which the gate still judges. The site's room passes it (`writers.NAMES`).

### Changed
- **`--fill` evens a timed set's sides** (`tools/fill.py`). A set whose two sides run unequal (the commonest block on the host's first draft: 17 of 32) gets fixed holds at the paragraph breaks of its shorter side, before fill's own quiet, which spread over a whole set could widen the gap; the time checks are placed again after (`--retime`). Quiet only: no word changes and no hold passes the silence limit.

On the bench (18 scripts, the same research), reviews fell from 0.89 to 0.72 a script and the room from 6.75 to 6.03 cents, with as many scripts left for the agent (3); replayed on 32 host drafts, uneven sides fell from 17 to 3 and off-menu short names from 6 to 1.

## [0.105.5] - 2026-12-17

The site's check against stories told before reads the whole year again.

### Fixed
- **The told check on a long history** (`web/webapp/agent/writers.py`). The writers' room checks each story against everything told in the last year, read from `content plan --json`. It read that through the agent's tool runner, which cuts output at 120,000 characters, and a year of told stories passes that (one folder's plan was 251,000), so the cut JSON couldn't be read and stories were checked against the plan's short list alone. The plan is now read whole (`writers.plan_facts`), with a test for a told list past the cut.

## [0.105.4] - 2026-12-17

The weather is said in the listener's own unit, and the writer is told to speak the way their place does.

### Fixed
- **The forecast in the place's own unit** (`tools/feeds.py`). Every forecast was fetched in Fahrenheit, so a listener in Bristol heard "fifty degrees". It's fetched in Celsius now and said in Fahrenheit only where the forecast's own time zone is in the United States, its territories or Liberia. A weather feed's value takes a third word, `celsius` or `fahrenheit`, for a listener who wants the other. The sheet's weather opens with a `Units:` line.

### Changed
- **Their place, their words** (`knowledge/script.md`, Keeping them engaged): the temperature as the sheet gives it, weights in their kit's unit, distances, sports' names and spelling as their country has them. Nothing defaults to American.
- **Setup and the template** (`.claude/skills/setup/SKILL.md`, `me.example/content.md`) say how to ask for the other unit.

### Tests
- **The weather** (`tests/test_tools.py`): a forecast in New York is said in Fahrenheit, one in London in Celsius, and the feed's own word wins.

### For forks
- **No migration.** A weather feed with no third word keeps working; outside the United States it now reads in Celsius.

## [0.105.3] - 2026-12-17

The site's script is written by one writer from the catalog's own coaching, with no trainer call. Blind judges preferred it to the old room, and its writing costs less than half as much.

### Changed
- **One writer from the catalog's sheets** (`web/webapp/agent/writers.py`, `writers.ONE_WRITER`, `onewriter.md`). The trainer's notes are gone from the room.
  - **Code lays each segment's sheet beside it** (`writers.sheets`): its movements' setup, cues, rep, feel and faults from the catalog, their safe-menu lines with any healthy-side-only flag, first set (the lesson) or a later one (the target and one point), and what comes next.
  - **The host writes the coaching and the safety points from those facts,** in the coach's voice. Its guide gains the trainer's guidance and the safety rules, and its prompt gains the listener's kit (the brief's Equipment notes), so it names only what they own.
  - **The review is unchanged.** It still runs only when the build's check finds something, and it reads the same sheets.
  - **On the bench** (18 settings, replayed on the same plans and stories, judged blind in both orders): preferred 24 to 12, then 23 to 13 after the judges' faults went into its guide, with fewer safety slips (4 and 7 against 12 and 11). The room cost 4.0 to 4.6 cents against 9.4 at 10 and 15 minutes, and 5.6 to 9.2 against 11 to 16 at 45, and took about a minute against two and a half.
  - With the setting off, the room asks the trainer as before: the bench's control.
- **The docs say so:** CLAUDE.md, `web/README.md` and `docs/cost-design.md` describe the room without a trainer.

### Tests
- **`Sheets`** (`web/webtests/test_writers.py`): a healthy-side-only movement's flag reaches every set that names it, and the welcome's sheet asks for the session's rules.

### Bench
- **A pantry, off** (`writers.PANTRY`, `web/webapp/agent/pantry.py`, `web/bench/pantry_run.py`, `room.py --stock`). It researches stories off the request path into the listener's stock and fills a session's places from it by code. Every place came from the stock, but its stories lost to research made in the session (5 to 11, and 4 to 12 with the one writer): the cards were too thin and the picker took the oldest of each topic. Results in `web/bench/README.md`.
- **`--set NAME=False` turns a switch off** (`run_one.apply`); before, "False" read as on.
- **The ladder's results** (2026-12-17, a room built up from code alone, one ingredient at a time) are in `web/bench/README.md`; its bench code was never shipped.

### For forks
- **No migration.** To keep the trainer, set `writers.ONE_WRITER = False`.

## [0.105.2] - 2026-12-17

Under a one-sided shoulder limit, the menu no longer offers movements that lie on that shoulder or hold the weight in both hands. Under a wrist limit, it no longer offers a row that leans on a planted hand.

### Fixed
- **What the resting side bears is now rated** (`knowledge/movements.toml`, `support`). The screen already keeps a movement out when the resting side's `support` meets the limit. Some movements rated nothing there, so under an off-limits right shoulder the menu offered:
  - clamshells and side-lying leg raises, done on both sides, so one side lay on that shoulder
  - the Pallof press and the woodchop "left side only", though both hands hold the handle
  - the figure-four stretch, whose hands draw the thigh in
  - the calf stretch that leans into the wall, and the world's greatest stretch, whose floor hand takes the body's weight

  Under a delicate wrist, it offered the bench-supported row with its hand planted. Now:
  - **The shoulder underneath** in a side-lying movement is rated 2, so a delicate shoulder rules these out too: body weight on a sore shoulder is what it minds most.
  - **Two hands holding or pulling** are rated on both sides.
  - **The planted hand** of the single-arm row is rated 2 on the wrist.
  - 14 values in all. Seven of 18 bench plans made under a knee and shoulder limit, or a wrist limit, held one of these movements.
- **The criterion is written down** (`knowledge/injury-playbook.md`, How the filter applies limits): weight or force through the area counts, never a touch. Fingertips on a wall for balance, a hand resting on the chest, or palms on the floor while lying rate 0.

### Tests
- **`TheRestingSideBearsNothing`** (`tests/test_safety.py`): under a left or right shoulder limit, at either level, nothing done lying on one side is offered. Under a one-sided shoulder, elbow or wrist limit, nothing whose setup or cues hold it in both hands is offered on the healthy side.

### For forks
- **No migration.** A private movement in `me/movements.toml` that lies on one side or is held in both hands should rate the resting side in its `support` the same way.

## [0.105.1] - 2026-12-17

The cost audit for a workout made on the listener's own computer, under Claude Code or Codex: the time, the requests, the tokens and the rounds, read from the assistant's own session log.

### Added
- **`./harmonicfitness audit workout [<folder | build id>]` and `audit recent`** (`tools/audit.py`, `docs/cost-design.md`). For a workout made here, it shows the time from the first message to the last step (model, tools, rendering), the requests by who made them (the session or a subagent) and by phase, the tokens (in, cached, out, thinking) and searches, and the rounds (the listener's turns, drafts written, lints, builds). Then the renders, from `builds.jsonl`.
  - **Claude Code's logs** are read with each subagent's, and a request is counted once, however many lines it spans. Only the turns the listener typed count as turns, not task notifications or injected text.
  - **Claude Code's own count for the session** is shown beside it: its tokens and its dollars at API prices, which a subscription doesn't pay. For a session that was all one workout, the audit also shows what that count holds beyond the log, Claude Code's background requests (the permission check, the advisor, the title). On a real 40-minute workout that was 1.17M tokens in of 10.36M. The session's own requests matched Claude Code's count exactly.
  - **Codex's logs:** each `token_count` whose running total moved is one request. A shell call's script is read from its `bash -lc` or PowerShell `-Command` form.
  - **Each engine call in a chained shell line** counts. Only `harmonicfitness` run as the program counts, so a word in a commit message is never a phase.
  - **The time** is each session's own span, so the night between a session and a re-record the next day isn't counted.
  - **Only the session that made the workout counts** (it ran a brief, a lint, a build or log-session, or wrote the draft, naming its folder), and only its share of that session. One that only looked at it doesn't count.
  - **A workout made on the web app** says so and points to `python -m webapp.costaudit`. The site's worker folder (`wt-job-`) in its draft's path shows it, which also covers workouts from before 0.96.0, when the site's voices went through OpenRouter.
  - **It prints numbers, model names, command names and folder names only, and writes nothing.** The logs hold the listener's words.
  - Each takes `--json`.

### Not done
- **Antigravity's logs** aren't read yet.
- **The Codex reader hasn't been run on a real Codex session.** Codex isn't installed on the maintainer's computer. Its token, model, folder and message fields were checked against Codex's source; the shell tools' argument names weren't, and the reader accepts each known form.
- **A draft changed through the shell** (not the file tools) isn't counted as a draft written; the lints still count.
- **Workouts whose session logs are gone** read "unknown". Claude Code removes old logs after a while.

### For forks
- **No migration.** `audit` is a new command.

## [0.105.0] - 2026-12-17

What a workout cost, from the listener's first message to the MP3, itemized by who asked for what. Before, the site kept one writing total and one voice total for each job, joined to no workout, so a harness change could be judged only on the bench. The design is in `docs/cost-design.md`.

### Added
- **A line item for every request and every render** (`cost_items`, migration 030).
  - **Writing:** each model request a job makes is an item. It says who asked (the agent, a writer, the enricher), the agent's phase, the model, the tokens (in, cached, out, thinking), the web searches, the seconds and OpenRouter's own charge. It also says whether OpenRouter gave a charge at all, and for a request that raised, the kind of error. The items are collected by `costs.Metered`, and writers are named by `costs.asking` in `writers._ask`.
  - **Voice:** each render a job made, an MP3 or a render that stopped partway, is a voice item with its build and the voice machine's seconds.
  - **Linked to the workout:** every item and every books row is stamped with the workout, the conversation for a turn and the build for feedback, so one query adds up a workout from start to finish.
  - **No words kept:** numbers, model names and ids only, never a prompt or a listener's words.
- **The cost audit** (`python -m webapp.costaudit`), which only reads the database:
  - **`workout <conversation id | build id>`** shows one workout by writer and phase, with its renders and totals. It separates what OpenRouter reported from what's estimated and names what isn't counted. The voice machine's idle minutes and model load are shown as an upper bound outside the total.
  - **`recent`** gives a line per workout that made an MP3.
  - **`check`** tests that each job's items add up to its books rows and that every reply that used tokens said what it cost. It lists the requests that raised and each day's OpenRouter spend no job claimed, and exits 1 when an invariant fails.
  - **JSON for admins:** each command takes `--json`, and the same reports are at `GET /api/admin/costs/workout/{ref}`, `/recent` and `/check`.

### Fixed
- **The spend no job claimed was understated.** The books took both the writing and the voice away from OpenRouter's daily count. Since 0.96.0 the voice is Fly machine time, not OpenRouter, so a day's lost writing was hidden up to the size of its voice estimate. From that day on, only the writing is taken away.

### Not done
- **The admin screen still labels the voice "OpenRouter: voices"** and has no page for the audit. That's a screen change, to be reviewed locally first.
- **The voice machine's idle minutes and model load** are estimated, not measured, and no workout is charged for them.
- **A listener's own computer** keeps no writing cost: Claude Code or Codex writes on the listener's own plan, which the engine can't see.
- **Bench runs on the site's own key** read as unclaimed spend on their day.

### For forks
- **A database migration (030)** adds `cost_items` and the `conversation_id` and `build_id` columns of `costs`. The web service applies it at start.
- **`costs.Metered(model, who=...)`** takes the name of the job's own asker. Its `phase` is a callable set by the worker, and `snapshot()` gives the total and the items together. Name a writer's requests with `costs.asking(who)`.
- **New:** `costs.voice_items`, `costs.record_items`, `costs.WHO`, the `conversation_id` and `build_id` arguments of `costs.record`, and `costaudit.VOICE_IDLE_S` and `costaudit.VOICE_ON_FLY`.

## [0.104.1] - 2026-12-16

A 15-minute stretching session's stories, mended. In 0.104.0 the lean harness's stretch scripts lost to the old way on their stories; now, on Gemini 3.8 Flash, blind judges preferred them 4 to 0 over 0.104.0's and called them level (2 to 2) with the old way's, while 30-minute strength scripts still beat the old way 3 to 1. Writing cost and time are unchanged (about 15 to 25 cents a script).

### Fixed
- **A stretching session's holds carry its stories.** The skeleton treated a part named for mobility or stretching as a warm-up, whose items get no story place, so a stretch session's stories were all squeezed into rests. Only warm-up and cool-down parts are easy now (`tools/skeleton.py`); mobility and stretch parts still don't count toward the two-set limit.
- **A set's changeover isn't a rest place.** A set laid out with its short rest folded in ("Seated twist, 30 seconds, then 10 seconds' rest") was read by the writers' room as a rest, and its story told in the ten seconds after the rest cue.
- **The researcher writes for the skeleton's places.** In the lean harness it starts once the skeleton is laid out, not when the brief is saved, and is told each place in order (during the work or in a rest, and its words): one piece for each and one spare, not 17 for 5 places. Each piece is told in its own place, so a question comes before its answer and a serial's beats run in order; a piece dropped as told before leaves its place to the spare. The host's pick of the 17 had kept one session to one topic and told a quiz's answer before its question. A passing failure of that research is tried once more.
- **The host claims no favourite the listener's files don't give** (one said "I know Blue in Green is one of your favorite pieces").

### Not done
- **Stretching stories still trail the old way's** by a point on the judges' scale: the old way told more pieces (9 to 12 against 3 or 4 in the holds). Worth watching.
- **A second host pass on length** still adds 10 to 60 seconds to some scripts.

## [0.104.0] - 2026-12-16

The site writes a script from a plan that code lays out on the clock, and its scripts land on their length. On the bench, a 30-minute strength script on Gemini 3.8 Flash came out at 0.0 % of plan, where the old way came out 3.5 % short, at the same cost. Blind judges preferred it 4 to 0. On Sonnet 5.5 it cost $0.87 a script against $1.49, and its slowest took 6 minutes against 14.

### Added
- **`./harmonicfitness skeleton <draft> --plan <plan.json>`** lays an agent's plan out as a skeleton draft (`tools/skeleton.py`). The plan gives the parts, and each movement from the brief's menu with its dose, load and rest. Code writes the opening, each set (its go, reps or story place, both sides of a one-sided movement or only the side the menu allows, its rest cue), each rest of 20 s or more as a segment of its own, and the close. It settles the seconds to the request.
  - **It refuses** a movement off the menu, and a plan too far from the length, giving the range of work to add or take away.
  - **No movement in more than two working sets.** Listeners want variety more than a fourth round of the same squat. A warm-up's or cool-down's rehearsal of a movement doesn't count.
  - **A rest the plan set is never shortened,** so a sprint's rest and a method's fixed rest stay as planned. A rest under 20 s is the set's changeover, named in its label.
- **`build --fill`** holds a segment that is short of words to its seconds with code's own quiet (`tools/fill.py`, and the new `[fill]` marker in `knowledge/tts-rules.md`). A set gets a bare `[hold]`; any other segment gets `[fill]`, which also gives back time the segments before it ran over.
  - It never leaves a silence past the limit, never runs the script past its plan, and never touches the opening or a story.
  - The words still wanted are said as a warning, and so are the words to cut when the script runs long.

### Changed
- **The site's writers work in the lean harness** (`writers.LEAN`, on):
  - **The agent plans and code lays out the skeleton.** The agent calls `plan_workout`, and code lays the skeleton out from it.
  - **The room's check runs with `--retime --fill`.**
  - **The host gets one more ask, only when the check still fails.** It is asked at LOW, for the words a segment still needs or the words to cut.
  - **The review reads only the segments the check names,** in two rounds at most.
  - **The agent is handed one line back, not the draft.** The line holds what's left to fix and only those segments.
  - **Once the plan is laid out, the brief's tool result is cut to a stub.**
  - **The writers are told the build places the quiet:** whole spoken sentences, no holds of their own, and never a segment's label read out.
  - **With it off, the site writes as in 0.103.1.**

### Not done
- **A 15-minute stretch was preferred the other way,** 2 to 6 over two rounds of judging, on its stories. It was rated safer, faster and on time. Stretching's stories are the thing to watch.

### For forks
- **No migration** of `me/` or the database.
- **A draft may now hold `[fill]`.** A writer never writes one, and an older engine refuses it as an unknown marker. Keep the engine and the site on the same version.
- **New in `webapp.agent.writers`:** `LEAN`, `LEAN_REVIEWS`, `LEAN_QUIET`, `TOP_UP_LEVEL`, `wants_top_up`, `topup_prompt`, `lone_words`, `named_segments`, `fill_asks`, `only_segments`.
- **New in `webapp.agent.tools`:** `PlanItem`, `PlanPart`, `plan_skeleton`, and `Deps.lean` and `Deps.planned`.
- **`plan_workout` is a new agent tool.** It is offered only to a lean turn with three writers.

## [0.103.1] - 2026-12-16

The site's planning agent reads a fifth less of its instructions on a workout turn, and a script costs about two and a half cents less.

### Changed
- **The agent's instructions carry only what the turn needs** (`web/webapp/agent/instructions.md`, `agent.wants`). Its parts for a new listener (the setup skill's quick start), a workout for later, "lately I enjoyed", topics and kits from photos are marked `<!-- when: ... -->` and go only to a turn that needs one, read from the listener's state (set up or not, a scheduled run, a photo sent) and what they wrote. With the writers' room, the workout skill's own writing steps, which the room does, are left out (`agent.room_skill`). A set-up listener's workout turn goes from 46,457 characters to 36,849.
- **The privacy line says what the site does:** the script goes to the services that write and speak it, and can mention an injury. The lines about keys and a service's free tier, which the hosted site has neither of, are gone, as is the line about a coach whose service has no key.
- **On the bench** (`web/bench/README.md`, 2026-12-16), over fifteen settings: the agent cost 3.5 cents a script against 4.9, the script 18.3 cents mean against 20.7, with fewer agent requests (2.8 against 3.3), fewer review rounds (1.7 against 2.0) and a median of 154 seconds against 223. Judged blind, level: preferred in 12 of 30, safety 0.10 lower, stories 0.30 higher.

### For forks
- **No migration.** `preamble(writers, wants)` takes the parts to keep (all by default), `skill_text(..., photos)` adds the photo rules only when asked, `agent.wants(deps, line, history)` picks them, and `Deps` has `photos` and `wants`. A fork's own `instructions.md` without `<!-- when: -->` blocks reads as before.

## [0.103.0] - 2026-12-16

The site's own research stock is taken out of the code.

### Removed
- **The site's stock** (`writers.KEEP_STOCK`, about 130 lines in `web/webapp/agent/writers.py` and its tests). It kept the lasting pieces a session's researcher found and had no place for, and gave them the next session's first places. It shipped off in 0.102.3 after two tries on the bench, which saved nothing: every search was still made, a session kept 0 to 6 of the 12 to 46 pieces it researched, and a piece costs about a twentieth of a cent to write.
  - **Taken out with it:** the `Kept` researcher and its fields (`stock`, `good_until`), `bank`, `stock_stories`, `stock_slug`, `plan_facts`, `retire_retold` and the lower search budget once the stock filled a third of a session (`STOCK_SEARCHES`).
  - **The researcher is asked as it was in 0.102.2,** with three searches, and the told log's line has an empty slug, as before.
- **What stays:** the researcher still reads the engine's own stock pieces the content plan names (`writers._stock`), as a computer's research does. A stock piece is still never read as a told title, so the researcher can tell from it (`writers.told_titles`).

### For forks
- **No migration** of `me/` or the database. Stock sheets the site wrote while a bench ran with the stock on are ordinary `research/reserve/` sheets, read by the engine as any other.
- **Gone from `webapp.agent.writers`:** `KEEP_STOCK`, `RESERVE`, `STOCK_MOST`, `STOCK_SEARCHES`, `STOCK_TIED`, `STOCK_DAYS`, `SLUG`, `Kept`, `KeptStories`, `STOCKING`, `researcher`, `retire_retold`, `plan_facts`, `stock_slug`, `stock_stories`, `with_stock`, `lasting`, `sheet` and `bank`. A bench run with `--set KEEP_STOCK=1` sets a name nothing reads. `writers.STOCK` matches a stock line's path alone again.

## [0.102.3] - 2026-12-16

The site's scripts are put right by code where they were put right by a second writer, and its researcher searches three times, not four. A day's bench looked for a quarter to a half off what a script costs the site and found about three percent that holds, and a cent of research the whole script's mean doesn't show; the rest is written down as tried and not kept (`web/bench/README.md`, 2026-12-16).

### Added
- **`build --retime` places a draft's time checks by code** (`tools/retime.py`). A writer can't hear the clock: "halfway" lands six seconds into a set and "ten seconds left" three seconds before the rest, the lint refuses both, and a second writer was paid to take them out (293 of them in 28 of the site's scripts, and no first draft of 30 passed the check). The step does it by the layout's own arithmetic before the lint: a fixed hold where the segment has the room to make the time true, the time check's own sentence or clause taken out where it hasn't. It never changes a story's word, a cue, a side, a movement or a count, and a segment it would leave with a new issue goes back as it was written. The draft is rewritten, and the lint, the menu check and the render read the rewritten text. Without the flag a build is as it was, to the character.
  - **The site's writers' room runs its check with it** (`writers.RETIME`). Over 45 replays each way the review cost a quarter less (1.9 cents a script against 2.5, about 3 percent of the script) and took seven seconds less, ten scripts needed no review where none had, and the final scripts were judged level blind (13 of 28 with a tie, safety equal).
  - **What it doesn't do:** the listener still hears few time checks. 271 of 295 are taken out, because a set full of talk has no room for the quiet that would make them true.

### Changed
- **The site's researcher makes three web searches a session, not four** (`writers.SEARCHES`). Through the bench's fifteen settings the cap held (3.0 a session against 4.4), research cost 1.4 cents less, and the scripts were judged level twice, 15 of 30 each time, with stories 0.15 of a point lower. The saving is inside what the other writers swing from run to run, so the whole script's mean did not move. Two searches saved a cent more and lost 0.4 of a point on stories for a listener with no feeds, so two was not taken.

### For the site's maintainers
- **A writer may be given a model of its own, and none is** (`writers.MODELS`, with `writers.EFFORT` for a model that keeps to no thinking budget and `writers.ROUTE` to pin one to an OpenRouter host; all empty). The worker makes each on the site's key and meters it beside the job's own model, so a job still has one cost total (`costs.Metered.beside`), and a test holds that. Tried and not switched on: Claude Haiku 5.5 as agent, review and researcher, Amazon Ergo 1.0, DeepSeek V4.1 Flash, Gemini 4 Hydrogen, GPT-6 Luna (level as host alone, about two cents less; not as trainer), and Qwen 3.8 Flash on Alibaba as trainer and host, which passed the gate's count at a fifth less a script and lost on a real folder, where its drafts ran so long that the review cut the stories. A word share of its own did not mend that.
- **The site's stock of researched pieces is written and off** (`writers.KEEP_STOCK`): placed by code it works, and over six second sessions it saved nothing, since every search is still made and a piece costs a twentieth of a cent to write.
- **The bench runs as the hosted site does** (`web/bench/`): `run_one.py` builds a turn as the worker does, with a stock coach and the voice service's price; `room.py --provider openrouter --replay <writers> --set NAME=VALUE` writes the room again from a recorded run's plan, answering the named writers from the record; `tokens.py` prints OpenRouter's own cost beside its estimate.

### Not done
- **Tried on 2026-12-16 and not kept:** telling the writers which movement names to say whole (short-name stops in 4 of 12 first drafts against 5 of 12); a word share for the host by kind of segment (on the recorded drafts no table put more of them inside the length band than today's 16 of 30: the miss is the scatter from draft to draft, not the middle).
- **Not tried:** GPT-6 Luna as host through the whole gate; a shorter set of instructions for the planning agent, which reads about 25,000 tokens of them twice a session; a short name put right by code before the check, as the time checks now are.
- **Two holes the bench's judges found and the build's check doesn't hold:** a limit that a movement with no side of its own loads (the name carries no side for the check to read), and a script with no go marker in any set.
- **A skeleton may give a timed set no room for its set-up:** of 74 timed sets whose label names a time, 39 give under four fifths of it as work, and the lint doesn't check it.

### For forks
- **No migration** of `me/` or the database.
- **`build` gains `--retime`;** nothing runs it unless asked, and a build without it is unchanged.
- **`tts_build.time_checks(i, seg, found)`** now takes what the new `tts_build.time_said(...)` returns (each untrue time as a dict); the lint's rows carry them as `times`, and each silence over the limit as `quiets`.
- **`providers.model_for(provider, key, model=None)`** takes another of the provider's model ids; `agent.Deps` has `model_for`.

## [0.102.2] - 2026-12-13

More words a voice reads the wrong way are written around.

### Changed
- **The writer rewords six more homographs:** "wind", "wound", "bow", "minute", "present" and "content" join "lead", "live", "read", "close", "row" and "tear" (`knowledge/tts-rules.md`, Words that trip a voice). A voice picks one reading and often the wrong one: in a workout on 2026-12-13 Phonon read "wind" (as in winding a clock) as the wind that blows. The site's writers read the same section, so the site follows with no change of its own.

### For forks
- **No migration.**

## [0.102.1] - 2026-12-05

A local coach says "three, two, one, go" in its own voice.

### Changed
- **A short count into a cue is spoken, not played from the recordings.** `[count 3 go]`, `[count 3 rest]`, `[count 2 switch sides]` and the like (at most three, with a cue: `counts.SPOKEN_MAX`) are now said in words by every coach, as web coaches already did. The recorded numbers, a second apart at another pace, sounded pasted in beside the coach's speech. Spoken in the coach's own speaking voice, the count carries on from the line before it, and it won all five blind listens (three coaches, a strength set, a stretch and an all-out effort, on 2026-12-05).
  - **Longer countdowns,** a count with no cue and a cue alone still play the recorded clips, on the beat. A lone word is what a local voice garbles most.
  - **The take check hears each spoken count like any coaching line.** Across the ten local coaches, 477 of 480 takes passed first time; the three misses were "…one, hold", which a retake fixes.
  - **The lint times a spoken count at 0.7 s a word** (`counts.SPOKEN_PIECE`, measured as 0.55 to 0.77 by coach) until a build measures the coach's own (`voices.beat`, kept in `me/`). Drafts don't change, and the site follows on its own: the voice service speaks the count as any other line.

## [0.102.0] - 2026-12-05

More movements, fewer repeats in a session, and a take check that no longer stops a recording over a number in a story.

### Changed
- **A loop runs three rounds at most.** A timed loop or a circuit used to repeat one set of four to six stations as often as the session's time allowed, so a forty-minute whole-body session came out as one loop of five movements done five times. `sessions.toml` gives both methods `loop_rounds = 3`, and the brief now works out the split for the writer: at forty minutes, about twenty-four timed sets become about eight movements in two loops of different movements, each whole-body on its own, and no loop runs a fourth round. Volume is counted per muscle a week, not per movement (`programming.md`, Volume and Variety), so the dose is unchanged. A menu with too few movements may repeat a loop, only ever with movements from the menu. Heavy counted strength sets keep their dose (three to five at the advanced level).
- **A story's words are never a cue in the take check.** The check treated every number word, and words like "left", "last", "start" and "side", as cue words in every line, stories included. A story line such as "noon to one fifteen" or "nineteen fifty-eight" was retaken four times and, misheard each time, stopped the build after all the voice work: two of the site's three forty-minute recordings on 4 and 5 December failed this way after about fourteen minutes. Now each clip's coaching is told apart from its story (`render.clip_cues`): only the coaching's cue words must be heard, and a story is heard for clarity only (a garbled one is still retaken, but never stops a build).
  - **The voice service** takes the coaching as each clip's optional `cues` and retakes by the same rule. A service without it still works: the build's own summary reads every verdict the same way, so a story's number stops no build either way.

### For forks
- **No migration** of `me/` or the database.
- **`knowledge/sessions.toml`:** a `timed` or `rounds` method may carry `loop_rounds` (a whole number above zero); `check` refuses another value.
- **The voice service's wire format** gains an optional `cues` string on each clip, at most the line's length. `render.best_take`, `verify.judge` and `verify.score` take an optional `cues`; `Voices.render` takes `(text, seed, cues)` clips. Deploy the voice service and the site at this version together; either order is safe.

## [0.101.0] - 2026-11-30

Many computers and the web app kept in step (`docs/sync-design.md`). There are three ways to use it, all on one folder layout: one computer, as before; several computers sharing a private repo with no account; or an account and any number of computers, with the web app as the hub.

### Changed
- **A file changed on both sides is merged by its kind,** not set aside whole (`tools/syncrules.py`). It merges from the copy both sides last agreed on, which sync now keeps in `me/web/base/`.
  - **Logs** (`log.md`'s sessions and feedback, and every `.jsonl`) combine line by line. Nothing added on either side is lost, a line deleted on one side stays deleted, and sessions stay in date order.
  - **Hand-edited files** (`profile.md`, `training.md`, `content.md`, a coach's `persona.md`, `settings.toml`, `movements.toml`) merge setting by setting, kit by kit and section by section.
  - **`## Learned from you`** is never compared as text: the web app's copy is taken, then written again from the merged interests.
- **The web app's copy wins a clash** (the same setting or section changed on both sides, or any other file): this computer's copy is saved in `me/web/conflicts/`, and sync names what clashed. 0.100.1 kept the computer's copy.
- **`settings.toml`'s per-computer settings** (`render`, `deliver_to`, `keep_mp3`, `cloud_max_chars`) are never taken from the web app.

- **Each computer's own settings moved to `me/this-computer.toml`:** `render`, `deliver_to`, `keep_mp3` and `cloud_max_chars`. The file is never synced to the web app or backed up, so each computer keeps its own audio routes, delivery folders and recordings. `settings.toml` keeps what's the same everywhere (`setup`, `words_per_minute`, `bed`). The tools still read the four from `settings.toml` until `migrate` moves them, and `check` notes any left there. The template, the setup skill, `setup`'s route check and the README follow.

- **A different workout under a name the web app already has is renamed before it's sent.** Two computers offline on the same day, or a computer and the web app, can both make `2026-12-01-strength-25`. Sync renames the folder this computer made, which was never synced, to the next free name (`-2`, `-3`), with its draft, brief and menu and the paths in its build records, and says so. Nothing else names a folder: log lines and the told log carry the build id. The same workout edited on both sides is never renamed.

### Added
- **A key for each computer.** The web app's Settings has a new **Account** tab: who's signed in, **Computers** (each linked computer with when it last synced, its engine version and **Revoke**, then **Link a computer**, which shows the new key once), signing in another device, the password, signing out and deleting the account. The foot of Settings keeps only the version.
  - On the computer, "link this computer" (the setup skill) runs `./harmonicfitness keys paste computer`, which saves the key to `me/.env` as `HARMONIC_COMPUTER_KEY` without showing it. From then on `sync` signs in with it: no password, no link, no session.
  - **A key only syncs.** It opens the sync routes, the workout MP3s and `/api/me`, nothing else: never minutes, recording, conversations, billing, computers or the account. The site keeps only its SHA-256, seals the computer's name with the account's key (migration 029), and notes each computer's last sync and engine version. Revoking stops the key at once. Up to 20 computers per account.
- **Sync runs by itself on a linked computer.** The workout skill runs `./harmonicfitness sync --if-linked` before the check-in, so it reads today's health and log, and again after logging, so the workout, its log line and MP3 reach the web app and the other computers. The setup and coach skills run it after any change. On a computer that isn't linked it does nothing and says nothing. When it can't run (no network, a revoked key), it says why in a line and the workout goes on with this computer's copy.
- **A sync with nothing to do is one small request.** The site answers `GET /api/sync?since=<fingerprint>` with "unchanged" when nothing has changed since this computer's last sync, which records the fingerprint.
- **`doctor` says how this computer syncs:** linked or not, when and as whom it last synced, and whether a `health.md` is waiting.
- **Logs shows where each workout was made:** "Made here, on the web app" or "Made on Kitchen Mac". Each build records `built_on` (`"web"`, else this computer's `name` from `this-computer.toml`, else its network name), and the engine's `workouts --json` lists it. An older web build is known by its record; an older local one shows nothing.
- **Logs downloads each workout's script** (`GET /api/workouts/{ref}/script?download=1`), beside the MP3 download that was there while the site keeps the MP3. A line at the top says every script stays, the site keeps the five newest recordings, and a computer that syncs keeps as many as you like.
- **`keep_mp3 = "all"`** keeps every recording on this computer.
- **Several computers with no account share one private repo.** Before pushing, `backup` brings in what the other computers pushed and merges it by kind. The rules are the same as sync's: logs line by line, settings one by one, the pulled copy winning a clash, and this computer's copy kept in `me/web/conflicts/`. It runs through `./harmonicfitness merge-file`, the git merge driver `backup` itself sets up (`me/.gitattributes`, which travels with the repo, and the driver's path in this computer's git). A `health.md` changed on both computers is never merged: nothing is pushed, the other computer's copy is saved aside, and no workout is planned until `backup --settled-health`. On a computer linked to the web app, the web app is the hub, and `backup` only pushes, as history.
- **`health.md` is never merged.** When it changed on both sides, sync keeps both copies, sends neither, and `brief` and the build's menu check refuse until the listener says which limits hold. Then `sync --settled-health` sends this computer's copy. A limit is never dropped by a merge.

### For forks
- **Run `./harmonicfitness migrate`:** it moves `render`, `deliver_to`, `keep_mp3` and `cloud_max_chars`, with the comment above each, from `settings.toml` to `me/this-computer.toml`, and adds that file to `me/.gitignore`. A setting already in `this-computer.toml` stays the one in effect.
- **`sync`** merges a file changed on both sides, and the web app's copy wins a clash (0.100.1 kept the computer's). `health.md` changed on both sides stops the brief and the build until `sync --settled-health`.

## [0.100.1] - 2026-11-30

Workout MP3s in `./harmonicfitness sync`, both ways, and five kept on the site.

### Added
- **`./harmonicfitness sync` carries the workout MP3s too, both ways.** After the files, it compares MP3s by the build that made each (an MP3 never changes, so there's nothing to merge): the newest five across this computer and the web app are sent where they're missing. A site recording lands in the workout folder whose build record names it; a local one goes to the site, which plays it on the Logs page and in the podcast feed. Two new routes: `GET /api/sync/audio` lists the kept MP3s by build, and `PUT /api/sync/audio/{build_id}` (audio/mpeg; `name` and `made_at` in the query) keeps one made on a computer, counted as made when its build ran, so an older one never pushes out a newer.
- **`keep_mp3` in `settings.toml`:** how many of the newest workout MP3s stay in their workout folders after delivery (0 to 50). Unset, it's five once this computer syncs, else none, as before. An older one is removed only once a delivery folder or the site has it.
- **`sync --link`** signs in with a one-time link from the app's Settings, as `pull --link` does, so sync works where the app signs in through Clerk.
- **Sync keeps to one account.** A sign-in as an account other than the one this computer last synced with (named in `me/web/sync-state.json`) is refused before anything moves: a first sync with it would merge both folders, and a sign-in link signs in as whoever the browser has. `--switch-account` says it's meant.

### Changed
- **The site keeps each listener's five newest workout MP3s** (it was three), for Logs, the podcast feed and sync.

### For forks
- **No migration** of `me/` or the database. `media.put` takes an optional `made_at`.

## [0.100.0] - 2026-11-30

A front-end audit's fixes: the guards that keep the client, the docs and the web player page on one set of tokens are back, the hooks are linted, and the signed-in page passes its settings and its request through context instead of long prop lists.

### Fixed
- **The token copies are held again.** `tokens.css` said a test kept `docs/tokens.css` and the web player page in step, but that test went with the simpler suite (0.84.0). `theme.test.ts` now checks that `docs/tokens.css` is the client's exactly, and that every colour the style guide shows is one `tokens.css` defines. The player page (`tools/webcopy.py`) inlines `docs/tokens.css`, which ships with the engine, in place of a hand-typed fallback that had already drifted, and styles by role (`--surface`, `--text`), not by palette name.
- **Signing out where Clerk signs in** read a stale value: `signOut`'s callback left `clerk` out of its dependencies. Found by the new lint.

### Changed
- **The hooks are linted.** ESLint runs the two hooks rules alone (`rules-of-hooks`, `exhaustive-deps`) as `npm run lint` in `web/client`, and CI runs it beside `tsc` and the tests. Each rule switched off says why.
- **Lines are drawn with the line tokens everywhere,** never a solid border (a table's cells and a rule excepted), so a line takes no room and rows don't shift by a pixel between a ringed card and a bordered list. `theme.test.ts` holds it.
- **The docs' stylesheet keeps to the tokens as the app's does:** `docs/docs.css` is now checked by every rule in `theme.test.ts` (colours by role, weights, lines, widths), its weights and lines moved onto tokens, its page width a token.
- **Layout widths are tokens:** `--sheet-w` (the Settings drawer and the request's pickers, which shared a 600px typed twice), `--chat-max`, `--landing`, `--player-w`, `--player-compact`. A width over 400px typed in pixels fails the theme test.
- **The sky's drift reads its period from the code that draws it** (`--drift`, set from `skyPaint.W`), where a `1440px` in `frame.css` had to match it by hand.
- **The tints are mixed from the roles,** not the palette, so a second theme would redefine the roles alone.
- **Icons come in named sizes** (`xs` to `xl`), each with the line weight that reads at it, plus `heavy` for the header's plus; `layers.test.ts` refuses a size or weight typed in.
- **A refused instant save says why under the control it changed:** the level's under its cards (it was at the foot of the section). One hook, `useOptimistic`, holds that error for the level, a workout's rating and `useSaved`.
- **The signed-in page provides two contexts:** `lib/account.ts` (the minutes, the background, recording without asking) for Settings and its sections, and `lib/start.ts` (the request's coaches and defaults, choosing a coach) for the request and the chat. Settings lost eight props and the chat six.
- The header's page buttons are one table (`PAGES` in `App.tsx`); the Settings sections' hidden headings use `.sr`, and the copy of it (`.cx-h`) is gone.

### For forks
- **`Icon`** takes `size` as a name (`"xs"`, `"sm"`, `"md"`, `"base"`, `"lg"`, `"xl"`: 10 to 20px) and `heavy` instead of a pixel `size` and a `weight`.
- **`Settings`** no longer takes `minutes`, `back`, `sky`, `onSky`, `skyError`, `autoRecord`, `onAutoRecord` or `autoRecordError`: provide them in `AccountContext` (`lib/account.ts`). **`Starter`** takes only `onStart` and `ask`, and **`Chat`**'s `first` only `waiting` and `onResume`: provide the rest in `StartContext` (`lib/start.ts`).
- **A stylesheet of your own** in `web/client/src/styles/` or `docs/docs.css` must draw lines with the line tokens and cap widths with tokens, or `theme.test.ts` fails. Run `npm ci` in `web/client` for the new lint packages.
- **No migration** of `me/` or the database.

## [0.99.4] - 2026-11-30

### Fixed
- **"Pick up where you left off" shows only when something waits on you.** The first screen offered any conversation from today in which the coach spoke last, which is nearly all of them, so a finished one ("You're fully set up...") came back as "Your coach asked you something". The worker now marks a conversation `asked` when the coach's last reply holds a question in bold (how the site's coach asks) or ends on a question mark (`agent.asks`), and the page offers one that was asked something, has a Record offer open, or holds a workout for later not yet scheduled ("Your workout is ready to schedule"). A conversation saved before this version carries no mark, so it's offered only for an open offer.

### Changed
- **The Workout blank opens on what you asked for last,** read from the newest workout's menu (its goal, and its focus when that's legs, upper body or core), and on "full-body workout" before a first workout. The suggestion from the log, a body part not trained this week with its "Suggested because of your log" line, is gone: balancing the week is the plan's job, and the line often named a part the request didn't. The first screen no longer runs `coverage` (`web/webapp/start.py`).
- **"Voiced by Phonon" on the first screen links to the model's page,** the repo the engine pins (`hosted.VOICE_PAGE`).

## [0.99.3] - 2026-11-30

### Fixed
- **"Finish setting me up" goes away once setup is finished.** Finishing setup removes the `setup = "quick"` line, which the engine reads as a full setup (`tools/check.py`), but the site's first screen read a missing line as "quick", so its setup line stayed for good. It now reads it as the engine does (`web/webapp/start.py`).

### Changed
- **The first screen is three sections with room between them:** the request with its button; under them, the box to write in on a row of its own (0.99.1 had put it beside the button, where it crowded the request's own action); then the other asks.

## [0.99.2] - 2026-11-30

### Changed
- **The other asks sit under the box to write in,** a fixed step below it, where on a tall screen they were pinned to the foot of the page and read as a footer. Their two sentences stack, the unfinished setup's first, and their type is a size larger (22px, from 18px) (`web/client/src/styles/request.css`).
- **Send is an outline until there's something to send,** on the first screen and in a conversation, where it was a solid grey block (`styles/chat.css`).

## [0.99.1] - 2026-11-30

### Changed
- **The first screen keeps its two ways to ask together.** The box to write in sits beside "Plan my workout" (wrapping under it on a phone) with a brighter outline, and goes back to the foot of the page once a conversation starts (`web/client/src/zones/Starter.tsx`, `chat/Chat.tsx`).
- **The other asks are a sentence, not cards.** At the foot of the first screen: "Something changed? Tell Danny about an injury or pain, your equipment or what you're into.", each underlined phrase sending its ask at once, as its card did. With setup unfinished, "You've done the quick setup. Finish setting me up for workouts that fit you better." comes first.
- **The request spans the screen.** Its lines share the width evenly, and on a wide screen its type grows (to 88px, from 70px: the new `--fs-ask` token; the sign-in page's demos keep `--fs-request`).
- **The request ends "at the moment."**, not "today.", since a workout may be planned for later, and with nothing to go easy on it reads "No physical limitations at the moment." (was "Nothing's bothering me today."). The sign-in page's demos, built from the same words, read the same; the site's agent reads both forms (`web/webapp/agent/instructions.md`), and still takes a named area as for this request only.

## [0.99.0] - 2026-11-30

### Fixed
- **A one-sided limit can't be talked round.** A code review found ordinary wording that sent the listener to the side their injury rests, and the menu gate now refuses each (`tools/menu.py`, every way round it a regression test in `tests/test_safety.py`):
  - a movement named only in its segment's label ("@@ ... | Right single-leg glute bridge"), its words saying only "the bridge";
  - a second segment after it that names no movement ("Second side: same again, now on the left, ten"): a one-sided movement now carries into the segments after it until another movement is named, where a side word stops the build only with a count or a turn ("Shake out both legs" in the rest still passes);
  - turn words in other forms: "switching legs", "switching sides", "swapping sides", "changing legs", "alternates";
  - work for the other side said gently: "Then the left leg, nice and easy", "Then ten on the left, feel the squeeze". A gentle word now excuses a side word only when the sentence gives no dose or turn; the resting side's care ("Notice how that left knee feels", "Keep the left leg relaxed") is still only a warning;
  - a story that turns the listener ("[story] Now switch legs while I tell you. [/story]"), and one that gives an off-menu movement as an instruction with no "you" in it ("Drop and give me ten burpees"); a story's bare "left" or "right" ("He left you with three options") still passes;
  - a negated skip: "Don't skip the burpees" and "Do them like burpees" are instructions, where "Skip the burpees" and "It feels like burpees" stay excused.
  Every shipped demo and ready-made draft gets the same verdict as before.
- **No recording for free, and no refunded minutes kept.** On the site's minutes ledger (`web/webapp/minutes.py`):
  - a recording whose hold the sweep had handed back (its turn reaped while it still ran) and that then stored its MP3 is held again, rather than kept for nothing (and, before, its script's next recording was free too);
  - a refund made while a recording's minutes were held takes what it was short from them when they're handed back;
  - a refund that Stripe delivers before its payment is recorded, so the payment is never credited, and the sale is booked refunded (for a deleted account too);
  - a turn that records twice on its own (its first build failed) re-prices its one hold, and counts the day's allowance once.
- **A database error isn't "today's allowance".** The worker's recording reservation logs what failed and no longer tells the listener their allowance ran out.
- **A build's every stop leaves its outcome line,** a name, a draft or a profile it can't use included (stage `start`); and a menu that can't be read stops the build at the menu check with its reason, where it crashed (exit 70).
- **Even sides counts a switch said in words** ("Switch sides, and go."), not only a switch marker.
- **The repeat check no longer matches on the listener's interests.** A story's "Why it's theirs" notes are left out of the words a told title is matched against, so a told title made of the listener's topics no longer drops every new story on them; a told list that can't be read is logged.

### Changed
- **Billed speech is sent again at most once.** A web coach's speech call that meets a server error or a timeout after sending may already have been charged, so it's resent once, not up to six times (`cloud.request(..., billed=True)`); a rate limit or a refused connection keeps every try.
- **The voice service:** each batch carries its voice's clip-cache key, and the service refuses (409) one that isn't its own voice file, so a site and a voice service out of step never cache the wrong voice; a batch whose client has gone is skipped, or stopped between clips; one loaded voice per coach, and no second warm for a coach loaded or warming; a too-deeply nested request is a 400. The client checks a verdict's `takes` before it caches any clip of the batch.
- `cloud` uses `net`'s TLS context, with its certificate fallbacks. `menu.gate` lost its `strict` option, which nothing but tests passed: a lint and a build hold the menu alike.

### Not done
- From the same review, left for later: splitting the longest functions (`tts_build.lint`, `render._run`, `worker._turn`, `web/webapp/agent/`); a voice service 422 still drops its batch's good clips; one `[reps]` spanning both sides of a counted set isn't split for even sides; a hold open when its purchase is refunded and then kept isn't recovered. Still to confirm by hand: that a real Stripe refund's Charge carries the purchase's metadata, and that Fly's proxy closes the voice service's connection when the client gives up (else a left batch still renders to its end).

### For forks
- **Drafts:** the menu gate is stricter (above). A draft for a one-sided limit that turns to the other side in a later segment, a story or a gentle sentence is now refused: keep every segment after a one-sided set, until another movement is named, to its side.
- **`menu.gate`** takes no `strict` argument; drop it from any call.
- **`cloud.request`** has a `billed` argument; a service module of your own should pass `billed=True` on its speech call.
- **The voice app** must be redeployed with the site (CI does it, since its source changed). Either order is safe: an older service ignores the voice key, and the new one speaks a batch without one.
- **No migration.** The ledger keeps its rows' kinds: a re-held recording is a kept `record` row with ref `<job>:kept`, a refund row may be 0 minutes (before its payment) and may grow when a hold it was short from is handed back.

## [0.98.0] - 2026-11-30

### Changed
- **Both sides of a set get the same time.** The lint lays out each timed set that switches sides, as the render will, and refuses one whose sides run more than six seconds or a quarter apart (`tts_build.side_checks`). A 20-minute stretch had told each story whole on the first side, so in all four two-sided stretches the first side ran about three times the second, under a label that said "thirty seconds a side". In the writers' room, the host now tells a story in such a set half on each side, each half in its own `[story]` ... `[/story]`, and the trainer's review knows how to fix one that comes back uneven. `knowledge/script.md` says the same for every writer.
- **A story told before stays told.** The Plante mask story was told three times in a month: it was logged by title alone ("Jacques Plante introduces the goalie face mask"), and the repeat check looked only in a story's opening 40 words, so a retelling from another angle got past it. The check now looks for a told title's words anywhere in the story's notes (`writers.retold`). The researcher is shown every story told in the last year, as a list never to come back to. And a story the researcher writes again in place of a repeat is checked too: before, that second pass went to the host unchecked.
- **The host writes closer to what's true.** The host's guide now forbids moving a date to make a story timely ("late November" for the first), rounding a claim up past the notes ("standard for every goalie"), or tying a story to the listener's other topics with a fact of its own. It also covers leading a breathing set breath by breath rather than leaving it quiet, greeting for the real time of day (not "this morning" at 1 AM), and naming only the sounds the workout has (no "buzzer"). The researcher drops a piece whose source leaves a person half-named or doesn't say why it matters.

### Fixed
- **`pull` works with Clerk sign-in.** The site signs in through Clerk, so `pull`'s username and password sign-in had answered 404. `./harmonicfitness pull --link` signs in instead with a one-time link from the site (Settings > Account, a link for another device), read from the clipboard and never shown. A password sign-in that meets Clerk now says so. `sync` still needs a password.

### Faster
- **The voice service loads while the writers write.** When a skeleton goes to the writers, the site sends `coaches warm` (a new engine command): the voice service's new `POST /warm` (token-guarded, like `/render`) loads the coach and the take checker in the background. The recording's first batch no longer waits about 38 s for them. Nothing is rendered or billed beyond the machine's seconds, which the recording would spend anyway.
- **No second research request when the places are already covered.** Once the skeleton is known, its places for a piece tell the researcher's repeat handling how many new stories it needs. Enough left after the repeats are dropped means no rewrite (one had held the host up 16 s), and a shortfall asks again for only that many.
- **The worker's log names what a failed lint found** (silence, a time check, uneven sides, a long paragraph, reps timing and more), where it had said "no line issue".

### For forks
- **Drafts:** a draft whose timed set runs its two sides unequal is now refused by the lint. Tell a set's story half on each side, or give the shorter side cues and fixed holds. No shipped draft trips it.
- **The voice app** has a new route, `POST /warm`, and must be redeployed with the site (CI does it, since its source changed); a site on 0.98.0 talking to an older voice app just gets a 404 from `coaches warm` and loads on the first batch as before.
- **`net.opener("stay")`** is a new redirect mode: a redirect is handed back as the answer (an `HTTPError` with its headers), never followed. `pull`'s link sign-in uses it to read the session cookie from the site's 303.

## [0.97.0] - 2026-11-30

### Changed
- **A release deploys in about a minute again.** The voice service is redeployed only when something it runs changed since the commit it runs: a release's bump of the project's own version in `pyproject.toml` and `uv.lock` no longer counts (a dependency change still does). 0.96.1's deploy took six minutes, almost five of them rebuilding a voice service nothing had changed in.
- **The voice image keeps its models between builds.** `Dockerfile.voice` fetches Phonon and the take checker in a stage of their own, which reads only `tools/voices.py` and the six modules it loads, so a code change rebuilds without downloading both models again.

### For forks
- Nothing to migrate. `Dockerfile.voice` now has a `models` stage that installs `huggingface_hub` at uv.lock's Linux version (1.33.0): raise it there if uv.lock moves it. If `tools/voices.py` comes to import another of the engine's modules, add that module to the stage's `COPY` line (the build fails at the download if one is missing).

## [0.96.1] - 2026-11-29

### Fixed
- **The site's Coaches page shows all ten coaches, each with its sample.** A listener whose copy of their folder on the site held a coach of their own (synced from a computer before 0.95.0) named as a stock coach, as "Coach Jess", lost that stock coach from the page: an own coach hides a stock one of the same name. On the site no own coach can record, so the engine there no longer sees their folders (`hosted.engine_files`); they stay in the listener's files, untouched. And every stock coach now offers its sample, which is on the media bucket, where the page had looked only for one in the coach's own folder ("No sample yet").

## [0.96.0] - 2026-11-29

### Changed
- **The site speaks with Phonon, on a voice service of its own.** A recording on the hosted site now uses only the ten stock local coaches (Jess, Amy, Zoey, Tina, Harper, Jake, Danny, Chris, Mike and Russell), Coach Mike by default, spoken by Phonon on a private Fly app, `harmonicfitness-voice` (`web/voiceservice/`, `Dockerfile.voice`, `fly.voice.toml`). It also runs the take check (Parakeet, up to four takes), so the site's takes are checked as a computer's are. The site's twelve Gemini-voiced OpenRouter coaches left the site (they stay in the engine, for listeners on their own computers).
  - **Cheaper:** about 1.3 cents of voice for a 40-minute workout, where Gemini Flash Lite TTS cost about 28 to 43 cents. The service is a performance-2x machine (4 GB, `iad`) that starts on a request and stops when idle, so it costs nothing between recordings. Measured on the deployed service, 2026-11-29: warm, 0.33 s of machine time per second of speech with the take check; the first batch after a stop adds about 38 s of model loading; the stopped machine answers over Flycast in about 2 s. The site's voice cost is the machine's busy seconds times `VOICE_USD_PER_SECOND` (0.0917/3600, an estimate). That booked cost leaves out the minutes the machine stays up idle after its last request before Fly stops it (it stopped 409 s after the last request when measured), about a cent more per recording, or per run of recordings close together. Minute packs are unchanged.
  - **No fallback:** with the service down, a recording fails with the site's existing "isn't answering" wording and the listener's minutes are released; there is no second voice. With either secret missing, the site offers no recording.
  - **Private:** no public address, only Flycast, with a bearer token. `net.allowed_base` allows plain http only for a `.flycast` or `.internal` host, and only the address in `HARMONICFITNESS_VOICE_URL`.
- **A local coach can speak through the service:** with `HARMONICFITNESS_VOICE_URL` and `HARMONICFITNESS_VOICE_TOKEN` set, `tools/render.py` uses a `remote` backend (`tools/voiceclient.py`) in place of Phonon on the machine: batches of at most 24 clips of at most 600 characters, each closed before its predicted speech passes two minutes (a longer line goes alone), so no request runs long (a cold 532 s batch once took 222 s, against the client's 240 s wait); one retry of a dropped batch, a few seconds later, then `VoiceServiceError` (exit 1). A line the service can't speak (its 422) stops the build with `RenderStopped` and the service's reason, which the site passes on as the script's to fix, never as the service being down. Fly's proxy holds a silent request up to 600 s (`idle_timeout` in `fly.voice.toml`). The service's runtime must match the engine's pins.
- **Each listener's saved coach moves with the change** (migration 028): a retired hosted coach goes to the same-gender Phonon coach, and anything else not hosted becomes Coach Mike (null, the default). The same table is `hosted.RETIRED`, so a workout logged after the coach was chosen, which names the old coach, keeps the listener on its match (the first screen, the turn's coach and a coach the model names) rather than Coach Mike.
- **CI deploys the voice app first,** before the site, only when what its image is built from changed since the commit it runs (`HARMONICFITNESS_VOICE_COMMIT`, set by each deploy and read back from its machines; anything unclear deploys), then starts it and waits for its health check to pass.

### Docs
- `CLAUDE.md` (the voice service, the hosted cost, `net`'s one exception, web mode), `web/README.md` (the site's secrets, the coaches that speak here, the voice app and its deploy), `README.md`, `knowledge/voices.md`, `docs/index.html` and `me.example/settings.toml` say the site speaks Phonon through the voice service. `README.md`'s coach counts are corrected (forty-three stock coaches).

### For forks
- **Two new secrets, one value:** `HARMONICFITNESS_VOICE_TOKEN` on both the site (`fly secrets set`) and the voice app (`fly secrets set -a harmonicfitness-voice`), and `HARMONICFITNESS_VOICE_URL` (`http://harmonicfitness-voice.flycast`) on the site only, never on the voice app. Without both, the site offers no recording.
- **The voice app:** make it with `fly apps create harmonicfitness-voice`, give it a private address only (`fly ips allocate-v6 --private -a harmonicfitness-voice`, never a plain `fly ips allocate`) and deploy with `fly deploy -c fly.voice.toml --ha=false` (one machine; CI also passes `--env HARMONICFITNESS_VOICE_COMMIT=<commit>`, so a deploy by hand without it makes the next CI run deploy again). For CI, add the GitHub secret `FLY_VOICE_API_TOKEN` (`fly tokens create deploy -a harmonicfitness-voice`), or the deploy job fails on a change to what the voice image is built from.
- **Code:** a voice service is a new backend, `remote`, in `tools/render.py` and `tools/voiceclient.py`; `VoiceServiceError` is exit 1. `hosted.speaks` is true for the ten stock local coaches only.
- **Migration 028** runs when the site starts and rewrites `users` coach values; read its comments for the table of coaches.
- **No change to `me/`:** a listener's own computer is unaffected; the Gemini-voiced coaches still speak there with an OpenRouter key.

## [0.95.0] - 2026-11-29

### Changed
- **The local voice is Phonon 31M, not Pocket TTS.** Phonon (Gradium, Apache 2.0, built on Kyutai's Pocket TTS and Mimi) runs through the `ptts` 0.8.0 runtime, with no PyTorch, from the public `gradium/phonon-31m-en` (8-bit, about 65 MB, pinned) in `models/phonon-31m-en/`: fetched with no login and no Authorization header, each file checked by SHA-256.
  - **Local voices now run on every computer with a `ptts` wheel:** Apple Silicon and Intel Macs, Windows x64 and Arm, Linux x86_64 and aarch64. An Intel Mac could not run them before.
  - **The download is much smaller:** about 65 MB for the voice, against about 0.4 GB for Pocket plus PyTorch, and the Parakeet take checker (about 2.5 GB) is unchanged.
  - **One setup extra, `local`,** replaces `cpu` and `cuda`; `setup` rewrites an older marker to `local`.
  - **Speed:** about 16 times faster than real time on an Apple Silicon Mac. Measured on Fly's performance-2x (2 CPUs, 2026-11-29): 0.17 s of compute per second of speech and 158 MB for the voice alone; with the take check, a whole render takes 0.31 s per second of speech and peaks at 3.5 GB.
- **Ten new stock local coaches,** cast from Phonon's US catalog voices by ear, all neutral American: Coach Jess, Amy, Zoey, Tina and Harper (women), and Coach Jake, Danny, Chris, Mike and Russell (men). Coach Mike is the stand-in. The old ten are aliases that find them: Andy (and Demo) is Mike, Marcus is Danny, Theo is Jake, Sam is Russell, Callum is Chris, Maya is Jess, Claire is Tina, Rosa is Harper, Helen is Zoey and Kate is Amy, so a log line or a last coach still resolves. A listener's own coach of the same name hides the stock coach's name, never its old names (`check` notes the clash), so a log naming Coach Maya stays on the free local Coach Jess. That coach is handed on by its folder name (`get coach` and the log say `coach-jess-local`), and a stock web coach's made copy (Reed, Ellis, Owen) is meant to win and gets no note.
- **Pace and cues:** speech runs at `duration_delta` 0.4 (`voices.SLOW`), and counts and cues are lone clips at 0.0, one per beat. The go cue is "Go." with a full stop (an exclamation mark came out high-pitched); rest and hold are "Rest," and "Hold," with a comma (a full stop added a syllable); Coach Tina's ten is "Ten,". A take is not reproducible from its seed, so a chosen count or cue is kept as its WAV, and the coach maker keeps what was heard.
- **A build with nothing that speaks here** still takes a web coach, never a local one that can't run.
- **The smoke test's opening is ten words shorter,** so it fits the slower coaches.
- **Each stock local coach's pace is measured from about three minutes of speech:** its sample's takes with the lines of the smoke test and `knowledge/pace-sample.draft.txt`, spoken only to be measured. The sample's five lines alone read about 5 percent faster than the demo renders did, pooled per coach (Coach Zoey 12.10 weighted characters a second, her renders 11.50; Coach Chris 12.76, his 12.15).
- **The home page's seven demo clips are re-made (demos v2),** voiced by the stock local coaches Tina (Jo, Ines, Frank), Chris (Lena, Mo) and Zoey (Ben, Ravi): rendered on this computer, free, with no keys, the same scripts with only the coach's name changed and lines trimmed to the slower pace. The v1 clips (ElevenLabs) stay at `demos/v1/`; the sign-in page plays `demos/v2/`. Jo's full draft moves two "halfway" lines, outside its clip, so it passes 0.93.0's time-check lint at Coach Tina's pace. The five ready-made workouts are unchanged, still on ElevenLabs' stock voices.
- **All ten new coaches' 45-second samples** are on the media bucket and listed in `coaches/samples.json`.
- **Every Phonon model file is pinned by SHA-256** (`config.json` and `tokenizer.json` were not), and setup fetches a damaged one again. `./harmonicfitness models` lists `models/phonon-31m-en/`, and `models adopt` moves no Phonon cache.
- **A recorded number is chosen** from the takes heard alone when any pass, and from takes heard only in a short count otherwise (maintainer's cue tools; four clips changed).
- **The ten local coaches' `[character]` lines** say how each talks, never what to do.
- **The dead "experimental" local tier** is gone from `doctor` and the routes: the readiness check says only fast or no for a local voice.

### Removed
- **Pocket TTS and PyTorch,** with the old ten coaches' clips, `pocket.safetensors` and Qwen3 design tools (`coachmaker/design.py`, `design_worker.py`, `export_pocket.py`, `pick.py`, `rekey_pace.py`).
- **`build --model`** (a local coach's model is the one pinned in `tools/voices.py`).

### Docs
- `CLAUDE.md`, `README.md`, `knowledge/voices.md`, `knowledge/tts-rules.md`, `docs/`, the `setup` and `coach` skills and `SHARE-HARMONIC.md` name Phonon, the ten coaches, the demos on local coaches and the new download size; the Codex rule no longer says a local voice needs a GPU.

### For forks
- **Setup:** the `cpu` and `cuda` extras are one `local` extra. `./harmonicfitness setup` rewrites `.venv/.harmonicfitness-extra`; run it again, then `./harmonicfitness setup --local` to fetch Phonon. PyTorch and `pocket-tts` leave `uv.lock`; the old `models/` Pocket folder can be deleted (`./harmonicfitness models` lists it).
- **Coaches:** the ten stock local coaches are replaced and the old names are aliases. A local coach of your own is not supported (as since 0.15.0). A stock local `persona.md` now reads `[local] engine = "phonon"`, `voice_id` and `slow`, with `voice.safetensors` in place of `clip.wav` and `pocket.safetensors`.
- **Code:** `build --model` and `BuildOptions.model` are gone. `engines.public_only`, `torch_device`, `cuda_available` and the Pocket pins (`voices.POCKET_*`, `GATED_POCKET`, `BACKEND`) are gone. `counts.folder` takes the coach's folder, not its clip. `Persona.has_clip` and `clip` (and `clip_words`) are replaced by `has_voice` and `voice_file`. The local voice dict has no `generate` key.
- **A hidden stock coach:** `personas.lookup` and `coachpick.default()` find a stock coach an own coach's name hid by its old names and its folder name, never by its name, and `context` (`get coach`) returns `coachpick.handle(coach)`, the folder name, for it. `./harmonicfitness check` notes the clash. The `experimental` value of the readiness check's `local_hw` is gone.
- **Clip cache:** every local clip is voiced again once: the cache key holds the voice's identity and runtime.

## [0.94.0] - 2026-11-28

### Added
- **`./harmonicfitness` runs from PowerShell on Windows,** so Codex and Antigravity, whose shells are PowerShell there, can run HarmonicFitness on a PC. `harmonicfitness.cmd`, beside the shell script, finds Git for Windows' own `bash.exe` (by `where git`, then its usual install folders; never the `bash` on PATH, which in PowerShell is often WSL's), hands it the same command and passes its exit code back. PowerShell 7 and Windows PowerShell 5.1 both pick the `.cmd` for `./harmonicfitness`, so the command is typed, allowed and matched the same on every system, and `.codex/rules/` and the Antigravity allow list are unchanged. In cmd it's `.\harmonicfitness`. Without Git for Windows it says where to get it and exits 1. `HARMONICFITNESS_BASH` names another `bash.exe`.

### Changed
- **`.gitattributes` checks out `*.cmd` with CRLF** (everything else stays LF), since cmd reads a batch file with LF endings wrongly; `test_contract` holds it.
- **`AGENTS.md` has an "On Windows" section** (`tools/harness.py`): type `./harmonicfitness` as written, never through `bash`, `sh` or `wsl`; ask the listener to install Git for Windows when it's missing; the PowerShell forms of the skills' other shell lines (`Test-Path`, `Get-Command git`, `$HOME`).
- **The setup skill** says what to do on a PC without Git for Windows, and gives each delivery service's folder on Windows as well as a Mac (iCloud for Windows `~/iCloudDrive`, Dropbox `~/Dropbox`, Google Drive `G:/My Drive`).
- **`me.example/settings.toml`** shows `deliver_to` examples for a Mac, Windows and both.

### Docs
- The README (What you need, Start here for Antigravity, the terminal line, Where it runs, and the steps for an assistant setting someone up, now naming Antigravity in the first), `CLAUDE.md`, `docs/index.html` and `SHARE-HARMONIC.md` say Git for Windows comes first on a PC and how the commands reach Git Bash from PowerShell.

### For forks
- **Keep `harmonicfitness.cmd` and the `*.cmd text eol=crlf` line in `.gitattributes`**: without them, Codex and Antigravity on Windows can't run any command. If you renamed the entry point, rename the `.cmd` to match and change its `HF_SCRIPT` line.
- **Your own `me/settings.toml` is unchanged;** the new examples are only in the template. A Windows listener's `deliver_to` uses forward slashes, as before.

## [0.93.0] - 2026-11-28

### Changed
- **A time the coach says is true when it's heard.** A web script of 2026-11-22 said "twenty-two seconds down", "fifteen seconds left" and "ten seconds left" a few seconds apart: each line was placed by its words, and a timed set's spare time went to its bare `[hold]` before them, so they all played just before the rest cue. The lint (`tts_build.time_checks`) now lays each segment out as the render will and refuses a time check more than four seconds off, or three tenths of the time said (`TIME_SLACK`):
  - "N seconds left", "to go", "remaining", "last N seconds", "N more seconds" and "a minute left", measured to the next cue or count, or the segment's end;
  - "N seconds down", "in" or "done", measured from the go or switch;
  - "halfway", against the middle of the work.
  
  Not checked: a story's own clock ("ten seconds left in the final"), anything before the go (a tempo like "three seconds down"), a tempo under five seconds, and halfway in a set counted by `[reps]`.
- **The writers are told where a time check goes:** `knowledge/tts-rules.md` (Markers, "A time said is a time true"), `knowledge/script.md` (the timed set's worked example now ends `Last ten seconds, ... [hold 4s] [count 5 rest]`), and the web app's trainer and review prompts. After "ten seconds left", only short cues and fixed holds up to the cue, about ten seconds in all; the bare `[hold]` goes before the time check, never after it.
- **The demo and ready-made drafts are fixed to pass it** (frank, jo, lena, mo, ravi, ready-strength): time checks with nothing after them say no number ("Last few seconds"), "last ten seconds" followed by a four-second hold now gets seven, and halfway lines that came early or late have moved. The published clips and workouts are unchanged.

### For forks
- **A draft that linted clean may now be refused** for a time check in the wrong place. Run `./harmonicfitness build <draft> "<name>" --lint-only --coach "<coach>"` on any draft you keep and re-make; for each "takes the coach's word for the time" line, move the time check, give it fixed holds up to the cue, or drop its number. Your own worked examples or prompts that end a set with "Last ten seconds. [cue rest]" teach the old way: follow `knowledge/script.md`'s example.

## [0.92.1] - 2026-11-26

### Fixed
- **The admin screen is no longer blank under an ad blocker.** Its classes started `ad-`, and EasyList, the list most ad blockers use, hides `.ad-block`, `.ad-head`, `.ad-span`, `.ad-table`, `.ad-scroll`, `.ad-note` and `.ad-bar` on every site, which took everything under the range buttons. They now start `bk-` (books), and `admin.css` says why.

### For forks
- Nothing to migrate.

## [0.92.0] - 2026-11-22

### Changed
- **The researcher is asked for the places a session really has** (`writers.PIECES_A_MINUTE`, 1.15 a minute: 23 for a 20-minute session, from 18), so the second research request is rarely needed. Skeletons had 20 to 23 places, and in 7 of 14 paid runs the top-up wrote the rest at 2 to 6 cents, with searches it was told to keep to one and made up to four of: OpenRouter doesn't hold a search limit on Gemini either. A piece more costs about a twenty-fifth of a cent. In five rooms on the bench, one needed a top-up.

### Removed
- **The 2026-11-10 token bench's run files** (`docs/benchmark-script-writing/`): its figures are kept in `web/bench/README.md` and where they were cited.

### Docs
- `CLAUDE.md`, `docs/index.html` and `web/README.md` say the trainer's review runs only when the build's check finds something, how many pieces and searches the researcher is asked for, and that the host is given the listener's Never bring up list.
- `web/bench/README.md` documents the room run alone and written by Claude (`room.py`, `claude_cli.py`), the host asked again (`host.py`) and the blind read by Opus (`judge.py`), with the results of 2026-11-22: what was kept, and what was tried and dropped (the trainer's notes by code, a room with no trainer, the host at LOW).

### For forks
- Nothing to migrate. A link to `docs/benchmark-script-writing/` no longer resolves: its figures are in `web/bench/README.md`.

## [0.91.3] - 2026-11-22

### Changed
- **The web app's script costs about a fifth less** (three paid 20-minute runs: $0.17 to $0.22, against $0.21 to $0.27 before), from three changes to the writers' room:
  - **One research pass, on a search budget** (`writers.SEARCHES`, `PIECES_A_MINUTE`): the researcher is asked for the places a session of its length has had, may search at most four times and makes each search feed several pieces; the top-up writes from what was found, with one more search at most. Searches were the biggest cost (six to ten a script, about 1.4 cents each); now four or five.
  - **A script the build's check passes goes without a review:** the check holds the opening's rules, the sides and the menu in code, and a review of a clean script spent a request restyling it. A script a story was taken out of is still reviewed.
  - **The planning agent no longer looks up the movements' coaching notes** (`movements --about`) before the skeleton: the writers read them themselves.
- **The host and the review are given the listener's Never bring up list:** the host is handed the date and the weather, and named the weekday to a listener whose list rules it out.

### Fixed
- **The opening's made-by-AI line may be spelled out** ("an A I"): the menu check refused it as no AI line.
- **The trainer gets the menu's entries for every planned movement** when the `movements:` line names them by name rather than id ("wall slide"): it got none, and with them lost the light-only, one-side and easier and harder lines.
- **A check-in limit the same as a `health.md` row is listed once in the brief:** printed twice, the writers read two limits. A stricter level or the other side from the check-in is still listed.

### Maintainers
- The bench (`web/bench/`) gains `room.py` (the writers' room alone on a recorded run, written by Claude through `claude -p`), `host.py` (the host asked again on a recorded prompt), `judge.py` (a blind pairwise read by Opus, run as subagents) and `claude_cli.py`; `run_one.py` builds a model each turn and the bench asks for Coach Ana.

### For forks
- Nothing to migrate.

## [0.91.2] - 2026-11-22

### Fixed
- **A story's topic written with the listener's note is logged** (`content log`, `content thread`): the researcher often gives a topic as the plan lists it, note and all ("Music: jazz (Miles Davis) and new albums"), and `content log` refused it as no topic of theirs, and with it the whole session's log. On the web app that left the sessions of 2026-11-05, 11-08 and 11-10 unrecorded, so their stories could come round again. A topic with a note after its colon is now taken as the topic it names.

### For forks
- Nothing to migrate.

## [0.91.1] - 2026-11-22

### Changed
- **The web app catches a story retold in other words** (`writers.retold`): each story the writers tell is now logged with its key words (the names, numbers and content words that stay when it's reworded), and each new story the researcher brings is matched against a year of them, the rarer words counting more, besides the title check as before. On the 2026-11-22 sessions it caught 13 of the 16 stories retold under new titles (Voyager, Toy Story, the MIT ultrasound patch, the NBER persistence paper and others), and of the 20 new stories flagged only a rye debate told after a rye review. Items logged before this have no key words and are matched by their titles alone.
- **`content log` takes an item's key words** as a sixth field: `"topic | format | title | source | stock slug | key words"` (lowercase, by spaces, at most 80), kept as `keys` in told.jsonl. `content plan --json`'s `told_checked` is now `[{title, keys}]`, not titles alone.

### Fixed
- A `|` in a researched story's title or source no longer breaks the site's log line for it: it's written as `/`.

### For forks
- Nothing to migrate. A tool that read 0.91.0's `told_checked` as a list of titles reads each item's `title`.

## [0.91.0] - 2026-11-22

### Changed
- **A lasting story is kept from coming round again for six months, not thirty days** (`content plan`): news (quick hits, roundups, big stories, what's on, on this day) is still listed for thirty days, since it's stale after that, but every other format (an explainer, a quiz, a profile, a number, a research summary) is listed for 180. Those stay true, so a researcher found them again within weeks once the thirty days had passed. The plan's heading is now "Told before: news in the last 30 days, the lasting formats in the last 180".
- **The web app checks each researched story against a full year of what's been told** (`writers.checked_titles`): the check runs in code, after the researcher writes, so the year costs nothing in the prompt. `content plan --json` has two new keys for it: `lasting_days` and `told_checked` (every title told in the last 365 days).

### For forks
- Nothing to migrate. A fork that reads the plan's "Told in the last 30 days" heading by its words should read "Told before" instead; `told_recent` in `--json` keeps its shape and now holds the longer list.

## [0.90.3] - 2026-11-22

### Fixed
- **Every story a long session tells is recorded again** (web app, `agent.log_after`): the site logged the writers' stories in one `content log` with an `--item` per story, and a session with more than 27 (a 40-minute one tells about 36) went over the cap on a command's arguments and was refused whole. Nothing it told was recorded, so the next day's researcher, not seeing it, told much of it again. The site now logs them in batches under the cap.
- **`web/env-sync.ps1` runs in Windows PowerShell 5.1:** the Fly CLI's "Connecting to..." line on stderr stopped the script before it read anything.

### For forks
- Nothing to migrate. Stories told before this release by sessions over 27 stories weren't recorded, so they may come round once more.

## [0.90.2] - 2026-11-22

### Added
- **`web/env-sync.sh` and `web/env-sync.ps1`** (maintainer only): fill the repo's `.env` on another computer with the live site's keys from its Fly secrets (OpenRouter and Clerk; `--bucket` adds the media bucket's), never printing one and keeping every other line. Live Stripe keys, the database and the master key are never copied; keys that live only on your own computers are named for you to add.

### Fixed
- **Promotion codes work at checkout** (`billing.checkout`): Stripe's page now offers "Add promotion code", for a code made from a coupon in Stripe. A discounted sale goes in the books at what was paid, and a code for the whole price ("no payment required") still credits the pack's minutes. A code never changes which pack's minutes are given.

### For forks
- Nothing to migrate. To offer a discount, make a coupon in Stripe and a promotion code from it: buyers type the code.

## [0.90.1] - 2026-11-22

### Fixed
- **Back from Stripe's checkout page gives the Buy button back** (`lib/useAction.ts`): the browser restored the page from its memory with the button still saying "Opening…", and nothing could press it. A button held busy for a page that goes away on its own is now released when the browser brings the page back.

### For forks
- Nothing to migrate.

## [0.90.0] - 2026-11-22

Shorter rests, set by research. A 30-minute timed session had rested about nine minutes for thirteen and a half of work, thirty seconds after every station; now a loop of stations only switches between them, and rests after the whole loop.

### Changed
- **A switch between movements** (`transition_seconds` in the strength dose, `knowledge/sessions.toml`): 20 to 30 seconds for a novice, 10 to 20 experienced, 10 to 15 advanced, between the stations of a timed loop or a circuit and between the two halves of a pair. It carries the next movement's setup, and never a story. After Ramos-Campo's meta-analysis of resistance circuits (10 to 30 s between exercises), Paz's trial of opposing pairs (no rest to a minute between the halves) and Klika and Jordan's bodyweight circuit (10 s to switch).
- **A timed loop is four to six stations** (`loop_stations`), never one pair repeated, and rests 60 to 90 seconds between rounds (was 30 to 60 after every station), after the American College of Sports Medicine's under 90 seconds for light-load work and Singer's meta-analysis (little gained past 60 to 90 seconds).
- **A pair rests after the pair**, not a minute between its halves.
- **The brief** shows the switch with the doses, says how each format rests, and works out a timed set's time from them (`brief._timed_set_seconds`). `knowledge/programming.md`'s Rest and pairing has the sources and the rule; `knowledge/script.md` says a switch is no rest and carries no story.

### For forks
- Nothing to migrate. `knowledge/sessions.toml`'s strength doses need `transition_seconds` for each level (the check refuses a table without it), and a timed method's `rest_seconds` is now the rest between rounds.

## [0.89.0] - 2026-11-22

A recording no longer fails because OpenRouter is busy with other requests on the same account, and the web app no longer tells a listener to check a key they don't have.

### Fixed
- **A busy account waits instead of failing** (`cloud._settling`): OpenRouter refuses a request with a 402 when its worst-case cost, added to every request still running on the account, is more than the credit left, and asks to retry once those settle. That refusal comes before anything is made, so the engine now waits and sends it again, as it does a 429 (with backoff, within the request's five minutes). A 402 for an account truly out of credit still stops at once and is never sent again.
- **No key talk on the web app** (`keys.WEB_NO_KEYS`, `keys.WEB_COACHES`): a refused recording says it's the site's own account and to try again in a while; a coach whose service the site doesn't use points to the Coaches page; and the `keys` commands say there's no key to add. The engine no longer says "Check the key in HarmonicFitness's settings, under Keys".

### For forks
- Nothing to migrate. `keys.APP_SETTINGS` is gone; anything that used it says what the web app now says instead.

## [0.88.0] - 2026-11-22

The web app runs only one way now: the site's own key writes and speaks every workout, and listeners pay in minutes. The "bring your own keys" mode is gone. Minutes cost half what they did, and Settings' Minutes tab is easier to read.

### Changed
- **Minutes cost half as much** (`minutes.PACKS`): 120 minutes for $5, 280 for $10, 640 for $20. The dollar prices and the Stripe lookup keys are unchanged, so a checkout opened before the release, a refund and the books still find their pack.
- **The Minutes tab** (`zones/settings/MinutesBox.tsx`): the packs are three cards side by side (stacked on a phone), each with its minutes, how many half-hour workouts that is, the price, the price a minute and the saving, with the best value marked. Its wording is shorter.
- **`stripe_setup` updates a pack's product** in Stripe when its name or description no longer says its minutes, as well as its tax code.
- **`OPENROUTER_API_KEY` is required** (`webapp/config.py`): the site's own key, which writes and speaks every workout. The server won't start without it.

### Removed
- **Listeners' own keys:** the Keys tab, the first screen's "add one key" welcome, the key, writer and balance routes (`/api/keys`, `/api/writer`, `/api/balances`) and the balance job, the choice of Claude, ChatGPT or Gemini to write with, and prices in dollars on the Record and Schedule cards. `webapp/keystore.py` is now `webapp/prefs.py` and keeps only the listener's coach, background and Record without asking.
- **`./harmonicfitness keys upload`** (`tools/webkeys.py`), which sent keys from `me/.env` to the web app.
- **`HARMONICFITNESS_HOSTED` and `HARMONICFITNESS_PROVIDERS`** are no longer read.

### For forks
- Set `OPENROUTER_API_KEY` on the web and worker services before deploying; `HARMONICFITNESS_HOSTED` and `HARMONICFITNESS_PROVIDERS` can be unset.
- Migration 027 runs at start and **deletes the keys listeners stored** (`user_keys`) and their choice of writer (`users.writer`). It can't be undone.
- Run `cd web && python -m webapp.stripe_setup --site <address> --env ../.env` once so each pack's product in Stripe names its new minutes.
- `web/dev.sh` needs `OPENROUTER_API_KEY` in the repo's `.env`.
- Anything calling `keys upload` must stop: the command is gone.

## [0.87.0] - 2026-11-22

An admin screen for the hosted site: how it's used, what it earns and what it costs. Revenue is the minute packs sold through Stripe; the cost of goods is OpenRouter (the writing and the voices) and Fly (the machines). Costs are captured from this release on, and anything not yet tracked says so instead of reading as $0.

### Added
- **The Admin page** (`zones/Admin.tsx`; `GET /api/admin/books?days=`, `webapp/books.py`), for 7, 30 or 90 days or all time: net revenue, costs, profit and margin; a profit and loss with Stripe's fee (estimated at 2.9% + 30¢), OpenRouter's writing, voices and spend no job claimed, and Fly; money in against money out day by day (each bar's numbers on hover, and as a table); what a minute sells for and costs to make; who's using it; and each listener (username and numbers only).
- **Only named admins** (`HARMONICFITNESS_ADMINS`, account ids, never usernames) see it; anyone else gets 404. `python -m webapp.admin id <username>` prints an account's id.
- **Sales kept for the books** (migration 026, `sales`): each paid pack at what was paid, written with its minutes, kept when the account is deleted, and a full refund taken back once. Earlier purchases are backfilled from the ledger.
- **What OpenRouter charged** (`webapp/costs.py`, `costs`): every model reply's own charge, added up across the conversation, the writers' room and the enricher and written as the job ends however it ends; a recording's voice at the engine's estimate, marked estimated. OpenRouter's own daily count for the site's key is read every ten minutes (`provider_spend`), so spend no job claimed shows. The worker's log line for a turn says what it cost.
- **Fly's cost, estimated** (`webapp/fly.py`) from the machines and volumes running, read with a read-only token (`FLY_API_TOKEN`) and priced at Fly's published rates; what it leaves out (the shared Postgres cluster, the media bucket, bandwidth) is said on the screen.

### For forks
- Migration 026 runs at start and backfills `sales` from the ledger at the packs' current prices.
- To use the screen: set `HARMONICFITNESS_ADMINS` to your account id (`cd web && python -m webapp.admin id <username>`), and optionally `FLY_API_TOKEN` (`fly tokens create readonly`) for the Fly estimate. Costs are recorded only on a hosted site (`HARMONICFITNESS_HOSTED`), where the key is the site's own.

## [0.86.0] - 2026-11-21

The sign-in page leads with what HarmonicFitness is: custom audio workouts for your mind and body. This release gathers the evening's work on the hosted site's first screens (0.85.2 to 0.85.7) under a new header.

### Changed
- **The sign-in page's header is "Custom audio workouts for your mind and body."** (`zones/SignIn.tsx`), set on three lines at any size, with "Each workout is new and made just for you. You get clear instruction for every set and, in between, stories about the things you care about." under it.

### For forks
- Nothing to migrate.

## [0.85.7] - 2026-11-21

### Changed
- **The sign-in form is evenly spaced** (`styles/signin.css`): more room around the edges and under the title, one gap between its parts, a smaller title, and room above the Google button for Clerk's "Last used" mark, which had sat against the title.

### For forks
- Nothing to migrate.

## [0.85.6] - 2026-11-21

### Fixed
- **An outlined button's words stay readable under the pointer** (`styles/primitives.css`). They took the cream button's dark hover colour on a see-through background and vanished, on the sign-in page's way to the demos and every other outlined button; they now brighten instead.

### For forks
- Nothing to migrate.

## [0.85.5] - 2026-11-21

The sign-in page says what HarmonicFitness is, beside the form, with a clear way to the demos.

### Changed
- **The sign-in page is two columns** (`ui/Solo.tsx`'s new `pitch`, `zones/SignIn.tsx`): on a wide screen, "A coach in your ear." and one sentence on what the coach does on the left, the form on the right, both in the middle of the window; stacked on a tablet or phone.
- **The way to the demos is a button with a play mark** in place of an underlined link, under the pitch (last on a phone).
- **A new tagline:** "A coach in your ear, and a workout written for today" (`Solo.TAGLINE`), over the other one-task pages and the sign-in page's demos, in place of "Workouts for your earbuds, written and voiced fresh each time you ask".

### For forks
- Nothing to migrate.

## [0.85.4] - 2026-11-21

The sign-in form is compact, and the night sky shows through it.

### Fixed
- **Clerk's form title is a heading's size again** (`styles/signin.css`). Clerk 6 makes its title an `h1`, which took the sign-in page's hero size and filled the screen; the page's own heading style now leaves it alone.

### Changed
- **The sign-in form is see-through and tighter:** a veil in place of Clerk's solid card, with less room around the title, the fields and the footer.

### For forks
- Nothing to migrate.

## [0.85.3] - 2026-11-21

Signing in to the hosted site works again. Clerk stopped accepting its older React package, so its form showed "This app uses an outdated version of Clerk" and signed no one in.

### Fixed
- **The web client signs in through `@clerk/react` 6** (6.18.9) in place of `@clerk/clerk-react` 5, which Clerk now refuses. The provider, the sign-in form and the session hook are as before.

### For forks
- Nothing to migrate. Run `npm install` in `web/client`.

## [0.85.2] - 2026-11-21

The Coaches page is a grid of coaches under one player bar. Tapping a coach plays them in the bar, and nothing else on the page moves.

### Changed
- **The Coaches page is a player bar over a grid of tiles** (`zones/Coaches.tsx`, `styles/coaches.css`), in place of the stage and name chips.
  - The bar stays at the top of the page as it scrolls. It holds the coach you're hearing: their sample, what a workout costs, and Make them my coach, Coaching you now or the key they need. Every slot is always there, so the bar keeps its height whoever is in it.
  - Each coach is a tile with their name and how they talk, four across on a wide screen, three on a tablet and two on a phone. A tap plays them in the bar; a tile never moves.
  - On the hosted site the coaches are one grid, A to Z, in place of the Women and Men rows. Elsewhere they stay grouped by service.

### For forks
- Nothing to migrate.

## [0.85.1] - 2026-11-21

The hosted site's coaches are twelve new ones, six men and six women, on Google's Gemini voices through Gemini 3.8 Flash Lite TTS on OpenRouter. In auditions against Microsoft's MAI-Voice, HeyGen and Speechify on a rounds-and-countdown script, every model said every word, but only Gemini counted in real seconds (about one a second; the others ran a ten-second count in six to eight), and it costs less: about $14 a million characters as billed, against MAI-Voice's $22. Minute packs on the live site are sold through Stripe's live account.

### Added
- **Twelve ready-made coaches on OpenRouter's Gemini voices:** Ben, Cole, Dev, Drew, Hank and Paul; Ana, Elise, Jo, Lena, Ruth and Zoe (`coaches/roster.toml`), each with a 45-second sample on the media bucket and a pace estimate. They're the coaches of a site that sells minutes, and anyone's own OpenRouter key speaks them too.
- **Gemini voices on OpenRouter** (`google/gemini-3.8-flash-lite-tts`, `tools/services/openrouter.py`): asked for as raw PCM, the only form Gemini sends there, and read at the rate the reply names. An OpenRouter audition now offers a Gemini voice as its third candidate, in place of an MAI one.

### Changed
- **The hosted site speaks with Gemini Flash Lite** (`hosted.VOICE_MODEL`). The six MAI-Voice coaches (Hugh, Ivy, Luke, Nell, Seth, Skye) stay for anyone's own key; on the hosted site a listener who had chosen one gets the first of the new twelve until they choose again.
- **The Coaches page is a stage with name chips** (`zones/Coaches.tsx`): the coach you're hearing across the top, with their sample, how they talk and Make them my coach (with your coach named beside it), and every coach below as a chip whose tap plays them. On the hosted site the chips are Women and Men, from each stock voice's gender (`coaches list --json`'s new `gender`, a service's optional `voice_gender()`), and who makes the voices is a line at the foot; elsewhere they stay by service.
- **Stripe's setup gives each pack's product a tax code** (`stripe_setup.TAX_CODE`). Stripe's Managed Payments, on by default on a new account, refused a checkout page for a product without one, so the site said its checkout page wasn't answering.

### For forks
- Nothing to migrate. A fork running a hosted site can keep MAI-Voice by setting `hosted.VOICE_MODEL` back to `microsoft/mai-voice-2.1`. A fork with products already in Stripe should run `python -m webapp.stripe_setup` again, which gives each product its tax code.

## [0.85.0] - 2026-11-21

The web app can be a site people sign up for and pay by the minute, with no keys of their own. Sign-in goes through Clerk, minutes are sold in packs through Stripe, and the site's own OpenRouter key writes each workout with Gemini and speaks it with six new coaches on Microsoft's MAI-Voice. Each part is switched on by its own settings; without them the web app runs on a listener's own keys as before, and nothing changes on a computer.

### Added
- **Sign-in through Clerk** (`CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY`; `webapp/clerk.py`, `ui/ClerkGate.tsx`). The page shows Clerk's form and trades Clerk's session token for the site's own session (`POST /api/session`), checked here against the instance's public keys, so a signed-in request never calls Clerk. The username and password routes are then off (404). The site stores no email address.
  - An account from before Clerk is linked at its first sign-in when its Clerk user carries the account's id as `external_id`.
  - Deleting an account asks for a fresh Clerk token in place of the password and deletes the Clerk user too.
- **Minutes** (`webapp/minutes.py`, migration 025): a balance and a ledger in which each thing happens once.
  - A recording costs its planned length, rounded up. The minutes are held at Record, kept when the MP3 is stored and handed back when the recording fails.
  - The first time a script is recorded again costs nothing.
  - Twenty minutes to start with, once a person, at the first sign-in with a verified email address.
  - `python -m webapp.admin grant <username> <minutes>` adds minutes by hand.
- **Minute packs through Stripe Checkout** (`STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`; `webapp/billing.py`, `routes/billing.py`): 60 minutes for $5, 140 for $10, 320 for $20. The listener pays on Stripe's page; only Stripe's signed webhook credits the minutes, once per payment, and a full refund takes back what's left of them. `python -m webapp.stripe_setup` makes the products, prices and webhook endpoint, and is safe to run again.
- **The hosted site** (`HARMONICFITNESS_HOSTED=1`, `OPENROUTER_API_KEY`; `webapp/hosted.py`): the site's key writes (`google/gemini-3.8-flash`) and speaks (`microsoft/mai-voice-2.1`), and no listener's key is opened. Settings shows Minutes in place of Keys, the header shows the minutes left, the Record card says what a recording takes in minutes, and a recording refused for too few (402, `no_minutes`) offers the packs. A listener may start forty turns in 24 hours.
- **Six more ready-made coaches on OpenRouter,** each one of Microsoft's MAI-Voice voices: Hugh, Ivy, Luke, Nell, Seth and Skye. At $22 per million characters they cost about half what ElevenLabs' voices do there (about $0.44 a thirty-minute workout on a listener's own key), and they are the coaches that speak on the hosted site. Eighteen ready-made web coaches now ship, thirty-one stock coaches in all.

### Changed
- **`coaches list --json` names each web coach's `model`,** which is how the hosted site knows which coaches it can afford to speak with.
- **`web/dev.sh` reads the site's own keys by name** from the repo's `.env` (git-ignored), never printing them; what the shell sets wins.
- **The sign-in page waits for `GET /api/auth`** before it shows a form, since that says which form to show.

### For forks
- Run the web app's migrations (`025_minutes_and_clerk.sql`) and `npm ci` in `web/client` (`@clerk/clerk-react`, a new dependency of the browser client). The server needs no new package.
- A site that sets none of the new variables behaves as before. Half a pair is refused at start: both Clerk keys or neither, and `HARMONICFITNESS_HOSTED` only with `OPENROUTER_API_KEY` and `openrouter` among `HARMONICFITNESS_PROVIDERS`.
- `GET /api/auth` gains `clerk` (the publishable key, or null) and `hosted`; `GET /api/me` gains `clerk`, `clerk_linked`, `hosted` and `minutes`. A Record offer may carry `minutes` and `charge`, and a workout for later `minutes`.
- `api.create_app` takes `clerk_send` and `stripe_send` (the tests' fakes); `start.gather` takes `paid`.
- OpenRouter's stand-in for a listener with only its key is still Coach Graham: the six new coaches' names sort after his.
- Run `./harmonicfitness harness sync` after merging: the setup and coach skills changed.

## [0.84.0] - 2026-11-17

A simpler test suite and a faster CI. About 2,000 tests become about 720, and a push is green in about a minute and a half instead of four (or fifteen, the day a Mac runner never came). Support for context folders from before 0.12.0 is removed.

### Changed
- **The tests guard what must never break, and nothing else.** Kept: the listener's safety (the screen, limits, the menu gate, the opening's rules), money (a paid call never retried, quotas, ceilings, Record approval, the allowance), privacy and keys, security, the integrity of the listener's files, and the enforcers. Dropped: wording, tuning numbers, audio rendering and encoding, the take checker and the maintainer-only tools (demos, ready-made workouts, remaking coaches, the bench). Repeated cases fold into one table each.
  - Engine: 1,161 tests become 399, and the whole engine run takes about 50 s on Windows instead of about four minutes. Tests that started `./harmonicfitness` as a process (seconds each under Git Bash) now call the code in-process.
  - Web server: about 600 become 215. Browser client: 223 become 104.
- **`test changed` follows imports.** A test module is picked when it imports what changed, never because a file name such as `content.md` appears in passing, and the modules every tool imports (paths, context, cli, errors, fileio) are followed only when they changed themselves. One tool's change now picks a handful of modules, not all 45. The docs, the changelog and the version pick none.
- **CI runs on Linux only:** the privacy job, then side by side the engine's tests with the new smoke test, the web server's against Postgres, and the browser client's. On main the deploy waits for all of them, then checks the live site serves the commit. Mac and Windows are no longer run in CI; the suite and the smoke test still run on them by hand.

### Added
- **`tools/smoke.sh`, the fresh-clone smoke test:** setup, doctor, check, a brief and a lint, in a temporary context folder of its own, with no voice and no MP3. `sh tools/smoke.sh` runs it on any system.

### Removed
- **Context folders from before 0.12.0 (schemas 4 and 5).** `migrate` no longer brings them up; any tool that meets one says to start again from the template (move `me/` aside, run `./harmonicfitness setup`, carry the details across) or to ask on GitHub. The steps that remain (the folder steps since then, the `.gitignore` additions) still run.

### For forks
- A `me/` folder at schema 4 or 5 must be migrated with 0.83.0 (or earlier) first, then brought to this version.
- `tools/migrate.py` loses `to_5`, `to_6`, `STEPS`, `FLOOR`, `persona_to_5` and `PERSONA_STEPS`; `plan()` becomes `check_schemas()`. `tools/workouts.py` loses `reorganize` and the helpers only it used. `store.OLDER` is the refusal's wording.
- `tools/testpick.py` matches imports only. A fork whose tests reach a tool without importing it should import it.
- `.github/workflows/test.yml` has a `client` job of its own and no Mac or Windows matrix; the deploy needs `privacy`, `engine`, `web` and `client`.

## [0.83.0] - 2026-11-17

Kit photos on the web app. The camera button beside the message box adds up to three photos of where the listener trains, and the coach reads the kit and its weights from them, reads it back, and writes nothing until the listener says it's right, as on a computer since 0.66.0. The photos are looked at, never kept.

### Added
- **The camera button** in the chat's message box (`zones/chat/Chat.tsx`, `lib/photos.ts`). Previews can be removed before sending, and a note says the photos go to the listener's AI provider to be read and aren't kept. Photos alone send as "Here are photos of my kit." The chat line shows how many photos it carried, never the photos.
- **Photos are shrunk in the browser** to 1600 pixels on the longer side and re-saved as a plain JPEG before they leave the phone, so the original's metadata (where it was taken among it) never does.
- **The server re-saves each photo again** (`webapp/photos.py`, with Pillow 13.0.0, a new web dependency): upright, a plain JPEG with nothing carried over. Anything but a JPEG, PNG or WebP is refused, as is a photo over 3 MB or over 40 million pixels, and more than three in one message.
- **`turn_photos`** (migration 024) holds them, sealed with the user's key and tied to the turn's job, never in the job's args (kept fourteen days): the args hold only how many. The worker reads and deletes them in one statement as the turn begins, and the retention sweep deletes any no turn took within the hour.
- **The model sees them with the line** (`agent.with_photos`), and **the saved history keeps a line in their place** (`agent.without_photos`), so neither the conversation, `pull` nor a later turn holds them. A turn whose photos were swept before it began says so and asks for them again.

### Changed
- **The setup skill's Kits from photos is no longer computer-only.** Its web passage says how photos arrive there; only the computer's way of getting them stays marked `web: skip`. Every web turn now carries the section (`agent.kits_from_photos`), since the setup skill comes only while a listener is set up. The quick start's Kit question and the workout skill's check-in mention photos on the web too, and the web's "change my equipment" job reads them.
- **The message routes' body limit** grows to fit three photos (`api._BodyLimit.PATTERNS`), for those two paths only.
- **A workout for later takes no photos:** its turn runs after they'd be swept.

### For forks
- Run the web app's migrations (`024_turn_photos.sql`) and install the web extra again (`uv sync --extra web`: Pillow).
- A turn job's args may carry `photos` (1 to 3); `turns.request` refuses any other value, and a `photos` with no line.
- `agent.run_turn` takes `kit` (JPEG bytes); `conversations.create` and `begin_turn` take a photo count. `routes.conversations.queue_turn` takes the photos to keep beside the job.
- A chat line may carry `photos` (a count). A client that renders lines should allow it.
- Run `./harmonicfitness harness sync` after merging: the setup and workout skills changed.

## [0.82.0] - 2026-11-16

More stories, less instruction. The listener asked for half of each session to be stories. Their last three sessions measured 28 to 30 percent: most of the work was counted sets, which carry cues only, and later rounds repeated the first round's set-ups. The content plan now sets a balance, the build reports it, and a skeleton made almost entirely of counted sets is named before any words are written. Every cue the listener must catch and every safety line stays.

### Added
- **`story_share` in `knowledge/content.toml`'s `[mix]`** (house default 0.5, from the listener's feedback of 2026-11-08 and 2026-11-10). The content plan states the balance and what makes room for it.
- **A Balance section in the build** (`repeats.story_share`, `repeats.story_balance`):
  - A draft with words reports its stories' share of the spoken words, and warns when it's more than ten points under the plan.
  - A skeleton warns when it marks fewer timed sets for a piece than the plan's In the work and has more counted sets than marked ones.
- **The web app holds such a skeleton back once** before the writers start, so the agent can make the steady sets timed. Sent again unchanged, it goes on, so a heavy day that needs its counted sets is never stuck.

### Changed
- **The web writers give stories more of each slot:** 80 percent of a rest (was 70) and 65 percent of a timed set (was 55). The coaching floor still keeps a short slot's breath, set-up and cues whole.
- **The skeleton favors timed sets.** The brief's work line and the web agent's instructions say to make most sets timed, each carrying a piece, and keep counted sets for the heaviest lifts.
- **`knowledge/script.md`:**
  - From a movement's second round, its set-up is one line: the movement, the load, the side and the one point that matters.
  - A counted set's cues say only what the listener needs (the side, the tempo, the switch, how many are left).
  - A piece is a story with a person, a moment or a turn, never a finding summed up as claim, result and moral.
  - Two pieces on the same idea count as one.
- **A new `[mix]` rule:** never two pieces on the same idea, and never three heavy ones in a row, most of all in the last rounds.
- **The can't-see-them check names more praise for how it went:** "the tempo has been rock solid", "dialed in", "you're moving with tremendous focus", "that was sharp", "crushed all three rounds", "sharp control", "great focus". Instructions such as "torso rock solid" still pass.

### For forks
- `content.Recipe` has a new field, `story_share`, and `content plan --json` has a new key of the same name. A fork that builds a `Recipe` positionally, or pins the plan's keys, should add it.
- `[mix] story_share` must be a fraction from 0 up to, but not including, 1; anything else stops the plan as a context error. Leaving it out (0) turns the balance warning off.
- The build prints a `Balance:` section after `Variety:`. A fork that parses the build's output should allow it.

## [0.81.0] - 2026-11-16

More variety from session to session. The brief only knew the last session, so the writer avoided it and picked the one before. The sessions settled into two templates taking turns, about 25 movements from a home menu of about 120. The brief now looks back four sessions and puts what they didn't use first, and the build warns when a draft reruns a recent workout.

### Added
- **`## Variety` in `knowledge/programming.md`**, sourced: planned variation helps strength and growth while random rotation may not (a systematic review), and varied exercises keep trained people more motivated (a trial). House rule: keep at most two main movements from the last two sessions so their loads progress, and rotate the rest, warm-up and cool-down included. Strength and general briefs carry the rule.
- **A variety warning in the build** (`repeats.same_movements`). It warns when four or more, and at least half, of a draft's movements match those of one of the last two days' workouts, naming them. An earlier draft from the same day isn't compared. It shows from the skeleton on, while movements can still change.

### Changed
- **The brief's menu tags each movement with its recent use** ("in 2 of the last 4 sessions"; "in the last session, and 3 of the last 4"), not only "in the last session".
- **Movements the last four sessions didn't use come first in each menu group, in an order that changes each day** but holds within a day. The writer leaned on whatever came first.
- **The week section names the movements it keeps coming back to**, with counts, and asks for what's new to be said in the audio.
- **"Last loads (progress from these)" is reworded:** progress from a load for a movement you keep; a new movement starts from the nearest one a step lighter, and is never chosen just because it has a load.

### For forks
- `brief.menu_lines` takes `uses` and `today` (both optional) and orders each group by recent use and then by day; the menu's order is no longer the catalog's. A fork that reads the brief's menu in catalog order should read it by id.
- The menu tag "in the last session" can now carry a count after it. A fork that matches the tag exactly should match its start.
- `tests/test_catalog.py` now requires `## Variety` in `knowledge/programming.md`.

## [0.80.0] - 2026-11-11

Easier to hand on. A listener can send a friend one message from `SHARE-HARMONIC.md`. Google's Antigravity joins Claude Code and Codex, though it hasn't been tried end to end yet. A voice key goes from the clipboard to `me/.env` with one command, so nobody edits the key file by hand.

### Added
- **Antigravity.** It reads `AGENTS.md` and `.agents/skills/`, the files Codex reads, so `harness sync` now writes `AGENTS.md` for both.
  - Rules that hold everywhere come first. Then a section for Codex: the sandbox rule, and ChatGPT's "Improve the model for everyone" line.
  - Then a section for Antigravity:
    - Its command permissions are the listener's own settings, not the project's, so the assistant says what they may allow and never edits those settings itself.
    - If `me/` can't be read or written, Strict Mode is the likely cause, since it respects `.gitignore`.
  - The README covers it in Start here, Where it runs and the For Claude handoff.
  - Not yet tried end to end. Only the instructions keep it out of `me/.env`, as on Codex.
- **`./harmonicfitness keys paste <service>`** saves the key on the clipboard to `me/.env`, private to this user, and never shows it.
  - The clipboard is read with `pbpaste` on a Mac, PowerShell's `Get-Clipboard` on Windows, and `wl-paste`, `xclip` or `xsel` on Linux.
  - It refuses what can't be a key and saves nothing: an empty clipboard, a web address, a space or line break, or anything shorter than 16 or longer than 1024 characters (the web app's bounds).
  - A key already set is kept unless `--replace` is given, since a service may show a key only once.
  - Every other line in the file is kept. On the web app and on Claude Code on the web it says where keys go instead, as `init` does.
  - The setup skill's key step now asks the listener to copy the key and say so, then runs it. `keys init` and `keys open` remain the fallback.
- **`SHARE-HARMONIC.md`:** the invite, moved out of the README. It adds a shorter version for a text message, a note for Antigravity and what a friend will need. The README links to it.

### For forks
- `AGENTS.md` is regenerated with a new structure: shared rules, then "On ChatGPT's Codex" and "On Google's Antigravity". A fork that edits `agents_md()` in `tools/harness.py` should merge, then run `./harmonicfitness harness sync`.
- The README's "Invite a friend" section is now `SHARE-HARMONIC.md`. A fork that links to the old heading should link to the file.
- `keys.py` imports `fileio` and gains `paste`, `save`, `read_clipboard` and `KeyExists` (exit 1). A fork that wraps the `keys` command should pass the new `paste` subcommand through.

## [0.79.0] - 2026-11-10

Leaner script writing. A token bench measured where a workout's writing spends (`docs/benchmark-script-writing/`). The cuts it pointed to are made, each kept only when three bench runs held every quality check. A 15-minute workout on Gemini now costs about 14 cents to write, down from 18, in 9 model requests rather than 11. OpenRouter now writes with Gemini too, at about 11 cents.

### Added
- **The token bench.** `web/bench/run_one.py` records every model request (`requests.jsonl`: who asked, the agent's phase, the size sent, the provider's usage), every engine command (`commands.jsonl`) and the draft as each lint read it (`drafts/`). It takes `--provider`, `--model` and `--line`, so it can run for an invented listener rather than `me/`.
- **The bench's tools.** `web/bench/tokens.py` prints a run's tokens and cost by step. `web/bench/compare.py` is the gate a change must pass: every completed run priced and clean, median cost no higher, and review rounds no more than the baseline. `summarize.py` also checks the coaching against the listener's "never bring up", reads the top-up's notes, and prints the host's words against the budget.
- **The findings and the plan**, in `docs/benchmark-script-writing/`: six recorded runs (two on Gemini, two on Opus, two through OpenRouter), what each step costs, the cuts ranked, and what they mean for a credit price.

### Changed
- **A three-writer turn ends at the price, in code.** The two requests the agent spent only to say the script was ready are gone.
  - The page already shows the plan and the price on the Record card.
  - The closing line is saved as the coach's reply. It has three forms: ready, longer than a scheduled ceiling, or today's allowance used up.
  - `run_turn` runs the agent with `AGENT.iter` on a loop of its own. The loop ends without waiting on the researcher's engine command.
- **The skeleton carries the session's log.** The agent passes `log` (format, topics, loads) with the skeleton's `write_file` and sends no `log-session`. A later turn that revises the same draft keeps the log.
- **Code adds the go a skeleton set left out** (`[count 3 go]` before a bare `[reps N]`), as the lint names it, so the agent doesn't re-send its conversation to fix it.
- **Smaller requests from the agent.** The three-writer agent carries only "The draft" and "Markers" from `tts-rules.md`; the writers read the rest.
- **Gemini's host is asked for 0.7 of a segment's words** (0.85 for other models), since it wrote about 1.4 times what it was asked. The review now usually passes in one round.
- **OpenRouter writes with `google/gemini-3.8-flash`**, not Claude Sonnet.
  - Its thinking runs on a token budget: 4,000 at MEDIUM, 8,000 at HIGH, effort low at LOW.
  - OpenRouter's effort "medium" ran past the trainer's patience, and "low" thought nothing.

### Fixed
- **A research call that fails on a temporary error no longer loses the workout.** This covers a 5xx, a 429 that isn't a quota, a timeout and a dropped connection. Every place gets coaching instead of a story. A refused key, a quota or the usage cap still stops the turn.

### For forks
- `run_turn` no longer calls `AGENT.run_sync`. A fork that wraps it, or calls it from a thread with a running event loop, must use a thread without one.
- The `write_file` and `edit_segments` agent tools take `log: tools.LogFields`. A fork's three-writer instructions should ask for it with the skeleton and drop the separate `log-session`.
- `writers.asked(n, body, budget, model)` takes the model. `COACH_AIM` is now `AIMS` (`"gemini"`, `"other"`).
- `writers.thinking_settings` maps OpenRouter's Gemini through `OPENROUTER_REASONING`.
- `HARMONICFITNESS_PROVIDERS` is unchanged, but a listener who chose OpenRouter now gets Gemini, not Claude.
- `web/bench/batch.sh` keeps one prepared copy per home (`.bench/base-<folder>`).

## [0.78.1] - 2026-11-09

A tidy-up: the docs checked against the code, and code nothing used taken out.

### Changed
- **The page's header shows the release alone** ("0.78.0"); the deployed commit ("0.78.0 (fceddc1)") is only at the foot of Settings, where it's for checking a deploy, not for a stranger on the sign-in page.
- **The docs match the code again:** `SCHEMA` lives in `tools/store.py` (CLAUDE.md said `context.py`); the trainer's review runs up to three rounds (docs/index.html said twice); `docs/demos/` holds the ready-made set too, and its page lists `ready.toml`, the `ready-*` listeners and `demos web`; the style guide names the colour roles the app's stylesheets use; the README's coaches paragraph no longer lists all twenty-five by name (`coaches list` does); the template's `.gitignore` and `settings.toml` notes point at what exists; the roadmap says what the brief and the web app already do with feedback.

### Removed
- **Two routes nothing called:** `GET /api/options` (the goals, presets and lengths a brief takes; neither the page nor the tools asked for them) and `GET /api/context` (`./harmonicfitness sync` reads `/api/sync`).
- **Dead code:** `paths.CHECKS`, `voices.write_wav`, `agent.UNFINISHABLE`; the coach-maker's unused `work` argument to `asr.transcribe` and `design.py`'s copies of `write_wav` and `transcribe`; `CORAL` and `WORDMARK_H` in the generated `brand.ts` (`assets/brand/make.py` no longer writes them; the retired wordmark files themselves stay); and `export` on twenty-odd client names only their own file uses.

### For forks
- A client of your own that read `GET /api/options` or `GET /api/context` gets a 404: read `/api/start` for the request's choices and `/api/sync` for the file listing. `AppState.options` and `webapp.api.MINUTES` are gone.
- `tools/coachmaker/asr.transcribe(wavs)` takes no second argument.

## [0.78.0] - 2026-11-09

The front-end audit: the web client already kept to its own rules, so this closes where the rules stopped looking. Every failure now says so, the phone gets full-size tap targets and its safe edges, lines and weights become tokens, and the two largest files are split by job. A minor release because the maintainer asked for one: files move and the client's tests ask more of a fork's code.

### Added
- **A page that breaks while drawing says so** (`ui/Boundary.tsx`), with a way to reload, where React left a blank sky. It wraps the whole app and each signed-in page, so a broken Logs page leaves the chat and a running workout on screen.
- **Stop and Cancel ask first.** Stop throws away a plan that may have taken minutes, and sits where Send was a moment before; it now asks "Stop, and lose this workout's plan?" with focus on Keep going. Cancelling a scheduled workout asks too. Every delete already did.

### Fixed
- **No failure is silent any more.** A list that fails to read again after a change keeps what it showed and says so above it, with Try again (`Loadable`; it used to say nothing). A play the browser refuses says "This didn't play." A copy the browser refuses selects the podcast link and says so. A scheduled workout's check that fails three times running says the page has lost touch (the workout is still scheduled), and takes it back once a check works.
- **A phone's controls are a fingertip's size.** The header's Settings, Coaches and Logs buttons (40 px), the demo chips (36 px) and both Close buttons now take a 44 px tap area on a touch screen, as the tokens said every control would. A theme test holds every control drawn under `--hit` to that rule.
- **The page keeps clear of a phone's notch and home bar** (`viewport-fit=cover`, the `--safe-*` tokens on the page and the Settings drawer); nothing changes on a computer.
- **Focus.** Opening Logs or Coaches puts focus on its title; closing it puts focus back on the button that opened it. The text box to write in shows the same 2 px ring as every other control (it had 1 px). Close is named "Close, back to the chat", so a voice command for "Close" finds it.
- **One look for what's chosen:** a 2 px coral ring (a demo chip had 1 px).
- **The web player page's stand-in tokens** (used without `web/`) had `--fs-md` at 14 px; they now equal the app's, and a test holds them so. Its rules take their spacing, line heights and lines from the tokens.
- **The first screen on a slow connection** shows the mark and "Loading HarmonicFitness…" after a moment, where it was the sky alone.

### Changed
- **Lines, weights and layers are tokens.** A border drawn as an inset shadow is a geometry token and a colour (`box-shadow: var(--ring) var(--border)`: `--ring`, `--ring-strong`, `--line-top|bottom|left`, `--mark-top|bottom|left`, `--halo`, `--halo-wide`, `--fade-edge`); weights are `--w-regular` to `--w-heavy`; `z-index: 0` is `--z-base`. `theme.test.ts` refuses a typed shadow, weight (in `font-weight` or the `font` shorthand) or layer.
- **Every colour by its role.** Five palette colours the stylesheets named directly have roles (`--surface-selected`, `--surface-hover`, `--underline-idle`, `--mark-off`, `--mark-done`), and the theme test now bans every palette name, read from `tokens.css` itself. `--s-9` and `--z-over`, never used, are gone.
- **Settings and Logs are folders.** `zones/settings/` holds the drawer and a file per section (`KeysBox`, `LevelBox`, `RecordBox`, `FeedBox`, `SkyBox`, `FilesBox`, `Account`); `zones/logs/` holds `Logs`, `WorkoutRow` and `FeedbackForm`. A workout's script loads through `useResource`, its feedback follow-up through `lib/useFeedbackNote.ts`, and its sort and filters are `lib/arrange.ts`.
- **Shared pieces for what was typed out twice:** `ui/Section.tsx`, `ui/PageHeader.tsx`, `ui/LevelCards.tsx`, `Failed` (in `ui/Notice.tsx`), `FlipWords` (in `ui/Flap.tsx`), and `LinkButton` and `FileButton` (`ui/ActionLink.tsx`) for Download your files and Bring in a folder.
- **Loads and actions go through the hooks:** sign-in's account check is a `useResource`, choosing who writes is a `useAction`, and the Logs list re-reads with the new `useResource.refresh`.
- **Forms:** a refused note on a workout is said under its box; every submit button that waits names what it's doing ("Saving…", "Planning…"); the balance check is a status. The sentences for a failure the server didn't explain are in `lib/messages.ts`.
- **The written guides match the code:** `theme.css`'s header no longer says "No accent colour" (coral marks what's chosen), the style guide says the app ships its faces, lists the line and weight tokens, and a test holds its swatches to `tokens.css`.

### For forks
- Moved: `zones/Settings.tsx` → `zones/settings/Settings.tsx`, `zones/KeysBox.tsx` → `zones/settings/KeysBox.tsx`, `zones/Logs.tsx` → `zones/logs/Logs.tsx` (with their tests). `arrange` moved from `Logs.tsx` to `lib/arrange.ts`, `balanceText` from `KeysBox.tsx` to `lib/keys.ts`.
- New tokens, in `tokens.css` and `docs/tokens.css` (copy the file): `--ring`, `--ring-strong`, `--line-*`, `--mark-*`, `--halo`, `--halo-wide`, `--fade-edge`, `--w-*`, `--z-base`, `--safe-*`, and the five roles above. Removed: `--s-9`, `--z-over`.
- A fork's stylesheet must now draw every `box-shadow` from tokens (`var(--ring) var(--border)`, not `inset 0 0 0 1px var(--rule)`), set every weight and `z-index` from a token, name no palette colour (use a role), and give any control sized at `--control`, `--control-sm` or `--chip` a tap area in `primitives.css`'s `pointer: coarse` rule. A script that asks about the window's width uses `lib/breakpoints.ts`.
- `layers.test.ts` now also refuses: a button's look (`go`, `act`, `quiet`…) or a shared piece's class (`cx-sec`, `page-top`, `level-card`, `failed`) on any element outside `ui/`; a `let|const live|alive|mounted` flag or an `api.*` call in a bare `useEffect` outside `lib/`; `"Couldn't …"` outside `lib/messages.ts`; a raw `aria-busy` line outside `ui/`; and a submit `Button` with `busy` but no `busyLabel`. The custom-button list is `slot`, `opt` and `bdot`.
- `Loadable` shows `error` above a value it already has (it used to hide it); `Notice` takes `inline` for a span; `useResource` returns `refresh`. The Close buttons' name is "Close, back to the chat".
- `tools/webcopy.py`'s `FALLBACK_TOKENS` must equal the app's tokens (`test_tokens`).

## [0.77.2] - 2026-11-09

### Fixed
- **`backup` no longer pushes this computer's note of its private remote.** `workouts/.logs/backup-remote.json` was meant to stay on the computer, but the template's `.gitignore` never left it out: every backup committed it, and since the note is rewritten after each commit, `me/` always showed it changed. The template now leaves it out, and `./harmonicfitness setup` adds the rule to an older folder's `.gitignore` and stops tracking the file (the next backup commits that).

### For forks
- `me.example/.gitignore` gains `workouts/.logs/backup-remote.json`. A listener's own `me/` gets it from `setup`; run it once, or add the line and `git rm --cached` the file yourself.

## [0.77.1] - 2026-11-09

### Fixed
- **`sync` works again for a copy first synced before 0.71.2.** The site still kept that copy's `workouts/.logs/backup-remote.json`, which `sync` has kept to the computer since 0.71.2 and, since 0.76.0, refuses to be named: every sync stopped with "The web app named a file it never keeps" and nothing was synced. The sync routes now never list or read what `sync` keeps to the computer (`folder.LOCAL_ONLY`, held in step with `tools/websync.py`'s by `test_sync`).

### For forks
- `webapp/folder.py` has `LOCAL_ONLY` and `local_only(path)`; `routes.files._syncable` leaves those paths out.

## [0.77.0] - 2026-11-09

The back-end audit's scaling part: what a request costs no longer grows with the number of listeners or the length of their history. A progress stream holds no connection, a small question reads only the files it needs, a player's seek opens one megabyte rather than the whole MP3, and one listener's recording no longer makes everyone else's turn wait. A minor release because the maintainer asked for one: three migrations, and the worker runs more than one turn at once.

### Changed
- **Progress streams share one listener** (`webapp/streams.py`). Each stream used to hold its own database connection and one of the web server's 40 threads for its whole life, so about forty open at once stopped the site answering. Now one thread holds one connection that listens for every job's events and wakes the streams following each; a stream reads its job through the pool in short calls, and still reads its status every five seconds in case an event was sent while the listener was reconnecting. A listener may have three streams open; a fourth ends their oldest, which the browser opens again fifteen seconds on, from its last event, so nothing is missed.
- **A request reads only the files it needs.** `sync`'s listing comes from each file's sealed SHA-256 (migration 021), not from opening every file; `sync`'s read opens only the files named; the Logs page's calls leave out the listener's coaches and research stock, which they never read, and its workout list is kept until a file changes.
- **MP3s are kept in sealed 1 MB chunks** (migration 022). A player's or podcast app's byte range opens only the chunks it covers, and the answer streams a chunk at a time, never holding a connection for a slow player. An MP3 kept before is read as before until newer ones replace it.
- **The worker runs two turns at once** (`HARMONICFITNESS_WORKER_SLOTS`, 1 to 4, default 2), so one listener's fifteen-to-thirty-minute recording no longer holds up another's message or scheduled workout. A balance check has a lane of its own (migration 023) and never waits behind a turn; that lane does the sweeps. One recording renders at a time in a worker (a turn waiting for one keeps its clock, and Stop still works), and the first step's engine commands run at most three at once across its turns. On a deploy the worker waits for every lane's job to finish or drain.

### For forks
- Migrations 021 (`context_files.digest`), 022 (`media_chunks`, `media.chunk_bytes`, `media.body` nullable) and 023 (`one_running_job_per_user` now leaves out `balances`; `one_running_quick_per_user`) apply at the web service's start. All add; a 0.76.2 worker keeps working beside them during the deploy, only waiting longer for a balance check.
- During the deploy a 0.76.2 web process still writes files without a digest: such a file's digest no longer opens at its version, and `sync` hashes its body instead, so nothing is taken as in step that isn't. 0.77.0 also keeps each new MP3 whole in `media.body` so a 0.76.2 web process can still play it; the next release stops writing it.
- New: `store.read_many`, `read_where`, `digests`; `media.describe`, `read_range`, `CHUNK`; `streams.Hub` and `Sub` on `AppState.hub` (`open_stream` is now the listener's connection); `workouts.needed`, `LEFT_OUT`, `kept_listing`, `keep_listing`, `forget`; `jobs.QUICK` and the `quick` lane; `config.Settings.worker_slots`, `config.MAX_SLOTS`; `worker.lanes`, `STOP_SLACK`, and `run_one(upkeep=)`, `serve(upkeep=)`; `agent.PREFETCH_AT_ONCE`; `agent.tools.RECORDING`; `routes.jobs.CLOSED_RETRY_MS`.
- `routes.jobs._stream` takes the app's state, not a connection opener. `media.get` still returns the whole MP3, from either form.
- `HARMONICFITNESS_WORKER_SLOTS=1` runs one turn at a time, as before. Two at once hasn't been measured on the 1 GB worker yet; watch its memory after the deploy.

## [0.76.2] - 2026-11-09

The engine's structural part of the back-end audit: every web request the engine makes goes through one module, `tools/net.py`, and `knowledge/services.toml` is read on first use. Release B of two, after 0.76.1's web server.

### Changed
- **One place for the engine's web requests** (`tools/net.py`): `cloud`, `feeds`, `webpull`, `bucket`, `media`, `ready` and `backup` open addresses only through `net.opener`, which carries verified TLS and follows a redirect only as each says. A test keeps it so (`test_imports`). Each still says a refused redirect in its own words, as before: `cloud` a `ServiceError`, `webpull` "The web app redirected to ...", `bucket` "The bucket refused ...: HTTP 302." A relative `Location` is now named by the host it resolves to, where `cloud` and `webpull` echoed the raw path.
- **`services.toml` is read on first use, not at import:** `keys` and `cloud` build `SERVICE_VARS`, `KEY_PAGES`, `SECRET_VARS`, `SERVICES` and `ROUTES` when first asked, so a command that reaches a damaged file through them stops with exit 1 (`SettingsError`), not a traceback. `routes` and `audition` still read it as they load.

### Fixed
- **`webpull`, `bucket`, `media`, `ready` and `backup` verify TLS against certifi's bundle** (or macOS's, on a Python that has none), as `cloud` and `feeds` did; they had the interpreter's own, which a python.org Python ships empty. `feeds` falls back the same way when certifi's file can't be read.
- **`backup` follows a redirect only on GitHub's own host.** Its visibility check carries `GH_TOKEN`, and urllib passes the token on to wherever a redirect points; it followed one anywhere.
- **`http://[::1]` counts as this computer for a base address in `cloud` and `media`** (`HARMONICFITNESS_<SERVICE>_URL`, `HARMONICFITNESS_MEDIA_URL`), as it already did for `webpull`'s `HARMONIC_URL`: all three decide with `net.allowed_base`.

### For forks
- `tools/net.py` is new (a leaf): `opener(follow, *handlers)` with `follow` one of `never`, `web`, `same-host`, `any`; `Redirected` (an `OSError`, with `url` and `status`), `TooLarge`, `tls_context()`, `check_scheme`, `allowed_base`, `read_capped`. It isn't `http.py`, which would shadow the standard library's `http` package from `tools/`.
- Gone: `cloud._NoRedirect`, `webpull._NoRedirect`, `bucket._NoRedirect`, `feeds._WebOnlyRedirects`, `feeds.ssl_context`, `feeds._TLS`, `feeds.MACOS_ROOTS` (`net.MACOS_ROOTS`) and `cloud.LOCAL_HOSTS`/`media.LOCAL_HOSTS` (`net.LOCAL_HOSTS`, which adds `::1`). `feeds._check_scheme` is now `net.check_scheme` under its old name. `cloud._open`, `cloud._tls` and `feeds._open` keep their names.
- A test that patched `urllib.request.urlopen` for `backup`, `media` or `ready` patches `net.opener` (or passes `opener=`) instead.
- `keys.SERVICE_VARS`, `KEY_PAGES`, `SECRET_VARS` and `cloud.SERVICES`, `ROUTES` are module `__getattr__` names: read them as attributes (`keys.SERVICE_VARS`); `from keys import SERVICE_VARS` still works, and `mock.patch.object` on them no longer changes what the module itself reads.

## [0.76.1] - 2026-11-09

The web server's structural part of the back-end audit, with no change in behaviour: every route keeps its method, path, statuses, body and headers. The web process no longer imports the worker, `create_app`'s thousand lines are routers, and one rule decides who commits a transaction.

### Changed (no change in behaviour)
- **The web process never imports the worker.** What both use moved out of `worker.py`: the engine's modules and lists to `webapp/enginelib.py`, a turn's arguments to `webapp/turns.py`. A test keeps it so.
- **The routes are routers** in `webapp/routes/`, one per area (`auth`, `account`, `files`, `logs`, `media`, `settings`, `jobs`, `conversations`, `client`), included in the order they were matched before; a test pins the route table and its order. `api.py` keeps the app: its middleware, its one shape of refusal and its connections.
- **One rule for who commits.** No function that reads or writes data commits or rolls back: its caller does, a route through `routes.state`'s `tx` (commits on the way out) or `read` (never does), either rolling back on any raise; the worker loop for its jobs. Only the job queue's single-step units of work, the sweeps and the migrations commit their own. A test keeps it so. A session older than a day is still renewed, and an expired one still deleted, when the answer is 401.
- `HARMONICFITNESS_DAILY_CHARS` and `HARMONICFITNESS_WRITERS` are read once, when the service starts (`config.Settings.daily_chars`, `.writers`), not on each request or turn.

### For forks
- Release A of two: no SQL, migration or job argument changed, so a worker on 0.76.0 keeps running beside a 0.76.1 web service during a deploy.
- `worker._engine_modules`, `engine_lists`, `engine_services`, `engine_keys` and `clean_key` are `enginelib.modules`, `lists`, `services`, `keys` and `clean_key`.
- `worker.check_turn`, `_turn_request`, `_today`, `local_clock`, `api_when` and `TURN_ARGS`, `TURN_NOW`, `MAX_LINE` are in `turns` (`check`, `request`, `day`, `local_clock`, `said_when`), raising `turns.Invalid`; the worker turns that into its own `_Stop` or `JobFailed`, with the same words. `api.said_when` is `turns.said_when`.
- `spend.daily_cap()` is gone: read `settings.daily_chars`. `agent.run_turn` no longer reads `HARMONICFITNESS_WRITERS`: the worker sets `Deps.writers` from `settings.writers` (`config.WRITERS`; `agent.WRITERS` is the same tuple).
- Routes moved out of `api.create_app` into `routes/<area>.py`, each a `router` (`account` has a second, `late`, for the level and the account's delete, included after the Logs routes where they always were). `routes.state` has `AppState` (on `app.state.hf`), `state`, `tx`, `read`, `session`, `same_origin`, `User`, `POST`, `confirming`, `COOKIE`, `MAX_QUEUED`, `JOB_ID` and `Day`.
- Names that moved with their routes: `api.POLL_EVERY`, `KEEP_ALIVE`, `WAIT_SLICE` and `_stream` to `routes.jobs`; `api.later_from`, `LEAD`, `FURTHEST`, `RECORD_LINE`, `STILL_WORKING` and the turn bodies to `routes.conversations`; `api.stock_sample_url` to `routes.account`; the throttle limits (`LOGIN_PER_NAME`, `LOGIN_PER_ADDRESS`, `REGISTER_PER_ADDRESS`, `REGISTER_ALL`, `CONFIRM_PER_USER`) to `routes.auth`; `api._workout_call` is `routes.logs.workout_call`; `api.folder_from_zip` and `IMPORT_MAX_*` to `folder`. `api.Throttle`, `error_body`, `ERROR_CODES`, `_BodyLimit`, `build_version`, `create_app` and `create_app_from_env` stay.
- `auth.register`, `sign_in`, `set_password`, `device_link`, `reset_link`, `redeem`, `user_for` and `sign_out` no longer commit or roll back: run them in a transaction and commit it (`python -m webapp.admin reset-password` does). `jobs.enqueue` is gone: `jobs.add` in the caller's transaction, then commit.

## [0.76.0] - 2026-11-09

The back-end audit's fixes. A recording the listener paid for survives a dropped database connection and a deploy; the clip cache keeps saving money; nothing a stranger wrote can loosen an injury limit; the engine on the web fetches only public addresses; and the site stops keeping what nobody can use. A minor release because the maintainer asked for one: the database gains two migrations, every refusal's body gains a field, and `sync` and `backup` refuse what they used to let through.

### Fixed
- **A recording survives a dropped database connection** (web worker):
  - Job events go on a connection of their own (autocommit, one at a time). A progress line never commits or rolls back the job's own work, from whichever thread says it, and one that can't be sent never fails the job.
  - What a recording made (its files, clips and MP3) is saved again on a fresh connection when the database dropped the first (`Ctx.retrying`). An MP3 counts as kept only once committed, so a retry keeps it.
  - The job is finished or failed on a connection that works, never left running for reap. A lane opens its connection again between jobs once it's twenty minutes old, and every worker connection has TCP keepalives.
- **A deploy stops a job cleanly.** SIGTERM still lets the running job finish, but one still running four minutes on (`DRAIN_SECONDS`, inside `fly.toml`'s five-minute `kill_timeout`) is stopped the way Stop stops it: clips kept, and the chat says the site restarted.
- **The heartbeat retries.** One that fails is tried again on a new connection, three tries inside reap's two minutes. Before, one error ended it for good: the job spent on, unwatched, Stop stopped working, and its result was thrown away. A job it does lose is now stopped too, and says "interrupted".
- **The worker's main lane restarts after an unexpected error,** as the enrichment lane already did.
- **The web clip cache works past its first 400 MB.** Loading it no longer marks every clip used, which meant nothing ever aged out for a listener who kept recording, and at the cap new clips were silently skipped, so a re-record paid for every line again. A clip the build read is marked used without being sent again, and at the cap the clips used longest ago make room.
- **The stock reaches the web researcher.** The content plan's paths are `me/...` by the time the writers' room reads them, which its pattern never matched, so the researched pieces in reserve were never told on the web.
- **No writer is asked twice for the same request.** A writer that runs past its patience is asked again thinking less only where the model has a thinking level (Gemini). For any other model the second ask was the identical request, paid for twice, with no timeout.
- **A voice service's outage is retried.** A 5xx whose page mentions a quota was taken for the listener's quota and never retried; a 400 echoing a story about payment read as a billing problem. Quota and billing now come from the refusal's own code, and its wording counts only on a 402, 403 or 429.
- **`backup` says so when git couldn't stage.** A failed `git add` (a leftover `index.lock`, say) was "Nothing new to commit", a push and exit 0. Now it's exit 1 with git's reason. The key-file check reads everything already backed up as well as what's staged, and every git call has a timeout.
- **Concurrent writes no longer lose a change.** Feedback, ratings, taking a session back, the level, topics, feeds and the learned interests each hold their file's lock (`log.md`, `profile.md`, `content.md`, `training.md`) while they read, change and write it, as `log-session` already did. Each write was atomic, but two at once lost one. `sync` takes the same lock while it replaces one of the six context files.
- **Feedback starting with a dash is saved.** "--help" or "-_-" was read as an option and dropped.

### Security
- **No request body over its route's limit is read into memory** (`api._BodyLimit`). A declared length over it is refused at once, and a chunked body is read only up to it. The limit is 64 KB by default, 10 MB for an import, a sync's 30 MB in base64, and 512 KB for a sync's read. Before, the import read the whole upload before checking it, and the sign-in link route read any body with no session at all.
- **`sync` refuses a file the web app should never name.** A listing or a read naming `.env`, `.git/`, `web/` or a path with `..` (read case-blind, so `.ENV` counts) stops the whole sync before anything is written. A linked folder can't send a write outside `me/`.
- **On the web, the engine fetches only public addresses** (`feeds.fetch`, and `topics` through it): every connection, each redirect's too, goes only to an address on the public internet, the very address checked, never through a proxy. `youtube` opens only YouTube's addresses there. The agent's `feeds`, `topics`, `youtube` and `content` commands get no voice key, only the listener's clock.
- **No page or feed can talk the agent out of a limit.** Once a turn has read text strangers wrote (its web search, the feeds, a fetched page, the research folder), a `health.md` that loosens a limit is refused: a limit lifted or cleared, off-limits eased to delicate, a clinician's rule dropped, or settings that can't be read. The check-in at a turn's start can still loosen one, as the listener asks, and tightening always goes through. A scheduled workout's turn never changes `health.md`.
- **`DELETE /api/workouts/all` can't delete the whole log:** "all" is never a workout's reference.
- Ten wrong passwords in fifteen minutes on a signed-in account (changing it, deleting the account) answer 429. Over https every response carries `Strict-Transport-Security`. Feedback queues at most three enrichment jobs at once; every line is still saved.

### Changed
- **Every refusal has one shape** (`api.error_body`): `detail` as before, `code` and `field` at the top when there are any, and beside them `error: {code, message, field}`. An error no route caught is a 500 in that shape, logged by type and frames, never its message.
- **Error codes are stored beside the words** (migration 020, `jobs.error_code`): a turn stopped for no model key, or a key the provider refused, stores its code, and `codes.of_status` reads it first. The Logs routes answer 404 or 400 from the bridge's kind, not by searching the words, and an engine crash shows a plain sentence, never its last stderr line.
- **The worker's failure lines say where:** the frames the exception passed through (file, line, function), never its message (`webapp/log.py`).
- **A conversation's saved history drops each request's instructions** (each run sends its own; kept, they added a megabyte or two a workout). Past 400,000 characters, an earlier turn's long tool results are shortened to a line (`agent.compact`).
- **Indexes for the busiest queries** (migration 019): a stream's events, the claim, each message's queued count, a conversation's job, and sessions and links by user.
- **The site stops keeping what nobody can use** (`webapp/retention.py`): finished jobs fourteen days on (their events with them; a conversation's own job is kept), expired sessions, sign-in links a day past their time, and allowance days over thirty days old. Conversations stay. The main lane sweeps once a minute, not on every five-second poll, and a claim that loses a race tries again at once.
- Each cloud answer is read up to 64 MB, a refusal up to 64 KB.
- `POST /api/jobs` answers `job_id` as every other route does (`id` kept).

### Not in this release
From the audit, left for later: splitting `api.create_app` into routers, a single rule for who commits a transaction, the web process no longer importing the worker, one HTTP module for the engine, a shared listener for progress streams, chunked media, smaller folder reads for the Logs page, more worker slots, a generated OpenAPI contract, a worker health check, a Content-Security-Policy (it needs a browser check), giving back the allowance a failed recording reserved, and counting retried speech requests in the cost.

### For forks
- Migrations 019 (indexes) and 020 (`jobs.error_code`) apply at the web service's start. Both only add, so a worker still on 0.75.0 keeps working against them during a deploy.
- A refusal's body gains `error: {code, message, field}`. A client that compares whole bodies needs the new key; one that reads `detail`, `code` and `field` is unchanged.
- `jobs.fail` takes `code=`, `jobs.status` returns `code`, and `worker.JobFailed`, `worker._Stop` and `workouts.Refused` carry a code or kind.
- `worker.Ctx` takes `connect`. Without it (tests), events go on `conn` as before.
- `clipcache.load` no longer marks clips used, and `clipcache.save` marks a loaded clip whose time moved as used without sending it.
- In the engine, `backup` raises `HarmonicFitnessError` (exit 1) when git can't stage, `sync` refuses a listing that names an unsyncable path, and on the web worker (`HARMONICFITNESS_WEB=1`) `feeds.fetch` refuses private addresses with `feeds.PrivateAddress`.

## [0.75.0] - 2026-11-09

A new front for the sign-in page. It had three things asking for attention at once (the form, a turning carousel of demos and the free workouts below the fold), and its large request wrapped with a lone comma or full stop on a line of its own. Now the page fits in one screen on a laptop: one demo request on the left, with its player and the seven names to pick another, and the free workouts in their own panel on the right. Sign in and Make an account move to the header.

### Changed
- **The sign-in page's front** (`zones/SignIn.tsx`, `ui/Solo.tsx`'s `landing` and `actions`):
  - Sign in and Make an account (when registration is open) sit at the header's right and open the form. The form has a link back to the front.
  - Someone who has signed in on that browser before opens on the form (`localStorage`, `harmonicfitness.returning`). Where browser storage is refused, it's the front.
  - Below 1000 pixels wide the two columns stack, and a link under the demo jumps to the free workouts.
- **The demos** (`zones/Demos.tsx`):
  - Each request shows at the first screen's size, the fixed words in coral and the blanks in cream.
  - A blank keeps the comma or full stop after it, so neither starts a line.
  - Under the request, what changed for an injury, or which workout the two minutes come from.
  - The seven names under the player pick another. The arrows, dots, ten-second turning and the "About" panel are gone; the moments are still marked on the player's line.
- **The free workouts on the sign-in page** are a panel of their own, "Full workouts, free", with the brand's coral line along its top (`ReadyWorkouts`'s `panel`). Elsewhere they show as before.

### Removed
- The tokens `--fs-request-demo` and `--fs-hero-pair`, which nothing uses now.

### For forks
- `Solo`'s `beside` prop is gone: a page beside a task now passes `landing` (the whole width) and `actions` (the header's buttons).
- A stylesheet that used `--fs-request-demo` or `--fs-hero-pair` takes `--fs-request` or `--fs-hero` instead.
- Tests that sign in from the sign-in page click the header's **Sign in** first, or set `harmonicfitness.returning` to `1` in `localStorage`.

## [0.74.0] - 2026-11-09

A shorter road to the first workout, and a private podcast feed. Five ready-made thirty-minute workouts, recorded once on ElevenLabs, play at once: on the sign-in page with no account, on the web before any key, and on a computer while the local voice downloads. On the web a new listener answers the setup's first questions on the first screen in one go, and their first workout records as soon as it's written. While the words are written the chat shows the workout's plan. A Podcast tab in Settings gives a private link that puts each new workout on the phone by itself. On a computer, the download starts as setup does, and choosing a coach is one listening step. `ROADMAP.md` says what's planned next.

### Added
- **A private podcast feed** (web, Settings' **Podcast** tab):
  - `POST`, `GET` and `DELETE /api/feed` make, show and stop the link. `GET /feed/<token>.xml` serves the RSS, with the iTunes tags and blocked from directories, and `GET /feed/<token>/<id>.mp3` serves each workout, with byte ranges.
  - The feed lists the three workouts the site keeps; a podcast app downloads each as it arrives.
  - Only the token's sha256 finds the user, and the token is sealed with their data key (migration 018, `webapp/feed.py`).
  - A new link stops the old one. Artwork: `podcast-cover.png`, from `assets/brand/make.py`.
- **A new listener's first screen asks the quick start's first questions:**
  - It asks what to call them, which level sounds like them and what's at home, above the request (`Starter.tsx`'s `AboutYou`, `GET /api/start`'s `new`).
  - The answers go after the request as one "About me:" line. The agent takes that as the round answered and asks none of the questions in the chat.
  - That conversation's first recording runs with no Record card (`agent.about_me`). The form already said it records at once, on their key, and where the script goes.
- **The plan while the words are written:** a clean skeleton's plan (`get plan --draft`) is sent as a `plan` job event as the writers' room starts (`tools.show_plan`), and the chat shows it under the coach's steps.
- **Ready-made workouts** (`./harmonicfitness ready`, `tools/ready.py`): five thirty-minute sessions, one each of full body, strength, cardio, mobility and core.
  - Each is bodyweight with a chair and a towel, low impact, at novice doses with a harder option for every movement.
  - They're written like the demos, as invented listeners (`docs/demos/ready.toml`, `docs/demos/listeners/ready-*/`; `demos home` and `demos run` take their slugs), recorded whole on the demos' ElevenLabs stock voices and published on the media bucket as `ready/v1/`.
  - Each script went through two rounds of review, one judge for rhythm and engagement and one for workout quality against its invented ask. Those rounds brought timed sets where the cues ask for slow reps, the full stop and heart rules in each coach's own words, a varied set, and no balancing on a chair that's against the wall.
  - They're made for no one, so the opening and the list say they aren't adapted to any injury.
  - `ready` lists them, and `ready file <slug>` fetches one into `me/workouts/.ready/`, checked against `knowledge/ready.json` (`--deliver` copies it to the delivery folders).
  - The maintainer's `ready publish` and `ready upload` put the whole set on the media bucket as `ready/v<version>/` and write `knowledge/ready.json` and `web/client/src/ready.json`.
  - On the web they're listed on the sign-in page (no account needed, below the demo clips), on the welcome card before any key, and on a new listener's first screen (`zones/Ready.tsx`).
  - Locally, setup offers one while the download runs.
- `doctor` says when the take checker is downloading.
- `ROADMAP.md`: smarter workouts (closing the loop after each workout, training blocks, feedback that sticks), music, tuning (still to be shaped), and later ideas.

### Changed
- **The take checker downloads one at a time** (`models/.take-checker.lock`): a build that needs it waits for setup's download, instead of starting a second, then checks every line.
- **Setup starts the local download as a new listener's quick start begins,** so it runs while they answer the questions.
- **Choosing a coach is one listening step:** one sample per style (Andy, Maya, Theo, Claire) and one question; a style's other coaches only on request. "Switch coach" works the same way.
- **The hand-off from the session that downloads HarmonicFitness is one step** with the exact words to type. In a terminal it's one line: `cd ~/harmonicfitness && claude "set up HarmonicFitness"`.
- A build on a computer where the local engine is still installing says so, instead of failing on an import.

### Fixed
- **Long ElevenLabs builds no longer stop partway** (`cloud.audio_pcm`). A reply was taken for an error message whenever its first byte was `{`, `[` or `<`, but raw PCM can start with any byte, so about one line in eighty-five was refused. A full-length workout almost always met one, and stopped with "the service answered with text, not audio". Now a reply counts as a message only when it reads whole as JSON or a web page; a reply typed as text is still refused by its type.
- The web welcome card no longer calls Gemini's key free: it says Google asks for 5 USD of prepaid credit, as the setup skill does.
- The web agent no longer says an MP3 is kept 24 hours: the site keeps the three newest workouts, and the agent points to the podcast feed for the phone.

### For forks
Minor, because the web app's database and the engine's commands change. After pulling:
- **Web database:** migration 018 adds `users.feed_hash` and `users.feed_token` for the podcast feed. The web service applies it as it starts, as with every migration. Deploy the web service before running `python -m webapp.admin` against the new code.
- **`HARMONICFITNESS_BASE_URL`** must be the address podcast apps can reach, since every feed link is built from it.
- **A new command, `ready`.** A fork with its own command of that name should rename it.
- **Ready-made workouts:** the recordings live on this project's media bucket, and `knowledge/ready.json` points at them. A fork with its own bucket should record its own set and run `./harmonicfitness ready upload` with that bucket's keys (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `BUCKET_NAME`; for Fly's Tigris, the app's own keys from `fly ssh console -C printenv` work), or keep this list to play this project's recordings.
- **The setup skill and the coach skill changed.** Run `./harmonicfitness harness sync` if you keep your own copies of `.agents/skills/`.

## [0.73.0] - 2026-11-08

The engine's tests now pass on Windows and a Mac as well as Linux, and CI runs them on all three. Three tests failed on Windows (two setup tests and a path check), and others leaned on the system's text encoding, which is UTF-8 on a Mac and cp1252 on Windows. Minor, since the repository now fixes LF line endings in every checkout (see For forks).

### Changed
- **CI runs the engine's tests on Linux, macOS and Windows** (`.github/workflows/test.yml`, a matrix on the `engine` job, in Git Bash on Windows).
- **LF line endings everywhere** (`.gitattributes`: `* text=auto eol=lf`, audio, images and model weights as binary). Git for Windows used to check the shell scripts out with CRLF.
- **Text names its encoding:** every text-mode `open()`, `Path.read_text`/`write_text` and `subprocess` call with `text=True`, in `tools/`, `tests/` and `web/`, says `encoding="utf-8"`. The tools that read git's, ffmpeg's and the readiness check's output (`backup`, `ffmpeg`, `machine`, `testpick`) decode it as UTF-8 and replace what they can't read, so a folder name with an accent no longer garbles or stops them on Windows.
- **The stock of researched pieces reads in one order everywhere** (`content.sheets`): oldest first, then by name, since each system lists a folder in its own order.
- `./harmonicfitness test` removes its temporary home when the run ends.

### Fixed
- **Setup's tests on Windows** (`test_setup.restricted_path`): the trimmed PATH holds small scripts that run each tool, not symlinks, which Git Bash's tools can't run from (they print nothing).
- **The Codex sandbox test** (`test_harness`) compares the cache folder as a path, so Git Bash's `C:/Users/...` matches Python's `C:\Users\...`.
- **Steadier tests:** the slow-service deadline and render-lock tests leave a slow runner more room; the models tests skip on a Windows computer that can't make symlinks; the skills and demo-listener tests skip a Mac's `.DS_Store`; the stand-in ffmpeg works on Windows; file handles and test servers are closed.

### Added
- **`test_contract.SameOnEveryComputer`:** fails on any text read or written without a named encoding, and checks `.gitattributes` keeps LF endings.
- `test_content.Sheets`, for the stock's order.

### For forks
- **Line endings:** after pulling, a Windows checkout made before this release keeps its CRLF files until they're checked out again. With no changes of your own waiting, run `git rm --cached -r -q . && git reset --hard` once to rewrite them with LF.
- **Tests:** a new test that opens text without `encoding=` fails `test_contract`; add `encoding="utf-8"`.

## [0.72.0] - 2026-11-08

The Logs and Coaches pages are easier to scan. Logs shows one line a workout, like a playlist: the date, the length, format, kit and coach, the topics, a dot where there's feedback, and the rating faces. A line opens in place to its MP3, movements, topics, feedback, script and delete. Coaches is an audition: each coach is a small tile, grouped by service, and a tap puts that coach on a stage beside the tiles and plays their sample, with their full description, what a workout costs, and one Choose button. The Coaches page uses more of a wide screen, since its tiles are compared side by side; Logs keeps the reading column. Minor, since the client's Coaches and Logs markup and styles changed (see For forks).

### Changed
- **Logs as rows that open** (`zones/Logs.tsx`, `styles/logs.css`): `WorkoutCard` becomes `WorkoutRow`; the line is a toggle (`.logs-toggle`, `aria-expanded`), and the details sit in `.logs-more`. A refused rating still says so on its own line, open or shut. Movements are chips. On a narrow screen the line shows the date over the details and drops the topics.
- **Coaches as an audition** (`zones/Coaches.tsx`, `styles/coaches.css`): tiles (`.cg-tile`, "Hear Coach …") beside a stage (`.cg-stage`) that starts on the coach coaching you. A tap plays the sample; hearing never chooses. The stage's button chooses, says "Coaching you now" for the current coach, or names the key a coach needs. On a narrow screen the stage sits above the tiles.
- **A wider column for comparing** (`--page-wide`, 84rem, in `tokens.css` and its copy in `docs/`; `.page.wide` in `styles/pages.css`), used by Coaches.

### Added
- `rowDate` in `lib/format.ts`: "Sun, Nov 8", with the year only when it isn't this one.

### For forks
- **Client:** the Coaches page's cards (`.cg-card`, `.cg-choose`, `.cg-head`, `.cg-foot`, `.cg-on`) are gone, replaced by `.cg-tile`, `.cg-stage` and their parts; a coach is chosen from the stage's Choose button, not by tapping its card. The Logs card's `.logs-head` is gone (the line is `.logs-line`). Copy `tokens.css` to `docs/tokens.css` (it gains `--page-wide`).

## [0.71.6] - 2026-11-08

The Logs and Coaches pages look like one app. Both sit in one centred column, as the chat does, and scroll the full width with a thin bar at the window's edge; both open with the same top (the name, one line under it, and Close where Settings has it). Logs says less on each card.

### Changed
- **One page column** (`styles/pages.css`, a new `--page` token in `tokens.css` and its copy in `docs/`): Logs and Coaches share it; the Coaches page is no longer the whole width.
- **The same top on each page:** the name, a line under it (the count on Logs), and Close (`.page-close`, Settings' Close), named "Back to the chat" for a screen reader.
- **Logs cards** (`zones/Logs.tsx`, `styles/logs.css`): the date as the title and the length in the line under it; the script, feedback and delete as words in one row, Delete at the right; the feedback box opens on Add feedback, with Cancel; no script link when none was kept; the rating faces without boxes; feedback shown as a quote. The filters say what they filter ("Any rating") in place of labels over them.
- **Coach cards** (`zones/Coaches.tsx`) drop the service's name, which their group's heading already says.

## [0.71.5] - 2026-11-08

The chat reads as one conversation on a wide screen. It used to start at the left and stretch to nearly 1500px, leaving the right of the window empty and a wide gap between the listener's lines and the coach's; its scrollbar, the browser's grey default with arrows, ran down the middle of the page beside the text.

### Changed
- **A conversation sits in one centred column** (`web/client/src/styles/frame.css`, `Chat.tsx`): once there's a line, the coach bar, the lines, the cards and the box to write in share a column at most `--talk` (52rem, a new token in `tokens.css` and its copy in `docs/`) wide. The first screen keeps its layout.
- **The log scrolls the full width,** so its bar sits at the window's edge, and it's thin and in the theme's colours (`chat.css`); the Logs and Settings pages' bar too (`pages.css`).

### Added
- **Four pulls and presses for small kits** (`knowledge/movements.toml`), where a bodyweight, band or one-weight kit had one or two to choose from, so a whole-body session repeated the same row or skipped pulling: `band-lat-pulldown` (kneeling, the band anchored high in a door), `band-overhead-press` (standing on the band), `staggered-stance-row` (one weight, the free hand on the front thigh, no bench) and `reverse-snow-angel` (face down, no kit). All novice. The evidence, and why a doorframe row was left out, is in `knowledge/research/2026-11-08-pulls-and-presses.md`.

## [0.71.4] - 2026-11-08

A scheduled workout's note no longer says to leave the page open. The writing and recording run on the server at their time, whether the page is open or not; an open page only shows the workout without a refresh.

### Fixed
- **The Scheduled note's wording** (`web/client/src/zones/chat/Offers.tsx`): "Writing starts at 2:15 PM, on our side, so you can close this page. The workout appears here, ready to play, by 2:30 PM."

## [0.71.3] - 2026-11-08

The coach bar above the chat no longer shows a number in a circle beside the coach's name. It was the coach's place in the coach list, from when that list was numbered; the Coaches page has no numbers now, so it pointed at nothing.

### Removed
- **The coach bar's number badge** (`web/client/src/zones/chat/Chat.tsx`): the bar shows the coach's name and service only. `coachBar` loses `n`, and the `.lane-badge` style is gone.

## [0.71.2] - 2026-11-08

`./harmonicfitness sync` no longer sends the backup's note of which GitHub remote this computer confirmed private (`me/workouts/.logs/backup-remote.json`). Each backup rewrites it, so it showed as changed on both sides at every sync.

### Fixed
- **Sync leaves `workouts/.logs/backup-remote.json` on this computer** (`tools/websync.py`'s `LOCAL_ONLY`): it means something only where the backup checked the remote. A copy the web app already holds is left alone in both directions.

## [0.71.1] - 2026-11-08

A new Settings drawer, and a workout's recording kept until three newer ones replace it, where it went after a day. Settings is now tabs (Keys, Level, Recording, Background, Files) over the one chosen section, with the account always at the foot; the level is three cards, the key in use is marked, and the logo's coral marks what's chosen. A patch: the database change (migration 017) applies itself on deploy.

### Changed
- **Settings, in three parts.** Tabs at the top, one per section, and only the chosen section below them; the account (who is signed in and the version, then Change password, Sign in another device, Sign out and Delete my account, one row of worded actions) always at the foot, with a line saying what signing in another device does. The drawer is narrower, and a phone works the same way.
- **The level is three cards,** each a short name (New or returning, Some experience, Experienced) over its sentence, the chosen one ringed. A new listener starts on New or returning, as before.
- **The keys:** the writer in use is marked In use, and a click anywhere on another writer's row picks it (no radio buttons). "+ voices" is plain muted text. An open key box has Save and a Cancel button, Get a key is a link out at its end, and a click outside the row closes it.
- **Recording** is an on/off switch.
- **A touch of the logo's coral** (the new `--accent` role) on what's chosen in Settings: the tab, the level, the switch, the background, the key in use.
- **A workout's MP3 is kept until three newer ones replace it** (making a fourth deletes the oldest), with no time limit; any other MP3 (a coach's sample in the chat) still goes after 24 hours. A chat whose recording was replaced says so in place of its player (`gone`), and the Logs page plays the three newest.

### Removed
- `ChoiceRow` and its `.choice-row` styles (the level cards replace it).

### For forks
- **Database:** migration 017 makes `media.expires_at` nullable, clears it for workout MP3s and deletes each listener's workout MP3s past the newest three. `media.put` returns `expires_at` null for a workout's, and the client's `Audio` type has `expires_at: string | null` and `gone`.
- **Client:** `ChoiceRow` is gone from `ui/Button.tsx`; the `.switch` styles moved from `chat.css` to `settings.css`. Copy `tokens.css` to `docs/tokens.css` (it gains `--accent`).

## [0.71.0] - 2026-11-08

The web client after a third front-end audit, and a cleanup of the tests, the leftovers and the docs. A listener whose coaches fail to load is told so, with Try again, where the app told them to add a key they already had. Every workout plays in the app's own player, and the stylesheets, the docs pages and their tests now hold every colour, size, line height and focus ring to the design tokens. Minor, since tokens, client files and a few engine functions were renamed or removed (see For forks).

### Fixed
- **A failed load of the coaches no longer looks like having none.** The Coaches page said "Coaches show here once a key is added" and the first screen asked the listener to choose a coach; both now say the coaches couldn't be loaded, with Try again (`useStartInfo` keeps the error and a reload).
- **"Open Settings" no longer depends on an error's wording.** The server sends a code beside its words (`web/webapp/codes.py`: `no_model_key` or `key_refused`, on a refusal, a job's result and its last event), and a step's `kind` (`think`, `recording`, `voice`) for the note on a long wait. The page reads the codes.
- **The other asks on the first screen** ("Update an injury or pain"…) are busy from the tap, so a slow server can't take a second one.
- **The body chart puts the page behind it to sleep,** as the Settings drawer does: it's drawn on the body, so a screen reader can't wander behind it.
- **On a phone,** the header's three icons are one size, and the docs' demos page no longer scrolls sideways.

### Changed
- **One audio player** (`ui/Player.tsx`'s `AudioPlayer`) for a workout's MP3, a coach's sample and a demo's clip, one clip at a time across the page. The chat and Logs used the browser's own player.
- **The request sentence has one source** (`lib/request.ts`'s `requestParts`, drawn by `ui/RequestLine.tsx`), so the sign-in demos read exactly as the first screen does.
- **Colours by role.** The app's stylesheets and the docs name a colour by what it's for (`--text`, `--text-muted`, `--surface`, `--border`, `--action`, `--danger`, `--sample`…), never the palette, so a second theme would redefine the roles alone.
- **The type scale is four sizes** (13, 15, 16, 18 px) where it was eight a pixel apart, and near-duplicate tints and durations are one each. Small text is a pixel larger in places.
- **New tokens** for control sizes, line heights, opacities, durations and the focus ring, and `theme.test.ts` refuses each typed by hand. `layers.test.ts` refuses a raw button outside `ui/` but five named custom widgets; `Button` gains `header`, `tile` and `bare` looks and `pressed`, and `ChoiceRow` is a radio row.
- **Deleting the account** uses the shared inline confirm, with the password inside it; sign-in and the password form check their rules through `lib/useChecked.ts`; success notes take a `done` tone.
- **The docs pages** keep their styles in `docs/docs.css`, with a focus ring for the keyboard; `tests/test_tokens.py` holds them to the app's style rules.
- **Files:** the chat is `zones/chat/` (`Chat`, `Offers`, `Working`), the Settings drawer is `zones/Settings.tsx`, the backgrounds' painters are `lib/skyPaint.ts`.
- **Tests:** 31 web tests and 7 engine tests ran twice through subclassing and now run once; tests named after removed commands and folders say what they check; new tests cover the player, the request's parts, the painters and `useChecked`.
- **Docs:** README, CLAUDE.md, `web/README.md`, the skills and `knowledge/voices.md` checked against the code (seven agent tools, every provider and background, the run tool's time limits, exit 3, Pocket's 0.4 GB, the stock samples on the bucket).

### Removed
- Unused engine code: `menu.one_side_problem`, `menu.both_sides`, `menu.SWITCH`, `voices.downloaded`, `voices.ENGINES`, `coachsample.characters`, `draft.STORY_OPEN` and `draft.STORY_CLOSE`.

### For forks
- **Tokens:** `--fs-xs`, `--fs-base`, `--fs-xl`, `--fs-btn`, `--hover-faint`, `--hover-soft`, `--panel-soft`, `--panel-solid`, `--scrim-dialog` and `--t-slow` are gone (use `--fs-sm`, `--fs-md`, `--fs-lg`, `--hover`, `--panel`, `--scrim`, `--t-fast`), and `--fs-md` is 15 px. A rule in `web/client/src/styles/` or `docs/docs.css` that names a palette colour (`--ink`, `--sheet`, `--stop`, `--blue`…) fails the tests: use its role. Copy `tokens.css` to `docs/tokens.css` after any change.
- **Client:** `zones/Chat.tsx` is `zones/chat/Chat.tsx`, `ContextColumn` is `Settings`, `KeysBox` and `Settings` take no `openRow` (provide `KeyAskContext` from `lib/keyAsk.ts`), `CoachGallery` keeps no now-playing context of its own, and `Starter`'s `SlotKey` comes from `lib/request.ts`.
- **Engine:** the functions under Removed are gone; nothing in the engine called them.
- **The bench's starter sentence** ends ", right now", as the app's does, so new runs send slightly different text from earlier ones.

## [0.70.1] - 2026-11-08

The two loose ends 0.70.0 left: a set whose reps had no time, and the resting arm named at every set. On three bench runs of a 10-minute workout, every set started with its go before its reps, and the right arm came up three or four times after the opening where 0.70.0's runs named it eight to ten.

### Fixed
- **A `[reps N]` needs its set's go before it, in the same segment.** The lint refuses one with no go (or switch) before it, as in "[reps 8] [count 3 go]", where the reps got no time, or a set whose go was left at the end of the segment before. A skeleton with a set out of shape now stops ("issue(s) in the skeleton's sets") instead of reading as clean, so the web agent fixes it before the writers write to it.
- **A limit's reminder is said once in the session,** at the first set that touches its area. The trainer's notes carry it nowhere else (not another movement on the same area, a rest or the cool-down), a later one-sided set names only the working side, and the review cuts a repeat.

## [0.70.0] - 2026-11-08

Safety is said once, in the coach's words, and the build stops only what would have the listener do something unsafe. The trainer no longer marks lines to say word for word, so no label can reach the voice; the rules are said once in the opening with the made-by-AI line, a limited area gets one short reminder at its first set, and the listener is trusted from there. On the bench, the time from the brief to the price fell from a median 218 s to 129 s, the review's passes from three to one, and the rooms whose first check failed "off the menu" from three in three to one (a knee hug off the menu, caught). Minor, since a draft whose opening never says it was made by AI is now refused (see For forks).

### Changed
- **The trainer's notes carry no `SAY EXACTLY:` or `SAY, EVERY PART KEPT:` lines.** Safety points are plain notes, and the host says them in the coach's own words, keeping each side and body part. The review no longer goes down a word-for-word checklist: it checks the opening's rules, the sides and the build's check. A label copied onto a line is still taken off before the voice hears it.
- **The safety guide is eight short rules, not thirteen** (`knowledge/script.md`): the menu, the rules once in the opening, made by AI, one reminder under a limit, one side only, nothing standing to fetch the kit, the weights on hand, never invent facts. Stop signs and limit cues are what to draw on, not lines to recite, and nothing asks for a self-check at every set.
- **The menu gate stops only what sends the listener somewhere unsafe.** For a one-sided movement it refuses "each side", "switch", "ten a side", "with both arms" or "then the left"; a word for the resting side in a sentence about its rest ("the right arm rests by your side", "down without loading that right arm", "notice how that shoulder feels") is a warning. "Heavy" beside a limited area's movement, and opening care that seems tied to the other side, are warnings too. "Right there" and "all right" are no side.
- **The host says a limit's reminder once,** and names each movement by its full menu name the first time in a segment (a shorter name is often another movement: "floor presses" for the single-arm floor press).

### Added
- **The build checks that the opening says the session was made by AI** (a draft of more than one segment; a demo clip from mid-session is excused by `excerpt_from` in its menu, which `demos excerpt` writes).

### For forks
- **A draft whose first segment never mentions AI ("AI", "A.I." or "artificial intelligence") is refused** when it has a menu and more than one segment. Add the made-by-AI sentence to the opening. Demo clip menus made before this release need `"excerpt_from": <first segment>` (the shipped ones have it).
- **`menu.side_issues` and `menu.opening_issues` return `(stops, warnings)`;** `side_problems` and `opening_problems` still return both together.
- **`writers.must_say` and `writers.SAY` are gone,** and the bench's summary reports `opening` (no made-by-AI line, no stop rule) in place of `must_say` and `missing`.

### Still open
- The lint doesn't time a set whose `[reps]` comes before its go, or whose cues sit in later paragraphs; two of three bench scripts had a set with no time left for its reps.
- The bench's story check reads only the researcher's notes, not the top-up's.

## [0.69.1] - 2026-11-08

The two timing questions 0.69.0 left open, measured on the maintainer's keys. Gemini's voice now sends eight requests at once, where it sent two: a 30-minute workout records in about 100 s rather than 400. The writers' thinking levels stay: each lower setting was much faster but wrote at least one script in three that a listener shouldn't hear.

### Changed
- **Gemini voices eight lines at once** (`concurrency = 8` under `[gemini]` in `knowledge/services.toml`). The same 30-minute script, from an empty cache: 401 s at two, 199 s at four, 103 s at eight, 56 s at sixteen, with no rate limit hit at any. Eight, not sixteen: sixteen is untried on a free or lower-tier key. The measurements are in `knowledge/voices.md`.

### Added
- **A render that meets a voice service's rate limit says so,** one line on stderr per wait: "(gemini asked to slow down: waiting 4 s)", the service and the wait, never the text or the key. It was retried silently, so a render on its limit only looked slow.

### Not changed
- **The writers' thinking levels.** The host, the trainer and both at LOW cut the median time to the price from 218 s to 91, 86 and 67 s, but each wrote at least one script in three with a fault: a story detail past its notes, a warm-up move off the menu, the off-limits arm in a set's setup, or a set's cues left untimed. The runs and what went wrong are in `web/bench/README.md`'s Results.

## [0.69.0] - 2026-11-08

What a browser walk of a new listener's first ten-minute workout on the web app found, fixed. The coach no longer assumes equipment: a new listener's home kit is bodyweight only until they say what they have, and the quick start asks. The Record card shows the plan, worked out by the engine from the script itself, so its times always add up (the model's own table had added a 600-second workout to 500 seconds), and, before the first recording, where the script goes (the privacy line, which the model had left out). The coach's lettered answers show one to a line, the first workout ends with what to do next, and a new listener is offered ten minutes and novice as the safe pick. Minor at the maintainer's ask: the template's kit changes what a new `me/` folder holds (see For forks).

### Added
- **`./harmonicfitness get plan --draft <draft>`**: the plan a draft holds, from its own segments: each declared movement's sets and time in the order it comes, then the rests, then the talk (welcome, setups, changeovers), with the total. `--json` prints `{"rows": [{"what", "kind", "segments", "seconds"}], "seconds"}`; without it, a small table. The rows always add up to the draft's length.
- **The Record card shows that plan**, read beside the price, so it adds no wait. A workout recorded with no card (Record without asking, a scheduled one) gives the model the same table to post as it stands.
- **The privacy line on the Record card** before the first build that sends a script to a voice service (`get web-builds` is 0): where the script goes, that it can mention injuries, what Gemini's free tier may do with it, and that the key is kept encrypted and removed in Settings. The model says it only when there's no card.
- **The first workout's closing.** After a new listener's first recording, the coach adds two lines: "switch coach" or the Coaches page for another voice, "finish setting me up" for stories about what they're into, and that a line on how it went shapes the next one.
- **The worker's log names what a failed room lint found,** by kind only ("digits x2", "total too long"), never the script's words, so what the host's draft misses most can be put in its guide.

### Changed
- **A new listener's home kit is bodyweight only** (`me.example/training.md`: `equipment = []`; it listed dumbbells, a band and a mat), and the quick start always asks the Kit question, with "Bodyweight only" recommended: "at home" in the first screen's sentence names the place, not what's there. A session never plans around equipment the listener hasn't said they own.
- **Novice is the recommended level** in the quick start (it was "experienced"): with nothing known yet, safe comes first.
- **On the web, the quick start's first reply asks the name and the level together** ("Sam, a" answers both), then the kit: two short replies before the workout is written, where it was name, then level.
- **The first screen offers ten minutes to a new listener** (no level yet), the quick start's first workout, in place of the template's twenty-five.
- **The coach's line breaks show as line breaks.** A reply's lines ("a) …", "b) …") ran together as one paragraph in the chat; each single break between two lines of text is kept now, while tables, lists and code keep Markdown's own rules.
- **The model writes no plan table on the web** and says nothing of the plan's times: its one line before the Record card names the format and the equipment ("A bodyweight circuit, no equipment needed"). It had said "the Record button above" of a button below.
- **The trainer's notes and the host's script are in plain words** (no "parasympathetic tone"), and the host leads into each story with a line of its own and ends it on its detail, never a moral.
- **A `log-session` sent ahead of the recording reads "Noting the session for your log"** on the listener's steps, as a success; it read "Logging the session" before anything was recorded, and the worker logged it as exit 1.
- **A web render sends its longest lines first,** so the last requests still out are short ones.
- **Settings' Record without asking, off:** "Shows you the price first (usually less than 1 USD) and waits for you to press Record." The step clock has a space before it for a screen reader ("…step away 8 s", not "away8s").

### For forks
- **New `me/` folders get a bodyweight-only home kit.** Nothing to migrate: an existing folder keeps its own kits. If your fork's first screen or tests read the template's kit, it's `equipment = []` now.
- **A Record offer can carry `plan` and `first`** (`GET /api/conversations/...`'s `offer`); a client that ignores them shows the card as before.

## [0.68.0] - 2026-11-08

The web client after a second front-end audit: the rules the stylesheet already kept for colour now hold for spacing, type size, corners, breakpoints and hover too; every button with a shared look is the one Button; every list loads, fails and sits empty the same way, with Try again and a next step; a refused username or password is said under its own box; the body chart takes a fingertip on a phone; and the request's lists close when focus leaves them. Minor at the maintainer's ask: nothing in `me/`, the drafts, the commands or the exit codes changes, but the client's files moved and two tokens were renamed (see For forks).

### Added
- **A tap area a fingertip can hit.** On a touch screen the body chart's sides are 40 px dots with 44 px tap areas, 44 px apart (they were 30 px dots, 38 px apart), so marking a sore knee doesn't mark the other one. The rating faces, the players' round buttons and the billing link get a 44 px tap area around them. The size is a token, `--hit`.
- **Try again** wherever a list fails to load (Logs, your keys, your level), in place of "close Settings and open it again".
- **An empty list says what will show there and offers the way:** Logs' "Your workouts show here once you've recorded one." with Plan a workout; Coaches' "Coaches show here once a key is added." with Open Settings.
- **"Feedback saved."** on a workout's card once a note is in, kept if the coach's summary never comes.
- **A username's problem under the username box.** Making an account checks the name's rule as you type (once you've tried), as the password's length already was, and the server's refusal ("That username is taken.") lands under the box it's about, which turns brick. The server says which box: `POST /api/register` and `POST /api/password` answer a refusal with `{"detail", "field"}`.
- **Shared parts:** `ui/Popover` (a list under its control, or a modal dialog over a scrim), `ui/Flap`, `Empty` beside `Loadable` in `ui/Notice`; `lib/useResource` (a screen's data: the answer, why it failed, reload), `lib/useBalances`, `lib/request.ts` (the request's words), `lib/bodyMarks.ts` (the body chart's taps, tested on their own) and `waitForJob` in `lib/api.ts` (the one loop that waits on a background job).
- **Tests that hold the new rules.** `theme.test.ts`, over every part of the stylesheet: no tint mixed in a rule, no type size or spacing typed in pixels, corners only from the corner tokens, only the four breakpoints, and no hover look on a disabled control. `layers.test.ts`: every file in `zones/`, `ui/` or `lib/`; no button typing a shared look's class by hand; `toLocale…` only in `lib/format.ts`; no page keeping its own still-mounted flag. `tests/test_tokens.py`: the docs' stylesheet types no size of its own.

### Changed
- **One spacing scale.** About 170 hand-typed spacings are tokens now, on steps of 4 and 8 px with half steps at 6, 10, 14, 20, 28 and 40 (`--s-1h` to `--s-9`). A few moved by 2 to 4 px to land on a step; the screens are otherwise as they were.
- **The display sizes are tokens:** the request (`--fs-request`), its copy in the demos, the sign-in heading and the welcome card. The docs' stylesheet takes its sizes and spaces from the tokens too.
- **Corners are named:** controls square (`--radius-control`), sheets 2 px round (`--radius-sheet`), a pill fully round. The Logs cards' corners match the other cards'.
- **Every tint is named in `tokens.css`** (`--danger-line`, `--danger-wash`, `--sample-line`, `--current-wash`, …), with a small layer of roles (`--text`, `--action`, `--danger`, `--sample`, …) for new rules.
- **Four breakpoints:** 480, 640, 760 and 1000 px. The Logs page's 560 is 640.
- **The chat's Send and Stop, and 15 other buttons, are the one Button,** so each shows it's busy and switches off the same way. A busy button without words of its own keeps its words, adds "…", and no longer looks switched off.
- **The request's lists** close when focus leaves them (Tab), and move with Home, End and an option's first letter. The body chart is a modal dialog over a scrim you can press to close it.
- **The coach cards lift under a pointer only:** on a phone a tapped card no longer stays raised.
- **Prices are written one way:** the Coaches page's "about $0.27 a workout" rounds up to the cent, as the Record button's quote does, so the two never differ by a cent.
- **The stylesheet is in parts:** `theme.css` imports `styles/base.css`, `primitives.css` and a part per area, in the same order as before. The shared looks are classes the components name (`label`, `head`, `outlined`), not lists of every class that uses them.
- **The style guide** says what shipped: body text 16 px in the app and 17 px in the docs, coral's one job in each, and the space, corner, tap and breakpoint rules.

### For forks
- **Nothing to migrate in `me/`.**
- **If you changed the web client,** these moved:
  - `api.ts`, `conversation.ts` and `when.ts` are in `lib/`; `SignIn.tsx` and `Demos.tsx` in `zones/`; `Mark.tsx`, `Sky.tsx` and `brand.ts` in `ui/` (`assets/brand/make.py` writes `ui/brand.ts`).
  - `kitWords`, `sentence` and `whenWords` moved from `zones/Starter.tsx` to `lib/request.ts`; `partOfDay` is `dayPart` in `lib/format.ts`; `longDate` moved from `zones/Logs.tsx`, and `timeOfDay` from `when.ts`, to `lib/format.ts`. `Starter` takes no `onFill`.
  - `useAction` also returns `field` and `errorFor(name)`; `ApiError` takes a third argument, `field`.
  - Button looks: `variant` takes `stop` and `icon` too, and `size` (`lg`, `sm`) replaces the `start` and `done` classes. An outlined control carries the class `outlined`; a label `label`; a display heading `head`. `.demo-arrow` is `.icon-btn`.
- **Two tokens were renamed:** `--radius` is `--radius-sheet` (with `--radius-control` for square controls) and `--ok` is `--step-done`. Copy `tokens.css` to `docs/tokens.css` after changing it.
- **Your own CSS** goes in a part under `styles/`, imported from `theme.css`, and must pass `theme.test.ts`: spacing and sizes from the tokens, a tint added to `tokens.css`, corners from the corner tokens.

## [0.67.0] - 2026-11-07

The web client after a front-end audit: one list of colours and sizes for the app, the docs and the web player page; one way to show a busy button, an error, a field and a disabled control; errors shown beside what failed; Logs and Coaches with addresses of their own; and Settings and the body chart holding the keyboard while they're open. Minor at the maintainer's ask: nothing in `me/`, the drafts, the commands or the exit codes changes, but the client's own parts moved (see For forks).

### Added
- **`web/client/src/tokens.css`**, the one list of every colour, type size, letter-spacing, space, corner, layer and duration. `theme.css` imports it and types in no colour of its own; `docs/tokens.css` is an exact copy that `docs.css` imports; the web player page inlines it.
- **Shared parts** in `client/src/ui/`: `Button` (busy and disabled in one place, with words like "Deleting…" while it waits), `Field` (a label, hint and error tied to the input for a screen reader), `Notice` and `Loadable` (errors, notes and loading, each said one way), `ConfirmInline` (asking before a delete, focus on the way back), `Player` (the round button, a real slider and the time), `AudioFile` (a workout's MP3), `icons`, `Solo` and `PasswordForm`.
- **Shared logic** in `client/src/lib/`: `format.ts` (prices, lists, times, "a" or "an"), `keys.ts`, `motion.ts`, `steps.ts`, `useAction` (a call's busy and error), `optimistic` and `useSaved` (change at once, put back with the reason), `useStartInfo`, `usePage` and `useFocusTrap`.
- **Logs and Coaches have addresses**, `#logs` and `#coaches`: a reload keeps the page, and the back button closes it.
- **Tests that hold the rules:** `theme.test.ts` (no colour typed into `theme.css`, no token used that isn't defined), `layers.test.ts` (`lib/` and `ui/` never reach into a page; a page takes only components from another; reduced motion asked in one place; no page signs itself out), and `tests/test_tokens.py` (the docs' copy is exact, the brand colours equal `assets/brand/make.py`'s, the player page is the app's look, with or without `web/`).

### Changed
- **A lost session is handled once:** `api.ts` tells the app on any 401 (`setAuthLost`), so no page needs to. `onSignedOut` went from 85 mentions in 11 files to the two that mean it: signing out and deleting the account.
- **Errors show beside what failed.** A refused rating or note on the Logs page says so on its own card, not at the top of the page. A background, the recording switch or a coach that didn't save now says why, where before it snapped back without a word. A too-short password is said under the password box, which turns brick.
- **One disabled look:** every disabled control dims the same (it was 40% to 60%, and some links didn't dim at all), and nothing disabled brightens under the pointer.
- **One look per kind of control:** the eight outlined buttons share one rule; the three input styles are one `.input`; the dozen small uppercase labels are one rule; headings take their sizes from one scale. Sixteen font sizes (with six half-pixel ones) became twelve steps; eleven letter-spacings became five.
- **Settings and the body chart hold the keyboard:** focus moves in, Tab stays inside, Escape closes, and focus goes back to the button that opened it. While Settings is open, the page behind can't be reached.
- **The sign-in demos' clip can be skipped through from the keyboard:** the line under it is a slider, as on the Coaches page.
- **Said, not hidden in a tooltip:** a body-chart side kept off by the health notes has a line saying how to change it, and a workout with no script says "No script was kept for this workout."
- **"Gemini key saved."** (or removed) shows once a key is saved; before, the row only closed.
- **Loading says what's loading**, in the room the content will take: the keys, your level (it was blank, then jumped in), the coaches.
- **The web player page** (`tools/webcopy.py`, made for Claude Code on the web) is in the app's colours and type, dark only. It had a green accent and a light theme of its own.
- **The chat's progress is announced once:** the coach's working steps no longer have a live region of their own inside the chat's.
- **The style guide** says the app's labels are in the body face, and the docs' in the display face, as each is; its surfaces table points at `tokens.css`.

### Fixed
- **An MP3 on the Logs page whose time has passed** says it has expired, as the chat does, rather than offering a player that can't play.

### For forks
- **Nothing to migrate in `me/`.**
- **If you changed the web client,** these moved:
  - `useConversation()` and `useJob()` take no argument.
  - `onSignedOut` is gone from `ContextColumn`, `KeysBox`, `Logs`, `PasswordForm` and `ChoosePassword`. The drawer takes `onDeleted` and `returnFocus` instead.
  - `Chat`'s props are grouped into `first` (the welcome, the waiting conversation, the request) and `offers` (Record, Schedule, Cancel).
  - `Solo` moved from `Sky.tsx`, and `PasswordForm` from `SignIn.tsx`, to `ui/`. `stepsOf` moved from `zones/Chat.tsx` to `lib/steps.ts`, `keyRows`, `hasModelKey` and `FIRST` from `zones/KeysBox.tsx` to `lib/keys.ts`, and `article` from `zones/Starter.tsx` to `lib/format.ts`. `when.ts`'s `clock` is `timeOfDay`.
  - The CSS classes `.logs`, `.logs-top` and `.logs-note` are `.page`, `.page-top` and `.page-note`. `.cg-play`, `.cg-btn`, `.cg-seek` and the demo player's classes are `.player`, `.play`, `.seek` and `.p-time`. `.logs-rate-btn` is `.rate-btn`, and `--mad` is `--coral`.
- **A colour of your own goes in `tokens.css`,** or `theme.test.ts` fails. Copy `tokens.css` to `docs/tokens.css` after changing it, or `test_tokens` fails.

## [0.66.0] - 2026-11-06

A kit can be shown instead of listed: drop a photo or two of the room, the garage or the hotel gym in the chat, and the assistant reads the equipment and weights from them, reads the list back, and writes nothing until the listener says it's right. The photos are never saved.

### Added
- **Kits from photos** (the `setup` skill's new reference section, on a computer only). Wherever a kit is described (the quick start, a kit change, a workout request), the listener can send photos.
  - **What's read:** each item becomes an id from the catalog's equipment list. Only what's clearly there counts: anything unclear is asked about or left out. An item the catalog has no id for is named as not used. Weights come from the numbers on the handles, bells, plates or rack, and one that can't be read is asked, never guessed.
  - **What a photo can't tell** is asked only where it changes what's safe: a band's kind, the top weight of adjustable dumbbells, a bike's pedals under a foot or ankle limit. Otherwise it takes the safer reading (a bench is flat). A pull-up bar's mount is never judged from a photo; the script still tests it before the first set.
  - **The readback:** one question, "From your photos I see: ... Is that right?", before anything is written or briefed. The listener's answer wins over the photo.
  - **A video can't be read:** the assistant asks for a few photos, or screenshots from the video.
- **Photos at the check-in** (the `workout` skill). Photos of today's kit settle the Kit slot, and the readback is the Kit question, one of the four. "Save it as a kit" writes a `[[kits]]` row so its weights print in the brief. "Today only" briefs with `--equipment` and says loads by feel, never a number. A photo sent with "just go" still gets this one question.
- **Codex:** `AGENTS.md` says how to read a photo, and to ask for the kit as a list where images can't be seen (`tools/harness.py`).

### Changed
- **A new rule in `CLAUDE.md`:** a photo the listener shares of their kit is looked at, never kept. No copy is made anywhere, and nothing it shows but the equipment goes into the chat or a file.
- **The README's check-in** says photos work in place of a list.

### For forks
- **Nothing to migrate in `me/`:** a kit from photos is an ordinary `[[kits]]` row. Run `./harmonicfitness harness sync` after merging, so `.agents/skills/` and `AGENTS.md` match. The web client is unchanged: the new passages are marked `web: skip`, since it has no image upload yet.

## [0.65.1] - 2026-11-05

On the web, the coach read the trainer's "SAY EXACTLY" label aloud before each of the welcome's safety rules. The label is now taken off before anything is spoken.

### Fixed
- **The must-say labels never reach the voice** (web, `webapp/agent/writers.py`). The trainer marks the lines the listener must hear with `SAY EXACTLY:` or `SAY, EVERY PART KEPT:`; the host copied the label onto five welcome rules and the review left it there. `apply_edits` now takes the label off the head of any line the host or the review returns, whatever its case or punctuation, and leaves the words in a sentence alone ("say exactly where").
- **The host and the review are told the labels are marks, never spoken** (`host.md`, `review.md`): the host writes only the line after the label, as part of its talk, and the review takes a label off any line that starts with one.

### For forks
- **Nothing to migrate.**

## [0.65.0] - 2026-11-04

The sign-in page now plays the demos: what seven invented listeners asked for, one at a time, each written as the request the app would send for them, with two minutes of the workout it made.

### Added
- **The demos on the sign-in page** (web, `client/src/Demos.tsx`). The sign-in form moves to the right, and the wide column says what the app is: "Ask in one sentence. Your coach builds the workout around your body, your kit and your time, and fills the rests with stories about what you're into."
  - **Each demo is the app's own request:** its two lines in coral, with the blanks in cream ("Hey, coach Priya, I'd like a 30-minute full-body workout in a hotel room, right now. Go easy on my left knee today."). A keep-off area has the request's brick underline. Above it is a line on who asked and what they're into.
  - **Play and move:** a play button plays the clip from the media bucket, with the moments marked on its line. Arrows and seven dots move between the asks.
  - **Turning:** the words flip in as the request's do. The demos turn every ten seconds until someone plays, taps or tabs in, and don't turn for anyone who asks for less motion.
  - **Behind one tap:** the ask in their own words, who they are, their kit and injury, what changed for them, and the moments, each jumping the clip to it.
- **`./harmonicfitness demos web`** writes `web/client/src/demos.json` from `docs/demos/demos.toml`: each built demo's request, card and clip address. The client builds with it, so the page asks nothing of the server, and the clips already on the bucket serve as they are. It refuses a request the app couldn't write: a workout type off the app's list, a place not in the app's words for a kit, a time not "right now" or a clock time, or an area not on the body chart.
- **`[demo.request]` for each demo** in `demos.toml`: `type`, `place`, `when`, `care` and `area`, plus a short `tag` on the card. Ben's kit is renamed `home` and Mo's `kettlebell`, so the app's own kit words read "at home" and "with my kettlebell kit".

### Changed
- **The signed-out pages' line** reads "Workouts for your earbuds, written and voiced fresh each time you ask" (was "Audio workouts for your earbuds, ...").
- **`Solo` takes a `beside` column** (`client/src/Sky.tsx`), which only the sign-in page uses. `Starter.tsx` exports `article` for the demos' "a 30-minute".

### For forks
- **Nothing to migrate in `me/`.** A fork with its own demos adds `[demo.request]` to each and runs `./harmonicfitness demos web`: `test_demos` fails while `web/client/src/demos.json` is out of step with `demos.toml`, or while the request lists in `tools/demos.py` differ from `Starter.tsx`'s. A fork without demos can drop `beside={<Demos />}` from `SignIn.tsx`.

## [0.64.0] - 2026-11-04

The stock coaches' samples moved out of git onto the website's media bucket on Fly, and the home page's seven demo clips are made: two minutes each, cut from full workouts written for invented listeners, waiting on the bucket for the home page to play them.

### Added
- **Demo clips for the home page** (`docs/demos/`, `./harmonicfitness demos`, the `demos` skill, maintainer only). Seven invented listeners in `docs/demos/listeners/<slug>/`, each with one ask in their own words. For each, a full workout of 25 to 45 minutes is written and linted, and only a two-minute clip of it is rendered, on ElevenLabs `eleven_v4`.
  - **What they show:** a hotel room with a cranky left knee, a first session with one chair, an advanced lifter's hardest dumbbell set, a park serial, a kettlebell brain teaser, a gentle session for a tight lower back, and legs and core around a healing right shoulder. Each tells a different story format.
  - **Coaches:** ElevenLabs stock voices, so nothing is designed and no voice slot is used: Lily for Coach Priya, Matilda for Bea, Charlie for Desmond (`docs/demos/coaches/`).
  - **Commands:** `demos run <slug> <command>` runs any engine command as that listener. `demos excerpt` cuts the clip's segments into a draft of their own, with the menu beside it. `demos publish` stages a clip in `docs/demos/clips/`. `demos upload` sends the clips and `demos.json` (each demo's ask, coach, card and clip address) to `demos/v<version>/` on the bucket.
  - **Cost:** the seven clips took about 12,100 characters, about 97 cents, against about 170,000 for the full workouts.
- **`HARMONICFITNESS_KEYS`** names the key file in place of `me/.env`. `demos run` sets it, so a demo listener speaks with the maintainer's keys without a copy. The tests drop it.
- **`coaches sample-file <coach>`** prints the path of a coach's sample, fetching a stock one once into `me/coaches/.samples/` and checking its SHA-256. The setup and coach skills use it to choose by ear.

### Changed
- **Stock samples are on the media bucket** (`harmonicfitness-media`, publicly readable), not in git: the 22 `coaches/*/sample.mp3` files (13 MB) are gone from the repo and ignored. `coaches/samples.json` lists each sample's size, SHA-256 and the bucket's address, and `tools/media.py` reads it. `tools/coachmaker/upload_samples.py` uploads a remade sample, signed by `tools/bucket.py` in the standard library, so no new dependency.
- **The website's sample route redirects a stock coach's sample to the bucket** (web, `GET /api/coaches/<slug>/sample.mp3`, a 307 cached for an hour). The listener's own coach's sample is served as before.
- **ElevenLabs voice design uses its newer model** (`knowledge/services.toml`: `design_model = "eleven_ttv_v3"`, `design_guidance = 3`). The candidates now read a line in full, unhurried sentences (`design_line`), since the shared line of short cues came out rushed. `services.validate` checks the three fields.
- **Audition previews are encoded at 128 kb/s** (`tools/audition.py`, was 48), so a candidate's voice isn't judged through a thin encoding.
- **OpenRouter is marked tried live** (`tried_live = true`): a full web workout ran on Coach Leah, so setup and `doctor` stop calling it untried.
- **The logo's H is a letter again** in the web header and the docs (`wordmark.svg`, `wordmark-reversed.svg`): at header size the meter H read poorly. The meter stays as the mark, the app icon and the favicon.

### For forks
- **Nothing to migrate in `me/`.** A fork that reads `coaches/<slug>/sample.mp3` directly should go through `coaches sample-file` or `coaches/samples.json`. To ship samples from your own bucket, upload them with `tools/coachmaker/upload_samples.py` (the bucket's `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` and `BUCKET_NAME` in the shell), or set `HARMONICFITNESS_MEDIA_URL` to another https address that serves the same paths.

## [0.63.0] - 2026-11-03

A thirty-minute workout on the website should take about six minutes less from request to MP3, and adding a topic takes seconds. On 2026-11-03 a thirty-minute workout with Coach Leah took about eighteen minutes end to end: making the MP3 took 373 seconds on the website's worker (a shared CPU, throttled after a day of recordings), the voice service 123. Telling the coach about a site they read took 40 seconds, most of it two web searches for the site's feed, and the model rewrote all of `content.md` to add one line.

### Added
- **`./harmonicfitness topics`** (`tools/topics.py`): the topics and venues, and `topics add "<Name>: <what about it>"` (several at once, `--venue` for a venue), written under `## Topics` by `context.add_topic_lines`, every other line kept and the template's hints dropped. `--feed "<address or podcast name>"` finds the feed without a web search (the address if it is one, the page's own feed link, the usual feed addresses with a `www.` retry for a bare domain, or Apple's podcast directory for a name), checks it, and adds it to `[[feeds]]` (`context.add_feed`) as `weekly` when its newest items come more than three days apart, else `rss`. It prints the feed's own title and description, marked as a stranger's text. About half a second for a site or a podcast.
- **Topics, quickly, on the website.** "I'd like to update my interests." (or "add a topic" with nothing named) is answered at once, with no model request: "What's on your mind? ... Or do you want me to offer some trending topics?" A topics job is a light turn: no workout skill or writing guides, no web search, no background feeds, only `content.md`'s topics, venues and never-bring-up lines in place of step 1, and `topics add` to write them. A workout asked for after the opener goes on as a first turn would.

### Changed
- **The MP3's loudness is set with a gain and a limiter** (`render.loudness_chain`), not loudnorm: after ebur128 measures the mix, `volume` brings it to -16 LUFS and `alimiter` (0.75, about -2.5 dBFS) holds the peaks. loudnorm resamples to 192 kHz to do the same; on thirty minutes the second pass takes 2.9 s against 24.6 s on an Apple Silicon Mac, landing at -16.6 LUFS with peaks at -1.4 dBTP against loudnorm's -16.5 and -1.4. A plain clamped gain was tried and dropped: on peaky speech it landed 5 dB quiet. `ffmpeg.capable` and `doctor` now look for ebur128 and alimiter.
- **OpenRouter speaks six lines at a time** (`knowledge/services.toml`, was three): thirty lines took 13.7 s at three, 7.4 s at five and 5.0 s at eight, with no rate limit hit.
- **The writers' room checks every edit its review makes** (web, `writers.REVIEWS = 3`): each review's edit is linted, and the review goes round again while the lint finds something, up to three rounds. The last edit used to go back unchecked; on 2026-11-03 the build after the room failed on it and the agent spent a 29-second request fixing it.
- **The site logs a recorded workout itself** (web, `agent.log_after`): the stories the writers' room told (`content log`) once the recording is made, and a `log-session` the agent sends ahead of the recording, which is kept ("Kept") and run then. Both ride on the offer to a Record button's turn. The agent sends `log-session` in the same reply as the skeleton, so after a recording only the closing reply is left: two model requests fewer.
- **The setup skill's Update my interests** asks "What's on your mind? Or do you want me to offer some trending topics?" when nothing's named, and adds topics with `topics add`, with nothing to look up.

### Fixed
- **The worker's log timed a recording from its last progress update** (web, `worker._step`): each "18 of 40" said the step again and restarted its clock, so a 503-second recording was logged as 383.

### For forks
- **Nothing to migrate in `me/`.** `topics` is a new command (the web agent may run it). An ffmpeg without `alimiter` now fails `doctor`; every standard build has it. A fork with its own web agent instructions should send `log-session` before the recording, or keep sending it after: an early one is kept, a late one after the site logged is answered "Already logged".

## [0.62.0] - 2026-11-03

The website's home page fills in faster once you're signed in. The opening sentence ("Hey, coach Reed, I'd like a 25-minute strength workout at home") was worked out from every one of the listener's files, by the engine run twice in a row, on every page load, and the page asked for it twice.

### Changed
- **The first screen's answer is kept per listener** (web, `GET /api/start`, `start.cached`): for up to an hour, under what it was made from: the files' versions (`store.fingerprint`, read from the rows without opening a path or body), the keyed services, the chosen coach and the day. A load with nothing changed reads no files and runs no engine; any change makes a fresh answer, and signing out or deleting the account drops it.
- **Its two engine reads run side by side** (`start.gather`): `coaches list --json` and `coverage --json` only read, so the one waits on neither.
- **The page asks for it once** (`App.tsx`): it asked again as soon as the keys list arrived, though the server had read the same keys; now it asks again only when a key changes.
- **The sentence shows at once** (`Chat`, `Starter`): as soon as the page knows the keys, with its blanks rolling in when the answer comes; "Plan my workout" waits for it.
- **`GET /api/level` reads only the profile's four files** (`level.parts`), not every file, on each page load.

### Fixed
- **A job test no longer fails after 22:30 UTC** (`webtests/test_jobs.py`): the listener's clock it sent was a fixed 08:00, more than fourteen hours off the server's late in the UTC day, so the listener's time zone was left out.

### For forks
- **Nothing to migrate.** A fork running several web processes keeps an answer in each, and each drops it on a change in the same way.

## [0.61.4] - 2026-11-03

A deploy no longer kills a workout being written or recorded on the website.

### Fixed
- **A deploy lets the worker finish its job** (`fly.toml`: `kill_signal = "SIGTERM"`, `kill_timeout = 300`): Fly stopped machines with SIGINT, which the worker doesn't catch, so a deploy ended a running job at once (one did, mid-recording). On SIGTERM the worker takes no new job and stops once the current one ends; Fly waits up to its longest, five minutes, for it. A recording with more than that left can still be cut off.

### For forks
- **Nothing to migrate;** a fork deploying elsewhere wants the same stop signal for its worker.

## [0.61.3] - 2026-11-03

A website recording may now take as long as the workout itself, not half of it: thirty minutes for a thirty-minute workout, never under ten.

### Changed
- **`tools.RECORD_SHARE` is 1.0** (web): `build_timeout` gives a full build the workout's own length, and the turn's clock waits for it as before. A slow voice on a busy day has room to finish, and a recording that ends early ends as soon as it's done.

### For forks
- **Nothing to migrate.**

## [0.61.2] - 2026-11-03

The website's recordings get time to finish. A thirty-minute workout on a Gemini coach, which speaks two clips at a time, takes about nine minutes to record, and the site gave a recording ten: a scheduled workout ran out of it, and its retry was cut off by the turn's fifteen-minute cap. Another recording made every line and then ran the worker's machine out of memory as it put the MP3 together. Separately, rendered silences ran past eight seconds in drafts the lint had passed, and the encode took longer than it needed.

### Changed
- **A recording may take half the workout's length** (web, `tools.build_timeout`): fifteen minutes for a thirty-minute workout, never under the ten it had. The turn's clock waits for it: a recording that starts late in a turn keeps its whole limit, plus two minutes to keep the MP3.
- **A held segment's spare time is shared out** (`draft.held_quiet`): past the silence limit, the excess goes to the talk's paragraph breaks after the go (up to one and a half seconds more each), not all to the one bare `[hold]`. The lint and the render lay it out the same way, so a cue such as "twenty seconds left" also lands where it's written.
- **Counts said in words are timed as the coach says them:** each render measures how long a web coach's spoken countdowns take and keeps it in its `pace.json` (`voices.record_beat`), and the lint times `[count]` and `[cue]` by it. A web voice says "Three, two, one, go." in about two seconds, not four.
- **The lint leaves room for a measured voice to run a little fast** (`tts_build.MEASURED_FAST`, three percent) when it checks silences; a voice's speed swings by about that from one segment to the next.
- **Loudness is measured with ffmpeg's `ebur128`** in the encode's first pass, in place of loudnorm's own measuring pass: the encode takes about 27 seconds for thirty minutes, not 44, with the same loudness. `doctor` now asks for both filters.
- **`tts-rules.md` says one `[story]` pair may span several paragraphs,** and the lint's summary calls its figure "talk, counts and fixed holds", which is what it counts.

### Fixed
- **The worker reads the listener's kept clips one at a time** (web, `clipcache.load`): it fetched a week's clips (up to 400 MB) at once and stayed that large through the recording, so the engine's encode took the 1 GB machine past its memory.
- **A turn past its time stops the engine command it was running** (web): a recording cut off by the turn's cap carried on sending lines to the voice service until its folder was removed.
- **A recording that fails partway keeps its clips** (web, `worker.turn`): each was paid for, so the next recording sends only what's missing. Until now the clips were kept only once an MP3 was made.

### For forks
- **`ffmpeg.capable()` needs `ebur128` as well as `loudnorm`;** every standard ffmpeg build has both.
- **A web coach's `pace.json` record gains a `beat` block;** older engines ignore it. No draft, command or `me/` change: nothing to migrate.

## [0.61.1] - 2026-11-03

A coach of the listener's own now has a 45-second sample like every stock coach. Until now, keeping or making a web coach saved the few seconds of the voice's design line as its `sample.mp3` (8 to 12 seconds), so on the Coaches page their own coaches sounded like a clip beside the stock coaches' 47 seconds.

### Added
- **`./harmonicfitness coaches sample "<name>"`** (`tools/coachsample.py`): speaks the script every stock coach's sample says, through the coach's own service, laid out and mastered as a build is, and writes their `sample.mp3`. About 500 characters, a cent or so. A coach that ships is refused (its sample comes with it), and so is the web client, where coaches are chosen.
- **Keep and make speak it too:** `coaches keep` and `coaches make` (and the first build that makes a stand-in) write the full sample once the coach is saved. If it fails, the design line's sample stays and the coach is kept; the message says how to try again.

### Changed
- **A sample's pace estimate never replaces a measured pace:** the full sample records an estimate only while the coach's pace hasn't been measured by real renders.
- **One sample script:** `coachsample.DRAFT`, which `tools/coachmaker/sample.py` and `web_coaches.py` (maintainer only) now read from there.

### For forks
- **`coaches make` and `coaches keep` send about 500 more characters** to the coach's service, after the save.
- **`me/` needs no migration;** a coach kept before this release keeps its short sample until `coaches sample` remakes it.

## [0.61.0] - 2026-11-03

The website's Coaches page plays every coach's sample, the listener's own included, and lists their own coaches first. Four faults are fixed: the listener's own coaches had no sample to play, since the site kept no MP3s; the Active label was cut off along its top; hovering a card brought up a tooltip that repeated its description over the player; and a stand-in coach whose voice was made in the listener's account (Coach Reed) was marked "Yours".

### Changed
- **The site keeps each coach's sample** (web, `folder.COACH_SAMPLE`): `coaches/<slug>/sample.mp3` is the one MP3 kept with the listener's files (an archived coach's isn't). `./harmonicfitness sync` sends and fetches it too, so a sample made on a computer plays on the site after a sync.
- **`GET /api/coaches/{slug}/sample.mp3` plays the listener's own copy first** (`store.read_one`), else the one the engine ships, with the same no-cache and ETag rules.
- **`coaches list --json` gives `sample` for every web coach with a `sample.mp3`**, not only the shipped ones.
- **"Yours" only for a coach the listener made** (web, `start._coaches`): a stand-in made in their account (`placeholder = true`, as Reed is) shows as the stock coach it is.
- **The listener's own coaches come first** in their service's group on the Coaches page, then A to Z, so a card still never moves when another is chosen.
- **A coach's `tone` is one sentence, in the stock coaches' shape** ("<two or three words>, a <who>; <one trait>."): the coach skill says so, since it's also the coach's line on the Coaches page; the rest of how they talk goes in the other `[character]` lines.

### Fixed
- **The Active label is whole** (web, `theme.css`): a choosable card carried the class `pick`, which is the menu's, so it took the menu's `overflow-y: auto` (clipping the label), its z-index, height cap and pop-in. The card's class is now `can`.
- **No tooltip over a card:** the card's button no longer repeats the description as its `title`.
- **The website agent can't write a coach's sample as text** (`write_file` refuses `coaches/<slug>/sample.mp3`; the engine makes it when a coach is kept).

### For forks
- **`folder.skipped` keeps `coaches/<slug>/sample.mp3`,** and `tools/websync.py` keeps the same pattern (`COACH_SAMPLE`; `test_sync` holds them equal). A sample made on the site before this release wasn't kept: on a computer that has it, `./harmonicfitness sync` sends it.
- **The start screen's `own`** is false for a stand-in (`placeholder`), and its `sample` comes from the engine's listing for every web coach.
- **The Coaches card class `pick` is now `can`** (`.cg-card.can`).
- **`me/` needs no migration;** drafts, engine commands and exit codes are unchanged.

## [0.60.0] - 2026-11-03

A workout can be planned for later on the website. The page's sentence now ends ", right now" or a time picked from the next day, every half hour ("at 7:00 PM", "tomorrow at 6:30 AM"). With a time, the check-in happens at once; then the chat shows what the session will cost with the coach, the most it may, and **Schedule it**. That press is the one approval. Fifteen minutes before the time, the site does the rest on its own: the brief, the research, the script and the recording, so the news, the weather and the menu are that hour's, and the MP3 is in the chat when the listener arrives. Tried live on Coach Freya: the check-in turn called the new tool and stopped (two model requests, no brief); the later turn wrote and checked the 15-minute script from it in 132 seconds, without a question, at 9,277 characters ($0.125) against a 12,000-character ceiling ($0.16).

### Added
- **The time in the sentence** (web client, `Starter`): a When blank, "right now" by default, then every half hour from half an hour ahead for a day. The start button reads "Plan it for later" when a time is picked, and a time that passed while the page sat open is a workout now.
- **A workout for later** (web): `POST /api/conversations` takes `start_at`; the first turn is the check-in only (`brief` is refused until the later turn); the agent's new `schedule_workout` tool, offered only then, prices the session with the coach's own `get cost` (650 characters a minute for the estimate, 800 for the ceiling, from priced scripts) and ends the turn.
- **Schedule it and Cancel** (web): `POST /api/conversations/{id}/schedule` queues the writing turn fifteen minutes before the time; the conversation is `scheduled` and takes no messages until it begins. `POST /api/conversations/{id}/cancel` takes it back before then, keeping the plan; once it has begun, Stop ends it. The page shows the scheduled workout with Cancel, reads it every 30 seconds to see the writing begin, and opens it when the listener comes back, written or not.
- **The scheduled turn records on its own, within its ceiling** (web): on the listener's clock as it is then, with Record without asking for that one turn. Over the ceiling, it waits with the Record button and its real price. The worker logs how long after its due time each scheduled turn began, to tune the fifteen minutes from data.
- **Jobs that wait** (`jobs.not_before`, migration 016): a worker claims a job only once it's due, and a job not yet due neither blocks the listener's other jobs nor counts toward the queued cap.

### For forks
- **Migration 016** adds `jobs.not_before` and the conversation state `scheduled`; the web service applies it on start.
- **A turn job may carry `scheduled` and `offset`** (minutes east of UTC); its `today` and `now` are set when it runs (`worker.local_clock`).
- **`conversations.Conversation.later`**, and `schedule`, `wake` and `unschedule`; `heal` covers a scheduled conversation whose job died.
- **The starter sentence ends ", right now"** or the picked time; the agent's instructions say what a time means.
- **`Deps.later`, `Deps.schedule`, `Deps.scheduled_run` and `Deps.ceiling`**; `agent.schedule_workout`, `agent.CHARS_A_MINUTE` and `agent.CEILING_A_MINUTE`.
- **`me/` needs no migration;** drafts, engine commands and exit codes are unchanged.

## [0.59.0] - 2026-11-03

Website scripts land at their length with every safety line in, rests no longer get stories made up from their labels, and the knowledge files agree with each other and with the code. On the 15-minute test request (a strength workout with two one-sided limits on opposite sides), the release's three runs reached a checked price in a median 130 seconds from the brief, against 149 for 0.58.0, with no fixes after the writers' room in any run (0.58.0: a median of two), every must-say line kept (41 of 41; 0.58.0 kept 51 of 54), and the host's words within a few percent of what it was asked. Its scripts reached the review 0.5 percent short to 11 percent long where 0.58.0's ran 17 to 24 percent long. At 30 minutes, measured before the stop-sign, rest-label, host-wording and short-rest fixes below, the median fell from 252 seconds to 172. The bench that measured this is now in the repo, at `web/bench/`, with every result.

### Changed
- **The trainer sees each segment's words** (web, `writers._plan_table`), and, where a story goes, the words left for the coaching around it; its task says to size the notes to them. Without them its notes ran as long as the segment, and the host wrote as many words as the notes held.
- **The host is told both shares** of a story slot, the story's and the coaching's (`writers.host_plan`).
- **A story slot leaves its coaching 60 words** (`writers.COACHING_FLOOR`), as far as a 40-word story still fits. A breath, a self-check and what's next took about that many wherever they went, so a short rest's 30 percent was written 80 percent over; the story now gives way, down to a short one.
- **The site settles a skeleton within ten percent of the request** (web, `tools.SETTLE`, from three percent), spreading the difference over the rests, as long as no rest ends under ten seconds or changes by more than half. Skeletons 3 to 6 percent off went back to the agent up to three times.
- **A limit's stop signs may be said at the healthy side's set** (`menu._cue_sentences`): "Stop that movement on any pain in the right shoulder" in the left-arm press, in the forms the brief gives them. The guide has an off-limits area's stop signs said at its first working set, often that very set, so the review or the agent cut them to pass the build.
- **The host and the review are told the one-side rule** (web, `host.md`, `review.md`): in a segment naming a one-sided movement, the other side comes up only in the lines the trainer marked to say word for word (the brief's limit cues and stop signs). "The injured arm", "the sore shoulder" and "keep the right arm out" in the left-arm press were the commonest reason a script failed after the room. The review may now change holds and pauses where the build's check asks for them.
- **The website agent's instructions:** the coach commands match what the site allows, the "don't ask how they feel" rule is said once, rests are labelled just `Rest` (or `Transition`), never with a topic or a movement's name, and, with the writers' room, the agent no longer runs `feeds` or reads its sheet (the researcher and the host already get them; measured on the bench, not yet in a live turn on the site).
- **The "three stories in a row" warning** (`repeats.stacked_stories`) leaves a timed set alone: one story broken by its time checks, as `knowledge/script.md`'s own example tells it, isn't a pile.

### Added
- **More stories when the skeleton has more places** (web, `writers.top_up`). The researcher writes before the skeleton exists; when there are more places than pieces, it's asked for the rest, going on from its own run, while the trainer works, so the room doesn't wait for it.
- **A story from nowhere is taken out** (web, `writers.without_unasked`). A rest given no story is told so, and that its label is no story to tell; a story the host tells there anyway is removed before the review, which fills the time with coaching.
- **The script-writing bench** (`web/bench/`): timed runs of the website's agent on a copy of the listener's folder, stopping at the price, with a summary of each step, each writer and the quality checks. Its README has the method, the rule for keeping a change and every result so far. Runs write to `.bench/`, which git ignores, the Fly image leaves out and the privacy hook refuses.

### Fixed (the knowledge files, checked against each other and the code)
- **Stop for today, under every area off limits:** calf, hamstring, groin, rib, low back and neck had no "still worse after a short rest" sign, though the playbook says every off-limits area has one, and the rib off limits was looser than the rib delicate. Each now has it, in its opening too.
- **The leg-clot red flag reaches every check-in:** it was asked only with a calf limit. It's in `[general]` now, with the thigh, and its emergency.
- **The ankle's clearing sign includes easy hops,** as the playbook's order has it; clearing brings jumping back.
- **What a limit's `rehab` list can bring in:** only the catalog's rehab drills (the ankle work, towel scrunch, single-leg balance). The playbook, the limits file and the kits guide promised calf raises and wrist handles that way; a calf raise stays with the physio's plan.
- **A delicate wrist's session line** no longer points to push-ups on handles, which its menu leaves out.
- **All-out rests:** the brief's line now says it's for flat-out efforts; the conditioning doses and a Tabata block's twenty seconds are hard, not flat out, and keep their own rests. The programming guide says the advanced dose's shorter rests are a house default.
- **Mobility holds** follow their source: thirty seconds a hold, two a muscle, about sixty seconds in all (they allowed up to three minutes, marked "not searched").
- **Timed-set arithmetic:** forty to sixty seconds at the brief's rep pace is eighteen to twenty-five reps, not ten to twenty.
- **The writer's guide** (`knowledge/script.md`): each limit's opening line stays in the welcome, where the build looks; the self-check example says "take the easier version" ("switch" is refused beside a one-sided movement); the one-side rule names what the build refuses; a story never names an off-menu movement in a sentence to the listener; the four-figure cap is stated; a rest's piece is told whole; markers inside a story point to `tts-rules.md`; the made-by-AI example names the doctor; the line about logging stories is for a computer only.
- **The workout skill** writes the skeleton first, as the brief and the guides assume.
- **The voices guide:** `me/personas/` (not `me/coaches/`) before 0.15.0, Pocket's model at 0.4 GB, the stand-in order is the services file's, OpenRouter's not-yet-tried-live status explained, a listener's own coach names removed.
- **Small ones:** the kits guide's dips (flagged `grip`, not `hanging`), impact out under any limit, "the listener"; the big story fits steady work first; stale counts in two code comments.

### Tried and not kept
- **Rest labels naming the next movement** ("Rest before single-arm floor press"): a label names its segment, so the rest before a one-sided set became that set's segment, where the guide's "say why the other side rests" can't be said. Builds failed five and six times over it, and the host thought for up to 150 seconds. Back to plain `Rest`.
- **The coaching floor in full:** in a session of thirty-second rests it left no room for a story, so three runs in twelve told none.

### Found, still open
- **The host sometimes thinks for 130 to 150 seconds** at MEDIUM, about one run in three on the release's code (its usual is 30 to 60), once past its patience and asked again at LOW. Nothing in its material marked those runs out.
- **The researcher's top-up can outlast the trainer** (47 seconds once), and at LOW it has no patience to cut it short.
- **The trainer swings** from 28 to 86 seconds at MEDIUM, its thinking level unchanged.

### For forks
- **`writers._plan_table(segs, budget, rests, marked)`** takes the slots, not story lengths; `writers.story_words` is gone. New: `writers.asked`, `writers.shares`, `writers.top_up`, `writers.without_unasked`, `writers.COACHING_FLOOR`, `Deps.research_history`, and a `top-up` writer in `writers.PATIENCE` and `guides()`.
- **`tools.SETTLE` is 0.10.**
- **`menu._cue_sentences`** includes the playbook's stop signs; **`repeats.stacked_stories`** skips a segment with a go count or a hold.
- **`knowledge/limits.toml`** has new `stop_today` rows and the clot flag in `[general]`; a fork's own rows keep theirs. **`knowledge/sessions.toml`'s mobility doses** are `hold_seconds = [30, 30]`, `rounds = [2, 2]`.
- **`.bench/` is in `tools/hooks/private-paths`.**
- **`me/` needs no migration;** drafts, commands and exit codes are unchanged.

## [0.58.0] - 2026-11-03

Scripts are written faster on the website, and a workout under two limits on opposite sides can be built at all. A 15-minute strength script under a one-sided knee limit and a one-sided shoulder limit on the other side now reaches a checked, priced draft in a median of 184 seconds from the brief, down from 234 and 239 in two baselines of three timed runs each. All runs priced. Before the fix to the opening check, that request couldn't pass the build: the agent rebuilt it 25 times and stopped at the token cap. Each writer's time is now in the worker's log, which is how the rest was found. With three runs a side the totals swing widely (154 to 262 seconds after, 160 to 344 before), so the clearest gain is step by step: the room now waits a median 6 seconds for the researcher, not 110.

### Changed
- **The researcher thinks at LOW** (web, `writers.LEVEL`). At MEDIUM it took 78 to 160 seconds, ran past its 160-second patience in five of fifteen timed runs (and was asked again at LOW anyway), and the room waited a median 110 seconds for it. At LOW it took 17 to 27 seconds, with six sourced stories every run, notes of about 100 words rather than 130, and no more names in the told stories that its notes don't hold.
- **A clean skeleton goes straight to the writers' room** (web, `agent._chain`). The `write_file` (or `edit_segments`) whose lint says "A skeleton, no words yet" starts the room in the same call: the model request that only handed the skeleton to `write_script` is gone. `write_script` stays for a skeleton written before. The instructions say so. Stop and the turn's time limit still end the room: the call looks for them each second and cancels it.
- **A story told before gives way to a spare** (web, `writers.without_retold`), rather than the researcher writing it again first, while what's left still fills all but the two spares.
- **The build after the room skips a lint it just did** (web): a clean lint in the trainer's review is remembered, so the build prices the same text without linting it again. Only the review's copy of the turn's state had remembered it.

### Added
- **The writers' room in the worker's log** (web): a `room` line for each writer (its thinking level, seconds, tokens in and out, web searches, and whether it ran past its patience and was asked again lower), each lint, how long the room waited for the researcher, and the room's whole time. Never what a writer read or wrote. `Deps.log` carries it; the worker prints it under the job's number.

### Fixed
- **Two one-sided limits on opposite sides** (`tools/menu.py`, `opening_problems`): the opening check read the left limit's own line ("your left knee stays light") as the right limit's care tied to the wrong side, so no script could pass. A sentence naming another limit's own side and body part is that limit's care.
- **The brief's own opening line beside a healthy-side movement** (`menu._cue_sentences`): a welcome that said the limit's opening line ("Your right arm rests today...") and named a movement allowed on the left only was refused for naming the right. The playbook's opening and "say" lines now count with the shipped limit cues, word for word; the writer's own wording still fails safe.
- **A skeleton under a one-sided limit lints clean** (`opening_problems`): an opening with no words yet isn't checked, so a skeleton's lint gives its budgets without "never names the left knee".

### Tried and not kept
Each was timed in three runs beside a baseline (n = 3: a difference under about 25 percent is noise).
- **The host writing in two parts at once:** the room waits for the slower part, and thinking, not writing, sets the time: 66, 169 and 142 seconds against about 46.
- **The host at LOW:** 15 seconds quicker, but its scripts ran 12 percent long with silences over eight seconds, and one run took eight fixes.
- **Code checking the must-say lines to skip the review:** the host's script never linted clean on its own, so the review was never skipped. Every must-say line was already in after the host.

### Found, still open
- **The host overshoots.** Rests asked for about 130 words come back with 175 to 236: the story notes are written for about 140 words, and the host is told to tell each whole. A movement's first set carries its whole lesson in a set's budget. Scripts reach the review 6 to 14 percent long; it takes two passes, and the build after the room still fails in about half the runs, for length or for one-sided wording ("other arm", a short name for a one-sided movement).
- **A rest labelled with a topic** ("Rest, hockey preview") gets a story from the label alone when the researcher brought none, with facts from nowhere.
- **The trainer is now the long pole:** 60 to 104 seconds at MEDIUM.

### For forks
- **`writers.LEVEL["research"]` is `"LOW"`.** Set it back to `"MEDIUM"` for richer notes at about a minute and a half more a script.
- **`write_file` and `edit_segments` may run the writers' room** when they write a clean skeleton in a three-writer turn: their result is then the room's (the draft and its build).
- **`Deps.log`:** an optional `Callable[[str], None]`. A caller without one gets no room lines. `Deps.room_job` and `Deps.ended` let the turn's end cancel a room a skeleton started.
- **`menu.opening_problems`** returns nothing for an opening with no words, and excuses another limit's own side.
- **`me/` needs no migration;** drafts, commands and exit codes are unchanged.

## [0.57.0] - 2026-11-02

Scripts are written faster, and workouts come in at the length you asked for. A 10-minute script now reaches a checked, priced draft in a median of 168 seconds, down from 251, in three timed runs each way. And every workout on record had come in short of plan (ten of ten, mean 3.4 percent, three of them past the five percent limit): the lint now predicts a voice's length the way it really speaks. Nine test recordings on 2026-11-02 showed why. A voice reads a script faster than its sample, a stock web coach on the website never had its measured pace while the script was written, and a count said in words takes a second a number, not the speed of talk.

### Changed
- **The writers' room is quicker** (web, `web/webapp/agent/writers.py`):
  - the trainer's review thinks at LOW (`writers.LEVEL`). At MEDIUM its first pass ran past its 80-second patience in four of six timed runs, and was asked again at LOW, which answered in about ten seconds: every turn waited 80 seconds for nothing. Its edits are the same kind as before, since production was already using the LOW answer;
  - after the skeleton, the agent thinks at MEDIUM rather than HIGH with the writers' room on: that request only hands the skeleton to `write_script` (one took 32 seconds);
  - the researcher, trainer and host stay at MEDIUM. At LOW the trainer was four times quicker but left out the knee check that follows a first set under a limit; the researcher at LOW took 12 seconds rather than 70, with stories a little thinner, and stays a choice for later.
- **Length, predicted as voices really speak** (`tools/voices.py`, `tools/tts_build.py`):
  - a pace estimated from a coach's sample is read 8 percent faster (`voices.SAMPLE_FAST`): Coach Freya's renders spoke 8 to 16 percent faster than her sample. With it, those renders' predicted length came within 1.5 points of the real one, from 3.7 to 6.4 points too long;
  - a measured pace remembers about ten minutes of speech (`voices.PACE_MEMORY`, 600 seconds): older renders count for no more than that, so the pace follows how the voice reads today's scripts. A designed web coach's all-time pace was 13.45 weighted characters a second; its six renders ran 4 to 13 percent faster, and five of six came in shorter than predicted;
  - a count a web coach says in words ("Four, three, two, one.") is timed at a second a number, as the voice says it: a box-breathing close of sixteen counts ran 50 seconds past its prediction, and its MP3 5.8 percent over plan;
  - with the estimate read faster, the silence check for an estimated pace adds 11 percent more (`ESTIMATED_FAST`), keeping the same margin as before.
- **The website plans by the coach's measured pace** (web, `web/webapp/clipcache.py`): a turn that writes a script loads `voice-pace.json` from the clip cache, as a recording turn does, so a stock web coach's words are planned by how it really speaks rather than by its sample.

### Fixed
- **A full-body script is checked by the writers' room** (web): a hyphenated workout name ("full-body") had no build name, so the trainer's review read the script without the build's check, twice, and the agent fixed it afterwards. `write_script` now passes on the build name and coach it was given, and the name pattern takes hyphens.

### For forks
- **Drafts are timed differently:** with an estimated pace, a draft is predicted 8 percent faster than before. A web coach's counts in words take longer, so the same draft may need a different number of words to land on plan. A draft that linted clean on 0.56.0 may now ask for words added or cut. Lint it again before recording.
- **`pace.json` and `voice-pace.json`:** a measured record over 600 seconds of speech is scaled down to 600 (its rate kept) when the next render is folded in. Nothing to migrate.
- **`writers.write()`** takes optional `name` and `coach`; `writers.LEVEL` sets each writer's thinking. `agent.thinking_level()` takes the turn's writers.
- **`me/` needs no migration.**

## [0.56.0] - 2026-11-02

Settings on the website is easier to read. On a wide screen it now fits in two balanced rows: the keys beside your own choices (your level, recording and the background), then your files beside the account. Each key is one line, the backgrounds are small pictures, and the notes are shorter.

### Changed
- **The Settings layout** (web): two rows of two on a wide screen, one column on a phone. Your keys and your choices sit side by side, and your files and account side by side below them.
- **Keys:** each service is one line: its name, the "+ voices" tag, what's left on the account (or a link to its billing page), then Replace and Remove. The date a key was added is now the name's tooltip. The chosen writer is tinted, with a bar on its left edge.
- **Your level:** three compact radio rows.
- **Background:** six small pictures, three across, with their names; each description is its tooltip.
- **Shorter notes:**
  - recording, in two lines either way;
  - one note for your files;
  - "Signed in as" once;
  - shorter notes on the two kinds of key.

  A note never ends on a single word.
- **Account:** "Change password" and "Sign in another device" share a row. "Sign out" and "Delete my account" are quiet links below them, with the version at the far end. Delete stays in brick, and the question before deleting opens on its own line.

### For forks
- **Web client CSS:** the Settings drawer's cells are `.cx-cell` (`.cx-keys`, `.cx-prefs`, `.cx-files`, `.cx-account`) in place of the two `.cx-col` columns. `.keys-state` and `.keys-when` are gone, and the balance sits in `.keys-label`.
- **Nothing else changes:** no engine, draft, command or `me/` change, and no migration.

## [0.55.1] - 2026-11-02

The level can be changed on the website at any time. Settings has a **Your level** box with the three sentences from setup, and the one that fits is chosen with a tap. Until one is chosen it shows novice, which is how workouts are planned without a level.

### Added
- **Your level, in Settings** (web): the three sentences, the current one checked. It says the level sets the movements, how much you do and how much your coach explains, and a level not yet chosen says so. A save the server refuses puts the old choice back, with the reason.
- **`GET /api/level` and `PUT /api/level`** (`web/webapp/level.py`): the level the engine reads (novice with `"set": false` when there's none) and the three choices; a change runs the engine's `set experience` and is written back against the versions read (409 when the files changed at the same moment).
- **`./harmonicfitness set experience <level>`**: writes the level into `me/profile.md`'s settings, every other line kept. A profile with no `experience` line gets one, with its comment. An unknown level exits 64.

## [0.55.0] - 2026-11-02

On the website, scripts are now written the way a show's team works. A trainer plans and hands over notes. A researcher brings the stories. A host, the coach's voice, writes every word. Then the trainer reviews it for safety. Two full test workouts led to the rest of this release. One script told the listener to go easy on the wrong side, so the build now checks the side the opening names. Others left weights unnamed, retold old news as new, or filled rests with breathing lines while the stories got a few sentences. The listener's level now also sets how much the coach explains, so someone who knows the moves isn't given a lesson on every push-up.

### Added
- **The writers' room** (`web/webapp/agent/writers.py`), replacing the coach writer, the content writer and the final writer:
  - a **researcher** (`researcher.md`) and a **trainer** (`trainer.md`) work side by side, each returning notes rather than prose. The trainer marks the lines to say word for word (`SAY EXACTLY:`) and those to keep whole (`SAY, EVERY PART KEPT:`);
  - a **host** (`host.md`) writes every segment from both, as one person talking;
  - the **trainer's review** (`review.md`) works through the must-say lines as a checklist, fixes what the build's check names and leaves the voice alone (up to twice).
- **The opening names the sore side.** Under a one-sided limit, the build refuses a draft whose first segment never names the side with its body part ("left knee"). It also refuses one that ties the limit's care to the other side ("the right side stays light today"). The refusal quotes the brief's opening line to put back.
- **The level, in the listener's words.** Setup asks "How would you describe yourself?":
  - "I'm new to this, or it's been a long while." (novice);
  - "I've trained before and know the basic moves, but I'm no expert." (experienced);
  - "I know my way around and want to be pushed." (advanced).

  The brief's Level line now says how much to explain: a full walk-through, the whole setup once, or one cue. The safety lines, the limit cues and the self-check under a limit stay in full at every level.
- **A heart rule per area** (`heart_rule` in `knowledge/limits.toml`): emergency signs said with the heart rule. The neck has one: a sudden headache or neck pain unlike any before, dizziness, slurred speech or a change in vision.
- **Two movements:** `single-arm-band-row` and `single-arm-floor-press`, so a one-arm day has a pull and a push.
- **The turn's log line counts the writers' room's web searches** with the agent's own.

### Changed
- **Loads by name.** The brief asks for every weight to be named in the plan and at each loaded movement's first set, never "moderate" or "your dumbbells" alone. For an experienced or advanced listener, a lunge, split squat or step-up is loaded too, unless a limit keeps that leg light.
- **Web skeletons:**
  - each set's label carries its dose and weight (`Reverse lunge set 1, 8 a side, 20 lb pair`), so the writers coach the plan's numbers;
  - each rest is a segment of its own, where the stories go.
- **Stories get the rests.** The host is told how many of a rest's words are the story, so it's told whole. The trainer keeps a story rest's coaching to a breath, the self-check and what's next.
- **News must be current.** The researcher calls something new only when a source from the past two weeks says so. A show in the listener's taste is a touchstone, never news, and no date, number or tally comes from memory.
- **`knowledge/script.md`:**
  - a movement's first lesson is as long as the brief's Level line says;
  - a rest's word budget is its time, not a quota of talk;
  - the heart rule mentions a limit's additions.
- **The brief:**
  - a whole-body day says which patterns today's limits and kit leave off the menu;
  - the work line gives the timed-set count;
  - a movement's Easier and Harder options list only what's on today's menu.
- **The menu gate:**
  - "push-ups into the floor" and the like are no longer read as a movement named off the menu;
  - the heavy-load check knows a healthy-side-only movement puts no load on the other side.
- **The build:**
  - `--lint-only` no longer needs the web coach's key: a lint needs only the coach's pace;
  - a menu stop also counts the lint's issues.

### For forks
- **Drafts:** a draft under a one-sided limit whose opening doesn't name the side with its body part, which 0.54.0 built, is now refused. Put the brief's opening line back in the first segment.
- **limits.toml:** each area may have an optional `heart_rule` string.
- **catalog.py:** each level has a line in `LEVEL_SAID` and one in `LEVEL_EXPLAINING`; a fork that adds a level adds both.
- **Web writers:**
  - `coach-writer.md`, `personal-content-writer.md` and `final-script-writer.md` became `trainer.md`, `researcher.md` and `review.md`, and `host.md` is new;
  - `writers.guides()` is keyed `research`, `trainer`, `host` and `review`;
  - `Deps.room_searches` counts the room's searches.
- **`me/` needs no migration.** Only `me.example/profile.md`'s comment on `experience` changed.

## [0.54.0] - 2026-11-02

Scripts now set an exercise up and then keep the listener company, instead of coaching through every second. The instructions come before "go": the movement, its one or two form points, the target. One cue follows in the first seconds. Steady timed work then carries the conversation, broken by time checks and one form reminder where tiredness bites. Hard efforts and counted sets keep to short cues, because a listener can't follow a story while working flat out or counting reps. Rests are for recovering first, with room for something short. The content formats now say how each kind is told, so stories sound like a friend talking rather than a news ticker.

### Added
- **`timed-sets`, a session method** (`knowledge/sessions.toml`). It is a short loop of movements, each for a set time at a steady pace. It comes first for a whole-body day; strength days still start from counted sets. The strength dose gains `timed_seconds` (40 to 60), and `programming.md` has its rule. Both are house defaults: timed work leaves room for talk and stays in step with a listener who moves faster or slower than planned.
- **Every content format says how it's told** (`knowledge/content.toml`):
  - `fits`: where it lands (in steady work, in a rest, at the close);
  - `tell`: its shape in beats;
  - `ends`: what it lands on;
  - `avoid`: the way it goes flat.

  The content plan prints all four.
- **A `[mix]` section** in content.toml, printed as the plan's "How they sit together":
  - never say a format's name or announce a segment;
  - never two news items in a row;
  - steady work carries the easy listening, and the rests what needs a moment;
  - a shape across the session;
  - every piece ends on its point and links to the one before when it's true.
- **Two formats:** `roundup` (two or three small results told as one catch-up, with a reaction) and `inside_the_move` (what today's movement does in the body).
- **A skeleton marks a story's place in the work** with an empty `[story] [/story]` after a steady timed set's go. The brief, the web agent's instructions and the web writers use it.
- **The web writers fill those places,** a marked warm-up included. The content writer marks each story as suited to steady work or a rest, and each place takes the next story that suits it, in the order told. The coach writer sets up a timed set before its story and puts the time checks and finish after it. The research brief can stock `inside_the_move`.
- **A worked example** in `knowledge/script.md`: a timed set that carries a story between its time checks.

### Changed
- **`knowledge/script.md`:**
  - "Coach fully once" became **Set it up, then keep them company**.
  - New: **Hard work and counted sets keep the coach's whole attention**.
  - "A rest holds one story" became **Tell it the way a friend would**.
  - The quick-hit exception became **Where stories go**.
  - A timed set keeps its full time with a bare `[hold]` before its last cue.
- **Content plan:**
  - It is titled "Content plan".
  - "Quick hits in the work" became **In the work**. Its band field `quick` became `in_work`: 3, 6 and 8 pieces by length, up from 2, 4 and 6.
- **Research suggests a format; the writer chooses it**, to suit where the piece lands.
- **The workout skill, CLAUDE.md, the README, the docs page and the template:** stories now go in the steady work as well as the rests.
- **The web writers' guide sections** now stop with an error when a bullet title they quote is renamed away, instead of leaving a silent gap in a prompt.
- **A front-end test** waits five seconds for the app's first screen, after a cold CI runner took 1.3.

### For forks
- **content.toml:**
  - Every `[[format]]` needs `fits` (one or more of steady, rest, close), or the content tools stop. `tell`, `ends` and `avoid` are optional.
  - The band field `quick` is now `in_work`; an old one reads as zero.
  - `content plan --json` has `in_work` and `mix` in place of `quick`.
- **sessions.toml:** a new work kind, `timed`, with `rest_seconds` allowed on it, and an optional strength dose key, `timed_seconds`.
- **Drafts:** an empty `[story] [/story]` was always valid. A web skeleton now uses it to mark where a story goes.
- **Web writers:** a story's `lands` field defaults to rest.
- **`me/` needs no migration.**

## [0.53.0] - 2026-11-02

Scripts written to their budgets land closer to plan. Writers had been coming in about 8 percent off on a first draft, for two reasons. The pace the budgets came from was slower than real coaching. And a set's word budget assumed the coach talked through the whole set. The budgets now use a pace sample that reads like real coaching, and a new `[reps N]` marker reserves each set's rep time. Separately, `check` now catches a name or weights written only in the prose, where the coach never sees them.

### Added
- **`[reps N]`**, a silent marker placed right after a set's "go".
  - **What the lint does:** it times the rest of that paragraph against N reps of the movement, at the seconds per rep the brief's menu shows. It takes the quiet half of that time out of the segment's word budget. Once the cues are written, it says how many seconds to add or cut.
  - **Finding the movement:** the one named before the marker, else the one in the segment's label, else the declared movement whose main word (press, squat, row) the segment says. Failing all three, it uses the usual rep time and says so.
  - **What it refuses:** a timed movement, a bare `[hold]` after the marker, and `[reps ten]` written in words. A story can't hold one.
  - It is documented in `knowledge/tts-rules.md`, the brief's skeleton line, the web agent's skeleton instructions and the coach writer's prompt.
- **`knowledge/pace-sample.draft.txt`:** a welcome, a set's cues, a rest and a story, mixed the way drafts mix them. The brief's Talk to time and a skeleton's budgets now come from it.
- **`check` notes:**
  - a name written in `profile.md`'s prose while `name` is empty;
  - a kit with dumbbells or a kettlebell but no `weights`. Without them, scripts name each load by effort.

### Changed
- **Skeleton budgets** come from the pace sample, not the smoke test. The smoke test's seated coaching read about 4 percent slower than real drafts, and up to 8 percent slower on some. The new sample lands within 1 percent for four coaches. Skeletons stripped from three finished drafts now budget within 3 percent of the words they hold. The smoke test still measures each coach's pace from real recordings.
- **The tests' invented listener** keeps its name and weights in the settings, as the template does.

### Fixed
- **A skeleton's reps note gives words, not just seconds.** It now says how many of the segment's words are cues inside the reps and how many go before the go. A test writer, told only the seconds, wrote later sets too short and drafted 6.6 percent under plan.
- **A skeleton's pauses each count.** Pauses with nothing between them yet ran together as one capped at ten seconds, so a breathing segment with eight pauses asked for about twice the words it could hold.
- **The guide and the side check now agree.** `script.md` asked the writer to say why the other side rests; the menu check refuses any word for the other side in the set's own segment. The guide now says to explain it in the segment before. A side refusal now names its segment and line.

### For forks
- **A new marker in the draft format.** An older engine reads `[reps N]` as words, so its lint refuses the digits. Drafts without it build as before.
- **Budgets change.** Skeleton budgets and the brief's Talk to time read about 4 percent higher, so a draft in progress may lint a little short against its old budgets.
- **`me/` needs no migration.**

## [0.52.0] - 2026-11-02

What an injury limit means is now data the tools read. `knowledge/limits.toml` says, for each of the thirteen body areas and both levels, what to say in the opening, how to plan the session, which signs end a movement and which end the session, and a reason worth giving (with the condition that makes it true). It also holds the check-in's signs for loosening a limit, what carries on for a few weeks after one clears, and the red flags and emergencies. The brief quotes only today's level. `knowledge/injury-playbook.md` becomes its evidence: which lines are sourced and which are house judgment. The guidance was tuned over three rounds of 10-minute scripts written for invented listeners with injuries, each scored by reviewers on nine points (opening, today's plan, stop signs, limit cues, adjustments, reason, consistency, ear, workout). Twelve scripts scored 175 of 216 in the first round and 186 in the second. A final check on three of those scenarios (a broken wrist, a sore neck with a sore shoulder, a bruised rib) scored 48 of 54, against 42 for the same three in round 2, and gave the last fixes below. Every opening now carries the full stop rule, the heart rule and a line saying the session was made by AI.

### Added
- **`knowledge/limits.toml`** and **`tools/playbook.py`**. `./harmonicfitness test` checks that every area and level is covered, and that no sign both ends a movement and ends the session.
- **`./harmonicfitness get limits`**: the check-in's signs for loosening each limit, what carries on after a cleared one, and the red flags and emergencies. The workout and setup skills read the red flags from it, and the web agent's step 1 runs it.
- **Clearing a limit:** `cleared = <YYYY-MM-DD>` on a `[[limits]]` row in `me/health.md`. The screen skips that row, and for the area's weeks the brief carries what should follow (a hamstring's slow lowering, say) and a line to say once.
- **Unlisted injuries reach the brief.** A "- Unlisted: <what>" line gets its own entry and a house rule: moderate effort, no jumping or breath holds, and pain at that site stops the move.
- **Evidence notes** in `knowledge/research/`: red flags; neck and hip; elbow, wrist and rib; Achilles, knee and how much pain during exercise the sources allow.
- **`docs/index.html`** maps how the knowledge, coaches, tools and `me/` fit together, and **`docs/style-guide.html`** sets the house style.

### Changed
- **The brief's limits section:** for each limit, the opening line, today's plan, "Stop that movement on" and "Stop for today on" signs, and a reason to say. `Avoid:` lines are no longer quoted as clinician rules; they're listed as left out of the menu. The clinician rules header says the menu applies only `Avoid:` lines, so a writer leaves out by hand anything a prose rule forbids, such as overhead work.
- **A movement offered on the healthy side only** is no longer marked LIGHT ONLY because of the other side's limit; only its resting side's load counts.
- **`knowledge/script.md`:**
  - Each sign means one thing everywhere: a stop sign ends the movement at any score, and is never answered with an easier version.
  - The opening says each thing once, and says the session was made by AI, not by a certified trainer or a clinician.
  - A limit cue is said at each first set where it fits the movement, word for word the first time and in a short form after.
  - "No worse than when you started" holds for an elbow, a rib, and a low back off limits.
- **The catalog's joint loads** (`knowledge/movements.toml`), where the screen let movements through:
  - The wrist now counts in forearm and side planks, the Copenhagen plank, wall slides, wall angels, the doorway chest stretch, the elliptical and shadow boxing, and in the resting hand of the world's greatest stretch (both hands go on the floor).
  - The foot counts in the leg press and heel-on-towel, heel-on-ball and suspension hamstring curls.
  - The ribs count in the goblet squat, bent-over and band rows, band pull-aparts and the floor press, and box breathing's breath holds now keep it off the menu for a sore rib.
  - The neck counts in the Romanian deadlift and bent-over row.
- **README and CLAUDE.md** trimmed, each with its own job.
- **Web app:** Woven Grid is fainter and Bloom bolder, both livelier.

### Removed
- **The script eval loop** (`docs/eval/`, which replaced `web/local_turn.py` and `docs/eval/timing.py` along the way) and the browser QAT setup (`.claude/browser-qat.md`, `web/qat_key.py`). The web writer `editor.md` is now `final-script-writer.md`.

### Fixed
- **Web tests** removed the temporary context folders they made. A leftover one was found by the cloud-mode home search on the next run, which made the cloud setup test fail.

### For forks
- **`me/` needs no migration.** `health.md` reads as before. `cleared` is a new optional key on a `[[limits]]` row, and an older engine refuses a row that carries it.
- **The brief no longer reads `knowledge/injury-playbook.md`.** Move any edits to it into `knowledge/limits.toml`; the tests check that it covers every area and level.
- **Menus change** where the catalog's new loads apply, under a wrist, foot, rib or neck limit.

## [0.51.0] - 2026-11-01

Three writers write the web app's scripts. The agent still plans the session (the skeleton: every segment's seconds, counts and holds); then a story writer, started as soon as the brief is saved, writes the rests' stories from the listener's topics, the day's sheets and its own searches, while a coach writer writes the coaching from the brief and the movements' notes; code lays them on the skeleton, the build checks the result, and an editor reads the whole script with that check and makes it one coach talking to one person. Each writer reads only its own material: its task is a paragraph, and its craft the part of `knowledge/script.md` and `knowledge/tts-rules.md` it writes by. A day of tuning the single writer had left engagement at about 3 (docs/eval/README.md; 0.50.2). Judged the same way, the stories went from 3 to 3.5 to about 4 in every run, and the last round scored 5 / 4 / 4 and 4 / 4 / 4 (safety / efficacy / engagement) against 4 / 4 / 3 and 4.5 / 4 / 3.5 for the single writer. The cost is time and tokens: about four minutes to a priced, checked draft (230 to 268 seconds in the last three runs, the 45-minute holdout included, each priced on its first build), against one and a half to two and a half, and more of the listener's Gemini tokens a workout. While the writers work, the page says it takes a few minutes and the listener can step away. Still open, for the next loop: praise that implies the coach watched, one story spread over four rests, light bodyweight doses, and stories that start cold.

### Changed
- **Web app, three writers** (`web/webapp/agent/writers.py`, and its `story-writer.md`, `coach-writer.md` and `editor.md`): the agent writes the skeleton and calls `write_script`, and its result is the draft and the build's. With three writers the agent reads `knowledge/script.md` only to its safety rules (about 1,700 words fewer a turn), and the story writer does the searching. `HARMONICFITNESS_WRITERS=one` has the agent write the script itself, in passes, as in 0.50.x.
- **What code holds around them:** a fixed hold or pause over eight seconds in the skeleton becomes words to talk through (the lint refuses that silence, and the coach kept such holds as given); the coach is asked for 85 percent of each segment's words (it wrote 9 to 23 percent over), all of them where a bare `[hold]` keeps the segment its length; a story that retells an item the content plan lists as told is written again; the editor's segments keep the skeleton's `@@` lines, and if the build still finds something after its edit, it gets one more pass; and a writer's call that runs past its patience (story 160, coach 110, editor 80 seconds) or hits Gemini's own deadline is asked again thinking less.
- **`web/local_turn.py`** saves each writer's call (its level, seconds, tokens, output, and what its searches found) to `<out>/writers.json`, and `docs/eval/timing.py` prints them.

### Fixed
- **Web app, contractions:** a verb that ends its clause is no longer contracted ("stay right where you are or drop a plate" had become "where you're or").

### For forks
- No migration: drafts, coaches, commands and `me/` are unchanged. The web app's turns write differently and take longer (about four minutes to a priced draft) and use more of the listener's model tokens; set `HARMONICFITNESS_WRITERS=one` in the worker's environment for the 0.50 behaviour.

## [0.50.6] - 2026-11-01

### Fixed
- **Web app:** the "Or ask for something else" cards keep their words inset from the shading. The card was pulled out to the left to make room, and on the first screen that strip was cut off, leaving the shading flush with the words; it now sits inside the column, in line with the heading.

## [0.50.5] - 2026-11-01

One way in for interests, and the backgrounds tuned.

### Changed
- **Web app, interests:** "Update my interests" and "Tell me what you enjoyed" are one shortcut, "Update my interests": tell your coach what you're into and what you've been up to, for things to talk about between sets. "Lately I enjoyed ..." typed in the chat still works as before.
- **Web app:** a one-off job (interests, equipment, an injury, a question) starts with "Reading your profile"; only a workout says "and today's limits".
- **Web app, Woven Grid** is zoomed out by a third (80 px cells, from 120).
- **Web app, Bloom** fades toward the left, behind the page's words, as the other backgrounds do.

### For forks
- No migration.

## [0.50.4] - 2026-11-01

Woven Grid in place of Hex Strands, and a larger Bloom.

### Added
- **Web app, Woven Grid:** a coarse grid pushed slowly out of shape, each warped cell divided between its four corners into fine threads both ways, straight inside a cell and bending only where they cross into the next, going over and under like stretched cloth. After Book of Shapes' Woven Grid.

### Changed
- **Web app, Bloom** is half again as large, filling the page, with more strokes so their spacing holds (and those off the page left undrawn).

### Removed
- **Web app, Hex Strands** (0.50.3). An account still set to it shows Flow until another is chosen.

### For forks
- No migration. The `sky` setting takes `woven`, and no longer `strands`.

## [0.50.3] - 2026-11-01

Two new backgrounds for the web app, in place of Lissajous.

### Added
- **Web app, Hex Strands:** a hexagon grid that slowly swells in places and crowds in others (never overlapping), with bundles of parallel lines wandering from cell to cell until a wall stops them. After Book of Shapes' Hex Strands.
- **Web app, Node Garden:** points drifting over the page, each linked to its near neighbours by a line that fades as they part, so clusters gather and break up. After Book of Shapes' Node Garden.

### Changed
- **Web app, Bloom** is a quarter bigger, with more strokes so their spacing holds.

### Removed
- **Web app, Lissajous.** An account still set to it shows Flow until another is chosen.

### For forks
- No migration. The `sky` setting takes `strands` and `garden`, and no longer `lissajous`.

## [0.50.2] - 2026-11-01

Less to read, more held in code. A five-iteration script-writing loop (docs/eval/README.md) on the web coach, the same two 30-minute requests an iteration against one snapshot, two judges a script. The writer reads about 2,630 fewer words a workout turn (a gym brief with a knee limit about 1,200 fewer), and every change kept is code: a 30-minute script reached a priced, checked draft in 104 to 152 seconds (baseline 117 and 129), safety 4 (3 once, from the Copenhagen set-up fixed below), efficacy 3 to 4 and engagement 3 to 4 (baseline 4 / 4 / 3 on both): the gym session's stories got the loop's first 4 from both judges once the rests thought hardest. A fifth iteration, each rest named in the skeleton for the item it tells, doubled the time (236 and 277 s: three times the thinking) without holding the plan, and was dropped. A holdout (a 45-minute upper-body session in a hotel gym) scored 4.5 / 4 / 3 against the baseline's 4 / 4 / 3, at 207 seconds against 164, the difference a silence the writer couldn't find by its words; with that fixed (below) it ran at 188 seconds, 4 / 4 / 3, its silences fixed by segment number with no detour. The holdouts, like the two requests, show the gains are in time held, words removed and faults gone rather than in the scores, which moved within a run's noise. Engagement is still the score to move: stories told as headlines with a tag line after, one big item over three rests, a generic coach.

### Changed
- **Web app, less to read:** passages of the workout skill, `knowledge/script.md` and `knowledge/tts-rules.md` for a computer only (step 1, background research, the CLI's write order and read-through, delivery, backup, the local voice) are marked `<!-- web: skip -->` ... `<!-- web: end -->`, and the web's copy leaves them out (about 1,450 words a turn; the CLI reads them as before). The skill's coaching-first, stories, read-it-through order no longer sits beside the web's skeleton, rests, coaching, one fix.
- **The brief:** the LIGHT ONLY rule is said once above the menu (it was on every limited movement's line, 61 times in a gym brief), and equipment notes come only for equipment a movement on today's menu can use.
- **Web app, contractions:** a draft's stiff forms ("let us", "that is one", "do not") are contracted as it's written, in spoken lines only (never a marker or label, never before a pause or "let us know"): Gemini wrote two or three dozen a script, and every judge quoted them as stilted. The menu scan reads doesn't, can't and the rest as negations, as it read "not".
- **Web app, the ask for words:** a build's "add about N words" is shown twice over the first time, then scaled by how much of the last ask the writer delivered (at most three times): asked for 600 words, Gemini added a third. A draft 15 percent short landed in one fix (three before). The lint's too-short hint no longer suggests stories run fuller.
- **Web app, the rests think hardest:** the request that writes the rests, right after the skeleton, thinks at high (the rest stay at medium and low), at no measured cost in time.

### Fixed
- **Safety:** a movement lying on one side is no longer offered for one side only. With a left knee limit the brief offered the Copenhagen plank "right side only"; its working leg is the top one, the one-side check refuses "left" in its segment, and the writer said "lie on your right side, right knee on the bench" (both judges).
- A long silence's lint issue names its segment and, when it's the cause, its bare `[hold]`; the writer, fixing by segment number, missed one twice and rewrote the draft.
- Web app: an edit whose seconds drift off the clock gets the skeleton's back, as a write does (it was refused, and the writer reran the brief).
- Web app: a long paragraph is never split after initials ("U.S. / Soccer" was heard as a pause mid-name).

### For forks
- No migration. Mark any passage of your own skills that a web turn shouldn't read with `<!-- web: skip -->` and `<!-- web: end -->` on their own lines.

## [0.50.1] - 2026-11-01

The clock before the words. A five-iteration script-writing loop (docs/eval/README.md) on the web coach, two 30-minute requests an iteration against one snapshot, two judges a script: a 30-minute script now reaches a priced, checked draft in 104 to 138 seconds (from 135 and 156; the median run of the last two iterations 114 s), with whole rewrites down from two or three a run to one or none, safety 4 throughout, efficacy 3.5 to 4 (from 3 and 4) and engagement 3 unchanged. The last iteration also tried a one-sentence "shape of a story" in the skeleton's report and dropped it (the judges heard editorializing); the two requests' last runs carried that sentence. A holdout (a 20-minute hotel-room conditioning session) ran at 71 seconds with it in (4 / 3.5 / 3) and at 143 on the released state (4 / 3 / 3: a first draft a quarter short, then seven edits each adding about half the words the lint asked for; the writer's under-delivery on an edit is the next thing to hold in code). The loop found the time went to arithmetic the writer can't do (thirty segment lengths summed to the request, a first draft 15 to 20 percent off its length) and to the whole rewrites that followed; every fix below is a check or a budget in code, and the writer reads 86 fewer words of guidance than in 0.50.0.

### Added
- **The skeleton:** a draft written as its `movements:` line and `@@` lines alone (with the counts and holds each will have) lints to each segment's word budget at the coach's rate (`tts_build.unfinished_report`, the rate from the coach on the smoke test's coaching, `sample_wpm`, which the brief's Talk to time line now shares), so the words are written to the clock rather than fitted to it after. Segments still empty get the same report with the words so far; the draft builds once every segment has words.
- **Web app, the draft in passes:** the skeleton, then the rests (each to its budget, one story), then the coaching, then one fix; each pass with segments still empty is a lint whose report is the budgets, labelled "Planning the script's timing" and "Checking the script so far".
- **Web app, the clock is held in code:** a full draft whose seconds don't add up to the request isn't built; the write says how far off, and which of the skeleton's segments it dropped or added, for one edit (a writer told only the total rewrote the whole draft two or three times). A draft that keeps the skeleton's segments but not their seconds gets the skeleton's back. A skeleton within three percent of the request is settled over its rests, in steps of five seconds (the writer re-planned the skeleton five to seven times to land "add 15 s"); rests over two minutes are named.
- `brief --goal full-body` and `cardio` are `general` and `conditioning` (the page's words; a round trip each).

### Changed
- **Less to read:** the brief's word target ("write about 3,170 words… count them before the first lint": drafts missed it by fifteen percent either way) is the skeleton's budgets; script.md's "What the build checks" paragraph (the build says so), its figures and stacking sentences (both checks in code since 0.49.6) and the close's ask for "what else they're into" (every judge heard app-speak; content.md already says) are gone, as is the web instructions' Logs-page line for the close. The write result's "lengthen it before the first lint" (which read as "rewrite") is gone with the target.
- **Web app, the write tool's labels:** "Planning your script" while the skeleton is designed, "Writing your script" while the draft is.

### Fixed
- A `--lint-only` build of a draft with no words no longer counts every segment as a timing issue.

### For forks
- No migration. A draft is built as before; the skeleton is a new way to start one.

## [0.50.0] - 2026-11-01

The script-writing loop replaces the judged grid. Five loops on 30-minute scripts (0.49.4 to 0.49.6) found a better way to try a change to the writing: real sessions written by the web coach on this computer, timed, and scored by two independent judges against written anchors. The forty-case grid of invented listeners, and the six-part rubric that marked scripts down for faults a listener wouldn't notice, are gone.

### Added
- **`docs/eval/README.md`, the loop:** run a turn with `web/local_turn.py` on a copy of a context folder, time it, judge it, change one thing; prefer a check in code to a sentence of guidance, and fewer rules to more.
- **`docs/eval/timing.py`:** where one turn's time went, from its `history.json` (`web/local_turn.py`'s or a `pull`'s): each model request's seconds, tokens and tool calls, what each draft write added up to, and each build's spread of segment fills and distance from plan.

### Changed
- **`docs/eval/judge.md` is the calibrated three-score judge** (safety, efficacy, engagement, each with anchors; two judges a script, averaged), from 0.49.5's `judge-three.md`.

### Removed
- **The judged grid:** `docs/eval/cases.toml` and `extra-cases.toml`, the four invented listeners (`docs/eval/listeners/`) and their research sheets, `briefs.sh`, the writer's brief, the six-part judge and the last results file. The test that checked the grid went with it.
- **`brief --save` into `docs/eval/out/`:** a brief and its menu are written only beside a draft in the workouts folder.

### For forks
- Anything that ran `docs/eval/briefs.sh`, or saved a brief into `docs/eval/out/`, now gets exit 64 from `brief --save`: run the loop in `docs/eval/README.md` instead. No `me/` migration.

## [0.49.6] - 2026-11-01

Eval loops 3 to 5 on 30-minute scripts, judged with the calibrated three-score rubric (two judges a script, averaged). Loop 3, on 0.49.5 live: full-body at home 4.5/4.0/4.0 in 182 seconds, gym strength easy on the left knee 5.0/4.0/3.0 in 172 (both 50 seconds quicker than loop 2). Loop 4 ran the changes below on this computer, on the web app's own turn code, without a deploy: 5.0/4.0/3.0 in 137 seconds (one write, clean at the first build) and 4.5/4.0/3.5 in 163. A last local loop with everything below: 4.0/4.0/3.0 in 257 seconds (the writer read engine files and fought a figure limit set too tight, both fixed since) and 4.5/4.0/4.0 in 150. Every judge in every loop marked engagement down for the same two things, now held in code: a filing read out as a list of figures, and the coach's own voice missing.

### Changed
- **A short draft is told how many words to add, and where:** "To land on plan, add about 520 words in one edit: #2 +90, #9 +60...", the segments furthest under their guide first (loop 3's drafts came in 9 to 20 percent short and were lengthened "a little" at a time, four full rewrites in one turn).
- **A rest that reads out more than four figures is refused:** a list of numbers isn't something an ear can follow mid-set (every loop told one company's filing as five to nine figures a rest). Keep the one or two that make the point.
- **A full-body session that leaves out a push, a pull, a squat or lunge, or a hinge is warned,** for any of them today's menu allows (no 30-minute full-body script in the evals had a pull until loop 4).
- **The coach's encouragement, without eyes:** the brief follows each coach's encouragement line with how to say it as this coach without claiming to have watched ("if the last two felt clean, that's the standard"); about half the stock coaches' examples ("that was steady", "now that's a strong set") praise what was seen, so drafts dropped the coach's voice for stock praise.
- "Two more crisp reps" and "five more smooth reps" are targets, not claims to have seen the set.
- **Web app, straight to the script:** the coach reads no knowledge files or engine code before writing (the brief and the guides hold what it needs); one loop read three, half a minute.
- **Web app, a draft always builds as it's written:** without `build_name` and `coach`, `write_file` and `edit_segments` take the name from the draft's folder and the coach from the turn's brief (both of loop 3's first writes forgot them, a round trip each).

### Added
- `web/local_turn.py` (maintainer only): one web-app workout turn on this computer, on a copy of a context folder, with the worker's own agent, tools and step 1 and a Gemini key from the repo's `.env`, saving the turn's files and a history `pull`'s shape. Loops 4 and 5 ran on it, minutes apart, with no deploy between.

## [0.49.5] - 2026-11-01

Eval loop 2 on 30-minute scripts, on 0.49.4: 233 and 223 seconds to a priced script. Judged now with a calibrated three-score rubric (`docs/eval/judge-three.md`: anchors for each score, two independent judges a script, averaged), which also re-scored loop 1 as a baseline: the earlier one-judge "find eight problems" prompt marked the same scripts a point or two lower. Full-body at home 5.0/3.5/3.0 (loop 1: 5.0/4.0/3.5); gym strength easy on the left knee 4.5/4.0/3.0 (loop 1: 4.0/3.0/3.0): 0.49.4's hard-set line gave the gym session three sets of four lifts. This release is a simplification: fewer, plainer rules, and less to read before the first word.

### Changed
- **Engagement as a recipe, not a list of rules** (`knowledge/script.md`): one coach being a good podcast host. A rest holds one story, told the way a friend would: why it's theirs, what happened, the one detail or number that lands, what it means for them; never a list of figures (loop 2 read nine numbers from one filing across three rests), never a stock tag line to end it; their taste counts as much as the news; the coach's own voice, with contractions; a self-check offers the harder option too where no limit touches the movement. Fourteen bullets became seven, keeping the listener's quick hits in the work.
- **The brief is shorter:** the menu leaves every movement's coaching notes to `movements --about` (a limited movement's too; its load on the limit and LIGHT ONLY stay on its line), and the programming guide prints only the rules that bear on the session's goal. A 30-minute gym brief with a knee limit went from 12,071 words to 7,301.
- **Web app, less to read and less thinking:** the research templates (for a computer's research agents and sheets) no longer come with the skill; the research and writing instructions are a third as long; Gemini thinks at medium while designing, writing and fixing the script and low between (its default thought for 3,000 to 9,500 tokens a request: a 96-second write, two thirds of it thinking).

## [0.49.4] - 2026-11-01

Eval loop 1 on 30-minute scripts: full-body at home and gym strength easy on the left knee, on 0.49.3, timed to a priced script and judged blind on safety, efficacy and engagement: 213 seconds, 4/3/2; 284 seconds, 4/2/2. The time went to round trips (72 seconds before the first word, a full rewrite after a word-count nag, up to five fix rounds), and the scores to too little work and loose stories.

### Fixed
- **The feeds sheet on the web was never fetched again after the day's first:** a sheet's freshness came from its file's time, and the web app writes every file afresh at each job, so a morning sheet (fetched before 0.49.2's time-zone fix, in the server's UTC) was read all day, shifting game nights by one and calling the morning's weather "right now". Freshness now comes from the time in the sheet's own header, and a sheet dated ahead of now is stale.
- **"Eight to ten clean reps" isn't a claim to have seen the set:** the check skips a rep target, and now catches more claims that are ("great execution", "with fantastic control", "outstanding carry", "you held your posture clean").

### Changed
- **The lint's segments off their slots say "trim it" only when the total is off.** With the total in range they're a note ("leave them as they are"): loop 1's first script spent 35 seconds fixing 14 segments that needed nothing.
- **The brief says how much work fits:** "about 11 hard sets in its 1350 s: three sets of each main movement, never two", rests at the dose's length (never longer to fit a story), and a welcome under a minute (loop 1's gym session had two sets a lift and 90-second rests filled with three stories each). Experienced and advanced listeners start each main movement at the heaviest weight that fits its reps; a kit with no weights listed (a gym preset) names loads by effort, never by pounds from another kit.
- **The brief's word count is what a clean lint holds:** 72 percent of the coach's words a minute times the minutes, from 76 (drafts that linted clean at 30 minutes held 3,000 to 3,250 words; the brief asked for 3,350, and the nag sent a draft that was fine to a full rewrite).
- **Web app, a draft builds as it's written:** `write_file` and `edit_segments` take the build's name and coach and run the build (its lint, then its price when clean) in the same call: one round trip a fix, not two.
- **Web app, long paragraphs are split by the site:** a clip over 225 characters (about 20 seconds at the slowest web coach's pace) is split at a sentence break as the draft is written, rather than refused by the lint a round trip later (one in every lint of loop 1's second script).
- **Web app, quicker to the first word:** `run feeds` hands over the whole sheet, so it isn't read again; a research sheet a computer wrote today comes with step 1; the coach doesn't run `brief --help`, list folders step 1 named, or read earlier drafts (38 seconds in loop 1).
- **Web app, stories:** one to a rest; an edit never changes a story's names, numbers or dates (loop 1's comedy listing changed between drafts); no analysis the source didn't give, and no age, date or tally worked out from memory; nothing under "Already told today" again (a Devils result from the morning was retold); fix only the build's issues, and of its warnings only claims to see them, repeats and stacked stories.

## [0.49.3] - 2026-11-01

Eval loop 2: the same two 25-minute requests on 0.49.2, judged blind on safety, efficacy and engagement: full-body at home 4/3/2, gym strength easy on the left knee 1/3/3. The 1 was a "heavy dumbbell" for a suitcase carry under the knee limit, which 0.49.2's new check missed; it's caught now, and so is a wider gap it exposed.

### Fixed
- **A movement named in the plural of a "-y" word is recognised** ("suitcase carries", "farmer carries"). The menu's text scan matched "-s" and "-es" plurals only, so every check built on it (a movement off the menu, one side only, light under a limit) missed these. This was a safety gap in the build's menu check.
- **"Heavy" with a limited movement, wherever it's said:** the check now reads a segment's label too, and when a segment names no movement (a rest setting up the next set, "pick up one heavy dumbbell"; a second set that only says "that heavy bell"), the movement of the set it sets up or follows.

### Changed
- **A second session in a day keeps a whole-body session whole:** what the morning trained stays in, light and short, rather than left out (loop 2's full-body script had no pull and no hinge), and nothing the morning told is told again: the content plan lists it under "Already told today" (a hockey item was retold four hours later).
- **The weights by name:** each loaded movement's first set names its load from the kit ("the fifteens", "set the bell to thirty-five"), never "your dumbbells" alone.
- **Stories:** the build warns when a segment tells three or more stories (one story to a rest); a story keeps at least one of its source's numbers, adds no colour, quote or play-by-play the source didn't give, and comes only from the plan's topics. On the web, a topic whose search found nothing current gets no news (loop 2 told Yankees news the research had marked unconfirmed), and the feeds sheet wins over a search that disagrees.
- **Web app, a limit from the first screen's sentence is for today:** the coach passes it as `--limit` and never asks whether it should last (loop 2 stopped to ask), and doesn't recite the red flags unless the listener describes pain.
- **Web app, a draft far from the brief's word count is told so:** `write_file` and `edit_segments` compare the draft's words with the brief's count and say how far over or under, before the first lint (loop 2's first draft was 24 percent over).
- More claims the coach can't make are warned on: "solid discipline", "solid work", "crisp technique".

## [0.49.2] - 2026-11-01

Eval loop 1: two 25-minute web scripts (full-body at home; gym strength going easy on the left knee), judged blind on safety, efficacy and engagement: 4/3/3 and 3/3/3. What the engine now holds because of them, and quicker turns (231 and 242 seconds, 11 model requests each: a 60-second full rewrite after each first lint, and half a minute on a research sheet nothing reads).

### Changed
- **Light loads under a limit, checked:** the build refuses "heavy" (or "max load", "go big") in a segment's coaching that names a movement loading one of today's limited areas ("Pick up a heavy pair" for a farmer carry with a delicate knee); "nothing too heavy" passes. The brief marks each such movement on the menu "LIGHT ONLY today: twelve to fifteen reps with three or more in reserve".
- **A second session in a day:** when the last session was today, the brief says so, names the patterns it trained, and says to leave them out or keep them light and never call a same-day repeat progress (both scripts ignored a session from that morning; one repeated its hinge).
- **A whole-body session covers a push, a pull, a squat or lunge and a hinge** (the brief's programming guide; a "full-body" script had no pull, with pulling untrained all week).
- **No padding stories:** a short segment gets more coaching or a question, never a story detail the source didn't give (a relative, a degree); paced breathing gets a hold as long as its count.
- **More claims the coach can't make** are warned on: "executed with clean form", "completely protected", "crisp deadlifts".
- **Web app, the listener's clock:** every engine command in a turn runs in the listener's time zone (from the time their page sent), so the brief's "written at" and the day the brief and the build check are theirs, not the server's UTC.
- **Web app, quicker to a draft:** the brief gives the session's word count to write to (about three quarters of the coach's words a minute times the minutes: drafts written by feel came in nine to twelve percent short); `write_file` and `edit_segments` report the draft's words with its seconds; a lint's fixes always go in one batch (a full rewrite only when the plan changes); `content.md` and `settings.toml` come with step 1; and no research sheet is written on the web.

## [0.49.1] - 2026-11-01

Fewer round trips to a finished script on the web app.

A 20-minute script on 0.49.0 (job 65) took 256 seconds and 36 model requests: the first draft came in 12 percent short with its segments adding up to 19 minutes rather than 20, and Gemini then fixed the lint's complaints one segment a request, 27 requests at about four seconds each.

### Changed
- **Web app, `edit_segments` in place of `edit_segment`:** every fix one lint names goes in one call (each edit a segment's place and its whole new text), all or nothing. The coach is told never to fix one segment a call, and to write the whole draft again in one go when most segments are off.
- **Web app, a draft says what it adds up to:** `write_file` and `edit_segments` reply with the draft's segment count and total seconds, so a length that misses the request is fixed before the first lint.
- **Drafts are written to length:** the web coach's instructions and the brief's Talk to time line say first drafts come in 10 to 15 percent short and to write each segment to its full time (about 2.4 words a second at 144 a minute, less holds and counts).
- **Web app, step 1 names today's workout folders,** so the coach doesn't list them to pick the day's stem.

## [0.49.0] - 2026-11-01

The coach learns what you like. Feedback, ratings and the things you tell it you enjoyed become evidence that builds with each signal and fades without one, so a one-off mention drifts away in a few months while what keeps coming back rises: a year of comedy nights and the sessions lean that way.

### Added
- **Interests as evidence** (`tools/interests.py`, `./harmonicfitness interests`; `me/workouts/research/interests.jsonl`): each signal is a topic, venue, taste, movement or effort, weighted -2 to 2, from a mention, a feedback line or a rating, with its day and, for a person or narrow subject, its broader topic (a comedian's: stand-up comedy). Strength halves every 90 days and a parent gets half its children's, so related interests build each other up. `add` (at most twelve at once), `forget`, `apply`, `--json`. Tuning is in `knowledge/content.toml`'s `[interests]`, every number a house default.
- **What's learned is used:** learned topics join the content plan's rotation (never told first, then strength times the days since each was told, so a strong interest comes round sooner); learned venues join What's on and learned taste its recommendations; learned likes join the menu's, and a firm dislike leaves a movement off it; "too easy" or "too hard" leans the brief's doses that way for a while. Your own lines in content.md and training.md are pinned: they never fade or drop, and nothing under Never bring up is ever learned.
- **A "Learned from you" section** in content.md and training.md, rewritten after each change, strongest first, with where each came from. It's the coach's own section: your lines are never moved or rewritten.
- **Ratings teach a little:** a positive or negative rating is a small signal on each topic that workout told, replaced if you rate again; deleting a workout takes its evidence back.
- **Web app, feedback is worked out in the background:** a feedback line on the Logs page starts an `enrich` job on your writer key (one request, with web search to pin down a name), which records what it teaches and shows a short note under the workout ("Noted: more stand-up, and a little harder next time"). It runs in a lane of its own (a second worker loop, started again if it ever stops), so it never waits behind a workout or holds one up. Each feedback line costs one model request, and up to a couple of searches, on your writer key; without a writer key nothing is queued.
- **Web app, "Tell me what you enjoyed"** on the first screen fills in "Lately I enjoyed " for you to finish: a show, a meal, a game. The coach works out who and what it was (the comedian and the venue, the chef and the cuisine), records it, and says what it picked up.
- `./harmonicfitness workouts context <n>`: a workout and what's known about the listener, as JSON (the enrich job reads it).

### Changed
- Pain or soreness in feedback is raised at the next check-in, as if just said; feedback never changes health.md by itself (the enrich job's output has no field for it).

### For forks
- The web app's database gains migration 015 (the enrichment lane's unique indexes), applied on start; the worker runs a second loop for the `enrich` lane. `POST /api/workouts/{ref}/feedback` now answers 202 with `{"job_id"}` instead of 204.
- No `me/` migration: the evidence file and the Learned sections are new and optional, and a folder without them reads as before.

## [0.48.1] - 2026-11-01

Sets timed to how fast people really move, shows at your venues, quick hits in the work, a coach on the web that can search, and a close that asks for your word.

### Added
- **Web app, the coach can search the web:** the writer's own provider search (Gemini's Google Search, Claude's, ChatGPT's or OpenRouter's), billed by that provider on the listener's key, about six searches a workout after the check-in: the topics due the feeds don't cover, what's on near them, and quick hits for the work. Before, research on the web had only the feeds and the stock, and skipped a topic they didn't cover. The turn's log line counts the searches.
- **Venues** (`## Venues` in `me/content.md`, `context.venues()`): places whose upcoming shows, talks and exhibitions the listener wants to hear about, one `- name: note` line each. A kind of show they like (singer-songwriters, stand-up, talks, the arts) is a topic as before, and research also looks at the major venues near their neighborhood for it. The setup skill asks for venues with interests and taste, and "add the Bell House" puts one there.
- **A What's on format** (`whats_on` in `knowledge/content.toml`): an upcoming show near them, who, where, which night and why it's theirs, from a listing page; never a price or "sold out" not seen there. `content plan` lists the venues under What's on (`--json`: `venues`).
- **Quick hits in the work** (`quick` in each `[[band]]`: 2, 4 or 6 by length): once a movement has had its full coaching, a later set that isn't hard trades a repeated cue for one or two sentences (on this day, a number, what's on, a quick fact), in `[story]`; never in a hard set, its last reps, or in place of a safety line, limit cue or count. `content plan` says how many (`--json`: `quick`).
- **The close asks for their word:** how hard it felt and what else they're into, so the next stories fit better; on the web app, the Logs page and the chat. Said a new way each time.

### Changed
- **Reps are planned a quarter quicker** (`[timing] rep_pace = 0.75` in `knowledge/sessions.toml`): the brief multiplies each catalog `seconds_per_rep` by it, so ten reps of a three-second movement are planned at about 22 seconds, not 30 (listener feedback: sets often finished at twice the audio's pace). `knowledge/script.md`'s example set is shorter to match, and says not to stretch a set past its time.
- Today's research may search a little more (ten searches and six page fetches, from eight and five) for what's on and the quick hits.

## [0.48.0] - 2026-11-01

A faster script on the web app, recording without the Record button when you want it, and a look at what the coach did.

A web workout's script took about four and a half minutes (job 60, 2026-11-01: 65 seconds of one-at-a-time reads and checks, a 76-second first draft, then two failed lints, each answered by writing the whole script again, 44 and 33 seconds, then about 27 seconds to check and price it). The changes below take out the reads, the second and third full writes and two of the checks; the new log lines will say how much the next one saves.

### Added
- **Web app, Record without asking** (Settings, Recording; off unless turned on): once the script is checked and priced, the coach records it in the same turn, with no Record button and no wait. Today's allowance still applies: the characters are reserved first, as the Record button does, and past the allowance the Record button comes back and says why (`users.auto_record`, migration 014; `PUT /api/auto-record`; `GET /api/me`'s `auto_record`).
- **Web app, `edit_segment`:** the coach fixes a lint's complaint by replacing the segments it names (by the lint's # column), not by writing the whole script again.
- **`./harmonicfitness pull` saves `history.json`:** the model's side of the conversation, every request, tool call and result with their times, from `GET /api/conversations/{id}/history` (its owner only; the page never shows it).
- **The worker's log times each step:** every tool's line says how long it took, each model request has its own (`think 76.1s`), a command's subcommand is named (`run get web-builds`, `run build --lint-only`), and each turn ends with its seconds, model requests and tokens in and out. Never what was read, written or said.
- **A web voice's lint says what it sends** ("Sends 4,812 characters to the voice service"), so a build's price needs no second lint to count it.

### Changed
- **Web app, fewer round trips before the script:** step 1 also runs `get web-builds` and plans the rests for the length the request names (it used `25` and the model ran it again); `knowledge/script.md` and `knowledge/tts-rules.md` come with the skill in the instructions instead of being read one by one; and today's feeds start in the background on the first turn when a set-up listener's first message asks for a workout (the page's sentence is the check-in), rather than a turn later.
- **Web app, one check to a price:** the coach runs the build straight away (it lints first) rather than a `--lint-only` step and then the build, and a draft that just linted clean with the same coach isn't linted again to be priced. The draft is written once, read through as it's written, then fixed by segment.

### For forks
- The web app's database gains `users.auto_record` (migration 014, applied on start). The engine's commands and `me/` work as before; a web app older than 0.48.0 ignores the new lint line, and `pull` against one saves no `history.json`.

## [0.47.0] - 2026-11-01

A tidier first screen on the web app.

### Changed
- **Web app, the request sentence is larger and airier:** the "Hey, coach ..., I'd like a ..." sentence scales up to about 70px (from 62px) with more line height and a little space between its two lines.
- **Web app, the note after Plan my workout is gone** ("Your coach plans it with you, then records it once you say go."). "Add a voice key in Settings first." still shows when no voice is set up.

## [0.46.2] - 2026-11-01

One key does it all: OpenRouter writes the workouts and voices six ready-made coaches, and Gemini gets six ready-made coaches of its own in place of Coach Nolan. On the web app, a Coaches page beside Logs where coaches are chosen by ear, never made; a simpler Settings; a coach who asks one question at a time and does one job per request; two new backgrounds; and a little more room around the logo's H.

### Added
- **OpenRouter as a voice service** (`openrouter` in `knowledge/services.toml`, `tools/services/openrouter.py`, `OPENROUTER_API_KEY`). OpenRouter can't design or save a voice, so its coaches are stock voices: ElevenLabs' 21 (on `elevenlabs/eleven-v4-turbo` by default, about $0.80 a workout, or `eleven-v4`, $1.60) and Microsoft's 12 English MAI-Voice voices (`microsoft/mai-voice-2.1`, about $0.44). An audition offers the three closest to the coach's description (gender, accent, age and a few sound words), and keeping one saves nothing at the service. Speech is asked for as MP3 and read through ffmpeg. `balances` reads its credit left.
- **OpenRouter as a writer on the web app** (`web/webapp/providers.py`, model `anthropic/claude-sonnet-5.5`, no retries). Its key is stored under the same id as the voice service's, so one key and one row on the Keys page do both.
- **Six ready-made Gemini coaches** (Fraser, Freya, June, Miles, Ruby, Wade; `coaches/coach-<name>-gemini/`), each one of Gemini's own voices by id (its prebuilt voices and its voice library's, which `GET /v1beta/voices` lists with gender, accent and pitch): three American voices, a Glasgow, a Southern US and a Midwest one. Like OpenRouter's, they belong to no account, so they ship made with a sample and a pace estimate; `[[web_coach]]` rows take a `service` (openrouter unless named), and `tools/coachmaker/web_coaches.py gemini` makes one service's. `gemini.delete` never sends a delete for one of Gemini's own voices.
- A service module may name the model that speaks each of its voices (`voice_model`): an MAI voice is billed, keyed and spoken as MAI's even though the service's default model is ElevenLabs'.
- **Six ready-made OpenRouter coaches** (Rowan, Graham, Jonah, Leah, Nora, Tess; `coaches/coach-<name>-openrouter/`, from `coaches/roster.toml`'s `[[web_coach]]` tables by `tools/coachmaker/web_coaches.py`, maintainer only). A stock voice belongs to no account, so unlike every other web coach they ship made: each with its 45-second `sample.mp3` and a pace estimate (`pace.json`), which `voices.pace` reads until a render here measures it. They replace the stand-in Coach Rowan.
- **`./harmonicfitness keys upload`** (`tools/webkeys.py`): sends the keys in `me/.env` to the listener's key store on the web app, signing in as `pull` and `sync` do. A key the app already holds stays unless `--replace`; `--only` and `--dry-run`; no value is ever printed. It also sends `ANTHROPIC_API_KEY` and `OPENAI_API_KEY` when `me/.env` holds them (the web app's writers; the engine never uses them, and they're scrubbed like the rest).
- **`coaches list --json`** says each coach's `tone`, whether a `sample` ships, and `usd_per_workout`.
- **Web app, the Coaches page** beside Logs: every coach as a card, with how they talk, a workout's cost, a sample where one ships (`GET /api/coaches/<slug>/sample.mp3`, the engine's own files only), and Choose, or the key it needs (which opens that key's row in Settings without changing who writes).
- **Web app, the first key decides the rest.** The welcome offers the four keys, OpenRouter and Gemini first (they also voice). With Gemini's or OpenRouter's key the first screen is ready, and the other voice keys wait behind "Add another voice". With Claude's or ChatGPT's, the first screen says "One more step: choose your coach" and opens the Coaches page.

### Changed
- **The logo's H meter stands a little apart from ARMONIC:** 12% of the cap height more room before the A (`H_GAP` in `assets/brand/make.py`), since the meter is heavier than a letter. The wordmark with the meter H (`assets/brand/wordmark-h*`, and the web app's header through `brand.ts`) was made again; the icons and lockups are unchanged.
- **Web app, the coach asks one question at a time:** each reply asks a single question (lettered options, its pick first, any answer in their own words) and waits, for setup and the check-in alike, in place of one numbered list of questions. A question whose answer is already known is skipped.
- **Web app, one request, one job:** "change my equipment", "update an injury" or "update my interests" (the first screen's shortcuts) does that job alone: its questions, the file written, `check`, a line on what changed; no check-in, plan or setup questions. A listener not set up yet gets the setup questions only with a workout request or when they ask to be set up (`agent.intent`), so a shortcut never starts the whole interview.
- **OpenRouter's coaches speak on ElevenLabs' Turbo model** (`elevenlabs/eleven-v4-turbo`), the same voices at half the price: about $0.80 a workout instead of $1.60. Their samples were recorded again on it. The web app says "OpenRouter, powered by ElevenLabs" above them (`coaches list --json`'s new `powered_by`, from the service module's optional `powered_by(model)`).
- **Coach Nolan is gone:** Gemini's stock coach, designed in the listener's account on first use, gives way to the six ready-made ones. A Nolan a listener already made stays theirs in `me/coaches/` and keeps working. Where a service ships several coaches, its stand-in is the first by name (`routes.stand_ins` now agrees with `coachpick.default`: Fraser on Gemini, Graham on OpenRouter).
- **Web app, the Coaches page shows only the coaches your keys can voice,** with one line naming the services whose key would add more. With no voice key yet (a Claude or ChatGPT key alone), it shows every coach grouped by service, samples playable, with one Add key button a service.
- **Web app, the first screen** puts "Finish setting me up" first while setup isn't finished, a little brighter than the rest (a cream rule, its arrow showing); it no longer offers "Pick a different coach" (the Coaches page does) or "Give feedback on my last workout" (the Logs page does).
- **Web app: coaches are chosen, never made.** The Coaches page replaces the coach list in Settings (keys only now). The assistant no longer auditions: `coaches audition` and `coaches keep` are refused in web mode (by the agent's tools and by the engine), and the coach skill loads only to close an audition left open. A coach someone made before stays theirs; a coach of their own is made on their own computer.
- On a phone, the header's Coaches and Logs show as icons.
- **Web app, Settings simplified:** OpenRouter and Gemini head the writers, each marked "+ voices"; each key row keeps its name left and its buttons right, with the date and balance beneath; an unset key shows just Add; shorter notes under Keys and Your files; the right column no longer stretches.
- **Web app, the Coaches page** uses the whole width, with compact cards (a description of three lines at most) and a small player of its own in each (one sample plays at a time). A tap anywhere on a card chooses that coach (it lifts under the pointer; the play button never chooses), and the cards stay in alphabetical order, so choosing one only rings it. Its one colour is a soft blue (`--blue`): the coaches' names, the samples, and the coach coaching you, ringed in blue with Active on its top edge.
- **Web app, backgrounds:** Arcs is gone (Book of Shapes' licence asks that its Brockmann Beethoven Arcs not be published); an account set to it shows Flow, with no migration. Two new ones, after Book of Shapes: **Bloom** (its Phyllotaxis Bloom: short strokes set out like a sunflower's seeds, large enough to run off the page, turning slowly, a soft pulse passing outward) and **Lissajous** (its Lissajous Field: a 2:3 figure in short dashes, large enough to run off the page, turning slowly). `PUT /api/sky` takes `flow`, `field`, `waves`, `bloom` or `lissajous`. Background now credits Book of Shapes and Nikolaj Sokolowski.

### Fixed
- **Web app:** a coach's sample is no longer cached for a day (`Cache-Control: private, no-cache`, answered with 304 when unchanged), so a re-recorded sample is heard at once.
- A refusal whose reason sits under `error.message` (OpenRouter's shape) is now said in words, not as raw JSON.

### Not yet tried
- A full workout on an OpenRouter coach, and a web app session written by OpenRouter. Speech on both voice families, the writer, `coaches make` and the balance were tried live on 2026-10-31.

### For forks
- Nothing to migrate. Coach Nolan is gone from `coaches/`: a listener who made him keeps their copy in `me/coaches/`, and one who never did gets the first of Gemini's six (Coach Fraser) as a stand-in, or names another.
- The web app offers OpenRouter as a writer only where `HARMONICFITNESS_PROVIDERS` is unset or names `openrouter`.

## [0.46.1] - 2026-10-31

A new logo: the H as a level meter.

### Changed
- **The logo** is now the wordmark with its H drawn as a stereo level meter: two channels of segments and a middle bar, half again as tall as the other capitals and centred on them, coloured Ember (deep coral at the foot, the brand's coral above, a pale flare at the peak). It replaces the coral trace from 0.43.0 in every file `assets/brand/make.py` writes: the lockups, the new `wordmark-h` files (the main logo), the mark alone in three sizes (`mark.svg`, the new `mark-mid.svg`, `mark-small.svg`), both app icons, the favicons and the web client's `brand.ts`. `make.py` now also needs `coloraide` (its README has the command).
- **The web app's logo moves where there's sound:** the header's H reads like a live meter while your coach is working or recording, and a small meter beside each workout's player, in the chat and on Logs, moves while it plays. It holds still otherwise, and for anyone whose system asks for reduced motion.

### For forks
- Nothing to migrate. A fork with its own brand keeps its `assets/brand/` and `brand.ts`; `Mark.tsx` now reads segments from `brand.ts` (`MARK`, `WORDMARK_H`) where it read one line.

## [0.46.0] - 2026-10-31

A tidy-up: Railway's leftovers gone now the web app runs on Fly, and the old names kept for one release removed.

### Removed
- **Railway:** `.railway/` (its infrastructure as code), the `RAILWAY_GIT_COMMIT_SHA` build argument in the `Dockerfile` and its fallback in the page's version, and the Railway notes in `.gitignore` and `.dockerignore`. The web app has run on Fly.io since 2026-10-28; `web/README.md`'s Deploy section now describes Fly (`fly.toml`, the CI deploy, `fly ssh console` for admin).
- **Old names, as promised for this minor release:** `personas.default`, `personas.resolve` and `routes.pick` (use `coachpick.default`, `coachpick.resolve` and `coachpick.pick`); the `coaches` module's re-exports of `tools/audition.py` and `tools/coachmake.py` (`coaches.keep_web`, `coaches.make`, `coaches.forget_audition`, `coaches.audition` and the rest: reach them in `audition` or `coachmake`); and `menu._part_of` (use `menu.part_of`). The `coaches` command itself is unchanged. Two import cycles went with them.

### For forks
- Code that called one of the removed names calls it in its own module (above). Nothing to migrate in `me/`; the web app's database is unchanged.
- A fork deploying on Railway keeps its own copy of `.railway/` and passes the commit as `--build-arg GIT_COMMIT_SHA=...`.

## [0.45.0] - 2026-10-31

`me/` on your computer and your files on the web app, kept in step.

### Added
- **`./harmonicfitness sync`** keeps `me/` in step with your files on the web app, both ways, signing in with `HARMONIC_USERNAME` and `HARMONIC_PASSWORD` from `me/.env` as `pull` does. A file changed on one side goes to the other (edits, new files and deletes alike); one changed on both is a conflict, where this computer's copy stays, the web app's is saved in `me/web/conflicts/<date>-<time>/`, and the next sync sends this computer's (`--prefer web` or `--prefer local` settles it at once). `--dry-run` says what would change. The first sync deletes nothing. It never sends `.env`, MP3s, WAVs, the clip cache, render logs, lock files, auditions in progress, backups or git, and keeps its record of the last sync in `me/web/sync-state.json`.
- **The web app's sync routes:** `GET /api/sync` (each file's path, version and sha256), `POST /api/sync/read` (bodies) and `POST /api/sync/write` (each change applied only over the version the computer last saw; a file changed on the site since is a conflict, left as it is). The listener's own session, as the browser has.

### Changed
- **`me/web/` is this computer's own:** `pull`'s copies, sync conflicts and the sync record. `me.example/.gitignore` leaves it out of a backup, and `migrate` (and the first `sync`) adds `web/` to an existing `me/.gitignore`.

### For forks
- Nothing to migrate: `./harmonicfitness migrate` (or the first `sync`) adds `web/` to `me/.gitignore`. A fork's web app needs no database change.

## [0.44.0] - 2026-10-31

A recording is final once it's made, nothing it made is lost after it, and a workout may run five percent off plan.

### Changed
- **Five percent, not three:** the whole workout is held within five percent of plan (`draft.TOTAL_TOLERANCE` 0.05), so the lint asks for four and a half with a measured pace and four with an estimated one. Exit 2 now means the total ran more than five percent off, and the MP3 is delivered as it is (copied to `deliver_to`, the web copy made, an outcome line `delivered` with its `drift`), where before it stayed in the workout folder; the workout skill no longer rewrites the script and builds again. The smoke test off plan still stops, measuring nothing.
- **One approval, one recording (web):** pressing Record approves one recording. Once it has made an MP3 (exit 0, or 2), the workout is final for the turn: the site refuses another build of it, or a rewrite of its draft, and a new recording needs a new price and Record. A recording that fails spends its approval too, so a retry is priced again.
- **Your daily recording allowance on the web app** is tripled, to 180,000 characters a day (`HARMONICFITNESS_DAILY_CHARS`).
- **Quieter steps:** a command the site refused (the coach's own mistake, which it fixes and retries) no longer shows as a failed step.

### Added
- **Logs plays a workout's MP3** while the site keeps it (24 hours after recording), with a download. Each kept MP3 names the build that made it, and the workout list carries it.

### Fixed
- **What a recording made is kept at once (web):** the files written back (a coach designed for the recording among them), the clips and the MP3 are saved the moment the recording finishes, so a turn that stops or fails afterwards loses none of it. Before, a turn that went on after recording and was then stopped lost everything, and the next recording designed the coach's voice again at the service.

### For forks
- The web app's database gains `media.build_id` (migration `013_media_build.sql`, run on start). Nothing to migrate in `me/`.
- A fork that relied on exit 2 at three percent passes `--tolerance 0.03` to `build`. A script that read exit 2 as "nothing delivered" now finds the MP3 delivered.

## [0.43.2] - 2026-10-31

The web app says more truthfully what a recording is doing.

### Changed
- **A recording counts as it goes:** while a web coach records, the step reads "Recording your workout: 18 of 40", from the pieces the build has sent (its log's `[n/m]` lines, read by the worker as they land, at most every two seconds).
- **A total off plan is done, not failed:** a build whose total ran more than three percent off plan (exit 2) still made the MP3, so the step ends done, as "Recording your workout (a little off its planned length)", not with the failure's coral dot.
- **After the recording, it's wrapping up:** files the coach reads once the recording is made (say, to see why its length was off) show as "Wrapping up", one line, not "Looking at your workout" and "Getting to know your coach" again.

### Fixed
- **The worker reconnects** when the database closes its connection (it did about hourly, "SSL connection has been closed unexpectedly"), rather than exiting and restarting the machine. A job running at that moment fails as any interrupted job does.

### For forks
- Nothing to migrate.

## [0.43.1] - 2026-10-31

Settings shows what's left on each voice service's account, where the service will say.

### Added
- **Balances in Settings:** a set Fish Audio key shows its API credit ("$12.50 left") and a set ElevenLabs key this period's credits left, each a link to the service's billing page (hover for used of limit and the reset day). Gemini, Inworld, Claude and ChatGPT don't report a balance to a plain API key, so their rows show a link icon to their billing pages instead. A key that's refused, or a check that takes longer than 90 seconds, falls back to the icon.
- **`./harmonicfitness balances [--json]`:** the same, on the command line, from `me/.env`. Each service module may have `balance()` (one GET that spends nothing); `knowledge/services.toml` gives every service a `billing_page`.
- **The web app:** `POST /api/balances` queues a `balances` worker job (the web process still never opens a key), `GET /api/keys` adds each row's `billing_page` and `reports`.

### For forks
- Nothing to migrate. A fork's own service in `services.toml` needs a `billing_page` (an https address), which `validate()` now checks. The Claude and ChatGPT billing addresses (`web/webapp/providers.py`) are the consoles' usual ones, not checked signed in.

## [0.43.0] - 2026-10-30

A new logo, for the web app's Moonrise look: one coral line, a burst of sound, and the name in the app's own display face.

### Changed
- **The mark** is one line in coral: a burst of sound that fades both ways, the loudest crest in the middle (a cosine under a Gaussian; `assets/brand/make.py` has the numbers). Five lobes below about 60 px, three below 40. The seven rounded sound bars are gone.
- **The wordmark** is HARMONICFITNESS in Big Shoulders Display Bold (SIL Open Font License), the face the web app's headings and request use, outlined so nothing needs the font; FITNESS at 62 %, as before. Inter Tight goes.
- **The web app's header** draws the new lockup (`web/client/src/Mark.tsx`, from `brand.ts`), its caps 19 px and the line 25 px tall; the favicon, the ICO and the Apple touch icon are remade.
- **`assets/brand/`:** the lockups, wordmarks, app icons and favicon are remade; `mark-reversed.svg` is gone, since the coral mark is the same on light and dark; the README has the new construction and colours (coral `#FF5A3C`, ink `#111215`, cream `#EDEAE0`).

### For forks
- Nothing to migrate: the brand is the engine's. A fork that copied `web/client/src/brand.ts`, `Mark.tsx` or the icons takes the new ones.

## [0.42.3] - 2026-10-30

### Changed
- **The web app's version** moved from the top header to the foot of Settings, under Account. The sign-in page still shows it.

## [0.42.2] - 2026-10-30

A Logs page in the web app: every workout you've done, its script, your feedback and a rating.

### Added
- **The Logs page:** a Logs button beside the settings gear opens your logged workouts, newest first: each one's date, length, format, kit, coach, movements and topics, the script it spoke (on request), your feedback, a rating (positive, neutral or negative; press it again to clear it), a box to add feedback, and delete (after a confirm, taking its log line, stories, feedback and files with it). Search, filter by rating, format and kit, and sort by date, length or rating. The chat stays as it was behind it.
- **`./harmonicfitness workouts --json`, `workouts show <n|build id>`** (the script a workout spoke) **and `workouts rate <n|build id> positive|neutral|negative|none`.** A rating is a feedback line ("rated positive"), so the coach reads it with the rest; rating again replaces it.
- **Web routes** for the page: `GET /api/workouts`, `GET /api/workouts/{ref}/script`, `POST /api/workouts/{ref}/feedback`, `PUT /api/workouts/{ref}/rating`, `DELETE /api/workouts/{ref}`.

### Fixed
- **`workouts delete --files` on the web** found no folder, since the build record's draft path pointed at an earlier run's temporary folder; a workout's folder is now found from its own `<name>.build.json`.

## [0.42.1] - 2026-10-30

The easy fixes from a thirty-script eval of 0.42.0 (`docs/eval/results-2026-10-30-run2.md`: safety 4.90, efficacy 4.17, adherence 4.43, ease 3.90, warmth 4.33, stories 4.43).

### Fixed
- **First drafts came up short:** the lint's guide column counted holds, counts and chimes into its words-a-minute, so a talk-only rest's guide ran a fifth to a third short; it now counts speech alone, around each segment's fixed time. The brief and `programming.md` now say a paired set takes about a minute and a half with its rest, not one. Writers had filled the gap with spare stories; the lint's "too short" advice now asks for fuller coaching and stories first.
- **An off-limits low back stripped all core work:** the dead bug (and its bench and ball versions), bird dog and Pallof press rate the low back 0, as the injury playbook's "neutral-spine core work continues" says.
- **An off-limits calf kept the bike, treadmill walk, elliptical and marching:** they rate the calf 1 now (a delicate calf keeps them).
- **Loaded overhead work rated the neck 1,** though the playbook says every overhead press rates 2: the overhead triceps extension, thruster, man-maker, Turkish get-up, overhead carry, landmine press and wall ball now do.
- **Hotel-room menus offered jumping** that the kit note rules out: a preset can carry an `avoid` list (`catalog.Catalog.preset_avoid`), and `hotel-room` avoids impact.
- **The dead bug's timing** is five seconds a rep, as its coaching says.

### Changed
- The low-back limit cues say how to get down to the floor as well as up, and to take weights up only once settled.
- `programming.md`: a movement touching a delicate area is light (twelve to fifteen reps, three or more left, only lighter or steady offered).
- The hotel-room kit note names the prone pulls for when a door can't be trusted for towel rows.
- The eval's listener a has no open threads, matching its empty log.

## [0.42.0] - 2026-10-30

Eight more kinds of equipment and 26 movements, and two equipment gaps closed that could put the wrong movement on a menu. Sources are in `knowledge/research/2026-10-30-movement-library.md`.

### For forks
- **`band` now means a long band** (or tube band) with a door anchor or a post, and the new **`mini-band`** a small loop band. Fifteen of the eighteen band movements need a long band and an anchor; clamshells and side steps take either. A kit that lists `band` keeps every band movement; a listener who has only a loop band should change their kit's `band` to `mini-band`. The aliases "mini band" and "loop band" now name `mini-band`.
- **The sprint needs `outdoors`.** It was coached as outdoors only but needed nothing, so it could land on an indoor menu.
- **The donkey kick rates the knee 2** (a knee on the floor bears weight), so a delicate knee now leaves it out.
- **The brief now prints the kit notes for the equipment added in 0.41.0** (`brief.KIT_SECTIONS` had missed them) and for this release's.
- **New shipped ids win over private ones** of the same id, as in 0.41.0: see the list below.
- `catalog.LOAD_EQUIPMENT` and `brief.BODY_ONLY` take the new keys.

### Added
- **New equipment**, each with a section in `knowledge/kits.md`: `mini-band`, `outdoors`, `stairs`, `ankle-weights`, `balance-pad` (a foam pad, wobble board or BOSU), `push-up-handles`, `weight-vest` and `smith-machine`. The full-gym preset takes all but the stairs and the outdoors.
- **New movements:**
  - Ankle weights: weighted straight-leg raises, side-lying leg raises and donkey kicks, standing hip abduction, seated knee extension and standing hamstring curls.
  - Weight vest: the vest walk, step-up and push-up.
  - Stairs: the stair climb, stair intervals, step-edge calf raises and the single-leg heel drop. Step-ups also take the stairs.
  - Outdoors: the outdoor run, hill repeats and the outdoor power walk.
  - Balance pad: single-leg stance, tandem stance and squat.
  - Push-up handles: the handle push-up, knee push-up and plank. They keep the floor version's wrist rating: no study shows handles lower the wrist's load.
  - Smith machine: squat, bench press, inverted row and split squat.

## [0.41.1] - 2026-10-30

Fourteen more movements for the thinnest spots in the small kits and for listeners working around an injury, researched and cited in `knowledge/research/2026-10-30-movement-library.md`.

### Added
- **Pulling and shoulders with no equipment:** the prone lat pulldown (the bodyweight kit's first pull-down move), wall angels, and the push-up plus with its easier wall version.
- **Joint-friendly holds and rehab drills:** the Spanish squat (a band behind the knees), the split squat hold and the knee-to-wall ankle mobilization.
- **Hamstrings and quads:** the Nordic hamstring curl (gym only: it needs a machine to anchor the heels) and the reverse Nordic.
- **Twisting and balance:** the side-lying open book and the hip airplane.
- **Carries:** the overhead carry and the front rack carry.
- **Cool-down:** 90/90 breathing, feet on a wall, a chair or the bed edge.

## [0.41.0] - 2026-10-30

A bigger movement library: every unfinished catalog entry finished, 63 new movements, and 13 new pieces of equipment, all researched and cited in `knowledge/research/2026-10-30-movement-library.md`.

### For forks
- **New shipped movement ids win over private ones:** a movement in your `me/movements.toml` whose id matches a new shipped one (`pull-up`, `chin-up`, `forward-lunge`, `walking-lunge`, `lateral-lunge`, `standing-calf-raise`, `good-morning` and the rest listed below) is now replaced by the shipped entry. Rename yours if you want to keep it.
- **The 49 drafts are finished,** so menus grow: they now offer movements such as the front squat, the Turkish get-up, the box jump and the cable work that were never planned from before. Some changed on the way: `bench-dip` is now an `arms` movement (out of push slots), `neck-rolls` is coached as half circles ("half neck circles"), `thruster` needs dumbbells only, `box-jump` needs a box, `jump-rope` needs a jump rope, and `towel-hamstring-curl` takes sliders or a towel. A menu saved before this release is still read, but rerun `./harmonicfitness brief ... --save` to see the new movements.
- **Aliases moved or dropped:** `burpee` gave "squat thrust" to the new `squat-thrust`; one-word aliases a story could say were dropped (pullover, halo, windmill, get-up, sphinx, bicycles, hyperextension, pull-through, shuffles), as were "double unders" from the jump rope. Those entries were drafts, never on a menu, so no log names them by those words; a logged "squat thrust" now reads as the squat thrust, not the burpee.
- **`[unlisted]` changed:** "forward lunge", "walking lunge", "side lunge" and "lateral lunge" are now real movements. Newly refused: neck circles, sissy squats, dragon flags, muscle-ups, kipping and butterfly pull-ups, power and hang cleans, barbell and kettlebell snatches, clean and jerk, Jefferson curls, behind-the-neck presses, upright rows and double unders.
- **The `full-gym` preset** now holds the new gym equipment.

### Added
- **New equipment** in the catalog's `[equipment]` table, each with a section in `knowledge/kits.md`: pull-up bar, dip station, suspension trainer, medicine ball, slam ball, box, sliders, stability ball, ab wheel, battle ropes, landmine, trap bar and jump rope.
- **New movements:**
  - Pull-up bar, dip station and suspension trainer: overhand pull-up, underhand chin-up, negative pull-up, scapular pull-up, dead hang, feet-supported hang, hanging knee raise, parallel bar dip, suspension row, chest press, face pull and hamstring curl, and the barbell inverted row.
  - Landmine, trap bar and ab wheel: landmine press, row, squat and rotation, the trap bar deadlift and the ab wheel rollout.
  - Box, sliders and stability ball: box step-down, lateral box step-up, slider reverse lunge, lateral lunge, mountain climber and body saw, and the stability ball hamstring curl, wall squat, dead bug, stir the pot, glute bridge and back extension. Step-ups and box squats also take a box.
  - Conditioning: battle rope alternating waves, double waves and slams, ball slams, wall ball shots, medicine ball chest passes and rotational throws, bear crawls, squat thrusts and plank shoulder taps.
  - The home kit: standing and single-leg calf raises, forward, walking and lateral lunges, the Cossack squat, single-leg and staggered-stance Romanian deadlifts, the dumbbell good morning, sumo kettlebell deadlift and sumo squat, the short-lever Copenhagen plank and side-lying hip adduction, the glute bridge march, wall slides, tibialis raises, the Arnold press, skull crushers, close-grip push-ups, dumbbell shrugs, bent-over reverse flies and front raises.
- **A research note** for all of it, with the sources opened, what set each load and level, and what wasn't confirmed (rated up).

## [0.40.3] - 2026-10-30

### Fixed
- **Scripts that went stale before they were played:** the brief now says when it was written, and `knowledge/script.md` says to give an event its day and time ("tonight at seven thirty"), never "in half an hour", and to treat anything starting within about an hour as under way. A script written at 8:19 had previewed a 7:30 tip-off.
- **The praise warning caught too little:** it now also names "that's where we want it", "and a strong first ride", "what a great climb", "nailed it" and "you're flying". What the plan guarantees ("that's all eight efforts done") still passes.

## [0.40.2] - 2026-10-30

### Fixed
- **`workouts delete --files` left the delivered MP3 behind:** the build record names the folder it copied into, and the file is `<name>.mp3` there; delete now removes that file.

## [0.40.1] - 2026-10-30

A way to delete a workout or leave feedback on one, and two fixes for a web coach's pace.

### Added
- **`./harmonicfitness workouts`** lists the workouts logged, newest first and numbered. **`workouts feedback 1 "too long; loved the quiz"`** adds a feedback line tied to that workout. **`workouts delete 1`** (or a build id, or `all`) takes a workout back as if it never happened: its log line, its feedback, the stories it told (so they can be told again) and the threads it opened or closed; `--files` also removes its folder and the MP3 copies it delivered. The workout skill deletes a workout that a redo replaces, and the web chat can run it too.
- **`content log --draft` and `content thread --draft`** tie told items and threads to the workout's build, so deleting it takes them back. A row from before has no build id and goes when no remaining workout shares its date.

### Fixed
- **The brief's talk rate** now counts each clip's edges and the breaks between paragraphs, as the lint does: it said about 225 words a minute for a web coach whose drafts fill time at about 215, so first drafts came out short.
- **A web coach's first render left long quiet:** with a pace still estimated from its sample, the lint now checks held rests as if the voice spoke 20 percent faster (a new Inworld voice did), since the spare time a fast voice leaves grows into quiet at the bare holds. Fixed pauses are checked as written.

## [0.40.0] - 2026-10-30

The fixes the 0.39.0 eval asked for: a coach that never claims to have seen the listener, one story to a rest, safer menus under an ankle or foot limit, and short names that follow the full ones.

### For forks
- **Menus change under some limits:** an off-limits ankle or foot now leaves out kneeling and all-fours movements too (`catalog.AREA_POSITIONS`), the bench presses with leg drive (dumbbell, incline dumbbell and barbell) load the ankle and foot 1, and mountain climbers load the groin 1. A menu saved before this release is still read, but the build's re-screen refuses a movement the new screen leaves out: rerun `./harmonicfitness brief ... --save`.
- **The menu check runs segment by segment** (`menu.check`), and `menu.short_for` excuses a short name that ends a declared movement's full name said earlier in the same segment.
- **`repeats.seen_claims`** is a second build warning, never an issue.

### Added
- **A warning when the coach claims to have seen the listener** ("that set looked smoother", "best set yet", "your back stayed flat every set", "not once"), in coaching outside `[story]`; `knowledge/script.md` says to notice effort as a question or a plan instead, never "you told me".
- **Short names after the full one:** once a segment has said "Bulgarian split squat", "romanian deadlift" or "seated shadow boxing", "split squats", "deadlift" and "shadow boxing" in that segment mean the same movement, even though each alone names another.
- **On a conditioning day,** the brief says the work intervals run at the guide's effort even when the profile likes moderate sessions; that preference sets the warm-up, steady work and easy spells.

### Changed
- **One story to a rest** (`knowledge/script.md`): tell about the plan's topic count, and give a longer rest a bigger story, not two or three stacked; spares are for a session that would run thin.
- **Nothing standing includes fetching the kit:** under an off-limits ankle or foot, the script plans only with what's within reach, or what someone sets out; never "pause me and get it".
- **The air squat's setup** says hip width, which no longer clashes with the groin's limit cue.
- **The eval grid:** listener d's research sheet no longer lists threads from sessions d never had; every sheet has a weather line; the writer runs `content plan` for the topic count.

## [0.39.0] - 2026-10-30

Scripts with more of the listener's world and less repeated coaching, a build that's safer about timing and quicker to check, and research that fits the session.

### For forks
- **`--lint-only` refuses a stale menu** (from another day, or older than `health.md`) as the full build does; it only warned before. Rerun `./harmonicfitness brief ... --save` when it says so. `build --today` pretends today is a date, for the eval grid's fixed briefs (its lint command now passes `--today 2026-10-21`).
- **The lint aims inside the render's tolerance:** the predicted total must land within 2.5 percent (2 with an estimated pace), not 3, so a draft that linted at 2.8 percent off now fails the lint. `tts_build.lint` takes `headroom=False` for the old behaviour.
- **A segment with a bare `[hold]` keeps its planned length however late it starts** (`draft.layout`); earlier talk that ran long is paid back by the next unheld segments, or lands in the total. A draft whose overrun used to be soaked up by a held rest may now run long (exit 1 at the lint, as predicted).
- **`[story]` and `[/story]` are markers:** a draft that spoke the words "[story]" literally would have been refused anyway (brackets); a story left open, or holding a timing marker, is a menu issue.
- **The brief's menu is compact:** a movement's coaching notes print only when it touches today's limits or works one side; `brief --full` prints them all, and `movements --about <ids>` prints the rest. `brief.build` and `brief.menu_lines` take `compact`.
- **`tts_build.silences` moved to `draft.silences`** (`tts_build` still imports the name). `audio.assemble` takes `quiet` and `max_silence`; `render.run` takes `bed` and `quiet`; `render.follow` takes `check`; `render.check_takes` takes `heard`.
- **`content plan --json` adds `threads` and `unreadable`.** `content.Piece` adds `bad_until`.
- **New settings and files:** `bed` in `settings.toml` (`"off"` or `"pulse"`; absent is off, no schema change) and `me/workouts/research/threads.jsonl`.

### Added
- **`[story]` ... `[/story]` around the listener's content.** Never spoken; the menu check, the one-side check and the written-countdown check read past it, so a story can mention "her deadlift record", "the other side of the river" or "ten, nine, eight, liftoff" without being refused. A story may hold no `[hold]`, `[count]`, `[cue]` or `[chime]` and closes in its segment; a story sentence that talks to the listener about a movement off today's menu is still refused, and with the tags wrong every word is checked as coaching.
- **The pulse bed** (`bed = "pulse"` in `settings.toml`, off by default): a soft tick each second through any quiet of two seconds or more, so a long hold sounds like a clock rather than a dropped earbud, and the silence limit rises from eight seconds to twenty.
- **Open threads** (`./harmonicfitness content thread --open "topic | kind | what"` and `--close <id>`): a quiz answered next session, a story to follow up, the coach's take on a this-or-that, a promise. The content plan lists them until closed, and research looks for follow-ups.
- **A repeat check:** the build warns about any sentence of six words or more said word for word in the last five workouts (safety lines and limit cues aside).
- **Worked examples in `knowledge/script.md`**: a welcome, a strength rest with a story, a quiz asked and answered, and a close; a test lints each one.
- **The eval grid scores the stories:** invented research sheets per listener (`docs/eval/research/`), the writers fill the rests from them, and the judges add a sixth score, Stories.

### Changed
- **Coach fully once, then briefly** (`knowledge/script.md`): a movement gets its setup, rep, feel and fault the first time, then a short reminder, so the rests and easy work carry the listener's topics. Safety lines never shrink.
- **Takes are checked while the render runs:** a worker thread hears each take as the next renders, so the check after the render has only retakes left (a one-minute check went from 4.7 seconds to 0.1, render and check together from 12.2 to 8.1). `--follow` now checks each take as it lands too, on a computer with at least 12 GB of memory.
- **The brief is about half the size** (about 6,600 words against 15,000 for a hotel-gym case): the menu keeps each movement's facts and easier and harder versions, and the skill reads the chosen movements' notes after designing.
- **The render re-checks silences as laid out** from the real clips and warns (never stops) about any over the limit, in the build output and the record's `long_silences`.
- **Research plans for the real length:** the workout skill sends the research agent the session's length once the check-in settles it (it planned for twenty-five minutes before). `./harmonicfitness feeds` reuses a sheet from the last three hours (`--refresh` fetches again), so the session and the agent don't fetch twice.
- **"Two left in the tank" and "five seconds left"** no longer count as a side for a movement allowed on one side only.

### Fixed
- **A stock piece whose `Good until` wasn't a date** ("Nov 15") was treated as evergreen and never expired; it's now left out, and the plan lists it to fix.
- **RSS 1.0 (RDF) feeds** came back empty; they read now.
- **ESPN:** a final with no score read as a draw; it's left out. A team name matching neither side no longer guesses who won.
- **yt-dlp** had no socket timeout; a stalled connection now gives up after twenty seconds.
- **The eval writer's brief** still timed work with `[hold 20s]`, which the lint refuses, and named the old topic beats; stale lines in `tts_build`'s docstring and `script.md` ("thirty seconds of quiet") are corrected.

## [0.38.0] - 2026-10-30

Switch coach from Settings, which now opens two columns wide on a desktop, with clearer actions and a quieter "Pick up where you left off".

### For forks
- **Migration 012 adds `users.coach` and `users.coach_day`** (the coach chosen on the web app, and the listener's own day it was chosen); it runs when the server starts. **`PUT /api/coach`** takes `{"slug", "day"}` (a coach's folder name, never a path; `day` as `YYYY-MM-DD`; anything else is 422).
- **`GET /api/start`'s current coach** is the chosen one while it can speak and no workout logged on a later day used another; otherwise the coach used last, as before. `start.gather` and `start.shape` take `chosen`; `start.names`, `start.chosen_holds` and `start.logged` are the shared rule.
- **The chat's first step names the chosen coach** (`Deps.picked`, read by the worker), when it differs from `get coach`'s, and checks its route.
- **`Starter`'s `onCoach`** now makes the pick the page's current coach (and saves it); without it, the pick stays in the sentence alone. `ContextColumn` takes `onCoach`.

### Added
- **Switch coach in Settings:** a coach whose service has a key is a row to tap. The current one is marked "Coaching you", and the first screen's sentence follows at once. The choice is saved, so it survives a refresh, and the chat uses that coach even for a request typed in your own words. A coach picked in the sentence is saved the same way. A coach without a key stays a plain row saying which key it needs.
- **CI runs the browser client's tests** (type check and Vitest), which it didn't before.

### Changed
- **Settings is two columns on a wide screen** (one on a phone, in the same order): your coaches and keys on the left; background, your files and account on the right, with deleting the account last. Spacing and type are tighter, so the drawer fits on one screen at a usual desktop size; the background tiles show the picture and name, with the description on hover.
- **Settings' actions are small outlined buttons** (download, bring in a folder, change password, sign in another device, sign out, delete), not underlined text. The account's are two rows: change password and another device, then sign out and delete. Anything a button opens comes below its row. The key rows' Add, Replace and Remove stay as links.
- **"Pick up where you left off" is a quiet line** above the request, no longer a boxed card.
- **CI runs side by side:** a privacy job first, then the engine's tests, the web app's tests and, on main, the Fly deploy at once, so a release goes live in about two minutes (was about four). The deploy no longer waits for the tests; a failure still shows on the run.
- **The engine's tests are skipped in CI when a push changed only `web/`,** the changelog, `VERSION` or a version line.
- **`./harmonicfitness test engine` and `test web`** run one half of the tests.

## [0.37.0] - 2026-10-30

The web app opens on its first screen after a refresh, and Stop, now beside Send, ends the chat.

### For forks
- **`useConversation` no longer reopens a waiting conversation on load.** It returns it as `waiting`, with `resume()` to open it; only a conversation still working reopens on its own. `Chat` takes `waiting` and `onResume` for the card that offers it. `halt()` now also closes the chat once the stop is sent.

### Changed
- **A refresh opens the first screen,** not the last chat. When today's chat is waiting on you (the coach asked something, or a workout is ready to record), a "Pick up where you left off" card above the sentence says so, with the time, and reopens it in one click; a new request starts a fresh chat instead. While the coach is still working, a refresh keeps that chat open, so you can follow it and stop it.
- **Stop ends the chat:** a button in the message box, beside Send, while the coach works (it was a small link beside "Your coach is working…"). It stops the coach's turn and goes back to the first screen; the stopped chat isn't offered again. If the stop can't be sent, the chat stays open with the error.

### Fixed
- **A job counts as working only while its chat is open,** so leaving a chat whose job is still finishing never leaves the page stuck as busy.

## [0.36.0] - 2026-10-30

The web app's Settings, reorganized: the background chooser moves to the bottom and gains two patterns after Book of Shapes.

### For forks
- **`PUT /api/sky` takes `arcs` and `waves`** as well as `flow` and `field`; `GET /api/me`'s `sky` can be any of the four. The column is unchanged (plain text), so there's no migration. The code, API and database still call it the sky; the page calls it Background.

### Added
- **Two backgrounds in the web app:** Arcs, after Book of Shapes' Brockmann Beethoven Arcs (concentric arcs, thicker outward, their turns stepped to 15 degrees, a few stepping round every couple of seconds), and Waves, after its Interference Mesh (level lines bent by two sources of ripples, moving outward slowly). Both hold still when the device asks for reduced motion, like Flow and Field.

### Changed
- **The Settings drawer, top to bottom:** your coaches; keys; account (who's signed in, change password, sign in another device, sign out, delete the account); your files (download them, bring in a folder); and last the background, now headed "Background" (was "Sky") with its four choices in a two-by-two grid. A rule separates each section.
- **Plainer wording** in the drawer: the coaches' note, the keys' notes and their storage line, and each file action now a link with one line under it ("Bring in a folder" replaces "Choose a ZIP").

## [0.35.0] - 2026-10-30

What fills the rests, rebuilt for any listener: a plain list of topics you like to stay current on and learn about, seventeen ways to tell them, research that judges how big each find is, a stock filled while the audio renders, and topic ideas from what's trending.

### For forks
- **Run `./harmonicfitness migrate`.** It turns `content.md`'s `[[interests]]` rows into lines under a new `## Topics` section ("- name: detail"), leaving out the rows that named a way of telling rather than a subject (video, news, puzzle, trivia), and backs the old file up as `content.md.before-topics`. It's a folder step with no schema change: an unmigrated folder still reads, its rows as topics, because the web client keeps listeners' folders and can't run migrate.
- **`knowledge/content.toml` is a list of formats** (`[[format]]`: id, name, group, what, words, research, across), `[[band]]` rows give `topics`, `spares` and `serial`, and `[stock]` the stock's targets. The slots (today, science, deep dive, quiz, delight, learn) and their default categories are gone.
- **`content log --item` is `"topic | format | title [| source [| stock slug]]"`** (was slot and category); the topic is one of the listener's, or `-`. Old `told.jsonl` lines still read, their category as the topic.
- **`content plan --json` has new keys:** minutes, topics, spares, serial, due, formats, skipped, recent_days, told_recent, reserve, restock (`slots` is gone).
- **A stock sheet's header** is `- Topic:`, `- Format:`, `- Source:`, `- Added:`, `- Good until:`; an old sheet's `- Slot:` and `- Category:` still read.

### Added
- **Topics:** `## Topics` in `me/content.md`, one line each, as many as you like, with an optional note in your own words ("Seattle Kraken: scores and previews; a big trade or a great long read is worth a fuller story"). No categories to fit them into. `context.topics()` reads them.
- **Seventeen formats,** open to any topic: quick hit, the big story, explainer, number of the day, myth or fact, on this day, serial, mini-profile, how they trained, quiz, this or that, memory game, brain teaser, language bite, recommendation, your progress and reflection. `skip_formats` in `content.md` leaves any out.
- **Research judges each find's size:** a routine result is a quick hit; a big move or a strong long read earns the big story or an explainer. A topic's note steers it only when the listener writes one.
- **The stock fills while the audio renders:** the workout skill launches the stock agent alongside the build when the plan has a Restock section, so the next session's research is short. Each piece carries a Good until date (or evergreen); stale pieces drop out of the plan.
- **`./harmonicfitness content trending`:** what's popular today, from Reddit's front page (safe for work only, one post per community) or, when Reddit refuses, Wikipedia's most read. **"Update my interests"** (the setup skill, and the web app's button) offers ten topic ideas from it, minus anything never to bring up or already listed.
- **The script guide's "Weave, don't insert":** callbacks across rests, a quiz or myth answered later, a memory list recalled in the cool-down, a story tied to the work when it fits.
- `./harmonicfitness check` notes an old `[[interests]]` block, a topic still showing the template's hint, an unknown `skip_formats` id, and no topics at all.

### Changed
- **The deep dive is now the serial,** told across the session from a video (when `youtube_favorites` lists channels) or a news story; log lines start `serial:`.
- **The eval listeners** have their own topics (birdwatching, Italian, Formula 1, gardening, personal finance among them), so the grid exercises more than one kind of listener.
- **The web app** loads the setup skill for "update my interests", "add a topic" and "suggest some topics", and its button now says what it does.

## [0.34.0] - 2026-10-30

A clearer first screen: a body chart for what's sore, the request across the full width, and the other asks anchored above the message box.

### For forks
- **Nothing to migrate.** The web client only.

### Changed
- **The body chart** replaces the body map: areas from head to feet in three groups (neck and arms, the trunk, the legs), a round L and R button for each side (one for the neck and the low back), each a three-way toggle: tap once for go easy (cream), twice for keep off (grey), again for OK. A two-column panel, centred on the page: the instructions, a key, a plain list of what's marked and Clear all and Done on the left, the chart on the right; on a phone they stack. Limits from `health.md` still can't be loosened, and a limit with no side holds both.
- **The request spans the full width**, a size smaller, and a long blank (a list of sore spots) wraps between words instead of running off the edge.
- **"Or ask for something else" sits just above the message box**, with the request alone at the top, and each ask lights up with an arrow on hover.
- **"Choose what I hear in the rests" is now "Update my interests."**

## [0.33.0] - 2026-10-29

The web app, redressed as Moonrise: a dark night sky behind every page, after Ansel Adams' "Moonrise, Hernandez", with a faint moving pattern you choose in Settings.

### For forks
- **The web service applies migration `011_sky.sql` on startup** (a `sky` column on `users`); nothing to run by hand.
- **The web app is dark only.** The light theme and the cobalt poster are gone, as is the Inter Tight font package (`@fontsource-variable/big-shoulders-display` and `@fontsource/ibm-plex-sans-condensed` replace it; the logo is outlined paths, so it doesn't need a font).

### Added
- **A choice of sky, in Settings:** Flow (fine lines drifting slowly sideways) or Field (a grid of dots that a ripple crosses every few seconds, spreading from the top right like sound from a speaker). It switches at once and is saved per account (`PUT /api/sky`; `GET /api/me` returns it), so it follows the listener to another device. Flow is the default. Both hold still when the device asks for reduced motion.
- **A line above the request** naming the day, its part and the coach: "Thursday night · Coach Reed, voiced by Fish Audio".

### Changed
- **The web app's look:** near-black ground and cream type; the request in tall, narrow capitals (Big Shoulders Display), all one size, its fixed words in the logo's coral and the parts you can change in cream and underlined (a "keep off" area with a brick underline); IBM Plex Sans Condensed for everything else; square cream buttons, cream marking the one action on each screen. The sky brightens a little while the coach works, where the poster's arcs used to sway.

### Removed
- **"See how my week is going"** from the first screen's other asks: it didn't start the right thing. Asking in the chat still works.

## [0.32.0] - 2026-10-29

The web app, redesigned: a cobalt poster of sound-ripple arcs beside a quiet work column, a plainer request sentence, a body map for what's sore, and a choice of which AI writes your workouts. The coach now says what it's thinking about while it works.

### For forks
- **The web service applies migration `010_writer.sql` on startup** (a `writer` column on `users`); nothing to run by hand.
- **`HARMONICFITNESS_PROVIDERS` now defaults to all three** (Claude, ChatGPT and Gemini). Set it to keep a narrower list; unset, every listener chooses.
- **The opening request reads differently:** "Hey, coach Reed, I'd like a 25-minute full-body workout at home. Go easy on my left knee today." `webapp/agent/instructions.md` reads both this and the older form.

### Added
- **A choice of writer.** Settings opens with "Who writes your workouts": Claude, ChatGPT or Gemini, each with its key; the pick is saved (`PUT /api/writer`), and the keys listing marks it. Gemini's one key also voices its coach. A listener with no key yet picks from three cards on the welcome screen.
- **The coach's thinking, said live.** While the model works between tools (reading the message, writing the script, fixing it after a failed check), a line says what it's thinking about, and goes once it's done (`agent.Narrated` wraps the turn's model; a step event with `think`). A running step shows its own clock after 8 seconds, and past 25 a line says why it's a long one.
- **A body map** for the request's second line: areas in three groups, each with its side (left, right, both) and "go easy" or "keep off"; limits from `health.md` come filled in and can be tightened, never loosened.
- **`web/dev.sh`:** the server and worker (and Vite with `hot`) in one terminal, stopped by one Ctrl-C; `web/dev.sh reset` deletes the local database and key.

### Changed
- **The web app's look:** a cobalt poster beside every page, with seven concentric arcs after Müller-Brockmann (the logo's bars bent into ripples) that draw in once and sway while the coach works, and the coach's name large below the logo; Inter Tight throughout, as in the wordmark; coral for planning a workout, sun for recording one. On a phone the poster is a band across the top.
- **Plainer words throughout:** the request sentence, "Plan my workout", "New workout", the other asks listed with a line each on what they do, and rewritten welcome, sign-in and error messages.
- **No "how are you feeling" question:** neither the request sentence nor the check-in asks about readiness on the web; an injury the listener mentions still gets its questions and red flags.
- **Step names say what's happening:** the coach guide, setup guide, voices, moves and pricing each named as such, the opening step named for the request, and "Working on it" gone.

### Fixed
- **"I want a new coach" on a new account** ran the whole setup questionnaire and check-in; the coach now comes first, and setup waits until it's made.
- **A phone opened the first screen scrolled to the bottom**, and a rolling word dropped its spaces.

## [0.31.0] - 2026-10-29

A logo: seven sound bars, the tallest in coral, and the wordmark "harmonicfitness". The web app wears it, with a favicon at last.

### For forks
- **Nothing to migrate.** New files only, and the web client's logo.

### Added
- **`assets/brand/`:** the mark, wordmark and lockups (light and reversed), app icons (SVG and 1024 px PNG), the favicon (SVG and a 16/32/48 px ICO), and a README with the colours (ink `#15171C`, coral `#FF5A3C`) and the construction. Every file comes from `assets/brand/make.py` (maintainer only), which outlines the wordmark from Inter Tight SemiBold (SIL Open Font License) so nothing needs the font.
- **The web app's favicon and Apple touch icon** (`web/client/public/`).

### Changed
- **The web app's logo** (`web/client/src/Mark.tsx`) is the sound-bar mark and the outlined wordmark, drawn in the text colour from `web/client/src/brand.ts` (written by `make.py`), in place of the yellow squircle and the name in type.

## [0.30.0] - 2026-10-29

Fewer rules for the script writer, a final rewrite pass, and local scripts written to flow.

A local build (Pocket) sounded stiffer than a web one. Tested on 2026-10-29 (`knowledge/voices.md`, Local coaches): Pocket speaks a paragraph in short chunks, each started fresh, so a string of two-word cues came out clipped and lost its last words. Every engine setting tried (longer chunks, carried state, a higher temperature, the 24-layer model) did worse. The same content written as fuller sentences came through clean and sounded better.

### For forks
- **Nothing to migrate.** Guidance, the workout skill, and one new line in the brief; `.agents/skills/` resynced.

### Changed
- **`knowledge/script.md` is rewritten around one hard rule, safety** (the menu, the opening's rules, clinician rules, limit cues, one side, adjustments, the weights on hand, the calendar's shape only, no invented facts). It adds what the build checks, and two aims: getting the workout done and keeping the listener engaged. The rest is the writer's call, written the way this coach would talk to this person.
- **`knowledge/tts-rules.md` is now what a voice can read:** the draft's format, characters, numbers, markers, counts, and how local and web voices differ. The style guidance (registers, arc, name counts, locators) is gone.
- **A final read-through and rewrite** before the lint (workout skill, step 5): rewrite the draft as one piece, with threads that carry through, handoffs that flow and one coach's voice, keeping every safety line. A total off plan is fixed by rewriting around the segments furthest off, not by trimming or padding words.
- **The brief's Voice line** tells the writer whether the coach is local (write fuller sentences, joining short cues with commas and "and", every cue and limit cue kept whole) or web (short cues are fine).
- **`knowledge/voices.md` records what was tried for a stiff local voice** (2026-10-29): Pocket's engine settings and its 24-layer model did worse, and Chatterbox Turbo, retried on a full script, read accurately but took about four times longer to render and was not materially better by ear.

## [0.29.1] - 2026-10-29

Time a session has left goes to more of the listener's own content, never to silence.

### For forks
- **Nothing to migrate.** Guidance and lint messages only; `.agents/skills/` resynced.

### Changed
- **The content plan's counts are the least a session carries** (`knowledge/script.md`, Filler): time left once the coaching is written goes to a longer deep-dive beat, the research sheet's spare items or more reserve pieces (still one quiz, nothing told in the last month, every extra logged).
- **Easy, steady work can carry a story** (the warm-up's mobility, a stretch, the cool-down): position first, then the story, with a cue between its paragraphs. Hard sets keep to their cues.
- **Research brings two spare items** beyond the plan, marked "spare" (`.claude/skills/workout/research.md`), so a session with time to fill has verified content to fill it with.
- **The lint's fixes name the listener's content:** a draft short on time says to add coaching in the sets or content in the rests; a silence over eight seconds in a rest or easy work, to tell more of their content.

## [0.29.0] - 2026-10-29

The coach talks the listener through every set: the lint refuses any silence over eight seconds, and spare time no longer goes quiet at the end of a set. And `./harmonicfitness pull` brings a workout made in the web app down to this computer.

A 25-minute session made in the web app on 0.28.0 (Coach Jess, Gemini) was safe and well chosen but hard to use: 733 of its 1,494 seconds were silence, in 29 gaps of 10 to 34 seconds. Every set was "three, two, one, go", twenty to thirty seconds of nothing, then "and rest", because the guidance said to put `[hold]` "where the listener works in silence" and a held segment spent all its spare time quiet. The set lengths didn't fit their reps either (twelve single-leg bridges at three seconds a rep, in twenty seconds).

### For forks
- **Nothing in `me/` to migrate, but drafts that built before may not now.** The lint refuses any stretch of silence over eight seconds (`draft.MAX_SILENCE`), counting pauses, fixed holds, a bare hold's share of the spare time and the breaks around them. A draft with `[hold 20s]` in a set, or a bare `[hold]` taking a long rest, stops at the lint; coach through the set in holds of a few seconds instead (`knowledge/script.md`, Timed work, has a worked example).
- **Only a bare `[hold]` keeps a segment its full length** (`draft.is_held`): a segment with only fixed holds ends early like any other, so a draft short on words now comes up short on the total until coaching fills it, rather than filling with silence.

### Added
- **`./harmonicfitness pull`** (`tools/webpull.py`): signs in to the web app as the listener, with `HARMONIC_USERNAME` and `HARMONIC_PASSWORD` from the environment or `me/.env` (`HARMONIC_URL`, default `https://harmonicfitness.fly.dev`), as the browser does, so it needs no server access. Saves the app's Export of their files, the latest conversation (or `--conversation N`) and that conversation's MP3s still kept into a new `me/web/<date>-<time>/`, never over `me/` itself, then signs out. A refused sign-in is exit 4, missing credentials 64. The password is read only through `keys.web_account()` and scrubbed from anything printed like a key.

### Changed
- **The lint refuses silence over eight seconds**, naming the line before it and how long it runs (`tts_build.silences`, laid out as the render lays it).
- **The writing guidance** (`knowledge/script.md`, `knowledge/tts-rules.md`): the coach stays with the listener through every set, a cue every five to eight seconds (lead the first reps to set the tempo, then form, the breath, how far through, "last few"); size the set from the brief's seconds a rep; every rest opens with the person (a word on the set, a check-in) before the story.

## [0.28.0] - 2026-10-28

Fixes from a browser walk of 0.27.0's redesign: a reload no longer drops a conversation the coach is waiting on, and the first screen settles once.

### For forks
- **Nothing in `me/` to migrate.** The page now reopens today's conversation when the coach spoke last or a Record offer is open (`resumable` in `web/client/src/conversation.ts`); a finished, failed, recorded or earlier day's one still gives the starter. New chat is in the top bar only while there is a conversation.

### Changed
- **A reload keeps a conversation that waits on the listener** (web): the coach's questions or an open Record offer come back, instead of the starter.
- **The starter's blanks roll in once** (web), with the listener's own words: the sentence waits for `/api/start`, now asked beside the keys rather than after them; plain defaults stand in if it fails.
- **New chat shows only once there is a conversation to clear** (web), instead of sitting greyed out on the fresh screen.
- The message box says "Add a key first" while it waits for one; each starter list has a name a screen reader can say ("How you feel", not "feel").

### Fixed
- **The coach bar was hidden on a reopened conversation:** scrolling to the newest line also scrolled the chat sheet; only the list of lines scrolls now, and it scrolls again when the coach bar arrives.

## [0.27.0] - 2026-10-28

The web client redesigned: a new look, a first screen that is one fill-in sentence, and Settings behind a gear. The page opens fresh instead of on the last conversation.

### For forks
- **Nothing in `me/` to migrate.** The web client's look and first screen changed, so a fork that styles or tests the client by its old greeting, its "Keys" button or its Zilla Slab and Figtree fonts needs updating: the client now uses Archivo (`@fontsource-variable/archivo`), and the messages that pointed at Keys now say Settings ("Add a key for Gemini in Settings first.").

### Added
- **The starter** (web): the first screen is a sentence with blanks, "Hey [Reed], I've got [25 minutes] [at home] for [strength work]. Easy on my [left knee] today, and I'm feeling [pick one]." Each blank opens its choices and the new word rolls in like a scoreboard (no motion with reduced motion on). The blanks are filled from the listener's coaches, kits, usual length, `health.md` limits and what their week has left out; a limit from `health.md` can be made stricter for the day, never removed; Start waits until they say how they feel. Below it, "Something else" starts the chat on gear, an injury, what fills the rests, a coach, feedback on the last workout or the week (and "Finish setting me up" while setup is quick). The text box stays for writing it yourself.
- **`GET /api/start`** (`web/webapp/start.py`): what the starter is filled in with, from the listener's files and `coaches list --json` and `coverage --json` run on a temporary copy; it changes nothing.
- **The agent takes the starter's sentence as the check-in, answered** (`agent/instructions.md`): it asks only what the sentence leaves open or what its answers raise.

### Changed
- **The look** (web): a deep blue field, a white sheet for the chat, Archivo upright and a little wide, yellow only for today's coach and for Record. A coach bar above the conversation names today's coach. No left bars or row highlights.
- **Keys is now Settings** (web): a gear button opens one panel with the listener's coaches, their keys and their account.
- **New chat** is a filled button with a plus, the clearest thing in the top bar; the logo is a yellow squircle for now.
- **The page opens fresh** (web): an earlier conversation isn't shown again. A conversation still working is followed, so a reload in the middle of a turn keeps its steps and Stop.

## [0.26.0] - 2026-10-28

The web client's first five minutes, from a walk of the live site as a new user: sign-up no longer says it failed, a new listener is asked for the one key they need and is set up before their first workout, and the wait shows what's happening.

### For forks
- **Nothing in `me/` to migrate.** `coaches list --json` gains `speaks_here` on each coach. On the web client, a Gemini model key and the Gemini voice key are now one key, stored under `gemini`; an old `google` row still counts for both and is removed with it. A job's step events carry `id` and `state` (`running`, `done`, `failed`); an event without them reads as a step already done.

### Added
- **`speaks_here` in `coaches list --json`:** a web coach whose service has a key here, or a local coach that renders here (never on the web client). The text list notes a web coach with no key.
- **A welcome card** (web): with no language-model key, the chat says what the app makes and which key it needs, and its button opens that key's row in Keys; the message box waits until the key is saved.
- **`.claude/browser-qat.md`:** how a browser walk serves the web client locally against a throwaway database, signs up and cleans up.
- **`web/qat_key.py`:** gives a local walk's throwaway account the Gemini key from the repo's root `.env` (now git-ignored) through the app's Keys API, so a walk can record without anyone pasting a key. It never prints the key and refuses any server but localhost.

### Changed
- **A new listener is set up first** (web): their first turn asks the setup skill's quick start and today's check-in as one numbered list, and writes the answers before the brief.
- **Only coaches that can speak are offered** (web): the agent is given the coaches with a key here; the others are mentioned only as "add a key in Keys for more voices".
- **Keys** (web): one row per key (Gemini once: it writes the workouts and can voice the coach), grouped as Required and Optional: more voices; the account settings sit under their own Account heading.
- **The privacy line on the web** says the key is stored encrypted on this site and removed in Keys, never a file. The price is said once, on the Record card, and the plan's table once, before it; the reply after recording is one line.
- **Progress** (web): each step shows while its tool runs and is ticked when it ends; a rewrite after a failed check reads "Tightening the script's timing", then "Checking the script again"; an approved recording shows "Designing <coach>'s voice" (when the coach is made then) and "Recording your workout" while it runs.
- **A coach's sample** is labelled with the coach's name, and left out when the same turn recorded the workout.
- The sign-in page says what the app is; a typed message survives a reload; buttons look like buttons again.

### Fixed
- **Sign-up showed "Couldn't reach the server" after it worked:** the client read register's empty 201 as JSON. An empty answer is now no body, whatever its status.
- **Three 401s on every page load:** the signed-in page now waits until the server says who is signed in.
- **Opening Keys left focus in the chat:** the drawer was still hidden at the moment it opened.

## [0.25.1] - 2026-10-28

### For forks
- **Nothing to migrate.**

### Added
- **`fly.toml`:** the web client runs on Fly.io as two process groups (web and worker) from the same image, beside Railway while it moves. The Dockerfile takes the deployed commit as `GIT_COMMIT_SHA` (`fly deploy --build-arg`) as well as Railway's `RAILWAY_GIT_COMMIT_SHA`.

### Changed
- **The check-in asks about the coach whenever it has room** (it holds four questions): the coach used last first, the others, then "A new coach of your own". It used to ask only when the request hinted at a change, so a listener never saw the choice.

## [0.25.0] - 2026-10-28

The web client's Railway project is defined in code: `.railway/railway.ts` replaces `railway.json`, which Railway retires on 2026-12-01.

### For forks
- **Nothing in `me/` to migrate.** A fork that deploys the web client on Railway: `railway config pull` imports its own project into `.railway/railway.ts` (its variables as `preserve()`, never their values), then `railway config plan` and `apply` (web/README.md, Deploy).

### Changed
- **Railway's settings as code.** `.railway/railway.ts` holds the project as Railway has it: the web and worker services built from the root Dockerfile and restarted on failure, the web's `/healthz` health check, Postgres and its volume, and the `media` bucket; every variable is named but kept as set in Railway. Railway's SDK is pinned in `.railway/package.json` (its `node_modules/` git-ignored), and `.railway/` stays out of the Docker image.

### Removed
- `railway.json`.

## [0.24.1] - 2026-10-28

### For forks
- **Nothing to migrate.**

### Changed
- **The check-in's coach question offers "A new coach of your own"** as its last option whenever a voice key is set, and when the coach used last can't speak here, so a listener can start the coach skill's quick coach from a workout request, on the web client and on a computer.

## [0.24.0] - 2026-10-28

A listener on the web client can make a coach of their own: an original voice designed from their description, auditioned on every voice service they have a key for (Fish Audio, ElevenLabs, Gemini, Inworld), and kept in their own account there.

### For forks
- **Nothing to migrate.** Only the web client changed; it needs no new database migration.

### Added
- **The coach skill on the site.** "I want a new coach", "a different voice" and the like bring the coach skill into the chat, as on a computer: the quick coach's one question, the narrative, an audition across every keyed service, then the listener's pick by letter, kept as their coach and named by them. The agent may now run `coaches audition` (one a turn, never `--play`), `keep`, `forget-audition` and `archive`.
- **The coach skill stays for the whole making:** a conversation remembers that a coach is being made, so the quick coach's answer ("Coach Dana") still has the skill, and an audition left open is closed before a workout.
- **Candidates play in the chat,** each as a player labeled "Candidate B, about $0.30 a workout", in letter order, never naming the service.

### Changed
- **An audition is kept between turns** with the listener's files (its narrative, candidates list and each candidate's WAV and MP3) until `forget-audition` closes it, since keeping a candidate sends its WAV to the service a turn later. The chat posts only audio a turn made, so an open audition's candidates aren't posted again.
- A voice design or save (`coaches make`, `audition`, `keep`) gets the build's 10-minute timeout.

## [0.23.0] - 2026-10-28

The web coach makes the whole workout: it records the audio once the listener approves the price, keeps it 24 hours to play or download, and stops on request. New listeners are set up in the chat, and an account can be exported or deleted.

### For forks
- **Nothing in `me/` to migrate.** The web client's database gains its tables on deploy (migrations 007 to 009).

### Added
- **The web coach records the audio.** The build runs in full on the site; each MP3 a turn makes is kept 24 hours, sealed with the listener's data key, and the chat shows it with a player and a download (`GET /api/media/{id}`: byte ranges for Safari, a private browser cache until it expires).
- **Recording waits for the listener's Record button,** with its price: a full build is first only priced (characters and dollars, the voice design included), and approving it reserves those characters from a daily allowance (`HARMONICFITNESS_DAILY_CHARS`, default 60,000) and records within that count.
- **Re-recording pays only for what changed:** recorded clips are kept a week per listener, sealed, and loaded for each recording.
- **Stop.** A Stop button ends a running turn within a few seconds: the model run is cancelled and the engine's processes are killed.
- **First-time setup on the site:** a new listener gets the setup skill's quick start in the chat (keys in Keys, the stock web coach for their service made and heard in the chat, a ten-minute first workout); "finish setting me up" runs the rest.
- **Export and delete:** the Keys drawer downloads every file as a ZIP laid out as `me/`, and deletes the account and everything in it, with the password.

### Changed
- **The check-in may change `health.md`** on the site, with the listener's permission, as on a computer.
- **The chat's steps say what they mean for the listener** ("Checking today's safety limits", "Writing your script", "Recording your workout"), never a command or a file's name; repeated steps show once.

### Removed
- The web client's scoping research and milestone plans (`docs/research/web-client/`) and the 0.15.0 plan (`docs/plans/`).

## [0.22.0] - 2026-10-28

The web coach answers sooner: the worker does the skill's first reads itself, all at once, and fetches the day's feeds in the background.

### For forks
- **Nothing to migrate.** Only the web client changed.

### Changed
- **The check-in arrives in one round trip.** On a conversation's first turn the worker runs step 1 of the workout skill (check, content plan, get coach, the coach's route, coaches list, and the profile, training, health and log files) before the first model request, in parallel, and hands the results to the model with the listener's first message. The model sees the same information as before, without a model request for each read.
- **Feeds run in the background.** On each turn after the first, the worker starts `feeds` as the turn begins (unless today's sheet is there), so the day's research is ready when the script needs it; the model's `run feeds` waits for that run. The coach no longer fetches feeds before the check-in.

## [0.21.0] - 2026-10-28

The web client, stripped back to a chat and Keys: the coach on the site works as Claude Code does on a listener's computer, following the workout skill itself. The engine gains the build checks the web needs (one side only, names the catalog doesn't hold, a character allowance and its price).

### For forks
- **The build's menu check is stricter.** A draft that speaks a one-sided movement with "each side", "switch", the other side's word or "the injured leg" in its segment is refused (exit 1), as is a movement name the catalog doesn't hold (`[unlisted]` in `knowledge/movements.toml`). An existing draft that passed before may need its wording changed; rerun the build and follow what it names.
- **A shipped limit cue changed words:** the groin's off-limits cue is now "No side lunges or wide stances, and no legs spread apart." Clips of the old line render once more.
- **Nothing in `me/` to migrate.**

### Added
- **Live steps in the web chat.** While the coach works, the chat shows a running clock and each step as it happens ("Reading me/profile.md", "Working out today's safe menu", "Checking the script"); the worker logs each tool and its exit code, never what it read.
- **The coach's replies render as Markdown** (tables, lists, bold) in the web chat; the listener's own lines stay plain text.
- **Bring in your folder.** The Keys drawer takes a ZIP of a listener's `me` folder and keeps its files over the starter ones (`POST /api/import`, at most 10 MB zipped, 2 MB a file); key files, audio, caches, logs, backups and git are left out.
- **A build's allowance and its cost.** `build --max-chars N` bounds a web build below the profile's `cloud_max_chars`: the lint stops a script over it (nothing is sent), and the render's own check names the flag when it was the lower bound; a local voice ignores it. `get cost --coach <coach> [--chars N] [--json]` prices a web build (`chars`, `usd`, `ceiling`, and the one-time voice design for a coach still to be made); a local coach, or a web coach with no key here, is exit 64.
- **A one-sided movement keeps to its side in the build.** When today's menu allows a movement on one side only, the build's menu check refuses a sentence that names it with another side's word, and a segment naming it that holds, in any sentence, a both-sides phrase ("each side", "alternating", "both legs", "switch", "other leg"...) any word naming the other side outside a shipped limit cue ("then ten on the left", "next, left", "now the injured leg"), or a turn without one ("change legs", "the other one", "ten a side", "the second leg", "apiece"); a colon or a parenthesis doesn't separate a dose from its name, and a negation doesn't excuse it. The rule moved from the web's plan check into `menu.side_problems`, so the build and the web refuse the same things. `menu.part_of` is public (`_part_of` stays as an alias for this release).
- **Names the catalog doesn't hold are refused.** The catalog's new `[unlisted]` table names real movements it doesn't hold ("pistol squat", "pistols", "forward lunge", "walking lunge", "side lunge", "lateral lunge", a bare "lunges"), singular or plural; a script that says one is refused, since it can't be on a menu, except a bare "lunges" after a declared lunge. The groin's off-limits cue now reads "No side lunges or wide stances, and no legs spread apart.", so its negation covers the name.
- **Web mode's key messages point at the app's Keys.** Under `HARMONICFITNESS_WEB=1` a missing, refused or malformed key says to add it in HarmonicFitness's settings, under Keys, and never mentions `keys init`, `keys open` or `me/.env`; the command line's wording is unchanged.
- **The web client's mode.** With `HARMONICFITNESS_WEB=1` (the web client's worker sets it) the engine has no local voice: a build with no coach named takes the first stock web coach, whose key the listener adds in the app, and a finished MP3 is kept in its workout folder for the app to upload, with no delivery folder asked for (`doctor` reports `web=yes`). Unset, nothing changes. A web coach with no key yet now shows its estimated pace in the brief instead of none.
- **Voice keys in the web app.** A listener enters each web voice service's key once in the app's Keys box; it is stored encrypted per user and never shown again. Only the worker opens the keys, for one job, and hands them to the engine under `services.toml`'s variable names, so the engine reads them instead of `me/.env`.
- **The web client is a chat and Keys.** The coach follows the workout skill itself, with four tools (run a `./harmonicfitness` command, read, write and list files, inside the listener's folder), asking its questions in the chat; the sentence band, check-in panel and plan table are gone. The build runs `--lint-only` for now: the audio comes later.
- **A language-model key in Keys.** Each listener adds their model key in the app's Keys box, stored like a voice key and used only by that job's model client.
- **The deployed version on the page.** The web client shows the engine's version and the deployed commit under the wordmark, on the sign-in page too, and `/healthz` returns it, so a deploy is visible at a glance ("0.20.0 (75da105)"; the commit is Railway's `RAILWAY_GIT_COMMIT_SHA`, baked in at build).

## [0.20.0] - 2026-10-27

sweatcast is now **HarmonicFitness**: the command, the package, the environment variables, the repositories and the web app all take the new name. Nothing about how a workout is built, heard or logged changes, and no context file changes its schema. The release also carries the first slice of the web client.

### For forks
- **The command is `./harmonicfitness`** (it was `./sweatcast`, which is gone: there is no shim). `tools/sweatcast.py` is `tools/harmonicfitness.py`, and Codex's rule file is `.codex/rules/harmonicfitness.rules`. Claude Code's allow rule is `Bash(./harmonicfitness:*)`.
- **Every `SWEATCAST_*` environment variable is `HARMONICFITNESS_*`** (`HARMONICFITNESS_HOME`, `HARMONICFITNESS_PYTHON`, `HARMONICFITNESS_DEVICE`, `HARMONICFITNESS_DEBUG`, `HARMONICFITNESS_<SERVICE>_URL`...). The old names are no longer read: a `SWEATCAST_HOME` left in a shell profile is ignored, so rename it.
- **The web client's `WT_*` variables are `HARMONICFITNESS_*`** (`HARMONICFITNESS_MASTER_KEY`, `HARMONICFITNESS_BASE_URL`, `HARMONICFITNESS_ROLE`, `HARMONICFITNESS_REGISTRATION`, `HARMONICFITNESS_ENGINE_ROOT`, `HARMONICFITNESS_TEST_DATABASE_URL`). Set the new names, with the same values, before deploying this release.
- **The Python package is `harmonicfitness`** and `errors.SweatcastError` is `errors.HarmonicFitnessError`. The local engine's marker is `.venv/.harmonicfitness-extra`: rerun `./harmonicfitness setup`, or rename the old `.venv/.sweatcast-extra` by hand.
- **The repositories are `RNCDev/harmonicfitness`** and, for the maintainer's context, `RNCDev/harmonicfitness-me`. GitHub redirects the old addresses; point a clone at the new one with `git remote set-url origin https://github.com/RNCDev/harmonicfitness.git`.
- **Nothing in `me/` to migrate.** Clip cache keys never held the name, so no clip renders again or is billed again.

### Changed
- New web voices are saved at the service as "harmonicfitness <name>". Voices saved before are still labeled "sweatcast <name>" there and keep working by their ID; the messages that say what to look for at the service name the new label.

### Added
- **The web client, Slice 1** (`web/`, the optional `web` extra; see `web/README.md`): a FastAPI server and a Python worker on Postgres, a React client, an encrypted per-file store for each listener's context, a job queue that runs `./harmonicfitness brief` in a sealed temporary context folder, and a live event stream. Sign-in is a username and password, with open registration behind `HARMONICFITNESS_REGISTRATION=open|closed` (default open). Deployed on Railway from this repository's `main`.

## [0.19.0] - 2026-10-27

The audit's remediation: money spent on web voices is guarded at every step, settings and names are checked where they come in, an engine bug is never mistaken for a draft to fix, and the coaches code is split by job. Workouts, drafts, coaches and the `me/` folder work as before; no context file changes its schema.

### For forks
- **Nothing in `me/` to migrate.** New `builds.jsonl` lines carry `kind` (`"mp3"`, `"failed"`, `"outcome"`); older lines are read by their fields and never rewritten, and older engines still read the new ones. A reader of its own should go through `records.build_records()` or `records.parse()` and branch on `rec["kind"]`.
- **Exit codes that changed, each to the one it should have been:**
  - 64 (the command was wrong) where a value was accepted before: a build name with `: ? * | " < >`, a control character, a trailing dot or space, or a Windows device name (`con`, `nul`...); `brief --save` outside `me/workouts/`; any numeric option of 0 or less (`--minutes`, `--recent`, `--hours`, `--last`, `--idle`; `--seed` and `cache --days` may be 0).
  - 1 (fix the file) where 64 was given before: `brief` or `content` with a damaged `sessions.toml`, `content.toml`, catalog or profile.
  - 1 where a silent default was used before: a malformed `cloud_max_chars` or `words_per_minute`, or a coach whose `kind` is neither local nor web.
  - 70 (an engine bug) where 1 was given before: an unexpected exception during a web render or an audition.
- **Moved:** auditions to `tools/audition.py` (`audition`, `keep_web`, `forget_audition`), making a stock web coach to `tools/coachmake.py` (`make`); `coaches.X` still works for this release, but patch `coachmake.make`, which the build now calls. `render` no longer re-exports the internals of `audio`, `clipcache` and `records`: import them from there. Renamed: `clipcache._cache_write` to `clipcache.write`, `_verdict` to `verdict`.
- **Signatures:** `logsession.log_session` takes keyword fields (`coach=`, `fmt=`, ...), not a parsed command line; `brief.main(argv)`; `cloud.request(..., deadline=)`; `cloud.audio_pcm(..., expect=, content_type=)`; `migrate.coaches_due` may list `("unreadable", coach)` (use `migrate.acting()` for the steps that change something).
- **`keys.BadKey` is an `errors.SweatcastError`** (still exit 4), so `except errors.PROBLEMS` catches it: the readiness check and the brief carry on past a key with a stray character. `keys` no longer imports `cli`; `tests/test_imports.py` fails on any import loop at load time.
- **`--route`** is the flag's name on `build`, `get route` and `coaches measured`; `--engine` still works.

### Fixed
- **The web spending cap can't be misread.** `cloud_max_chars = "5000"` (in quotes) no longer reads silently as the default 30,000: `./sweatcast check` names any single setting it can't use (`context.SCALARS`), and a build stops rather than guess.
- **A paid voice left behind is said on screen.** When the first build with a stock web coach saves its voice at the service but can't write the coach, the terminal names the service and the voice ID; before, only the build log did. A failed or interrupted design shows the log's last lines.
- **A slow web service can't hold a build for many minutes:** each paragraph gets five minutes in all, retries included, and three failures in a row stop the sending; the clips that came back are cached, so a rerun sends only the rest.
- **A reply that isn't audio is refused** (text, a cut-off or unreadable stream, under 0.1 s) instead of being cached, paid for once and replayed in every later build. Each service says what it asked for, and raw sound is accepted only where it was.
- **An empty or torn clip in the cache is rendered again**, and a clip that comes out empty stops the build naming its line. Clips are written atomically and flushed.
- **Ctrl-C during a web render says what was sent** (characters, clips cached, and that a rerun sends only the rest); any interrupted command says "Interrupted.".
- **A build name with a colon is refused on every system** ("Workout 1: Strength" hid the text in a Windows side stream); the build also checks the MP3 lands in its own folder.
- **On Windows, a build no longer fails at its last step** because a player has last time's MP3 open: replacing a file is retried for a moment. The Windows lock retries only on "busy", and its re-entry key ignores case.
- **Key values never print from the command line:** every message `cli.run` prints is scrubbed, a service's answer is scrubbed before it's shortened, and an unreadable `me/.env` still scrubs the environment's keys.
- An unreadable `me/movements.toml` is listed by `./sweatcast check` instead of printing a warning on every command; a coach file `migrate` can't read is named, never skipped silently or crashed on.
- A feed that declares a DOCTYPE or entities is refused unparsed; caption downloads are capped at 5 MB like feeds.

### Changed
- `tools/coaches.py` is the command line only; the list and `--json` are built from one `coaches.listing()`, and the rules for `coaches set` live in `personas.set_setting`.
- Library code reports through the callback it's given, never `print`; the delivery-folder note is `context.delivery_note`.
- Every numeric option is range-checked by one set of types (`cli.positive_int`, `non_negative_int`, `positive_float`, `non_negative_float`), and a test walks every parser to keep it so. `brief` checks its flags before it computes anything.
- A local build with the take check loads the voice model once; each repeated line is read once per build, and less audio is held in memory while the workout is assembled.
- Each build's part of its log ends with `--- end <build_id> <stage> <code>`. The sample, a made voice, audition files and the Codex skill copies are written atomically (`fileio.atomic_copy`, `fileio.replace`), and the `+++` block has one writer (`frontmatter.dump_block`).
- `builds.jsonl` and `told.jsonl` are read by one rule (`fileio.read_jsonl`), which skips a line a crash cut mid-character instead of failing the read.

### Added
- `SWEATCAST_DEBUG=1` prints a reported problem's scrubbed traceback, with what it was raised from.

## [0.18.0] - 2026-10-27

The safety gate can no longer be talked past, voice keys stay on their service's host, a replaced voice file is heard at once, every build leaves a trail to its end, and the middle of the engine is untangled. Workouts, drafts and coaches work as before; no context file changes its schema.

### For forks
- **Nothing in `me/` to migrate.** Things a listener notices once: every local coach's lines render again on the next build (the clip key now includes the voice file), every cached take is heard again once (verdicts now carry the checker's id), and a menu saved by an older brief asks for `brief --save` again (menus are daily anyway).
- **A new exit code, 70:** an unexpected exception (an engine bug) exits 70 with its scrubbed traceback on stderr, where it used to exit 1, the code for "fix the draft". A script that branched on 1 for every failure should treat 70 as "stop and report".
- **`log-session --draft` takes its coach from the build** when `--coach` is left out, refuses a different one, and ends the session line with `| build: <id>`; older lines read as before. `--coach` is still required without `--draft`.
- **Errors:** `personas.UnknownCoach` and `routes.WebCoachUnavailable` are now `errors.UsageError` (exit 64), no longer `SystemExit`; catch them with `except Exception` or `errors.PROBLEMS` (which no longer includes `cli.Usage`). Exit codes live in `errors.py` (`cli` re-exports them).
- **Moved:** `scrub` to `tools/redact.py` (`cloud.scrub` still works); coach choice (`default`, `resolve`, `pick`) to `tools/coachpick.py` (`personas.default`/`resolve` and `routes.pick` re-export it for this release); `doctor.facts`/`hub_dir` to `tools/machine.py`; `web_key` to `cloud`; log-session's logic to `tools/logsession.py`; `equipment_keys`/`about` to `catalog`. `context` no longer re-exports the health, store and session-log names: import them from `health`, `store`, `sessionlog`. Renamed public: `coverage.days_ago`, `personas.load_all`, `catalog.spoken_fault`.
- **Failure summaries moved to stderr** (a build's menu, lint, drift and unmeasured-coach lines; backup's refusals). The reports themselves stay on stdout.
- **A web service URL override** (`SWEATCAST_<SERVICE>_URL`) counts only for `https://` or `http://` to localhost.

### Fixed
- **The menu gate checks the menu itself.** `menu.validate` checks `menu.json`'s shape (a damaged menu is an issue, never a traceback), and a strict build re-runs the safety screen from the menu's request against today's `health.md`, profile and catalog, refusing any movement (or side) it doesn't allow: a movement added to the menu by hand no longer passes. The request can tighten health.md's limits, never loosen them. A missing `health.md` is named as such.
- **Voice keys never follow a redirect** to another host; feeds re-check http/https on every redirect hop. Voice IDs are URL-encoded and must look like one a service gives.
- **A local coach's clip cache key includes its voice file** (`pocket.safetensors`), so a remade voice is heard, not the old one's clips; the stock coaches' `pace.json` moved to the new keys (`tools/coachmaker/rekey_pace.py`).
- **Take verdicts carry the checker's id** (`verify.checker_id`), so a stricter checker hears cached lines again.
- `coaches forget-audition` and `keep` resolve an audition only inside the auditions folder (a folder elsewhere is never deleted); `candidates.json` is checked.
- Two builds can't design and pay for the same pending web coach (`coaches.make` holds a lock); a Gemini voice left behind after a failure is named.
- A local render that stops midway releases the model and keeps the pace it measured; a failed delivery records why (`couldn't copy to …: No space left on device`).
- Every ffmpeg call has a timeout (the final encode's grows with the audio), so a hung ffmpeg can't hold the render lock forever.

### Added
- **Every full build leaves one outcome line** in `builds.jsonl`: `stopped` with its stage (coach, pace, lint, menu, design, render, drift, web-copy, deliver), `measured` for the smoke test, or `delivered`. The render log now also holds the engine's own progress and, for a crash, its traceback; the build record has per-stage `timings`.
- `--json` on `coaches list`, `content plan`, `coverage` and `get`.
- `./sweatcast cache prune --logs-older DAYS` removes old render logs (never `builds.jsonl` or `told.jsonl`).
- `services.toml` is validated when read; `fileio.read_json` names a damaged JSON file.

### Changed
- `build.py` is split: `run_build(BuildOptions)` with `resolve_voice`, `gate`, `render_and_deliver` and a pure `delivery_plan`; `main` only parses.
- `tools/ffmpeg.py`'s `run` and `to_mp3` are the one way to run ffmpeg.
- The voice a build speaks with is built as a `LocalVoice` or `WebVoice` (`tools/voice.py`), passed on as today's dict.
- Import cycles cut from six to four, each with its reason; `tests/test_imports.py` keeps new ones out and pins the voice dicts and cache keys. Only command modules import `cli`, and no tool copies a path constant at import (both checked).
- One heading rule (`frontmatter.heading_index`), one movement key (`catalog.key`), one `--today` parser (`cli.today_arg`); `cli.py` states the `--date`/`--today` rule and a test holds every parser to it.
- The take check's clipping count and clip leveling use numpy.

## [0.17.0] - 2026-10-27

The engine, audited and reworked from the inside: the listener's records survive a crash or two writers at once, a hand-edited setting can no longer stop every command or be misread, errors are typed and reach stderr, the largest modules are split by job, and a build can be followed from its log to its delivery. Workouts, drafts, coaches, commands and exit codes work as before; briefs and exports come out byte-identical.

### For forks
- **Nearly nothing to migrate:** no context file changes its schema. `./sweatcast migrate` (which setup runs) adds `*.lock` to a `me/.gitignore` from before 0.5.4 that lacks it, so the new lock files beside `log.md`, `told.jsonl` and `builds.jsonl` never go into a backup.
- **Library code no longer raises `SystemExit`.** A fork's own code that called an engine function and caught `SystemExit` should catch `errors.PROBLEMS` (the typed errors and `cli.Usage`) or the kind it means (`errors.ContextError`, `CoachError`, `RenderStopped`...). Commands, and the exit codes the skills branch on, are unchanged.
- **Moved, still importable from where they were:** the front matter, the store, the health file and the session log from `context` (`frontmatter.py`, `store.py`, `health.py`, `sessionlog.py`); the PCM work, the clip cache and the build records from `render` (`audio.py`, `clipcache.py`, `records.py`). Both modules re-export every moved name.
- **Some errors moved from stdout to stderr** (a build stopped by a lost cue, the web cost ceiling, a web service's refusal, a missing profile or coach). A script that read them from stdout reads stderr.
- **`builds.jsonl` gains outcome lines** (`"event"`); a reader of its own that counts MP3s should skip them, as `records.is_mp3` does.

### Fixed
- **A crash mid-write no longer loses the next record.** `builds.jsonl` and `told.jsonl` are appended through `fileio.append_jsonl`: under the file's lock, flushed to disk, and a last line a crash left without its newline is sealed first, so the reader skips only that fragment (before, the next record was glued onto it and both were lost, and `log-session` could then refuse a session whose MP3 existed).
- **Two writers at once can't lose or double a record.** `log-session` holds `me/log.md`'s lock across its duplicate check and the write; `content log` holds `told.jsonl`'s across its "told once" check and the append; `migrate` holds it while it rewrites the file. The lock (`locks.file_lock`, the pace file's lock moved up) is re-entrant within a thread.
- **A hand-edited `me/movements.toml` can't stop every command.** An entry with no id, a list or table field of the wrong type, or a count that isn't a number is left out and named by `./sweatcast check` (before, `brief`, `build`, `movements` and `check` itself stopped with a traceback). A single `[movement]` table reads as one movement.
- **Every engine write is atomic:** the menu, the brief, the feeds sheet and the YouTube sheets now go through `fileio.atomic_write` (a test keeps it so); the pace file's hand-rolled copy uses it too.
- **A rate limit isn't a used-up quota.** A web service's 429 that names no wait is retried with backoff, even when its body says "quota"; only one that outlasts every try stops the build as the quota (exit 4).
- **The web player's links** survive a `#` or `?` in a workout's name (URL-encoded).
- The characters-sent count of a failed web render is exact (the workers' counter has a lock); the TLS context is built once per process.

- **A setting in the wrong shape is read as meant, and `check` says so.** A bare string where a list belongs (`likes = "goblet squat"`, `aliases = "Maya"`, a kit's `equipment = "dumbbells"`) is one item, never its letters (before, every letter became a like, or an alias, so a lookup for "a" found that coach); a single `[kits]`, `[feeds]` or `[interests]` table is one row (before, no kits at all). `./sweatcast check` notes each one and how to write it. `[[limits]]` stays strict: a malformed row still stops the brief.

### Added
- **A build can be followed end to end.** Each build has a `build_id`, in its log's header line, its record, a failed web render's line, and a new outcome line in `builds.jsonl`: `"event": "stopped"` (the stage, lint, menu or render, and why) when a full build stops, or `"delivered"` (where the MP3 went). Before, a local build that stopped on a dropped cue, the lint or the menu left no trace, and the delivery was only in the MP3's own `.build.json`. `log-session` and `get web-builds` skip the outcome lines, so they count as before.
- **`build --verbose`** leaves the engines' loading and rendering chatter on the terminal (it still goes in the log's header line).
- **A model that won't load says why:** the network's advice only when it was the network; otherwise out of memory, or the error by name (before, every failure said "check the network"). The take checker's load is caught the same way.
- Past 2 GB of clips, a build mentions `./sweatcast cache prune` (the cache is still never pruned on its own: a web coach's clips are paid for, and a render running ahead may be using them).

### Changed
- A build log past 1 MB starts over, its older lines kept once as `<name>.log.1`; a failure shows the last lines from its end instead of reading the whole log.
- **Errors are typed, and the engine never exits from library code.** `tools/errors.py` holds `SweatcastError` (exit 1 unless it says otherwise) and its kinds: `ContextError`, `LogRefused`, `CoachError`, `RouteUnavailable`, `EngineError`, `DraftError`, `RenderStopped`, `MigrateError`. The hundred-odd `raise SystemExit(...)` in the tools are now these, and the thirty-odd places that caught `SystemExit` to carry on catch the kind they mean, or `errors.PROBLEMS` (these and `cli.Usage`), so a real exit is never swallowed. Exit codes are unchanged; `tests/test_contract.py` pins them and keeps `SystemExit` out of the engine.
- **Errors go to stderr.** A build stopped by a cue lost in every take, the web cost ceiling, an over-long paragraph for a service, a web service's refusal, a missing profile or no coach now says so on stderr, through `cli.run`, instead of printing to stdout and exiting from inside the render.
- **The large modules are split by job, behind the names they had.** `context.py` keeps the profile, coach files and the command line; the front matter, the file store and its schema, the health file and the session log are `frontmatter.py`, `store.py`, `health.py` and `sessionlog.py`. `render.py` keeps the orchestration and the encode; the PCM work, the clip cache and `builds.jsonl` (its writers and `log-session`'s readers together) are `audio.py`, `clipcache.py` and `records.py`. Both re-export every moved name, so no caller changes; the moves are verbatim, and briefs, exports and both render routes come out as before.
- **One contract for the web voice services.** `cloud.service_module(name)` is the one lookup; `tools/services/__init__.py` states the contract (`speaker`, `design`, `save`, `delete`, in one argument order, checked by a test) and two optional flags, `STORES_DRAFTS` (Gemini) and `DESIGN_NOTE` (ElevenLabs), which replace the names `coaches.py` hard-coded. It also reads `knowledge/services.toml`, so `keys.py` no longer imports `cloud.py` and that import cycle is gone.
- **Shared helpers instead of copies:** one WAV writer (`tools/wav.py`, used by the engine and the maintainer's coach tools); `frontmatter.wrap` for every settings block `migrate` writes (it refuses one that doesn't parse); and one apostrophe folding (`catalog.fold`) for the menu scan, the name matcher and the take check, so "farmer’s", "farmer‘s" and "farmerʼs" read alike everywhere.
- **One reading of each setting.** `context.str_list` and `table_list` read the list settings for every tool, and `shape_problems` reports what they forgave; a kit's weights are read once (`kit_weight_table`) for both the brief and `check`, which used to keep its own copy of the rules.
- **The catalog is loaded once per command** (`catalog.default()`, reloaded when either catalog file changes), and `resolve` looks names up in an index instead of scanning every name and alias: `log-session` parsed the catalog four or five times and resolved every movement of every past session by a scan. A test holds the index to the scan's answers for every name in the catalog. The brief's menus are unchanged.
- A feed item's link goes into the research sheet only when it's a plain http(s) address.
- Stale names: a persona file's comments name Pocket for a local coach and cover Gemini and Inworld; docs say `me/coaches/`; `doctor.model_present` (unused) is gone; `locks.py` no longer claims the maintainer's coach tools take the render lock.
- `tests/test_contract.py` pins the command line's exit codes (help 0; a mistyped command or option 64 on every command); `tests/test_integrity.py` covers the above.

## [0.16.0] - 2026-10-27

Pocket TTS is settled as the local voice, so the research that chose it leaves the engine: the audio bench, its results and the voice research note. Nothing a workout uses changes.

**Version numbers restart at 0.16.0.** This release was first tagged 16.0.0; sweatcast is pre-1.0 in fact, so every release is renumbered in Semantic Versioning's 0.x form: old major X is now 0.X, and its releases count up as patches in order. The tags and GitHub releases were recreated under the new numbers on the same commits (each tagged commit's own `VERSION` file still shows the number it shipped with), and every version this changelog, the docs and the tools mention uses the new numbers.

| Old | New | Old | New | Old | New |
|---|---|---|---|---|---|
| 0.1.0–0.6.0 | 0.0.1–0.0.6 | 6.0.0, 6.1.0, 6.2.0 | 0.6.0, 0.6.1, 0.6.2 | 10.0.0–10.4.0 | 0.10.0–0.10.4 |
| 1.0.0, 1.1.0 | 0.1.0, 0.1.1 | 7.0.0, 7.1.0, 7.2.0 | 0.7.0, 0.7.1, 0.7.2 | 11.0.0, 11.0.1 | 0.11.0, 0.11.1 |
| 2.0.0 | 0.2.0 | 8.0.0, 8.0.1, 8.1.0 | 0.8.0, 0.8.1, 0.8.2 | 12.0.0, 13.0.0 | 0.12.0, 0.13.0 |
| 3.0.0, 3.0.1, 3.1.0 | 0.3.0, 0.3.1, 0.3.2 | 9.0.0, 9.1.0, 9.1.1, 9.1.2 | 0.9.0, 0.9.1, 0.9.2, 0.9.3 | 14.0.0, 14.1.0, 14.2.0 | 0.14.0, 0.14.1, 0.14.2 |
| 4.0.0 | 0.4.0 | 5.0.0–5.4.0 | 0.5.0–0.5.4 | 15.0.0, 16.0.0 | 0.15.0, 0.16.0 |

### For forks
- **Tags changed names.** `git fetch --tags --prune-tags --force` drops the old `v1.0.0`…`v16.0.0` tags and fetches the new ones. A checkout or script pinned to an old tag uses the new name from the table (`v12.0.0` is `v0.12.0`, which is where `./sweatcast migrate` sends a folder older than 0.9). The old `v0.3.0`…`v0.6.0` tags are now `v0.0.3`…`v0.0.6`, and the names `v0.3.0`…`v0.6.0` belong to old 3.0.0…6.0.0.
- **From here,** a 0.X.0 release may break something and says what to do here; a 0.x.Y release doesn't.
- **`./sweatcast bench` is gone,** with `tools/bench.py`, `tools/bench_worker.py`, `tests/test_bench.py` and `docs/audio-bench/` (the script, the 2026-10-26 results and their listening files). CLAUDE.md no longer has "run the MAC/PC audio test harness". Git history keeps all of it: `git checkout v0.15.0 -- tools/bench.py tools/bench_worker.py docs/audio-bench` brings it back.
- **`knowledge/research/2026-10-25-local-voices.md` is gone;** `knowledge/voices.md` keeps what it decided.
- **The maintainer's coach tools** (`tools/coachmaker/`) now run in the engine's own environment through `common.py` (Pocket, untrimmed, and the take checker's recognizer), not the bench's throwaway ones. `qa.py` and `embed_worker.py` are gone; the ear approvals and every build's take check cover what they measured. `export_pocket.py` loads the gated Pocket model in `.venv` (a Hugging Face login with its terms accepted, as before).
- **Disk:** a computer that ran the bench can delete `.cache/bench/` and `.cache/uv-bench/`; `./sweatcast models` names the models nothing uses.

## [0.15.0] - 2026-10-27

Ten local coaches ship with sweatcast, all on one local engine, Pocket TTS, on every computer. Each was designed once from a description, heard and approved by ear, and ships with its voice file, recorded counts and cues, a measured pace and a 45-second sample to choose by ear. Countdowns play those recorded numbers one second apart instead of a voice rushing through them. Local coaches are now chosen, not made: a voice of your own is a web coach.

### For forks
- **Run `./sweatcast migrate`** (setup runs it). `me/personas/` becomes `me/coaches/`. A local coach of your own moves to `me/coaches/.archive/`, since only the ten stock local coaches render now; old log lines still find it by name. An unmade copy of a stock web coach (Reed, Ellis, Nolan, Owen, still `pending = "design"`) goes to the backup, since the engine ships them now; a made one stays in `me/coaches/` and is used over the stock copy. `me/.gitignore`'s `personas/` rules become `coaches/` rules. No context file changes its schema.
- **The local engine is Pocket TTS on PyTorch everywhere**, the extras `cpu` (an Apple Silicon Mac, or a PC's processor) and `cuda`. MLX, Chatterbox Turbo, Qwen3-TTS and the local voice designer are gone from the engine. A `.venv/.sweatcast-extra` of `mlx` becomes `cpu`; rerun `./sweatcast setup`, which downloads Pocket's public model (about 0.6 GB) and the take checker (2.5 GB, now the ONNX Parakeet on every computer, so a PC's takes are checked too). No Hugging Face login is needed. The old models stay in `models/` until you delete them: `./sweatcast models` lists them with their sizes (about 30 GB on a Mac that ran everything). An Intel Mac has no local voices any more (PyTorch has no build for it).
- **Stock coaches live in the engine, in `coaches/`**, not in the template. This reverses 0.9.x's move of Coach Andy into `me.example/`: ten coaches with their voice files are public, versioned assets a release should be able to improve for everyone, and about 160 MB doesn't belong in each listener's private backup. The four stock web coaches moved there too. `personas.all()` merges `coaches/` with `me/coaches/`, yours winning on a name clash.
- **Removed commands:** `coaches design`, the local `coaches keep` (a take or a clip), `coaches set <coach> local.engine`, `coaches download --all` and `setup --all`. `coaches keep <audition>/<letter>` for web coaches is unchanged.
- **Countdowns are written as `[count 5 go]`.** With a coach that has recorded counts the lint refuses one written in words (three or more number words counting down); a coach without (a web coach) says the marker's count in words. With any coach, one word alone between markers ("Hold.") is refused too, since a local voice garbles it often; the message points to `[cue …]` where it's a cue. The smoke test changed to match; a fork's own drafts need the same change. The brief's new Counts line says how the coach counts.

### Added
- **The ten stock local coaches** (`coaches/coach-<name>-local/`): Andy, Marcus, Theo, Sam and Callum; Maya, Claire, Rosa, Helen and Kate. `coaches/roster.toml` holds each description and how it talks, and how each was made (designer, model revision, seed).
- **`[count N cue]` and `[cue x]`** in drafts (`tools/counts.py`): a coach's recorded five, four, three, two, one, a second apart, then go, rest, switch, switch sides, stop or hold; or one cue alone. The lint times them exactly from the clips; the render lays them on the beat; the transcript says them in words. A web coach says them in words.
- **Choosing a coach by ear:** setup's quick start and the coach skill's "switch coach" offer the ten by style, with their samples.
- **Maintainer tools** (`tools/coachmaker/`, not listener commands): `design.py` (Qwen3-TTS VoiceDesign through mlx-audio, in its own environment), `pick.py`, `export_pocket.py` (the gated Pocket model makes each `pocket.safetensors`), `qa.py`, `cues.py`, `sample.py` and `persona.py`.
- **`./sweatcast models`** lists the models older versions downloaded that nothing uses now.

### Changed
- **The take check runs on every computer** with Parakeet TDT 0.6B v3 through ONNX on the processor.
- **The engine refuses Pocket's gated cloning model** (`engines.public_only`), so a Hugging Face login never changes a coach's voice.
- **A stock local coach ships measured** (its pace from its sample), so no smoke test before a first workout; this computer's measurements go to the shared `me/workouts/.audio-cache/voice-pace.json`, so `me/coaches/` holds only your own coaches.
- **The audio bench** keeps cloning Andy's old clip, now `docs/audio-bench/voice/`, so runs stay comparable.

### Notes
- **Why Pocket alone:** in a blind test on 2026-10-26 Pocket was preferred over Chatterbox Turbo for six coaches, Turbo for three, one even; on the audio bench it never dropped a cue word in 176 takes and renders two to six times faster, in a third of the memory.
- **Not yet tried by hand:** a real build on the PC (its processor and its NVIDIA card), and the recognizer's speed on a PC's processor.

## [0.14.2] - 2026-10-26

The audio bench: every candidate local voice model reads the same five-minute script on a Mac and on a PC, measured and scored the same way, so the next local voice can be chosen on evidence. Nothing a workout uses changes.

### Added
- **`./sweatcast bench`** (`tools/bench.py`, `tools/bench_worker.py`, `docs/audio-bench/`):
  - **The candidates:** Chatterbox Turbo, Qwen3-TTS 1.7B, Lure 0.6B, Ming-3.0-tts 0.5B and Pocket TTS.
  - **The script:** `docs/audio-bench/script.toml`, 44 lines with a kind each.
  - **Where each model runs:**
    - on a Mac, through mlx-audio 0.6.1 (Pocket TTS on the processor);
    - on a PC, on the NVIDIA card, then the small ones on the processor;
    - each in its own throwaway uv environment, pinned to one model revision.
  - **The voice:** every model clones Coach Andy.
  - **Scoring:** one recognizer for both computers (Parakeet TDT 0.6B v3 through ONNX) and `verify.judge`.
  - **Results:** `docs/audio-bench/results/<date>-<mac|pc>/` holds `run.json`, `takes.jsonl`, `summary.md` and a listening MP3 per model.
  - `--quick` checks that every model installs and speaks; `--models` and `--seeds` narrow a run.
- **CLAUDE.md:** "run the MAC audio test harness" and "run the PC audio test harness" run the bench on that computer, then commit and push its results.
- Tests: `tests/test_bench.py`.

### Notes
- **Pocket TTS's voice-cloning weights are gated on Hugging Face.** Each computer needs its terms accepted and `uvx hf auth login` once; without that, the bench records it as gated.
- **Tried on an M5 Mac with `--quick`:**
  - Turbo, Qwen3, Lure and Ming each spoke three lines with no word errors.
  - The PC's PyTorch setups for Turbo and Lure ran on the Mac's processor.
  - Ming on CUDA and Pocket TTS are untried until the PC run.

## [0.14.1] - 2026-10-25

Every local take is now heard before it ships. A speech recognizer checks each clip against its line, renders a take that drops a cue word or breaks down again with the next seed, and stops the build only when four takes in a row lose the same cue. Clips are leveled to one speech level and lightly compressed before the loudness pass. Countdowns lose their ellipses, which made Chatterbox Turbo drop the words after them.

### For forks
- **A Mac downloads 2.5 GB more:** Parakeet TDT 0.6B v3 (`voices.CHECK_MODEL`, pinned), fetched with the coach's model by `./sweatcast setup` or `coaches download`, else on the first build. The readiness check now wants 9 GB free, up from 6.
- **The lint refuses an ellipsis** ("..." or "…") in spoken text. A draft with one fails until it uses commas or periods; `knowledge/tts-rules.md` and the smoke test changed to match. A customized `tts-rules.md` that teaches "Three... two... one..." needs the same change.
- **Exit 1 has a new cause:** a line whose cue word (go, rest, switch, stop, left, right, a count) the voice dropped in every take. The workout skill says to reword it; run `./sweatcast harness sync` after merging the skill.
- **The clip cache gains `<hash>.check.json` verdicts** beside the clips. Clips cached before this release are heard once on their next build, and only failed ones render again.

### Added
- **The take check** (`tools/verify.py`, `render.check_takes`, `engines.listener`):
  - Each new local clip is transcribed and aligned with its line. Digits are read as words, and a compound heard split or joined counts as said.
  - The audio itself is checked for a runaway or cut-off take against the coach's pace, a silence over a second and a half inside a clip, and clipping.
  - A take passes with every cue word said, no audio problem, and at most one word in twenty off. Otherwise the next seeds are tried, up to four takes, and the best is cached under the line's own key, so builds stay repeatable.
  - An unclear line keeps its best take and is listed; a line still missing a cue stops the build and names what was heard.
  - The build record says what was checked (`check`).
  - `./sweatcast build --no-check` skips the check. Web coaches aren't checked (each take is billed), nor is PyTorch on Windows or Linux yet.
- Tests: `tests/test_verify.py`.

### Changed
- **Clip leveling:** each clip's speech is brought to -24 dBFS (at most 12 dB either way, peaks under -1 dBFS) before assembly. Measured takes sat up to 4 dB apart, which the whole-file loudness pass couldn't even out.
- **A gentle compressor** (2.5:1 above -20 dBFS) runs ahead of both loudness passes, so quiet syllables stay audible over gym noise. The smoke test now measures a loudness range of 4.5 LU.
- **Countdowns use commas or periods.** On Chatterbox Turbo, "Three... two... one... and rest." lost "and rest" in three takes of five (seed 42, the default, among them); with commas or periods, nothing was lost in ten takes.
- `cache prune` removes a clip's verdict with it.

## [0.14.0] - 2026-10-25

A second review of the harness, after 0.13.0. The safety gate closes the holes that let an unsafe movement reach the MP3; nothing is paid for before the draft passes its checks, and nothing half-written is left in the delivery folder; the session log takes its facts from the menu and the build instead of retyping them; and two commands, a pantry fallback and the copies of the service list are gone.

### For forks
- **Commands gone:** `./sweatcast lint` (use `./sweatcast build <draft> "<name>" --lint-only`) and `./sweatcast render` (use `./sweatcast build`); both exit 64 naming the replacement. With them go lint without a coach and `--force`, `--strict`, `--wpm`, `--min-fill`, `--max-fill`, `--word-tolerance`, `--require-menu` and `--out`; also `content pantry` (use `content reserve`) and `coaches design --designer`.
- **Run `./sweatcast migrate`** once: it moves `me/workouts/research/pantry/` into `reserve/` (never overwriting; a sheet already in the reserve keeps its place and the pantry's copy goes to the backup unless the two are identical) and rewrites `told.jsonl`'s `pantry` keys. The tools no longer read the old name.
- **`log-session --draft`** now takes the date, length and kit from the draft's menu (a typed `--date`, `--minutes` or `--kit` that disagrees is refused; a session built with `brief --equipment` logs as `custom: <ids>`), needs a build record for that draft, requires `--format`, refuses a second line for the same date and movements, and writes `--loads` and `--rpe` names as the catalog's (a name that isn't one of the session's movements is refused). A customized workout skill's step 7 needs merging.
- **`health.md`:** an `Avoid:` line takes ids, flags (any case) or movement names, and an unknown word now stops the screen, as `--avoid` did; a `[[limits]]` row with an unknown key (`flag` for `flags`) stops it too; `check` notes an injury in the prose with no row. Run `./sweatcast check` after upgrading.
- **Drafts:** every one-word alias is scanned except a short list of everyday coaching words (`menu.EVERYDAY`), so "pushups" or "RDLs" now count; a "no" or "not" excuses a mention only right before it, with only small filler words between ("no rest between jumping jacks" counts). A draft that passed before may now name a movement to reword or declare.
- **Services:** `knowledge/services.toml` is the one list; a fork's own service section needs `key_var`, `key_page` and `candidates`. Skills that grepped `builds.jsonl` for a first web build use `./sweatcast get web-builds`; run `./sweatcast harness sync` after merging a skill.
- **Removed names:** `render.main`, `render.ffmpeg_exe` (use `ffmpeg.exe()`), `tts_build.main`, `tts_build.menu_check`, `personas.last_coach` (use `default`), `personas.WEB_SERVICES`, `context.ROUTE_NAMES`, `context.delivery`, `coaches.archive`, `coaches.last_line`, `coaches.DESIGNERS`, `paths.OLD_PANTRY`, `content.folders`, `content.used_slug`, `reserve(folders=)`. `render.run` and `build_record` now require `draft_path` and `draft_sha256`.

### Added
- **Jumping and sprint moves in the catalog:** burpee, mountain climber, jump squat, tuck jump, jump lunge and skater hop as full movements (impact-flagged, so they reach the menu only where it is safe), and box jump, broad jump, jump rope, running sprint and clap push-up as drafts (never on a menu, but named in a script they stop the build). Before, "twenty burpees" passed the scan for a delicate knee.
- **`./sweatcast get web-builds`:** how many web renders this computer has sent, for the skills' first-web-build notice.
- **`knowledge/research/`:** the evidence behind the knowledge files (training, biomechanics, exercises, equipment), one dated note per question, with an index of what each feeds; the session-structure research moved here from `docs/research/`.
- **A `failed` line in `builds.jsonl`** when a web render sent text and then failed, with the characters sent and the estimated cost.
- Tests: `tests/test_safety.py` (the scan, limits and Avoid lines), `tests/test_log.py` (the session and content log), and tests for every fix below, each failing before it.

### Changed
- **Off-limits rules out impact work, as delicate does.** Before, an off-limits neck, wrist, rib or groin kept jumping jacks, high knees and the treadmill run that a delicate one removed.
- **A pending web coach is designed only after the lint and the menu gate pass**, at its estimated pace; before, a draft that failed its checks had already paid for a voice.
- **The content log** checks each item's category against the ones the plan rotates for its slot, and refuses a reserve slug already told.
- **Backup asks GitHub on every push** whether the remote is private; a remembered answer is used only when GitHub can't say. Pushes run with `ssh -o BatchMode=yes` (unless you set `GIT_SSH_COMMAND`) and give up after five minutes.
- **The workout skill** names a workout's stem one way (`<date>-<goal>-<minutes>`, with `-2` when the folder exists), lints once, and logs with fewer flags; `script.md` points to `tts-rules.md` for paragraph length, names and box breathing instead of repeating them (its `[pause]` limit had disagreed).
- **Simpler code:** the service list in one place, `encode` reusing the render's preflight, and dead constants, wrappers and one-option abstractions removed (about 130 fewer lines in `tools/`).

### Fixed
- **`content plan` and `content reserve` crashed** (0.13.0): a parameter named `folders` hid the function of that name, so the workout skill's filler step failed every session.
- **A brought clip** in M4A, WebM, AIFF or another format was read as raw sound and saved as noise; every clip that isn't a 16-bit WAV now goes through ffmpeg.
- **A `@@ 0` segment** is refused when the draft is read; before, it crashed the render after every clip was rendered (and billed).
- **An unreadable answer from a voice service** (not JSON, or audio that isn't base64) and a dropped connection are service errors with their exit codes, not tracebacks; a dropped connection is retried for speech and never for a design or a save. Keeping an audition candidate marks it before the save is sent, so a voice saved at the service is never lost track of.
- **Delivery, encoding and the web copy are atomic:** the copy to `deliver_to` and ffmpeg's output are written beside the target and renamed, a failed one removed; an ffmpeg failure prints the end of its error. Rebuilding a web copy removes its old parts, and a timeout is a message.
- **Stopping a web render** (Ctrl-C or a failure) stops the retries at once instead of waiting out billed attempts.
- **`coaches measured`** answers 0 for a web coach, pending or made (it needs no smoke test); **`--tolerance`** accepts only a finite value from 0 to 0.5.
- **The profile split and the `.gitignore` update in `migrate`** write atomically.

### Removed
- `docs/superpowers/` and `docs/plans/` (shipped plans and specs; in the history), and `docs/eval/skeletons.sh` (the retired composer's baseline).

## [0.13.0] - 2026-10-25

A review of the whole harness, hardened where a check could be skipped and simplified where the same rule lived in several places. The build runs in one process; the menu is today's or the build stops; a key can't leak into a message; the tools exit with the documented codes from every entry point; and the code for sweatcast 0.8 and earlier is gone.

### For forks
- **Run `./sweatcast migrate`** (or `./sweatcast setup`, which runs it) from a `me/` at sweatcast 0.9 or later. A folder from sweatcast 0.8 or earlier (context schema 3 or below) is no longer migrated here: check out `v0.12.0`, run `./sweatcast migrate` there, then come back and run it again; the tool says so.
- **Gone:** `--voice` (use `--coach`) on build, render, lint, brief and log-session; `./sweatcast voices` (use `coaches`); `./sweatcast get default-voice` and `get voices` (use `get coach` and `coaches`); the sweatcast 0.8 voice import and `migrate --name`; the profile template's `## Narrator` section (how a coach talks lives in `persona.md`). `./sweatcast check` is its own tool (`tools/check.py`); `context.py check` is no more.
- **The menu is today's.** `./sweatcast brief --save` now records the day and a hash of `me/health.md` in the menu, and a build (or `./sweatcast render`) stops on a menu from another day or from before `health.md` changed; `--lint-only` warns. Rerun the brief with `--save` and build again. A menu saved by 0.12.x has no hash, so the first build after upgrading asks for a fresh brief. `./sweatcast render` and `./sweatcast lint` now hold a draft to its menu as `build` does; only `knowledge/smoke-test.draft.txt` itself builds without one (a copy of it elsewhere doesn't).
- **Drafts:** the text scan now reads one-word movement names (deadlift, thruster, woodchop, clamshell, inchworm, elliptical), spaced plurals ("push ups", "step ups"), and a shortened name that is itself another movement ("push-ups" after a declared wall push-up, "shadow boxing" after a declared seated shadow boxing); a "no" or "not" excuses a mention only in its own clause. A draft that passed before may now name a movement to reword or declare.
- **`log-session`** refuses a coach that doesn't exist (archived ones still log), a kit that isn't one of the profile's or a preset, a format that isn't a `sessions.toml` method, and any line break in a field. **`content log`** accepts the slot as the plan names it ("deep dive") and refuses a reserve slug with no sheet.
- **The template** (`me.example/`): `health.md`'s clinician line is `- Rule: [...]`, `content.md`'s "Never bring up" takes a hint (write "nothing" for none), an empty `- Label:` line is noted as unfilled in every file (a note, so a 0.12.x folder's empty lines don't fail `check`); `knowledge/sessions.toml` drops the retired composer's `blocks`, `min_slots` and `fixed` keys (a fork's copy keeps working; the loader ignores them).
- A customized workout skill needs merging: the brief and the lint take `--coach`, the "Would open up" rerun uses `brief --add <item>`, and steps 6 and 7 explain a stale menu and a malformed `--item`. Run `./sweatcast harness sync` after.

### Added
- **`brief --add <ids>`:** equipment on hand today, added to the kit, so the kit's weights still print (in place of rerunning with `--equipment`).
- **`./sweatcast backup --unverified`:** pushes when GitHub won't say whether the remote is private (after you checked); without it, such a push is refused, as a public one is.
- **`tools/check.py`**, `tools/fileio.py` (one atomic writer for every record, menu and context file), `tools/common.sh` (what the shell scripts share), `tests/helpers.py` (test isolation: every path redirected to a temporary home; a fixture draft given its menu).
- **Tests** for every bypass and gap this review closed: the render command needs a menu, the smoke test is known by its place, a stale menu, a changed health file, the scan cases, a key with a stray character, the hook's path list, backup's refusals, a long `Retry-After`, an unclosed `+++` block, one bad coach file, `--no-web` in a cloud session, unknown build flags, `cache prune` under the lock.

### Changed
- **One build process.** `./sweatcast build` parses its flags with argparse (an unknown flag exits 64 before anything runs or costs money), resolves the coach and route once, reads the draft once, and runs the lint, the menu gate and the render on that same text, so nothing can slip in between the lint and the render. The render's native chatter is logged by pointing the standard error descriptor at `me/workouts/.logs/<name>.log`, which is appended to with a dated line. `render.run`, `render.clips` and `render.follow` are what it calls; `./sweatcast render` is a thin wrapper that enforces the same menu rule. In a cloud session, `--no-web` now keeps the MP3 instead of deleting it.
- **One exit-code mapper:** `cli.run` wraps every tool's `main`; an unknown coach, a missing draft, a web coach with no key here and a bad `--engine` exit 64 from every command (before, 1 or 64 depending on which tool caught it); a service's refusal exits 4 everywhere; `screen.Unfit` exits 1.
- **One place each** for the service names (`cloud.service_name`), the render list (`context.render_preferences`), coach matching and folder listing (`personas.find`, `personas.persona_dirs`), the smoke test (`draft.is_smoke`), the build record's path (`workouts.record_path`), float-to-PCM, the version lookup, and movement-name matching (`catalog.resolve`: side words, plurals, hyphen or space). The lint predicts no chime under `--no-chime`, computes each segment's paragraphs once, and uses the render's rule for a held segment.
- **The shell scripts** share `tools/common.sh`; setup reads the render list through `./sweatcast get routes` instead of `sed` over TOML, keeps a `core.hooksPath` it didn't set, and matches `.env` literally.
- **`knowledge/sessions.toml`** carries only what the writer sees; the brief prints each method's work and its own rest (a circuit's rest between rounds).
- **`./sweatcast movements`** defaults to the profile's level.
- **Research paths** (`feeds`, `youtube`, `content`) are read at call time, so a redirected home redirects them too.

### Fixed
- **Keys:** a key is stripped of the whitespace around it, one holding a line break, a space or a symbol is refused by name (never shown) where it would be used, and counts as "not set" to the coach list, the default coach and the readiness check (so one bad key for a service you don't use stops nothing else; `./sweatcast keys` names it), an inline `# comment` isn't part of it, and every message the engine prints is scrubbed of key values. Before, a key with a stray line ending in the environment made the HTTP client raise an error whose text held the whole key, which the render and the audition printed.
- **The pre-push hook** now covers a renamed context folder (`me.real/`), the old top-level layout's files, `.env`, `personas/` and `voices/`, and spares only `me.example/`; its pattern has a test with must-match and must-not-match lists.
- **Backup** refuses any file named like a key file, not only `.env`, and fails closed when a GitHub remote's visibility can't be read (`--unverified` pushes once you've checked, and the answer is remembered for that remote on this computer, as is a "private" GitHub gave; a `GH_TOKEN` or `GITHUB_TOKEN` in the environment lets the read see a private repo, as on Claude Code on the web); `git` never waits on a credential prompt.
- **An unclosed `+++` block**, or a byte order mark from a Windows editor, no longer reads as "an older format, run migrate" (which would have wrapped the settings as prose); `check` names the broken block. One coach file the tools can't read no longer hides the others.
- **A 429 with a long `Retry-After`** is a quota, exit 4, instead of being slept through (up to five waits of an hour). A 5xx page mentioning "payment" is an outage, not a billing refusal. Fish Audio, ElevenLabs and Inworld designs (billed) are never retried after sending.
- **Before a clip is rendered** (or billed), the render checks ffmpeg is here and the output name ends in `.mp3`, `.m4a` or `.wav`.
- **`cache prune`** waits for the render lock, so it never deletes a clip a render is reading.
- **Windows:** a delivery folder on another drive no longer crashes `paths.show`; a missing `sh` leaves the readiness facts readable instead of crashing every build.
- **`pace.json`** records a short hash of the computer's name, not the hostname.
- **`harness`** copies a binary file in a skill, removes a dropped skill's subfolders, writes the Codex rule path with forward slashes on every system, and checks the three `.env` deny rules are still in `.claude/settings.json`.
- **`check`** notes a setting no tool reads (`deliver-to`: did you mean `deliver_to`?) and finds the quick-start flag beside the files it checks.

### Removed
- Migration from context schemas 0 to 3 and the sweatcast 0.8 voice import (`to_1` to `to_4`, `plan_coaches`, `make_coaches`, the `v0.8.1` clips, `tests/test_migrate4.py`, `tests/v8.py`); `--voice`, `./sweatcast voices`, `get default-voice`, `get voices`; `context.voices`, `default_voice`, the schema-1 `---` front matter and the legacy profile parser; `sessions.all_out`; the unreachable `setup` and `doctor` branches in `tools/sweatcast.py`; the `## Narrator` section.

## [0.12.0] - 2026-10-25

The profile is four files, split by how often each part changes and who reads it, so a workout reads a few dozen lines about you instead of a few hundred, and adding a feed can't touch your kits.

### Changed
- **The profile splits** (context schema 6):
  - `me/profile.md`: who you are (`name`, `experience`, the Basics and Listening setup prose). Rarely changes; every workout reads it.
  - `me/training.md`: how you train (`likes`, `dislikes`, `[[kits]]` with their weights, the Default session and Equipment kits notes). Changes with new gear or check-in feedback; every workout reads it.
  - `me/content.md`: what fills the rests (`youtube_favorites`, `puzzles`, `[[interests]]`, `[[feeds]]`, the Content and Taste prose). Changes most; only research and the story tools read it.
  - `me/settings.toml`: the tools' own settings (`setup`, `render`, `cloud_max_chars`, `deliver_to`, `words_per_minute`), plain TOML.
- **One reader:** `context.profile()` merges the four files' settings and joins their prose, so every tool reads them as before. A setting still counts in any of the four files, but each has a home file, which wins if it's written twice; `./sweatcast check` notes the duplicate and names each issue's file.
- **The template** (`me.example/`) comes in the four files, made by the same split, and its Equipment kits section no longer repeats the kit settings.
- **The skills** read and write the right file: a workout reads `profile.md` and `training.md` (research reads `content.md`), setup writes each setting to its home, and `setup = "quick"` lives in `settings.toml`.
- **Docs:** the README has a table of your files; CLAUDE.md describes the four files and their homes; the `render` setting's comment says it lists audio routes.

### Fixed
- `./sweatcast setup` reads `render` from `settings.toml` (an older folder's `profile.md` still works) when deciding whether to install the local engine.
- Messages that pointed at `profile.md` for feeds, YouTube channels and the web ceiling point at their new files.

### For forks
Run `./sweatcast migrate` once (or rerun `./sweatcast setup`, which runs it). It backs up `me/` first, splits `profile.md` into the four files and bumps `health.md` and `log.md` to schema 6. Each setting keeps its value; the settings' comments become the template's (your originals are in the backup). Any `## ` section of your profile other than Equipment kits, Default session, Content and Taste stays in `profile.md`. If `training.md`, `content.md` or `settings.toml` is already in `me/` (copied from the new template, say), migrate replaces it; the original goes to the backup.

## [0.11.1] - 2026-10-25

The README, CLAUDE.md and AGENTS.md are rewritten to be shorter and checked claim by claim against the code, and sweatcast can now be supported.

### Added
- **Support:** a Sponsor button on the repo (GitHub Sponsors and Ko-fi, `.github/FUNDING.yml`) and a line at the end of the README.
- **Invite a friend:** one message at the top of the README that works for someone with Claude or ChatGPT.

### Fixed
- **README:** segments don't all start on the clock (a segment with spare time ends early; only the total is held to plan); the disk and download figures now match the readiness check (6 GB free; about 4 GB on a Mac, up to 8 GB on Windows or Linux); the backup command commits before pushing and says it needs the GitHub CLI; Qwen3's render speed is no longer folded into Chatterbox's; Windows needs Git for Windows; an audition needs a voice key; coach folder names; and the license list covers Linux and the MLX tokenizer.
- **CLAUDE.md:** reorganized (what runs when, the listener's files, knowledge, tools by area, tests, audio, releases) with the errors fixed: the `render` setting lists routes, not engines; the lint doesn't read `words_per_minute`; the default web coach is made during setup's quick start; the feeds sheet's path; the `render` command and `test_tools.py`; the release rule now covers 0.11.0.
- **AGENTS.md:** tighter, and it gives every reason `./sweatcast` runs outside Codex's sandbox.
- **The setup skill** quotes the same download sizes as the README.
- **The profile template's `words_per_minute` comment** said the lint uses it; it doesn't.

## [0.11.0] - 2026-10-25

sweatcast runs under ChatGPT's Codex as well as Claude Code: Codex in the ChatGPT desktop app (any plan, Free included), the Codex CLI or an IDE, on the listener's own computer. Tried end to end with the Codex the ChatGPT app ships, on the Free plan's model: setup, then a ten-minute workout with Coach Andy on the local voice.

### Added
- **Codex's files.** `AGENTS.md` sends Codex to `CLAUDE.md` and says what to use in place of Claude Code's own tools (a numbered question for a multiple-choice one, `./sweatcast show` to hand over a file, research done in turn rather than by background agents), and never to read `me/.env`. `.agents/skills/` holds exact copies of the setup, workout and coach skills (the ChatGPT app's own import of Claude skills makes the same copy, so it changes nothing). `.codex/config.toml` turns on the sandbox's network, and `.codex/rules/sweatcast.rules` lets `./sweatcast` run outside Codex's sandbox, as `.claude/settings.json` allows it in Claude Code (both are read once the folder is trusted).
- **`./sweatcast harness`** checks that Codex's files match Claude Code's; `./sweatcast harness sync` rewrites them. Claude Code's files stay the one source: edit a skill there, then sync. The tests fail when they're out of step, and when the Codex rule and the Claude allow list stop naming the same command.
- **The README's ChatGPT path:** Start here, a message to send a friend with ChatGPT, where it runs, and the For Claude handoff for Codex.

### Changed
- **Inside Codex's sandbox without the rule** (an untrusted folder): `./sweatcast` keeps uv's cache in the project (`.cache/uv`, git-ignored), setup skips the privacy hook with the reason instead of stopping, and a local render that can't see the GPU says to run it again outside the sandbox.
- **Before the first workout under ChatGPT,** Codex says that ChatGPT may use what it reads, health notes included, for training unless "Improve the model for everyone" is off.

### For forks
Nothing to migrate: `me/` and every command work as before. If you change a skill, run `./sweatcast harness sync` and commit `AGENTS.md` and `.agents/skills/` with it.

### Known limits
- The key in `me/.env` is kept from Codex by instruction, as it is from Claude Code's shell commands; Codex followed it in every test. A system-level block is possible in Codex, but it stops sweatcast's own engine reading the key too, so web coaches couldn't speak.
- Not yet tried by hand in the ChatGPT app's window: its trust prompt, its multiple-choice questions, and its approval prompts.

## [0.10.4] - 2026-10-25

Onboarding is tidied for the two ways people actually start: a developer in an IDE or terminal, and a friend with the Claude desktop app. Claude Code on the web no longer sets up a new listener.

### Added
- **`./sweatcast show <file>`** opens the folder holding a file with it selected (Finder, Explorer or the file manager). Setup and the workout skill use it when the MP3 or a test clip can't be sent into the chat, so a listener never gets just a path.
- **Send this to a friend:** a README section with a message to paste to someone who has the Claude desktop app.

### Changed
- **The desktop path, step by step.** The README's Start here says which folder to pick when the Code tab asks (the home folder), to click Allow, and how to start the second session in the new `sweatcast` folder; the For Claude handoff uses the same literal steps.
- **One recommended voice service.** When a web coach is needed, setup recommends Fish Audio for a first key and walks through it with links (sign up, add credit, make a key), listing the other three with their key pages as more choices.
- **The phone folder comes right after the first workout,** as one question (iCloud Drive, Google Drive, Dropbox, or keep them on this computer), instead of waiting for "finish setting me up".
- **Claude Code on the web doesn't set up a new listener.** Setup and the README's For Claude section point to the desktop app instead. A listener already set up, with their private context repo attached, keeps working there.

## [0.10.3] - 2026-10-25

A new listener hears their stand-in coach before the first workout, and coach folders say where each coach speaks.

### Added
- **A test clip before the first workout.** Coach Andy, the local stand-in, ships with `sample.mp3`, fifteen seconds rendered on Chatterbox Turbo, which setup plays first. A web stand-in is made right after the key step (`./sweatcast coaches make`, its cost said first) rather than at the first build, and setup plays the clip that saves; a designed voice belongs to the account that made it, so each listener's is their own. Either way: if he isn't right, "I want a new coach". The setup skill, README, voices guide and CLAUDE.md say so.

### Changed
- **Coach Demo is Coach Andy**, in `me.example/personas/coach-andy-local/`, with "Coach Demo" kept as an alias, so log lines naming him still find him.
- **Coach folders name where the coach speaks:** the web stand-ins are `coach-reed-fish/`, `coach-ellis-elevenlabs/`, `coach-nolan-gemini/` and `coach-owen-inworld/`, and a coach kept from now on gets `coach-<name>-<service>` or `coach-<name>-local` (`personas.folder_for`). A coach already in a folder keeps it, and lookup by the plain slug (`coach-maya`) still finds `coach-maya-fish`.

### For forks
Nothing to migrate: folders in `me/personas/` keep their names, and renaming one by hand to the new pattern is safe (pace and sample move with it; cached clips are keyed by the voice, not the folder). The new stand-ins come only with a new `me/`; to have Coach Andy's clip, copy `me.example/personas/coach-andy-local/sample.mp3` beside your Coach Demo.

## [0.10.2] - 2026-10-25

The pantry is now the reserve: the evergreen filler (quizzes, things to enjoy, things to learn) researched ahead of time.

### Changed
- **The reserve.** `me/workouts/research/reserve/` holds the evergreen pieces, `./sweatcast content reserve` lists the unused ones, the plan prints "Reserve" and "The reserve is low", `knowledge/content.toml`'s per-slot target is `reserve`, and `./sweatcast content log` writes a piece's slug under `reserve`. The workout skill, its research templates, the script guide, the README and CLAUDE.md say the same.
- **CLAUDE.md** opens with the codegraph index: use the codegraph tool to find and read code, its callers and what a change touches, before grepping.

### For forks
Nothing to migrate. A `research/pantry/` folder is still read beside `research/reserve/` (a slug in both counts once), a record item logged with `pantry` still marks its piece as told, and `./sweatcast content pantry` still works as an alias. New pieces go to `reserve/`; move the old sheets over whenever you like.

## [0.10.1] - 2026-10-25

Setup now opens with the one big choice: where the coach's voice is made.

### Added
- **The fork, said first.** Right after the readiness check and before any question, the setup skill lays out local versus web in a few plain lines: on this computer (free and private, a one-time 3 to 4 GB download, about 0.7 times the speech's length to render on Apple Silicon) or a web coach (no download, a 30-minute workout in a minute or two, about $0.27 to $1.60 a workout with a key of your own, and the script goes to the service). It says which way this computer starts, and how to revisit it: nothing is locked in, both kinds can live side by side, and "I want a new coach", "add a voice key" or "set up local voices" changes it at any time. The README's Start here says the same.

### Changed
- **A renamed context folder stays private.** The engine's `.gitignore` now ignores `me.*/` (such as `me.real/` or `me.test/`, kept aside while trying the new-listener flow), with `me.example/` still part of the engine.

## [0.10.0] - 2026-10-25

Web coaches: describe, audition, approve, keep. A web coach is an original voice a service designs from the listener's description and saves in the listener's own account, at Fish Audio, ElevenLabs, Gemini or Inworld, pay-as-you-go with no subscription anywhere. One audition makes candidates on every service with a key, lettered and priced a workout; the listener picks by ear, names each one they keep, and a workout then uses it by name, always on the service that made it. Four default web coaches ship, one per service, designed the first time they're used. Copying a clip on the web is gone, and so are Cartesia and Deepgram: a clip-based coach is now a local coach, which renders only on the computer's own engine.

### For forks
This release changes the coach files (persona schema 4 to 5), the routes, the keys and the coach commands. After pulling it:
- **Run `./sweatcast migrate`** (or `./sweatcast setup`, which runs it). Every coach's `persona.md`, archived ones too, gains `kind = "local"` and `schema = 5`, and nothing else in it changes; `me/.gitignore` gains `!personas/*/sample.mp3` and `!personas/.archive/*/sample.mp3` (a web coach's approved sample is kept, archived or not), `personas/.auditions/` (auditions in progress aren't) and `personas/*/.made.json` and `.made.wav` (a make between saving a voice and writing the coach). Changed files are backed up first, never `.env`.
- **Your existing coaches are local coaches now.** A clip-based coach renders locally only: clip copying on Fish Audio (the clip sent with every request) and ElevenLabs (a clone of the clip) is removed, along with `services.json`. A coach you used on Cartesia or Deepgram renders locally, or make a web coach with an audition ("I want a new coach", or `./sweatcast coaches audition`).
- **The profile's `render` list orders local engines only.** A web coach always speaks through its own service, whatever the list says; a service named there no longer renders a local coach. A local coach tries the local engine even when the list leaves it out; where local voices don't run (say Claude Code on the web, with `["fish"]` and only local coaches), `get route` and the build stop (exit 1) and name the way out: make a web coach, or copy the stand-in for a service with a key (`me.example/personas/coach-reed/` for Fish Audio, and so on) into `me/personas/`. The readiness check on the web says "No web coach yet" with the same way out, and the workout skill offers both. `cloud_max_chars` still caps what one build sends.
- **Keys:** `GEMINI_API_KEY` and `INWORLD_API_KEY` are new (`./sweatcast keys init gemini`, `init inworld`); `CARTESIA_API_KEY` and `DEEPGRAM_API_KEY` are no longer read, so delete their lines from `me/.env`. `./sweatcast keys open` opens `me/.env` in the system's editor. On Claude Code on the web, the network allowlist gains `generativelanguage.googleapis.com` and `api.inworld.ai`.
- **The four default web coaches come only with a new `me/`.** To have them, copy `me.example/personas/coach-reed/`, `coach-ellis/`, `coach-nolan/` and `coach-owen/` into `me/personas/`; each is made the first time a build uses it.
- **A sweatcast 0.8 folder migrates only from a git clone** with the `v0.8.1` tag (`git fetch --tags`): `tools/migrate-assets/v8-voices/` is gone, as promised for 0.10.0, and the migration reads the clips sweatcast 0.8 shipped from the tag. A ZIP download can't migrate one.
- **Commands:** `./sweatcast coaches samples deepgram` is gone, and `coaches design` uses the local designer only (Fish Audio and ElevenLabs no longer design local coaches' clips). New: `coaches audition`, `coaches keep <audition>/<letter> --name`, `coaches forget-audition`, `coaches make`, `coaches archive`, `keys open`.
- **`tools/msgpack_min.py` is gone** (Fish Audio now takes JSON), with `tools/services/cartesia.py` and `tools/services/deepgram.py`.
- A customized coach, setup or workout skill needs merging: the coach skill is rewritten around auditions, setup gains the keys step and the default web coaches, and the workout skill checks the coach can speak here (exit 64) and offers the stable when the coach used last is archived.

### Added
- **Web coaches** (`kind = "web"` in `persona.md`): a voice designed and saved at a service, spoken by its saved voice ID, with `[voice]` (who, sound, energy, pace, avoid: what services design from) and `[character]` (how they talk, which the brief quotes), `sample.mp3` and a pace estimated from the sample, so the first workout needs no smoke test.
- **Auditions** (`./sweatcast coaches audition <narrative> [--services ...] [--coach "<name>"] [--play]`): candidates from every keyed service in parallel (Fish Audio 2, ElevenLabs 3, Gemini 1, Inworld 2), lettered A, B, C..., each saying the same coaching line, each with its approximate cost a workout, in `me/personas/.auditions/<date>-<n>/`. A service that fails is one line; the others still land. Nothing is saved at a service except Gemini's, which stores as it designs.
- **Keep, forget, make, archive:** `coaches keep <audition>/<letter> --name "<name>"` saves the voice at its service as "sweatcast <name>" and writes the coach (several from one audition, each its own coach); with an audition made by `--coach`, it re-voices that coach, and `--replace-old` deletes the old voice at the service. `coaches forget-audition` deletes Gemini's unkept voices and the folder. `coaches make "<name>"` designs and saves a pending default's voice (builds run it). `coaches archive "<name>"` moves a coach to `me/personas/.archive/`: out of the list, still found by name for old log lines.
- **Gemini** (an AI Studio key; `gemini-3.8-flash-tts`, about $0.27 a workout until 2026-12-31, about $0.54 from 2027) and **Inworld** (On-Demand; `inworld-tts-2`, about $0.50 a workout), both tried live. Gemini takes no style setting yet (`./sweatcast check` flags a `style`), runs about 35 percent slower (pace is measured per coach), and its free tier uses requests for training with human review.
- **Four default web coaches** in `me.example/personas/`, from one description (a man in his forties, a warm baritone, a seasoned trainer): Coach Reed (Fish Audio), Coach Ellis (ElevenLabs), Coach Nolan (Gemini), Coach Owen (Inworld), each `placeholder = true` and `pending = "design"`. The first build that needs one designs it and saves the first candidate, saying so first (about $0.01 on Fish Audio and Gemini; Inworld's design cost is unpublished; one of ElevenLabs Free's 3 voice slots); `--lint-only` never does.
- **`./sweatcast keys open`:** opens `me/.env` in the system's editor (`open -e`, `notepad`, `xdg-open`) without reading it (where there's no opener, it prints the file's path); on the web, it says to use the environment's settings.

### Changed
- **Routes:** a web coach speaks only through its own service; with no key for it here, `get route` and `build` exit 64 with the fix, as does `--engine` naming another service. A local coach renders only locally. The routes are local, fish, elevenlabs, gemini and inworld.
- **The default coach:** with none named, a build takes the coach used last; if that one is archived it stops and names the stable (exit 1), and if it was a stand-in and the listener now has a coach of their own, it takes theirs; with no sessions, the listener's own coach, then a stand-in that can speak here (a web default whose key is set, then Coach Demo where local runs).
- **Exit 3 is for local coaches only:** a web coach renders from its sample's estimate, and each render measures it.
- **Fish Audio** speaks by the saved voice (`reference_id`, JSON) on `s2.1-pro`, designs and saves private models; **ElevenLabs** designs three previews and saves the chosen one, on `eleven_v4` (or `eleven_v4_turbo`), labeled "not yet tried on a Free account" (Free keeps 3 voices and a monthly allowance). `knowledge/services.toml`: rates checked 2026-10-25, `design_usd`, a `note`, all four tried live.
- `./sweatcast coaches` shows where each coach speaks (`web · Fish Audio`, `local · chatterbox`) and which are made the first time they're used. `./sweatcast check` notes a pending default, and flags a web coach with no voice or with a `style`.
- The coach, setup and workout skills, `knowledge/voices.md`, the README and CLAUDE.md describe web coaches: the keys step with each service's cost and terms, the privacy line (every service receives the script, which can mention injuries; Gemini's free tier trains on it), the quick start with the keyed service's default web coach, and the workout's offer of other coaches when one can't speak here.

### Removed
- **Cartesia and Deepgram** (`tools/services/cartesia.py`, `tools/services/deepgram.py`, their keys and hosts, `coaches samples deepgram`): Cartesia's cloning needs a subscription, and Deepgram has stock voices only, so neither could make an original coach without one.
- **Clip copying on the web:** Fish Audio's inline clip, the ElevenLabs clone, `services.json` and the clone-once code; and Fish Audio and ElevenLabs as designers of local coaches' clips.
- **`tools/migrate-assets/`** (the clips sweatcast 0.8 shipped; the migration reads them from the `v0.8.1` tag) and **`tools/msgpack_min.py`**.

## [0.9.3] - 2026-10-24

ElevenLabs and Cartesia tried live, and setup says plainly that both need a monthly subscription.

### Changed
- **ElevenLabs and Cartesia are tried live** (`knowledge/services.toml`): a smoke test and a 10-minute workout on each, from a Mac, both within 1% of plan. Only Deepgram is still "not yet tried live".
- **Subscriptions:** copying the coach's voice from a clip (cloning) isn't on either service's free or pay-as-you-go plan: ElevenLabs needs Starter (about $6 a month) and Cartesia Pro (about $5 a month). The setup skill says so before the listener picks one, and the README and `knowledge/voices.md` show it. Fish Audio needs no subscription for this.
- An ElevenLabs key needs two permissions when it's made, Text to Speech and Voices: write; the setup skill and README say so.

## [0.9.2] - 2026-10-24

The README now starts where a new listener starts: "Can you use https://github.com/RNCDev/sweatcast and set me up?"

### Changed
- **README:** a Start here section (asking Claude with the link, what you need, what to say after setup, doing it yourself), a "Where it runs" table that says Claude Code on the web needs a GitHub account, and a "For Claude" section: how a Claude session outside a copy of the repo downloads it to `~/sweatcast` (git or the ZIP, no GitHub account needed) and hands over to a session opened in that folder, where the project's instructions and safety settings load.
- No GitHub account is fine: the README and the setup skill say `me/` then stays on the computer, and how to keep a copy.
- CLAUDE.md points to the README's "For Claude" section.

## [0.9.1] - 2026-10-24

A stranger's first workout in minutes, Claude Code on the web, and a folder per workout. Setup's quick start asks four questions and starts the listener with Coach Demo, a stand-in coach that ships measured, so the first ten-minute workout needs no voice design and no smoke test. Claude Code on the web runs sweatcast with a cloud voice, and the workout arrives as a page with a player. Each workout's files now live together in their own folder.

### For forks
This release moves files in `me/workouts/` (schema 4 to 5). It changes the `me/` layout, which the project's rules call a major release; it's released as a minor one at the maintainer's call, since `./sweatcast migrate` does everything. After pulling it:
- **Run `./sweatcast migrate`** (or `./sweatcast setup`, which runs it; `--dry-run` lists the moves first). Each draft in `workouts/drafts/` moves with its brief and menu to `workouts/<stem>/`, and each build's script and record moves beside the draft its record names (or the one draft from the same date). Smoke tests, and anything that can't be placed for sure, go to `workouts/checks/`; each day's research sheet and feeds go to `workouts/research/daily/`. Nothing is overwritten (a clash gets " (2)"). The context files change only their schema number; `me/.gitignore` gains `!*.web-*.mp3`.
- **Coach Demo** comes only with a new `me/`. To have it in yours, copy `me.example/personas/coach-demo/` into `me/personas/`.
- A customized workout skill needs its paths updated: the draft is `me/workouts/<stem>/<stem>.draft.txt`, and the feeds sheet `me/workouts/research/daily/<date>-feeds.md`. `SWEATCAST_ALLOW_CLOUD_SESSION` is gone.

### Added
- **Coach Demo** in `me.example/personas/coach-demo/`: sweatcast 0.8's public Chatterbox Coach clip with its measured pace on Chatterbox Turbo (MLX and PyTorch) and Fish Audio. It's marked `placeholder = true`: `./sweatcast check` notes it, `./sweatcast coaches` marks it a stand-in, and a build with no coach named picks any other coach before it.
- **A quick start** in the setup skill: one round of four questions (name, experience, kit, injuries), the audio route only when local voices don't run here, Coach Demo, and a ten-minute workout. "Finish setting me up" runs the rest. The profile's new `setup = "quick"` makes `./sweatcast check` report what's left as notes, not issues.
- **A quick coach** in the coach skill: three named sketches or their own, one take, keep it.
- **Claude Code on the web, with cloud voices only.** The readiness check turns local voices off there and says what to set: the key as an environment variable in the cloud environment's settings (`./sweatcast keys init` prints the line), the service's host for the network allowlist (and the feeds' hosts, optional), and whether the context folder is kept. The context folder is found beside the engine when the listener attaches their private `sweatcast-me` repo (or named by `SWEATCAST_HOME`); without one, setup explains it's a one-time session. `coaches download` and `setup --local` refuse there.
- **A web copy** (`tools/webcopy.py`, `build --web`, on by default on the web): the MP3 mono at 48 kbps in parts of at most 14 MB (about 38 minutes each) and a player page that plays them in order, which the workout skill publishes as a private artifact; `./sweatcast backup` commits the parts to the private repo.
- **A folder per workout** (`tools/workouts.py`): the build writes into the draft's own folder, or `checks/` for the smoke test and drafts outside one.
- The build record says where the MP3 went (`delivered_to`, `kept_local`, `reason`).
- `routes.hosts()` and `routes.feed_hosts()`: the hosts each route and the feeds reach.

### Changed
- `./sweatcast` no longer declines a Claude Code cloud session.
- `./sweatcast backup`'s check for a public remote works without `gh`, through GitHub's API.
- The README says where sweatcast runs: Claude Code on your own computer (terminal, IDE or the desktop app's Code tab) and Claude Code on the web, not the plain Claude chat.

## [0.9.0] - 2026-10-24

A standalone sweatcast: any reasonable computer, any voice engine, and coaches of the listener's own. Local audio now runs on Linux too, and on the processor where there's no NVIDIA card (experimental); a cloud voice with the listener's own key works on any computer, an Intel Mac included. Voices become coaches: a person's name, how they talk and a clip every engine copies, kept in `me/personas/`, so the same coach sounds the same locally or in the cloud.

### For forks
This release changes the `me/` layout (schema 3 to 4), the commands and the environment. After pulling it:
- **Run `./sweatcast setup`.** It migrates `me/` (backing up the changed files to `me/.backup-<time>/` first, never `.env`), installs the local engine as an extra where this computer runs one, and suggests moving models you already have.
- **Voices become coaches.** Each voice in the profile's `[[voices]]` becomes a folder in `me/personas/`, with its clip, words and measured pace: Chatterbox Coach becomes Coach Julius and Qwen3 Coach becomes Coach Solo, keeping their old names as aliases, so old log lines and `--voice "Chatterbox Coach"` still find them. The profile's `## Narrator` lines become how each coach talks (`## How this coach talks` in `persona.md`). Cached clips stay valid. A private voice named for a model needs a person's name: `./sweatcast migrate --name "<old>=Coach <Name>"`. `me/voices/` and `workouts/.audio-cache/voice-pace.json` move into the backup.
- **The profile** loses `[[voices]]` and gains `render = ["local"]`, the audio routes in order of preference; add a cloud service there (`["local", "fish"]`) to use one where local doesn't work. `cloud_max_chars` (default 30,000) caps what one build sends.
- **Commands:** `--voice` is now `--coach` on build, render, lint, brief and log-session (the old name still works); `./sweatcast voices` is now `./sweatcast coaches`; `./sweatcast get default-voice` is `get coach`. New: `doctor`, `keys`, `models`, `coaches`, `get route`, `build --engine`. The smoke test moved to `knowledge/smoke-test.draft.txt`. `voices/` is gone; the clips sweatcast 0.8 shipped wait in `tools/migrate-assets/v8-voices/` for the migration, until 0.10.0.
- **Models** download into `models/` at the repo root (git-ignored; a symlink or `SWEATCAST_MODELS` points it elsewhere) instead of `~/.cache/huggingface/hub`: `./sweatcast models adopt` moves the ones you have.
- **The environment:** the local engines are optional extras (`mlx`, `cuda`, `cpu`); `./sweatcast setup` picks one and remembers it in `.venv/.sweatcast-extra`. Run `uv sync` yourself only with `--extra <it>`, or it uninstalls the engine.
- **Keys** for cloud voices go in `me/.env` (`./sweatcast keys init <service>`), which `me/.gitignore` and `./sweatcast backup` keep out of the private repo. A customized setup or workout skill needs merging: setup gains the audio route and the coach step; the workout skill passes `--coach`, renders ahead only on a local route, and handles exit 4.

### Added
- **Cloud voices with the listener's own key** (`tools/cloud.py`, `tools/services/`): Fish Audio (the clip goes with every request; tried live), ElevenLabs (a clone made once, with each paragraph's neighbors for smoother joins), Cartesia (a clone made once) and Deepgram Aura-2 (stock voices only). ElevenLabs, Cartesia and Deepgram are built against local fakes of their documented APIs and labeled "not yet tried live". Before sending, a build prints the characters and approximate cost (rates in `knowledge/services.toml`, dated) and stops above `cloud_max_chars`; only the final build sends, a few requests at a time, retrying rate limits; a refused key, payment or quota exits 4; rendered clips stay cached, so a rerun sends only the rest. The build record logs the characters sent. Keys are never printed, logged, recorded or part of a cache key.
- **Coaches** (`tools/personas.py`, `./sweatcast coaches`, the `coach` skill): design takes from a description (Qwen3 VoiceDesign on an Apple Silicon Mac, or Fish Audio or ElevenLabs design), keep one, or bring a clip with its words; several coaches, the one used last by default; `set` for a coach's settings; Deepgram stock-voice samples.
- **Routes** (`tools/routes.py`): each build takes the first route in the profile's `render` list that works on the computer it runs on; `./sweatcast get route` and the readiness check say which.
- **`./sweatcast keys`** (`tools/keys.py`): which services have a key set, never the key; `init` makes the line for the listener to paste into. `.claude/settings.json` denies Claude reading or writing `me/.env`.
- **`./sweatcast models`** (`tools/models.py`): the models in `models/`, and `adopt`, which moves sweatcast's models out of Hugging Face's cache, shared blobs and all.
- **Local audio on more computers:** Linux with an NVIDIA card (not yet tried), and Windows or Linux on the processor (experimental, speed unknown until this computer's smoke test measures it; the readiness check then quotes a 30-minute workout's render time). Each render records the computer's render speed beside the pace.
- The readiness check reports the audio routes, the models folder, models waiting to be adopted, and a repo inside a synced folder.

### Changed
- The brief quotes the chosen coach's `persona.md` (who's coaching and how they talk) where it quoted the profile's Narrator, and its words-a-minute line uses that coach's pace on the route a build would take.
- `./sweatcast check` reports a missing coach, a coach without a clip or still showing a hint, and a route the profile names that isn't one.
- `log-session --coach` (with `--voice` kept); the workout skill's check-in says who's coaching and asks only when the request suggests a change.

### Not added
- A local voice designer on Windows or Linux: Qwen's PyTorch package (`qwen-tts`) pins transformers 4.57.3 against Chatterbox's 5.2.0, so they can't share an environment. Those computers design with Fish Audio or ElevenLabs, or bring a clip.

## [0.8.2] - 2026-10-24

Setup that a stranger can't trip over. Someone who clones sweatcast and says "set up sweatcast" in Claude Code is told up front what their computer can do, and setup no longer stops halfway for a missing prerequisite.

### For forks
Nothing to migrate: `me/` keeps schema 3. A customized setup skill gains a Step 0 (`./sweatcast doctor`, the cloud-session stop and the uv offer); merge it if you changed that skill.

### Added
- `./sweatcast doctor` (`tools/doctor.sh`, then `tools/doctor.py`): the readiness check. The system, chip, graphics, memory and free disk; uv, git, ffmpeg and the Python environment; whether local voices work on this computer and, when not, why; the voice models on disk; `me/` and its schema; each delivery folder, there or not on this computer; and whether ffmpeg can encode MP3 and normalize loudness. It runs before setup has made anything, and setup prints its first half as step 0. The memory and disk floors (8 GB, 6 GB free) are cautious guesses, said as such.
- Claude Code cloud sessions are declined: with `CLAUDE_CODE_REMOTE=true`, every command but `help`, `test` and `doctor` stops with the reasons (no graphics card, the model download blocked, nothing kept after the session) and suggests the listener's own computer. `SWEATCAST_ALLOW_CLOUD_SESSION=1` lets a developer through.
- `./sweatcast setup --install-uv` installs uv with Astral's official installer (no admin rights); the setup skill asks before running it.
- ffmpeg comes with the Python environment (`imageio-ffmpeg` 0.6.0, whose ffmpeg 7.1 has libmp3lame and loudnorm) when it isn't installed (`tools/ffmpeg.py`).
- `tools/player.py`: takes play with the system's own player (afplay on a Mac, xdg-open on Linux, the default player on Windows).

### Changed
- Setup no longer stops for a missing ffmpeg, and outside a git checkout (a zip download) it skips the privacy hook, says why, and carries on to the voice models. It always runs `uv sync`, which rebuilds a `.venv` copied from another computer.
- The setup skill answers "set up sweatcast", "setup sweatcast", "install sweatcast" and "get started", starts with the readiness check, and names the right installer for each system; the skills send samples with SendUserFile or the system's player, never `afplay` alone.
- The README starts from "open it in Claude Code and say set up sweatcast".

## [0.8.1] - 2026-10-23

### Fixed
- On Windows, `./sweatcast` prints in UTF-8, so a video title or headline with an emoji no longer crashes `./sweatcast youtube pick` (the console's default code page couldn't encode it).
- The pantry research template said "he" for the listener in one place; it says "they" like the rest.

## [0.8.0] - 2026-10-23

The filler between exercises gets a plan, a memory and a pantry. Each session's rests carry a planned mix (quick items from today, current science, a deep dive, a quiz, something to enjoy and something to learn), each slot rotating through the listener's interests, the one told longest ago first. A record of every item told keeps a story from being told twice. Evergreen pieces are researched ahead of time into a pantry, so session-day research covers only the news. The feeds reach further: Wikipedia's day, and whatever the listener's taste calls for.

### For forks
The research step changed, so a customized workout skill needs merging:
- The research templates moved out of the workout skill into `.claude/skills/workout/research.md`, rewritten around `./sweatcast content plan`: today's research (every session), a pantry agent (when the plan says to restock) and the video agent (when the plan's deep dive is video). The deep dive's video or news alternation now comes from the plan, not the log's topics.
- After each build, the skill records every filler item told: `./sweatcast content log --date <date> --item "<slot> | <category> | <title> [| <source> [| <pantry slug>]]"`. Sessions from before this release aren't in the record; add them the same way if you want them counted.
- `me/` keeps schema 3; nothing to migrate. Optional additions to `me/profile.md`: `[[interests]]` rows in the settings (name, slot, detail; without any, `knowledge/content.toml`'s defaults apply), a `## Taste` section of favorites with ratings, and `[[feeds]]` of the new `wikipedia` kind (`value = "featured"`). The setup skill now asks for interests and taste.

### Added
- `./sweatcast content` (`tools/content.py`): `plan --minutes N` prints what a session's rests carry, by slot and category, with the listener's detail for each, the last thirty days of items told, the pantry's unused pieces and what to restock; `log` records a session's items; `pantry` lists the unused pieces.
- `knowledge/content.toml`: the slots, how many of each a session carries by length (fifteen, thirty and longer), each evergreen slot's pantry target, and default categories.
- The record of what's been told, `me/workouts/research/told.jsonl`, and the pantry, `me/workouts/research/pantry/<slug>.md` (a piece is used once the record names its slug).
- Profile `[[interests]]` (checked by `./sweatcast check`: each needs a name and a known slot) and a `## Taste` section; the script guide says to recommend in their spirit, open each item with a hook tied to the listener, and never recommend something they rated three or less.
- A `wikipedia` feed kind: the day's featured article, the most-read pages, in the news, and did you know.

### Changed
- `knowledge/script.md`'s filler section follows the plan, and a slot with nothing verified gives its time to coaching.
- `./sweatcast youtube puzzles` also skips puzzle videos already in the pantry or the record.
- The workout skill reads the plan before the check-in, and again for the chosen length after it.

## [0.7.2] - 2026-10-23

Faster from check-in to MP3, with the same audio, and a smaller engine. The coaching is written while research runs, and the voice renders each paragraph as it lands in the draft, so the render mostly overlaps the writing instead of following it. The old session composer is retired: about 900 fewer lines of tools and 600 fewer of tests.

### For forks
- `./sweatcast session` is gone. The workout skill hasn't used it since 0.7.0 (`./sweatcast brief` plans); `docs/eval/skeletons.sh` runs it from the v0.7.1 tag as the eval's baseline. Code that imported `tools/session.py` for the safety screen imports `tools/screen.py` (`screen`, `Screen`, `Unfit`, and the helpers under public names: `ids`, `clamp`, `healthy_side`, `would_open`, `cue_lines`, `loads_line`, `parse_limit`, `words`).
- `./sweatcast build` is Python now (`tools/build.py`); `tools/build.sh` is gone. Its options and exit codes are unchanged.
- Nothing to migrate in `me/`. Cached clips are still used.

### Added
- `./sweatcast build <draft> <name> --follow` (`render.py --follow`): renders ahead while the draft is written. It keeps the voice loaded, rereads the draft between clips, renders each new or edited paragraph, and steps aside after its current clip when the full build starts (which renders only what's left), or after `--idle` seconds (fifteen minutes by default) with nothing new.
- The brief's Writing it section gives the voice's words a minute on this computer ("Talk to time"), from its measured pace, so segments come out the right length the first time; `--voice` picks a voice other than the profile's default.

### Changed
- The workout skill writes in this order: start `--follow`, write all the coaching from the brief without waiting for research, add the stories once research reports, then lint. `--clips-only` stays for a one-off render of what a draft holds.
- The voice engines no longer write a progress bar per clip or their dependency warnings into the render log (a 25-minute render's log was about 150 KB of bars; it's now only what matters).

### Removed
- `tools/session.py` (the composer) and its tests; the screen's tests moved to `tests/test_screen.py` and the session methods' to `tests/test_sessions.py`.
- `tools/build.sh`.

### Fixed
- `docs/eval/briefs.sh` and `skeletons.sh` run on Windows (the venv's Python path, and no `\r` on the case lines).

## [0.7.1] - 2026-10-23

The check-in comes first, and the session adjusts to the listener: before it starts, from how they're coming in today, and during it, from a self-check after each main movement's first set.

### For forks
Nothing to migrate. If you customized the workout skill, its first two steps changed: step 1 reads only the profile, health and log (plus `./sweatcast check`), and the headlines agent now runs `./sweatcast feeds` itself.

### Added
- A Readiness question in the check-in ("How are you coming in today?": normal, low, fresh after an easy session, or last one too hard), taking the place of the Last session question. The Limits question also offers "Sore somewhere else".
- `knowledge/programming.md`, Readiness and adjusting on the day: low readiness keeps the length but drops about a third of the hard sets, holds the loads, stops further from failure and skips all-out work; muscle soreness keeps that group light, and joint pain is a delicate limit for today. The brief prints the rule with the others.
- `knowledge/script.md`, Adjusting as you go: a target on every main set (reps and reps left), and after each main movement's first set a self-check by feel with one harder and one easier option for the sets after it, from the movement's notes and the progression order, within the set's time, never adding load to a limited area, and easier-only on a low day.

### Changed
- The workout skill asks the check-in straight after reading the profile, health and log; the feeds, the knowledge files and the brief wait until it's answered, so the listener can answer within seconds and step away.
- Past four open questions, the check-in drops Voice, then Length.

## [0.7.0] - 2026-10-23

Ingredients, not skeletons. The harness supplies what a session is built from, and the writer designs it: `./sweatcast brief` gathers the listener, the week, today's limits and the safe menu of movements with their coaching notes, the programming guide and the kit's notes, and the workout skill chooses the format, the movements, their order, doses and timing, then writes the script. The hard checks stay only where something must never go wrong: every movement from today's safe menu, text a voice reads cleanly, paragraphs short enough for one clip, and the total within three percent.

Judged on eleven cases against the previous run (`docs/eval/results-2026-10-23.md`): warmth 2.45 to 4.45, efficacy 3.64 to 4.09, adherence 3.82 to 4.18; safety 4.91 to 4.73, from three gaps the brief left the writer to fill (a clinician's rule softened later in a script, a carry heavier than a delicate neck allows, a walk to the rack under "nothing standing"), each fixed in this release.

### For forks
Nothing to migrate in `me/`; the context files stay schema 3 and the catalog format 3. What changes is the workflow and the draft:
- Plan with `./sweatcast brief --goal <goal> --minutes <N> (--kit | --preset | --equipment) [--limit ...] --save <draft path>` in place of `./sweatcast session`, which stays as an optional example shape. `--save` writes `<stem>.brief.md` and `<stem>.menu.json` beside the draft.
- A draft starts with a `movements:` line naming every movement it uses (by its menu name), then its segments, which add up to exactly the request. `./sweatcast build` won't build a draft without its menu, or with a movement the menu doesn't hold; only the voice smoke test builds without one. A draft you're halfway through from an older release needs a `brief --save` for its path and a `movements:` line.
- `./sweatcast log-session --draft <path>` logs the declared movements.
- The lint no longer warns on structure (locators, countdowns, praise, the name, openings, newsreader handoffs); that is guidance in `knowledge/tts-rules.md`. A segment far off its slot shows in the table without blocking (`--strict` makes it count).
- If you customized the workout skill, its script rules moved to `knowledge/script.md`.

### Added
- `./sweatcast brief` (`tools/brief.py`): today's ingredients in Markdown. The listener (name, level, likes and dislikes, the profile's Narrator and Default session lines); how today fits the week from the log; today's limits with what each means, the clinician's rules, the limit cues with the side filled in, the playbook's paragraph per area and the red flags; the safe menu, every movement the kit, level, limits, Avoid lines and dislikes allow, by primary pattern, each with its facts, its load on today's limited areas and its full coaching notes, healthy-side-only ones marked; the weights on hand; the programming guide (the level's doses, the sprint rest rule, the time shares, the formats that fit, every rule in `programming.md`); and the kit's notes from `kits.md`. It plans nothing.
- The menu check (`tools/menu.py`), run by the lint and required by the build: a declared movement off the menu, a catalog movement the text names that's off the menu, nothing declared, or segments that don't add up to the request stop the build, whatever `--force` says. Plain one-word names ("squat", "swing"), a shortened name of a declared movement ("the bench press") and "no neck rolls today" don't count; a menu movement named but not declared is a warning.
- The draft's `movements:` header line (`tools/draft.py`), never spoken, and where a draft's brief and menu sit beside it.
- `knowledge/script.md`: what goes in a script, from the welcome to the sign-off, moved out of the workout skill and added to (a clinician's rule beats the general stop rule; a limit cue beats a movement's own setup; under "nothing standing", the kit is set out within reach before the work starts).
- The lint's table shows each held segment's spare seconds, spent in silence, so a quiet strength rest is easy to spot.
- Eval: `docs/eval/briefs.sh`, `extra-cases.toml` (c41), the writer and judge briefs for the brief path, and run 5's results.

### Changed
- The workout skill is a page of procedure (from about 5,800 words to about 1,400, plus the research templates): read, check in and launch research, brief, design and post the plan, write, build, deliver, log and back up.
- `./sweatcast session` shares its safety screen with the brief (`session.screen`) and is an optional reference and the eval's baseline; it isn't extended.
- The lint keeps only what must hold: the text-to-speech line checks, the paragraph length, the total within three percent, and the menu check. Segment fill flags show without blocking.
- Catalog: carries rate a light neck load (a delicate neck allows them, marked; an off-limits neck rules them out); step jacks rate groin 2 (a side step is what loosens a groin limit); shadow boxing rates a light low-back load, so a delicate back screens it as fast work; the towel door row says the handle on your side.
- Docs harmonized around the brief: CLAUDE.md, the README, the setup skill, `kits.md`, the injury playbook, `programming.md`, `tts-rules.md`, the profile and health templates and the eval listeners (whose prose no longer names someone other than their `name`).

### Removed
- The lint's structure warnings and the workout skill's skeleton steps (`session --draft` markers, first candidates, per-slot rules).

## [0.6.2] - 2026-10-22

Scripts that sound like a coach who knows the listener, not a template read aloud: a name, a person's register around the work, continuity from the log, a session arc, and lint checks that catch the mechanical patterns. Plus the engine fixes the last eval left open.

This release was not judged on the eval grid; all forty skeletons compose and the tests pass. The next major release moves session design from the composer to the writer (a brief of safe ingredients in place of a fixed skeleton), so the composer changes below may be short-lived.

### For forks
Nothing to migrate; the context files stay schema 3. Optional: add `name = "<first name>"` to the profile's settings so the coach greets the listener by it (`./sweatcast check` notes when it's missing), and fill in the two new Narrator lines in the profile's prose.

### Added
- `name` in the profile's settings: the coach greets the listener by it in the opening line and uses it at the hardest set and the sign-off, two to four times. The setup skill asks for it.
- `knowledge/tts-rules.md`, Coaching voice, rewritten: short cues during the work, a person talking around it (contractions, "let's", one line of why per movement, the effort noticed plainly, continuity from the log), the session arc (welcome, build, peak, ease off, a specific and personal close), varied locators, and stories handed off the way a friend would.
- `./sweatcast coverage` prints the days since the last session, the sessions in the last seven days and the latest feedback, for the script's continuity lines.
- Lint warnings (not blocking): a set name that never comes up, isn't in the welcome or comes up more than five times; three or more segments in a row opening alike; newsreader handoffs ("Today's story is", "In other news"). The locator check accepts "two to go", "one more", "here we go", "back to" and "again".
- The profile template's Narrator section asks how the coach should talk to the listener and what encouragement works for them.
- Eval: the judge scores a fifth thing, warmth; the four invented listeners have first names.

- `[limit_cues]` in the catalog: one to three spoken cues for each area at each limit level (head and eye position for the neck, where the resting foot goes and how to get to and from the floor for an ankle or foot, brace and roll to the side for the low back, and so on), printed by `./sweatcast session` as a `Limit cues` block for each active limit, with its side.
- `[all_out]` in `knowledge/sessions.toml`: an all-out sprint (hard, timed, twenty seconds or less) rests at least four times its work, from `programming.md`'s sourced rule, with fewer rounds to fit; the finisher ranks sprints last.
- Two hard machine entries, `elliptical-surge` and `treadmill-hill-walk`, so a hotel gym's intervals can leave the bike.

### Changed
- The workout skill's opening greets by name and says how today fits the week; its close names what was done, gives a reason to come back and signs off by name. Under a limit, the script uses the skeleton's limit cues.
- A circuit groups its stations by place (standing, seat or bench, floor), so a round changes place as little as the movements allow (one change instead of four in the judged floor-and-bench case).
- Every set's segment holds its reps at the movement's pace (both sides of a one-sided move, plus a side change) and a few seconds to start, carried by the last set; the fitting lowers reps by about one where time is short.
- Intervals with several machines go round them: a hard movement on a machine nothing has led on yet comes before a second block on the same machine, and the steady block prefers an unused machine and is skipped when a machine change would leave it under ninety seconds.

## [0.6.1] - 2026-10-22

Better context for writing a script: the coaching a listener without a screen or a mirror needs for each movement, half of the unfinished catalog finished, sourced physiology for rest, effort, stretching, coverage and ankle rehab, and the kit's real weights.

### For forks
Nothing to migrate; the catalog stays format 3 and the context files schema 3. Optional: add `weights` (equipment id = the weights you have, lightest to heaviest) and `unit` (`"lb"` or `"kg"`) to a `[[kits]]` row, such as `weights = { dumbbells = [10, 15, 20] }`, so the session tool prints what's on hand. A private movement in `me/movements.toml` may add `rep`, `feel` and `faults`.

### Added
- Catalog coaching fields on every finished movement: `rep` (what one rep is, per side or not; for a timed entry what is held and a talk test), `feel` (where it should be felt and where not) and `faults` (one to three common mistakes, each with its fix). Spoken text, checked like `setup` and `cues`.
- `./sweatcast session` prints a Coaching section for its first picks (setup, cues, rep, feel, faults, easier and harder), a `Muscles:` line (the major groups the plan trains and the ones it leaves out) and, when the kit gives its weights, a `Loads on hand:` line. `./sweatcast movements --about <ids>` prints the coaching for any movement. The workout skill coaches from these, not from memory.
- Fifty movements finished from drafts (94 drafts down to 44), each reviewed for its joint ratings: seated conditioning (seated march, shadow boxing, arm pumps, speed bag), the eight stickhandling drills, ankle and foot rehab (band eversion, inversion, dorsiflexion and plantar flexion, towel scrunch, ankle alphabet and circles, single-leg balance, seated calf raise), seated mobility, curls, kickbacks, band external rotation, seated and band rows, band pull-apart, incline press, reverse crunch, bench dead bug, dumbbell and barbell hip thrust and bridge, clamshells, donkey kick, the hip and leg-curl machines, the lying dumbbell hamstring curl, sled push, rower intervals and ski erg.
- `[[kits]]` takes optional `weights` and `unit`; `./sweatcast check` lists a fault in them, and the setup skill asks for them.
- `knowledge/programming.md`: sourced sections on muscle coverage and recovery, exercise order, rest between intervals (an all-out effort gets at least four times its length in rest), effort by ear (the talk test and a ten-point scale) and stretching dose (about thirty seconds a hold, on as many days as the week allows), and a warm-up study that found no extra reps.
- `knowledge/injury-playbook.md`: the ankle's order of loading after a sprain, from the 2021 clinical practice guideline, and a balance-programme trial; sources for the foot, calf, hamstring and groin, which had none.
- `knowledge/kits.md`: what the session tool prints for a kit, and equipment notes for dumbbells (handling, changing weights, naming them), the single kettlebell, bike setup and pedals, resistance scales by feel, the rower's damper, the treadmill's belt-change time, and a hotel room without a mat.

### Changed
- The session tool reads the clinician's `Avoid:` lines in `me/health.md` itself, on every run; the skill no longer copies them into `--avoid` by hand, and `./sweatcast check` names any word in them that isn't a movement or flag. (Copied by hand, a ban was easy to leave off, and the plan then offered the movements it banned.)
- When straight sets would drop a movement pattern for time and paired sets drop fewer, the session runs paired sets and names what they still drop, so a short strength or general session covers more of the major groups. A targeted session keeps its own method.
- Paired-set markers count only the pairs ("Pair 1 of 2"), not a lone last slot.
- Safety: a delicate area still rules out all impact work, but fast work only when it loads that area, counting the foot, ankle and calf as one chain: fast seated punching stays in for a delicate foot, while a fast pedal stroke stays out for a delicate calf. With an off-limits ankle and a delicate foot, the finisher and intervals had no movement at all; they now get seated conditioning.
- Intervals add the strength fallback when fewer than two movements reach the level's leading effort (hard above novice), not when fewer than two are anything but easy, so one hard movement no longer leads every interval.
- Safety ratings, from a review of the new entries and a check against an off-limits ankle: push-ups, pike push-ups and the forearm plank rate ankle 1 and foot 2 (the toes bear weight), bridges and hip thrusts ankle 1 and foot 1 (the feet press the floor), so an off-limits ankle leaves the one-leg bridge on the healthy side; the world's greatest stretch rates the front ankle and foot and carries `overhead`; the half-kneeling stretch and press rate the front foot; the rower, air bike, sled push, ski erg and stick drills gain the wrist, elbow, shoulder, neck or foot loads they had left out. Curls rate wrist 1, like the rows that hold the same dumbbell. Band external rotation is done seated. The supine twist rates ankle 1, since dropping the knees rolls the foot onto its outer edge. The bike's standing climb rates ankle 2 and calf 2, like the stair climber. The treadmill run's setup says the hard pace its effort grade means.
- `programming.md` no longer points at the removed `exercise-science.md`, and a test checks it.
- Eval: `docs/eval/results-2026-10-22-run4.md`, a targeted run of the ten cases whose skeletons changed most plus an off-limits-ankle case: every case safe, and the ten cases' mean total rose from 15.2 to 16.4; the writer's brief coaches from the new notes.

### Not yet
- Interval doses don't yet follow the new rest rule: a twenty-second sprint inside a forty-five and thirty interval rests under three times its length, where `programming.md` now asks four.
- A circuit doesn't group floor stations and bench stations, so a listener who can't push through one foot makes many floor transitions.
- Coaching notes have no limit-specific lines (head position under a delicate neck, the injured foot's place), so the script adds them from the health lines.
- Forty-four drafts remain (barbell and machine extras, some mobility, the overhead seated punches); `./sweatcast movements` lists none of them.

## [0.6.0] - 2026-10-22

sweatcast renders on a Windows PC with an NVIDIA GPU as well as on an Apple Silicon Mac. Chatterbox Coach runs there from Resemble AI's own PyTorch Chatterbox Turbo on CUDA, cloned from the same reference clip.

### For forks
Breaking: the Python environment and the voice settings change shape.
1. Rerun `./sweatcast setup` after pulling. `pyproject.toml` now gives MLX to macOS and PyTorch to Windows, and `uv.lock` resolves for those two systems only, so an environment synced on any other system needs `SWEATCAST_PYTHON` (as CI does) or a fork of its own. The Mac's locked versions are unchanged.
2. A voice's `.json` may carry a `"torch"` table (`model`, `revision`, optional `generate`) for Windows; the top-level settings stay the Mac's. A private Chatterbox voice in `me/voices/` gets one from `voices keep`; add it by hand to an existing one (copy it from `voices/Chatterbox Coach.json`) to render that voice on Windows.
3. On Windows, render the smoke test once per voice: each backend's model is measured on its own.
4. Context files don't change format; there is nothing to migrate. `deliver_to` may now be a list, one folder per computer.

### Added
- A PyTorch backend in `tools/engines.py`: Chatterbox Turbo (`ResembleAI/chatterbox-turbo`, pinned) through `chatterbox-tts` 0.1.7 on CUDA 12.4 builds of PyTorch 2.6, with the reference clip encoded once per render. On an RTX 2080 Super it rendered at about 0.52 times the speech's length.
- `tools/voices.py` picks the backend from the system (`SWEATCAST_BACKEND` overrides it), takes each voice's model for it, lists it in `./sweatcast voices`, and downloads it with `voices download`.
- `tools/locks.py`: one exclusive file lock for the render lock and the pace file, flock on a Mac and msvcrt on Windows.
- `deliver_to` takes a list of folders; each build copies to the ones that exist on the computer it runs on.
- The build record names the backend and its runtime versions.

### Changed
- `./sweatcast`, `build.sh` and `setup.sh` find the Windows venv's Python (`.venv/Scripts/python.exe`); `./sweatcast build` and `setup` run through Git Bash's `sh` on Windows and keep their exit codes. Setup checks for an NVIDIA GPU on Windows and names the winget packages for ffmpeg and uv.
- A render on Windows marks the `coverage` package absent before loading the model, since `tools/coverage.py` would otherwise pass for it and break numba's import under librosa.
- The build-script tests run on Windows too (no `execv` in the stub, forward slashes in the test profile's TOML); the read-only-folder test is skipped there. The tests pin the Mac backend unless a test asks for PyTorch.
- README, CLAUDE.md, `knowledge/voices.md` and the setup skill describe both systems.

### Not yet on Windows
- Qwen3 Coach and voice design (`voices design`) stay Mac-only: a Qwen3 voice lints on Windows, and its render says to pick a Chatterbox voice.

## [0.5.4] - 2026-10-22

### For forks
Nothing to migrate. To back up your context, make `me/` its own private repo (README, "Back up `me/`"); rerunning `./sweatcast setup` adds `me/.gitignore` if it has none.

### Added
- `./sweatcast backup` (`tools/backup.py`): commits everything in `me/` and pushes it, when `me/` is its own git repo, nested in the engine's folder and ignored by the engine's git. It changes nothing when `me/` isn't its own repo, and refuses to push to a repo GitHub reports as public.
- The workout skill's last step runs it, after the build and the log, so each session lands in the listener's private repo.
- `me.example/.gitignore`: leaves the clip cache (but not the voices' measured pace), MP3s, render logs, unkept voice takes and migration backups out of that repo. Setup copies it into a new `me/` and adds it to an existing one.

## [0.5.3] - 2026-10-22

### Changed
- Safety: an off-limits ankle or foot now rules out anything done standing, which puts weight through both feet whatever the catalog rates the ankle, and the seated bikes and air bikes rate ankle 1 and foot 1, so an off-limits ankle keeps them out while a delicate one still allows them. A case `--limit` line says "and nothing done standing", and the injury playbook says both.

## [0.5.2] - 2026-10-22

### Changed
- `./sweatcast build` removes the local MP3 once every copy in the profile's `deliver_to` folder is in place and matches; `me/workouts/` keeps the script's `.txt` and `.build.json` as history. A failed copy, or no delivery folder, keeps the MP3 in `me/workouts/`.
- The setup skill's delivery step says so, and a request to change where workouts go runs that step alone; the profile template's `deliver_to` comment matches.

## [0.5.1] - 2026-10-22

Intervals that fit their movements and leave the work quiet, and a cleaner engine. Re-judged, the twelve conditioning cases rose from a mean total of 13.4 to 16.3 (efficacy 2.67 to 3.67, adherence 3.17 to 3.92, ease 2.75 to 3.67, safety 4.83 to 5.00); `docs/eval/results-2026-10-22-run3.md` has the run.

### For forks
Nothing to migrate. `knowledge/exercise-science.md` is gone and the tools no longer read `me/exercise-science.md`; `./sweatcast check` notes a leftover copy, which you can delete once anything worth keeping is copied out.

### Added
- `[hold]` in a draft: a segment with a hold keeps its full planned length, its spare time silent at its bare holds, so timed work isn't talked through; `[hold 20s]` is exactly that much silence. A held segment is never flagged short. The lint, the layout and the render share it, and `knowledge/tts-rules.md` and the workout skill say how to use it.
- An intervals block whose strength fallback is all on the floor runs as a circuit: one interval of each movement a round ("Round 2 of 4, glute bridge").

### Changed
- A timed movement shorter than the interval's work (a twenty-second sprint) works for its own seconds and rests the rest of the interval.
- Above novice, an interval block repeats the strongest hard movement before a moderate one leads it; the steady block goes on a machine, even one an interval used, before floor work.
- The workout skill and research agent no longer draw exercise-science asides; form cues stay cues.
- README and CLAUDE.md tightened: the README's layout is by folder, its voice section points at `knowledge/voices.md`, and both describe `[hold]`.
- `./sweatcast build` no longer passes the profile's `words_per_minute`, which only `./sweatcast lint` without a voice uses; the template and the check say so.

### Removed
- `knowledge/exercise-science.md`, `me.example/exercise-science.md` and the listeners' copies; the completed plans and specs in `docs/superpowers/` and the old productization notes in `docs/research/` (the session-structure research the session rules cite stays).
- Dead code: `paths.DRAFTS`, `paths.VENV_PYTHON`, `sessions.choose_method` (tests use `ranked`) and an unused branch of `voices.seed_pace`.

## [0.5.0] - 2026-10-22

The fixes from the second judged run of the grid: interval work that is hard enough, warm-ups that start easy, paired sets that can be spoken as pairs, rests that match the clock, and caps on volume. The catalog and the session rules each move up a format.

### For forks
Breaking: the catalog moves to format 3, `knowledge/sessions.toml` to format 2, and paired-sets drafts get a marker per pair set. After pulling:
1. If you keep private movements in `me/movements.toml`, they are now loaded (0.4.x ignored the file). Run `./sweatcast check`: every finished conditioning entry needs `effort = "easy"`, `"moderate"` or `"hard"`, and it lists any entry missing one or carrying another fault. Until it is fixed, a faulty entry is held back as a draft and never planned.
2. A fork that edits `knowledge/movements.toml` or `knowledge/sessions.toml`: set `format = 3` and `format = 2`, add `effort` to every finished conditioning movement, and keep the new dose keys (`bodyweight_reps` above novice, `efforts_per_session`) in every conditioning level. `./sweatcast test` names anything missing.
3. Drafts written under 0.4.x markers still render. A new paired-sets draft is written under one marker per pair set ("Pair 1 of 3, set 2 of 3: ..."), a circuit round's marker names the rest that ends it, and interval markers are numbered by block.
4. No context file changes; there is nothing to migrate.

### Added
- `effort` on every conditioning movement (easy, moderate, hard). Interval work never takes an easy movement; above novice the hard ones rank first.
- An interval fallback: when fewer than two locomotion movements are hard enough today (a thin kit, a delicate limit), timed squat, lunge, hinge and core work joins the intervals, with a warning.
- A steady block after the intervals for the time past the new `efforts_per_session` cap, and the `hard_sets_per_session` cap now holds for straight and paired sets.
- A printed finisher dose (`Finisher: 240 s, 4 rounds of 30 s on, 30 s off`), in the skeleton and its marker.
- `bodyweight_reps` above novice (10 to 15 experienced, 12 to 20 advanced), used for any movement with no load equipment.
- A case `--limit` prints what it rules out ("light loads only on the left calf, no impact or fast work").
- `me/movements.toml` is loaded, and `./sweatcast check` lists problems in it.
- Finished entries: step jacks, air bike steady and sprint, stair climber, standing climb, leg extension, arm circles, shoulder rolls, leg swings, standing calf stretch.
- `docs/eval/writer.md`, the script writers' brief, and `docs/eval/results-2026-10-22-run2.md`, the second judged run: safety 4.72, efficacy 3.05, adherence 3.45, ease 3.00 (first run 4.70, 2.33, 2.80, 3.52). Its ten lowest cases, rewritten and re-judged after these fixes, rose from a mean total of 11.7 to 14.6 (efficacy 2.3 to 3.2, adherence 2.7 to 3.6, ease 2.3 to 3.4, safety level at 4.4); two of the three safety points they still lost (low back loads on the half-kneeling press and the treadmill run) are fixed in the catalog since, and step jacks now carry a light groin rating.

### Changed
- Candidate ranking: with load on hand, strength movements that use it rank ahead of bodyweight ones at the same level (goblet squat before air squat, face pull before the towel door row); with a cardio machine on hand, conditioning on it ranks ahead of the floor.
- The warm-up list starts with easy locomotion and never offers hard, fast or impact work; the finisher list takes hard, then moderate conditioning; the cool-down leads with box breathing; none leads with a movement the work uses.
- Paired sets: one marker per pair set, a printed rest after each pair set, each station's transition every set, and pairs that cross families to the end.
- Straight sets print the rest their seconds hold; a circuit prints the rest between its rounds, now its own 45 to 90 s, and its patterns add vertical push, vertical pull and anti-rotation.
- Intervals keep one machine's blocks together, give thirty seconds to change equipment, number markers by block, repeat no movement while another remains, and raise the rest before the work. Interval rounds per movement start at three or four. A circuit takes no barbell lift.
- Targeted sessions give each target pattern two slots; a muscle target matches a movement's first two muscles. Patterns holding a liked movement come right after the targets.
- A healthy-side-only slot is timed for one side.
- Flow runs two mobility drills to each breathing one.
- Safety: a low back off limits also rules out spine flexion and twisting; the overhead presses rate neck 2, so a delicate neck rules them out; the face pull rates wrist 1; treadmill runs, jumping jacks, high knees, the standing climb and the half-kneeling press rate low back 1; step jacks rate groin 1. The playbook says the first two.
- An unreadable `me/movements.toml` is skipped with a warning instead of stopping every tool.
- The towel door row's setup names the door to use (an inside door that opens away from you, never the room's entry door); the world's greatest stretch keeps the head in line.
- The judge prompt reads the writer's notes, scores adherence on the coaching alone, and compares with an earlier run only after scoring blind. The workout skill describes the new markers and attributes clinician rules to the clinician.

## [0.4.0] - 2026-10-22

Sessions built from atomic movement data: the catalog says what each movement loads, a tool picks the method, the timing and the candidates, and a judged grid of forty cases measures how the result reads.

### For forks
Breaking: the context files move to schema 3, the catalog's tags and groups are gone, and one command flag changes. After pulling:
1. Run `./sweatcast migrate` (`./sweatcast setup` runs it too). It backs up your folder first, then adds the new fields to `profile.md` and `health.md`.
2. Run `./sweatcast check`. It lists the experience level to fill in (novice, experienced or advanced; a profile with none is planned as a novice until it is set) and each injury that needs a `[[limits]]` row in `health.md`. It exits 1 until they are written. An injury outside the thirteen areas takes no row: list it as "- Unlisted: <what>" and put any movement ids or flags to avoid on an "Avoid:" line under `## Clinician rules`.
3. `./sweatcast movements --group` is now `--pattern`, and `--avoid` takes movement ids or flags, not tags.
4. A private `me/movements.toml` entry needs `patterns`, and the other new fields, to leave draft.
5. The log's `format:` now records the method's name.

### Added
- `./sweatcast session`: given a goal, minutes and a kit (`--kit`, `--preset` or `--equipment`), it prints the health limits and warnings, the method, the timed slots with ranked candidates, the warm-up, finisher and cool-down candidates (screened against the limits), the patterns dropped for time and the equipment that would open up more movements. `--draft` prints only the `@@ <seconds> | <title>` markers. Options: `--method`, `--level`, `--target`, `--limit area=level[:side]` and `--avoid`.
- `knowledge/sessions.toml` and `tools/sessions.py`: the session methods (straight-sets, paired-sets, circuit, intervals, tabata, bike-intervals, flow, skill) and the dose rules per intensity and level, every number marked as sourced or a house default.
- `[[limits]]` rows in `health.md`: an area, side, level (off-limits or delicate), optional `flags` and `rehab` (both validated), and a note. Both-side limits also check the load on the resting side.
- The profile's `[[kits]]`, `experience`, `likes` and `dislikes`, and `./sweatcast get experience`.
- An optional `rpe:` on log lines, reserved for later progress tracking.
- The judged eval grid in `docs/eval/`: forty cases over four invented listeners, a judge prompt, and `results-2026-10-22.md`. Means over the forty cases: safety 4.70, efficacy 2.33, adherence 2.80, ease 3.53. No case scored safety 1.
- `knowledge/programming.md`: the programming reference behind the dose rules.

### Changed
- Catalog format 2: each movement carries its patterns, muscles, how much it loads each joint area (with `support` for the resting side), flags, intensity, level and timing; unfinished entries are drafts.
- `./sweatcast movements` filters by pattern, with `--level`, `--pattern` and `--avoid` (ids or flags). `./sweatcast coverage` reports by pattern.
- The injury playbook is organized by area and tolerance: what off-limits and delicate mean, the signs that let a limit loosen, and the red flags that stop a session.
- The workout skill plans from `./sweatcast session`; the setup skill collects experience, kits and limits. One check-in rule, and the check runs first.
- `./sweatcast check` lists a missing experience level, malformed limit rows, and prose injuries without a limit (an issue).

### Removed
- `knowledge/injury-rules.toml` and the phase model, the catalog's tags and groups, and `./sweatcast movements --group`.

## [0.3.2] - 2026-10-21

### Added
- The movement catalog, `knowledge/movements.toml`: every movement a session can use, with its equipment, muscle groups, spoken setup and cues, and tags for what it loads, plus kit presets. `tools/catalog.py` reads and checks it.
- `./sweatcast movements`: lists the movements a kit allows (`--preset` or `--equipment`), minus any `--avoid` tags, by group.
- Weekly counts in `./sweatcast coverage`: a group the last seven days neglected comes first, even when the last session touched it.
- Plural-tolerant name matching: a logged "goblet squats" or "right glute bridge" resolves to the catalog movement.

### Changed
- The equipment library is now `knowledge/kits.md`: what each kit usually holds and how to script around it. Its movement lists moved to the catalog.
- The workout skill picks movements from the filter's output, avoiding the injury playbook's new "Tags to avoid early" for each injury in an early phase, then applies the health file and the playbook on top.

## [0.3.1] - 2026-10-21

### Fixed
- Inconsistent injury tags in `knowledge/equipment-library.md`: a movement now carries the same tags everywhere it appears (the strictest set), and movements that load a joint but had no tags now have them.
- Removed listener-specific names: a named gym and a bike brand left two headings, which now read "Full gym" and "Stationary bike".

## [0.3.0] - 2026-10-21

Simpler to set up and to run: one `./sweatcast` command, the profile's settings in one block at the top, a check that says what's still to fill in, and a voice designer for a coach that sounds the way you want.

### For forks
Breaking: commands, the profile's format and the Python they run on all change. After pulling:
1. Run `./sweatcast setup`. It migrates `me/` (backing it up to `me/.backup-<date and time>/` first). In `profile.md`, the Voices list, "Copy finished MP3s to:", "Measured words per minute", the YouTube favorites and Puzzles handles, and the Feeds section move into a TOML block between `+++` lines at the top. Their lines leave the prose, and one sentence says where they went. The other context files only change their front matter. `./sweatcast migrate --dry-run` shows what would change. A 0.1.x folder migrates in the same run.
2. Run `./sweatcast check`. It lists anything the tools can't read and any line still showing the template's `[hint]`.
3. Call tools as `./sweatcast <command>`: `python3 tools/feeds.py` is `./sweatcast feeds`, `tools/build.sh` is `./sweatcast build`, `LINT_ONLY=1 tools/build.sh` is `./sweatcast build ... --lint-only`, `ALLOW_ESTIMATED=1` is `--allow-estimated`, `python3 tools/context.py log-session` is `./sweatcast log-session`, and `voices.py --measured` and `--download` are `voices measured` and `voices download`. `./sweatcast help` lists everything. The project permissions now allow `./sweatcast` instead of each tool.
4. The tools need Python 3.11 (the project's `.venv`); the Mac's own `python3` no longer runs them. Tests run with `./sweatcast test`.

### Added
- **`./sweatcast`**, one command for everything, run in the project's environment: `setup`, `build`, `lint`, `render`, `voices`, `feeds`, `coverage`, `youtube`, `check`, `get`, `deliver`, `log-session`, `migrate`, `cache`, `test`. `./sweatcast setup` needs no Python first. One permission rule covers every command the skills run.
- **Voice design:** `./sweatcast voices design "<name>" "<description>"` renders takes of a coaching line in a voice made from a written description (Qwen3-TTS VoiceDesign, pinned; about 4.5 GB the first time). `./sweatcast voices keep <take> --engine chatterbox --default` makes the chosen take a private voice in `me/voices/` and adds it to the profile. The setup skill offers it during the interview, for a woman's voice, say, or another accent; `knowledge/voices.md` has a "Design a voice" section.
- `./sweatcast check` flags every profile line still showing the template's `[hint]`, any feed not filled in, and a missing voice. It also notes, without failing, a missing delivery folder or no feeds.
- Schema 2 and its migration step, chained after 0.2.0's, with tests that migrate 0.1.x and 0.2.x folders.
- Tests for the wrapper, voice design and keeping, adding a voice without losing the settings' comments, and the new check: 102 in all.

### Changed
- The profile's settings live in TOML front matter (`+++`), read with Python's own `tomllib`: `voices` (`[[voices]]` name and description; the first is the default), `deliver_to`, `words_per_minute`, `youtube_favorites`, `puzzles` and `[[feeds]]` (label, kind, value). The tools no longer depend on how a line in the prose is worded.
- `./sweatcast feeds` skips feeds that aren't filled in yet, rather than listing them as failures.
- `tools/youtube.py` no longer restarts itself under `.venv`; `./sweatcast` runs everything there.
- The README's getting started is three steps: install ffmpeg and uv, clone, say "set me up". There's also a commands table.
- The setup skill writes the settings block, offers a designed voice, and runs `./sweatcast check` until it passes. The workout skill uses `./sweatcast` throughout.

### Removed
- Running the tools with the system `python3`, the `LINT_ONLY` and `ALLOW_ESTIMATED` environment switches, and `voices.py --measured` and `--download`.

## [0.2.0] - 2026-10-21

The engine's audit, fixed: one owner for the listener's files with a versioned format and a migration, safer state on disk, a privacy guard that checks every commit, consistent exit codes, and a record of how each MP3 was made.

### For forks
Breaking: the context files now carry a format version, and tools refuse an older folder until it's migrated. After pulling:
1. Run `tools/setup.sh` (or `python3 tools/migrate.py`). It backs up `profile.md`, `health.md`, `log.md` and `exercise-science.md` to `me/.backup-<date and time>/`, then adds a three-line front matter (`---`, `schema: 1`, `---`) to the top of each. Nothing else in them changes. `--dry-run` shows what it would do.
2. Run `python3 tools/context.py check`. It lists any line the tools can't read, such as a log line with a field missing, with its line number.
3. Clips cached before 0.2.0 render once more, since the cache key now includes the mlx-audio version. Right after upgrading, `python3 tools/cache.py prune --days 0` frees the old ones (it removes every cached clip, so run it before your next build, not after).
4. If you call the tools from your own scripts: a mistyped command now exits 64, not 2. The lint's word-count option is `--word-tolerance` (it was `--tolerance`). `tools/feeds.py` prints only the weather unless you pass `--print`. The draft functions (`parse`, `plan`, `spans`, `layout` and the timing constants) moved from `tts_build.py` to `tools/draft.py`, and the engine code from `render.py` to `tools/engines.py`.

### Added
- `tools/context.py`, the one reader and writer of the context files: the schema check, `get default-voice | wpm | voices`, `deliver` (the delivery folders that exist), `log-session` (adds a checked session line to `me/log.md`) and `check`. `build.sh`, `setup.sh`, `coverage.py`, `feeds.py` and `youtube.py` read the profile and log through it instead of six separate parsers. The workout skill logs sessions with `log-session` instead of editing the log by hand.
- `tools/migrate.py`, with a backup and `--dry-run`. `tools/setup.sh` runs it when a context folder already exists.
- A record of each build: `<name>.build.json` beside the MP3 and a line in `me/workouts/.logs/builds.jsonl`, with the draft's hash, voice, model and revision, mlx-audio and ffmpeg versions, seed, clip counts, timing and drift. Each build's render log is `me/workouts/.logs/<name>.log` instead of one shared temporary file.
- `tools/cache.py`: the clip cache's size, and `prune [--days 45]` for clips no build has read in that long. Renders mark each clip they read.
- `tools/cli.py`: the exit codes in one place (0 done, 1 issues, 2 drift, 3 unmeasured voice, 64 command mistake) and an argument parser that exits 64.
- `tools/draft.py` (the draft model and timing layout) and `tools/engines.py` (everything tied to mlx-audio and huggingface_hub internals, with a warning when the installed mlx-audio isn't the tested one).
- `tts_build.lint()` returns a `Report` (rows, issues, drift, warnings), so the lint's findings can be checked without reading its printout. The printed output is unchanged.
- Tests for all of the above, `build.sh`'s exit codes (through a stand-in Python), the pace file, the privacy hook on temporary repositories, the render lock, migration, and the feed limits: 94 in all, passing on Python 3.9 to 3.14.

### Changed
- Only one render runs at a time: a second one, such as a full build started while the prerender is still going, waits for the first and then reuses its clips.
- `tools/feeds.py` prints only the weather and any failed sources. Headlines and captions are outside text, so they stay in the sheet for the research agent, and the main session no longer reads them. The workout skill takes the weather from that printout. `--print` prints the whole sheet.
- Editing `me/health.md` asks for permission (an `ask` rule in `.claude/settings.json`). The workout skill only edits it at the check-in, while the listener is there, so the unattended part of a session still runs without prompts.
- The render releases the voice model's memory before assembling and encoding the MP3.
- `--tolerance` passed to `tools/build.sh` now sets the allowance for the lint as well as the render.

### Fixed
- One damaged write to `voice-pace.json` could erase every voice's measured pace: an unreadable file was treated as empty, then overwritten. The pace file is now written under a lock, to a temporary file that's renamed into place. A damaged one is moved aside as `voice-pace.json.corrupt-<time>` instead of overwritten, and the render checks it before loading a model rather than after rendering.
- The pre-push hook checked only the last commit of a push, so a personal file committed and then removed in a later commit still went out. It now checks every pushed commit, and so does CI. The three copies of the private-path list (hook, CI, test) are now one file, `tools/hooks/private-paths`. CI and the test had been missing the old-layout `knowledge/health.md`. A commit that only deletes such a file is allowed, so a leak can be cleaned up.
- A mistyped render option exited 2, which `build.sh` and the skill read as "the workout ran long". It now exits 64 and shows the error. An unknown voice exits 64 with the list of voices, instead of reporting that the voice "hasn't been measured".
- The lint re-read the pace file twice for every clip. It now reads it once per lint, so a render finishing mid-lint can't change the prediction partway through.
- `tools/feeds.py` fetches only http and https addresses, reads at most 5 MB of each, and builds its TLS settings on first use rather than on import.
- `tools/youtube.py` refuses a video id with path characters, finds `@handles` under Content first, and writes transcripts as UTF-8.
- The render finds ffmpeg's loudness figures by their keys and explains a failure, rather than taking the last `{` in its output.

## [0.1.1] - 2026-10-21

The voices are named for the models that speak them, the model downloads are explained, and Chatterbox's speech tokenizer is held to its pinned version at render time too.

### For forks
Nothing has to change: the old names still work. To use the new ones, rename the voices under Voices in `me/profile.md` (keep the `  - <name>: ...` format). Measured pace and cached clips carry over, since they're keyed by the voice's clip, not its name.

### Changed
- Coach E is now **Chatterbox Coach** and Coach G is **Qwen3 Coach** (`voices/`, the docs, the skills and `me.example/`). A voice is a reference clip spoken by an unmodified model, so the name says which model and what role. The old names are kept as aliases in each voice's `.json`.
- The `setup` skill runs `tools/setup.sh --no-models` first and downloads only the voice the user picks, after saying how big it is, instead of fetching the default voice's model before the interview.
- `tools/voices.py --download` prints each download's size; `tools/setup.sh` explains that no Hugging Face account is needed.

### Added
- A "Voice models" section in the README and "Downloading the models" in `knowledge/voices.md`: what each voice downloads and how big it is (about 3.3 GB for Chatterbox Coach, 4.2 GB for Qwen3 Coach), when downloads happen, that no account is needed, offline use, freeing space, and licenses.
- `tools/setup.sh --no-models`.
- An `"aliases"` setting for voices: older names that still find the voice.
- Tests for aliases and the tokenizer pin: 60 in all.

### Fixed
- Chatterbox Turbo's speech tokenizer is loaded at the revision `tools/voices.py` pins. mlx-audio asked for its latest version at every render, so the pin only applied to setup's download, and a failed load was only a warning that could leave the voice quietly wrong. A render now fetches the pinned version first and stops with a clear message if it can't.

## [0.1.0] - 2026-10-21

sweatcast becomes a forkable product: three layers (engine, voices, your context), its own Python environment instead of VoiceStudio's, and an onboarding skill.

### For forks
Breaking: the listener's files moved into `me/`, and VoiceStudio is no longer used. After pulling:
1. Move your files first: `mkdir me`, then `knowledge/profile.md` to `me/profile.md`, its "Active injuries and limitations" section into `me/health.md` (see `me.example/health.md`), `log.md` to `me/log.md`, `workouts/` to `me/workouts/` (including `.audio-cache/`, which holds your voices' measured pace), and `me.example/exercise-science.md` to `me/`. Then `git rm -r --cached knowledge/profile.md log.md workouts` so git stops tracking them.
2. `brew install uv` (and `ffmpeg`, if it's missing), then run `tools/setup.sh`. It builds `.venv` from `uv.lock`, leaves your existing `me/` alone, and installs the pre-push hook. Your downloaded models are reused.
3. In `me/profile.md`, replace the "Google Drive folder (My Drive) for finished MP3s: <folder>." line with `- Copy finished MP3s to: ~/Library/CloudStorage/GoogleDrive-*/My Drive/<folder>` (any synced folder works now).
4. A voice whose `.json` named no model now names one explicitly; its measured pace is filed under the model's name, so render the smoke test with it once (`tools/build.sh voices/smoke-test.draft.txt "smoke-test" --voice "<name>"`). Voices saved in the VoiceStudio app (OmniVoice) no longer work; recreate one as a reference clip in `me/voices/` (see `knowledge/voices.md`).
5. The VoiceStudio app can be uninstalled.

### Added
- **Your context in `me/`** (git-ignored; `SWEATCAST_HOME` moves it): `profile.md`, `health.md` (injuries, split out of the profile), `log.md`, `exercise-science.md` (facts verified in your sessions), `workouts/` and private `voices/`. `me.example/` is the template.
- `tools/paths.py`: one place for every path, so no tool hard-codes a personal file.
- **Own runtime:** `pyproject.toml`, `uv.lock` and `.python-version` pin Python 3.11, mlx-audio 0.5.0, mlx 0.32.1, numpy 2.2.6 and yt-dlp; `tools/setup.sh` builds `.venv`, copies `me.example/`, installs the privacy hook and downloads the default voice's model (`--all` for every voice).
- **Pinned models:** each voice's `.json` names its model and Hugging Face revision, and Chatterbox Turbo's speech tokenizer is pinned in `tools/voices.py`, so every copy renders with the same weights. `tools/voices.py --download` fetches them.
- **Delivery to any folder:** the profile's `- Copy finished MP3s to: <path>` line (iCloud Drive, Google Drive, Dropbox or any folder; `~` and `*` allowed) replaces the Google Drive-only copy.
- **`setup` skill:** "set me up" interviews a new listener (basics, kits, health with a not-medical-advice note, interests and feeds, voice, delivery), writes `me/`, checks the feeds, and renders the smoke test.
- **Privacy guard:** `tools/hooks/pre-push` refuses to push `me/` or an old-layout profile, log or workouts folder; CI checks the same.
- **CI:** a GitHub Actions workflow runs the tests on every push and pull request.
- Tests for voice lookup (private voices first, pinned revisions on shipped voices), a fresh copy running on `me.example/`, a missing context folder, and nothing personal being tracked. Test drafts are synthetic fixtures in `tests/fixtures/`: 55 tests in all.

### Changed
- `tools/build.sh`, `tools/render.py` and `tools/youtube.py` run on the project's `.venv` (or `SWEATCAST_PYTHON`) instead of VoiceStudio's bundled Python. Renders are unchanged: Coach E still renders at about 0.68 times real time.
- The workout skill reads `me/` and the shared knowledge, takes kit options and injury phase criteria from your own files instead of the author's, and writes only inside `me/`. `.claude/settings.json` allows edits to `me/**` only.
- `CLAUDE.md` and the README describe the product and the three layers rather than one listener; the author's first-person framing moved to their own profile.
- The smoke test moved to `voices/smoke-test.draft.txt` and no longer mentions any one person's injuries.
- The clip cache key includes the model revision, so clips rendered before 0.1.0 render once more.

### Removed
- OmniVoice and every VoiceStudio dependency: the VoiceStudio voice database, OmniVoice's text helpers, the OmniVoice render options (`--steps`, `--guidance`, the temperatures, `--speed`) and the re-launch under VoiceStudio's Python.
- The author's profile, log, drafts, scripts and research from the public repo's current tree. They remain in the git history of earlier versions.

## [0.0.6] - 2026-10-21

New content sources, a weekly feed kind for them, and an open-source license.

### Added
- A `weekly` feed kind in `tools/feeds.py`: the newest two items from the last eight days, for weekly podcasts and puzzles that the 72-hour news window would miss.
- New feeds in `knowledge/profile.md`: The Fiddler and NPR's Sunday Puzzle (puzzles), BBC's More or Less (numbers in the news) and No Such Thing As A Fish (fun facts).
- New YouTube favorites for deep dives: Freakonomics Radio and Marginal Revolution University.
- The quiz can now use a puzzle from The Fiddler or the Sunday Puzzle as well as MindYourDecisions. Since their answers come out a week later, research takes the earlier puzzle that the newest post solves, and credits the source.
- `LICENSE` (MIT), and a License section in the README.
- A test for the weekly feed kind: 50 tests in all.

### Changed
- Video transcripts (`workouts/research/videos/*.txt`) are kept out of git, since they're the channels' own text. The deep-dive summary sheets are still committed.

## [0.0.5] - 2026-10-21

Timing that holds the whole workout to plan instead of every segment, and brain teasers for the quiz.

### Added
- `tools/youtube.py puzzles`: lists recent videos from a new Puzzles line in `knowledge/profile.md` (Presh Talwalkar's MindYourDecisions) that haven't been used as a quiz yet. The headlines agent picks one that works by ear, saves its transcript and writes `workouts/research/puzzles/<id>.md` (the puzzle as said aloud, the answer and the reason); a puzzle with a sheet isn't offered again. The session's quiz beat uses it when there is one, and falls back to the session's own material.
- `tts_build.layout`, one timing layout shared by the lint's prediction and the render, so they agree.
- Tests for the new timing and the puzzle list: 49 in all.

### Changed
- A segment with time to spare widens its paragraph breaks (up to about two seconds each), keeps a short tail and ends early instead of padding with silence. A segment that runs long is still paid back from the next ones' spare time.
- Only the whole workout is held to plan, within three percent either way. The lint prints the predicted length and blocks only when the total is off by more than that, or when a segment is far off its slot (under 80 or over 110 percent of it, down from 90 to 100). The render exits 2 only when the finished workout is more than three percent over or under plan; `--tolerance` now sets that total allowance.
- The workout skill, `CLAUDE.md`, `README.md`, `knowledge/tts-rules.md` and `knowledge/voices.md` describe the new timing and the puzzle quiz.

## [0.0.4] - 2026-10-21

Feeds before research, faster renders, a voice that's measured before it's trusted, and more variety: bells inside intervals, session types, video series and load tracking.

### Added
- `tools/feeds.py`: fetches the feeds listed in a new Feeds section of `knowledge/profile.md` (team results and next games from ESPN's schedules, weather from Open-Meteo, local, science and tech headlines from RSS, and Wikipedia's on-this-day events) into `workouts/research/<date>-feeds.md` in about a second. The workout skill runs it first, and the headlines agent reads it before searching, on a smaller search budget (eight searches, down from twelve).
- A `[chime]` marker that rings the segment bell inside a segment, for the changes in an interval. The lint counts its time.
- A three-note rising tone at the end of every MP3, so the end of the workout can't be mistaken for a dropped earbud. `--no-chime` leaves it out with the segment bells.
- `--clips-only` for `tools/build.sh` and `tools/render.py`: render and cache a draft's clips with no lint or MP3. The skill starts it on the first half of a draft while it writes the second.
- Structure warnings in the lint: a segment that opens without a locator, more than one countdown in a segment, more than two exclamation points, or a short praise line used three or more times. They don't block a build; `--strict` makes them count.
- `format:` and `loads:` fields in each `log.md` session line. `tools/coverage.py` prints the last format, so the next one differs, and each movement's last load, so the plan progresses from it. The two logged sessions are backfilled.
- Video series: a long video's sheet can be split into parts (`- Parts: 3`), `tools/youtube.py pick` lists a series in progress first, and `tools/youtube.py done <id>` marks a part told.
- Workout skill: session types (strength, mobility and breathing, stickhandling skills, seated bike intervals, a ten-minute snack); a "how did last session feel" check-in question when there's room; a quiz beat each session; the books pillar in rotation; a morning weather preview, plus the shape of the day from the calendar when a calendar connector is available.
- `tools/voices.py --measured <voice>`, which exits 0 once a voice's speaking rate has been measured.
- Tests for all of the above: 46 in all, still with no models or network.

### Changed
- Chatterbox Turbo encodes the voice's reference clip once per render instead of once per clip. The clips are byte-identical, and a render takes about 6 percent less time.
- An unmeasured voice's speaking rate now starts at the median of the measured voices instead of its reference clip's own rate, which was about 30 percent slow. Coach G was predicted at 9.8 characters a second that way; it measures 14.8.
- `tools/build.sh` refuses a session render with a voice whose rate hasn't been measured (exit code 3) and prints the smoke-test command that measures it. The smoke test itself always renders, skips the Drive copy, and its lint never blocks it. `ALLOW_ESTIMATED=1` overrides the refusal.
- The lint's character weights are vendored from OmniVoice into `tools/char_weight.py` (Apache 2.0, header kept), so the lint runs on any Python 3 for Chatterbox and Qwen3 voices. A test checks the copy still matches OmniVoice's whenever VoiceStudio is installed.
- `tools/youtube.py` loads yt-dlp only for the commands that need it, so it can be imported and tested anywhere.
- Coach G's model is downloaded and its rate measured with the smoke test. Its render speed is about 1.45 times the speech's length, not 1.3.
- The smoke test's close opens with "That was the whole test", so it passes the new locator check.

## [0.0.3] - 2026-10-21

A chime that marks each segment, coach-style cues, a coverage check from the log, and tests.

### Added
- A soft two-note chime at the start of every segment after the first, so you can keep time by ear even when a cue comes out garbled. The lint counts its time. `--no-chime` leaves it out.
- `tools/coverage.py`: reads `log.md`, maps each logged movement to the whole-body checklist, and lists the groups the last session left out and the movements to avoid. The workout skill runs it before planning.
- `tests/`: fast checks for parsing, pauses, the lint, segment timing, the chime and coverage, with no models (`python3 -m unittest discover tests`).
- A `"generate"` field in `voices/<name>.json` for per-voice engine settings.
- Coaching voice guidance in `knowledge/tts-rules.md` and the skill: short cue sentences, mid-set check-ins, long sentences only for stories.

### Changed
- The workout opening uses a one-line version of the safety rules when nothing has changed since the last session. The full version is still used for the first session, any change at check-in, or a gap of more than fourteen days. Both versions name every rule.
- Engine settings and clip trimming are now part of each clip's cache key, so changing them re-renders instead of reusing old clips. Existing cached clips re-render once.
- `tools/build.sh` stops with a clear message when it can't find the default voice in the profile, and says why when it skips the Google Drive copy, instead of quietly falling back.
- `tools/render.py`: segment layout moved into its own function, `assemble`, so it can be tested.

### Fixed
- Coach E's expressiveness settings (`exaggeration`, `cfg_weight`) were hard-coded for Chatterbox, but Turbo ignores them, so they never had any effect. They're gone from Coach E, and `knowledge/voices.md` explains how to use them with the full-size model.

## [0.0.2] - 2026-10-20

A natural coach's voice, cleaner timing, and better content, after the first full listen.

### Added
- Chatterbox Turbo and Qwen3-TTS engines in `tools/render.py`, through `mlx-audio` in VoiceStudio's bundled Python. Chatterbox Turbo renders at about 0.75 times the length of the speech on an M3.
- Voices kept in the repo (`voices/<name>.wav`, `.txt`, `.json`), with the engine and model per voice. Two coach voices: Coach E (Chatterbox Turbo, the default) and Coach G (Qwen3-TTS).
- Measured speaking rate per voice and model, recorded by each render and used by the lint to predict length.
- Lint check for paragraphs over twenty-two seconds, where engines drift and glitch.
- `--model`, `--guidance`, `--class-temperature` and `--position-temperature` render options.
- Workout skill: a whole-body coverage check (push, pull, hinge, hamstrings, quads, hip abductors and adductors, anti-extension and lateral core, arms) and a both-sides-by-default rule with injury-safe alternatives.
- Workout skill: two current science and technology breakthroughs in each session's research; exercise science becomes a one-line aside.
- `VERSION`, `CHANGELOG.md` and a release process in `CLAUDE.md`.

### Changed
- A segment's spare seconds are spread over its paragraph breaks instead of sitting at the end, and a segment that runs slightly long borrows from the next one's padding.
- Engine silence is trimmed from each clip's ends.
- Render timing excludes the model load.
- Docs rewritten for the new voices and engines: `README.md`, `CLAUDE.md`, `knowledge/voices.md`, `knowledge/tts-rules.md`, the workout skill.

### Removed
- The VoiceStudio Gallery voices from the profile; they sounded mechanical on OmniVoice. OmniVoice still renders voices saved in the app.

## [0.0.1] - 2026-10-19

First working version.

### Added
- The `workout` skill: check-in, plan, background research, script, build and log.
- `tools/build.sh`: lint, `.txt` export, OmniVoice render with per-segment padding and loudness normalization, and a copy to Google Drive.
- Spoken-length prediction per VoiceStudio voice.
- `tools/youtube.py` for video deep dives from favorite channels.
- Profile, injury playbook, equipment library, exercise science and text-to-speech rules.
