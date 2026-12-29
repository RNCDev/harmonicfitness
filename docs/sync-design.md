# Keeping a listener's folder in step: one computer, many computers, and the web app

**Status:** built in 0.101.0 (2026-11-30), except the web app's own merging (below, and `ROADMAP.md`). Before it,
0.100.1's `./harmonicfitness sync` compared whole files with the web app, carried the newest five workout MP3s both
ways, signed in with a password or a one-time link, and kept to one account per computer. This page is the design as
it shipped; the code is the final word.

## The question

A listener may make workouts on the web app, and in Claude Code, Codex or Antigravity on any number of computers. How
do their profile, health, log, workouts and MP3s stay the same everywhere? And how does someone who never wants an
account keep everything working?

## What a real sync showed

A computer's first sync with the web app after three weeks apart found seven files changed on both sides. One was
a real disagreement: the kit had been edited on the web app. The other six weren't:

- **Four were logs that only grow** (`log.md`, `told.jsonl`, `interests.jsonl`, `builds.jsonl`). Each side had added
  lines. That's two sets of additions, not a conflict, but a sync that compares whole files can't tell.
- **One was a computed number written as text:** an interest's strength in `content.md`'s `## Learned from you`
  section, which `./harmonicfitness interests` works out from `interests.jsonl` and which fades by the day. Two
  computers that work it out on different days disagree.
- **One was template wording** in `profile.md`, from the version of the template the file was made with.

`settings.toml` also came down from the web app over the computer's own copy, and it holds what belongs to one
computer: `deliver_to` paths, the audio routes, `keep_mp3`.

So the transport works. What's missing is knowing that the folder holds several kinds of data, and that each kind has
its own right way to come together.

## Principles

1. **Every copy of the folder is whole.** A computer never needs the web app to brief, build or play a workout, and
   the web app never needs a computer. Sync only brings copies together. It is never something a workout waits on,
   except for the one safety rule below.
2. **One hub, never a mesh.** With an account, the web app is the hub and every computer syncs only with it. The web
   app is always on, knows who the listener is, and already stores each file with a version number, accepting a write
   only over the version the writer last saw. Computers never sync with each other directly.
3. **Each kind of data has one merge rule,** written once in a table (below). Most kinds can't
   conflict at all.
4. **With an account, the web app wins a conflict.** When the same setting or section changed on both sides, the web
   app's copy is kept and the computer's is saved aside in `me/web/conflicts/`, where the listener can take back what
   they want.
   **The one exception is `health.md`, which a machine never settles.** If the web app simply won, a limit added on
   the computer would be lost, and the next workout could load an injury. So if both sides changed it, the listener
   says which limits hold, and no workout is briefed until they do.
5. **What belongs to one computer never leaves it:** keys, delivery folders, audio routes, models, the clip cache.
6. **Sync runs at the moments a workout already has,** not when the listener remembers. It pulls before the check-in
   and pushes after the session is logged, so nothing runs in the background and there's no screen to watch.
7. **A computer proves who it is with its own key,** made once in the web app's Settings, which only syncs and
   can be taken back at any time.

## The two modes

| | This computer alone | An account, any number of computers |
|---|---|---|
| Who it's for | Anyone who wants to stay local. The default. | Someone who also uses the web app, or has more than one computer. |
| The hub | None | The web app |
| How copies come together | Nothing to bring together | `./harmonicfitness sync`, with the merge rules below |
| When it runs | Never | Both ways, before the check-in and after the session is logged |
| Sign-in | None | A key for this computer, in `me/.env` |
| MP3s | Delivered to its folders; as many kept here as the listener likes (`keep_mp3`) | The web app keeps the newest five; each computer keeps as many as it likes, and fetches any the web app still has |
| What leaves the computer | Nothing | The folder, to the listener's account, sealed with its key |
| Moving to the other mode | Link an account: the first sync brings in the whole folder | Revoke the computer's key; the account's Export gives everything back |

Both use the same folder layout, so a listener can move between them at any time without converting anything. A
local-only listener is never asked about an account. The skills ask nothing about sync unless the listener brings it
up or a computer is already linked. A third mode, a private GitHub repo as the hub (`./harmonicfitness backup`), was
removed in 0.126.0.

## The kinds of data, and how each comes together

| Kind | Files | How two copies come together |
|---|---|---|
| **Grows only** | `log.md` (the `## Sessions` lines, and the `## Feedback` lines), `workouts/research/told.jsonl`, `threads.jsonl`, `interests.jsonl`, `workouts/.logs/builds.jsonl`, `workouts/research/daily/`, `videos/`, `puzzles/`, `reserve/` | Every line from both sides, each once, in date order. A session line is identified by its build id (by date and name when it has none), so a line changed on one side (a rating or feedback added) replaces its own earlier copy instead of appearing twice. **Never a conflict.** |
| **Written once** | each `workouts/<stem>/` folder: draft, brief, menu, the build's `.txt` and `.build.json`; the workout's MP3 | A folder is made by one computer and filled by its builds. Two folders of the same name with different drafts are two workouts: the one not yet sent is renamed to the next free `-N` before it goes (see below). An MP3 is identified by its build and never changes. |
| **Edited by hand** | `profile.md`, `training.md`, `content.md` (Topics, Venues, Never bring up, Taste, feeds), `movements.toml`, `coaches/<slug>/persona.md` | Merged against the copy both sides last agreed on, setting by setting and section by section. Different settings or sections changed on each side: both kept. The same one changed on both: **the web app's wins**, and the computer's copy is saved in `me/web/conflicts/`, with sync naming the file. (0.100.1 kept the computer's.) |
| **Safety: never merged** | `health.md` | Changed on one side only: that side wins, as with any file. Changed on both: **the build stops** (the brief refuses: "health.md changed here and on the web app since they last matched"), and the check-in shows both versions and asks which limits hold. No workout is planned against a health file that may be missing a limit. |
| **Computed** | `## Learned from you` in `content.md` and `training.md`; `coaches/<slug>/pace.json` measured here; `workouts/.audio-cache/` | Never compared as text. After a sync the section is worked out again from the merged `interests.jsonl` (`./harmonicfitness interests` rewrites it), and its lines are left out when two copies are compared. A pace is measured per computer and voice and stays where it was measured, except a web coach's, which syncs. The clip cache never syncs. |
| **This computer's own** | `render`, `deliver_to`, `keep_mp3`, `cloud_max_chars` (in `me/this-computer.toml`); `me/.env`; `me/web/`; `models/` | Never synced or committed. |
| **Shared settings** | `setup`, `words_per_minute`, `bed` (stay in `settings.toml`) | Edited by hand, as above. |

The table lives in one module, `tools/syncrules.py`, which `tools/websync.py`
reads. What never syncs is listed twice, in `tools/websync.py` and `web/webapp/folder.py`'s `SKIP`, and `test_websync`
keeps the two in step.

### Workout folders of the same name

Folders are named `<date>-<goal>-<minutes>`, with `-2`, `-3` added when the name is already taken. Pulling before the
check-in means a computer almost always sees the web app's folders before it names a new one. Two computers offline
on the same day can still both make `2026-12-01-strength-25`. Sync finds the clash before sending: same name,
different `draft_sha256`. It renames the folder that hasn't been sent yet to the next free name, with its draft,
brief, menu and build files inside, and updates the `draft` and `out` paths in its build records. Nothing else names
a folder: log lines hold the build id, not the folder.

## A key for each computer

Signing in with a password or a one-time link works once. A computer needs a key of its own.

- **Making one:** Settings > Account > Computers > **Link a computer** shows a key once, with a name to give it
  ("Kitchen Mac"). The listener copies it and says "link this computer". The assistant runs
  `./harmonicfitness keys paste`, which saves it to `me/.env` as `HARMONIC_COMPUTER_KEY` without showing it. The
  assistant never sees it, as with voice keys.
- **What it can do:** read and write the listener's files and workout MP3s (`/api/sync*`, `/api/media/{id}`), and
  read `/api/me`. Nothing else: no minutes, no recording, no conversations, no billing, no deleting the account, no
  making or revoking keys. Every other route refuses it.
- **What the site keeps:** its SHA-256 only, with the name, when it was made, when it last synced, and the
  version of the engine that last used it (`computers` table, a new migration). The listener's files stay sealed
  with the account's data key, as they are for a signed-in session.
- **Revoking:** Settings lists every computer with when it last synced. **Revoke** stops its key at once; its next
  sync says so and syncs nothing.
- **The fallbacks stay:** `sync --link` for a computer that isn't linked yet, and a password where the site has one.

## Where each workout was built

Every build records where it ran, and the log carries it, so the web app can show it and count costs by where they
fell:

- **The build record** (`<name>.build.json`) gains `built_on`: `"web"` for the web app's worker, else this computer's
  name. The name comes from `me/this-computer.toml` (`name = "Kitchen Mac"`), set when the computer is linked (the
  name given to its key) and otherwise defaulting to the computer's own name.
- **The log line** gains `built_on`, which `log-session` copies from the build record, so the Logs page shows it
  without opening the build records.
- **Logs** shows it on each workout: "Made on the web app" or "Made on Kitchen Mac".
- **Costing:** a build on the web app is paid in minutes and its cost is in the minutes ledger. A build on a
  computer cost the web app nothing: its voice ran there, and any web voice was paid with the listener's own key.
  With `built_on` beside the record's `route`, `busy_s` and `usd_estimate`, the admin's books can split the site's
  costs from work done elsewhere, and show a listener what their computers spent on web voices.

## When sync runs

The workout skill already has the moments:

- **Before the check-in:** `./harmonicfitness sync --if-linked`. It does nothing, with no output, on a computer
  that isn't linked, so a local-only listener never sees it. On a linked computer it pulls and pushes. If the web
  app can't be reached, the workout goes ahead on this computer's copy, and the check-in says once that health and
  the log are as of the last sync (with its date). An open `health.md` conflict is the one thing that stops it.
- **After the session is logged:** the same command again, so the new workout, its log line and its MP3 reach the
  web app and the other computers.
- **By hand:** `./harmonicfitness sync`, and `--dry-run` to see what would move.
- **A quick "anything changed?":** sync asks the web app for one fingerprint of the whole folder (the store already
  computes one: `store.fingerprint`) and compares it with the one from the last sync. When neither side has changed,
  that one request is the whole sync.

The setup and coach skills sync the same way after they change the profile or a coach. `doctor` adds a line: linked
to which account, as which computer, and when it last synced.

## The web app

- **The web app writes as one more computer:** after each turn the worker writes its files back only over the
  versions it read. When a computer synced in between, the worker's write of that file is refused and the turn's
  change to it is reported as a conflict, so it's lost. The design has the worker merge with the same rules and
  write again, as it already does for `interests.jsonl`. **Not built yet** (`ROADMAP.md`).
- **Its own settings:** the web app has no `this-computer.toml`. Its routes, delivery and MP3s are its own, and it
  ignores the computer-only settings in any `settings.toml` it reads.
- **MP3s:** as in 0.100.1, the web app keeps the newest five, by build.
- **Logs says where the rest live, and offers downloads:**
  - A line at the top: the web app keeps your five newest recordings, and a computer you sync keeps as many as you
    like (`keep_mp3`, up to `"all"`).
  - Each workout offers **Download script** (its `.txt`, always: scripts are small and the web app keeps every one)
    and **Download MP3** while the web app still keeps it (`/api/media/{id}?download=1`, which exists).
  - **Export** in Settings > Files stays the way to take every script at once.
- **`keep_mp3` takes `"all"`** as well as a number, so a computer can keep every recording. Older ones are then
  never removed.

### Settings > Account

Settings had six tabs (Minutes, Level, Recording, Podcast, Background, Files), with the account at the foot of the
drawer. Linked computers needed room the foot didn't have, so the account became a seventh tab:

- **Account:** who's signed in and how (Clerk or a password); **Computers** (each linked computer with its name, when
  it last synced and **Revoke**, then **Link a computer**); **Another device** (the one-time sign-in link and its QR
  code, as now); the password, where there is one; **Sign out**; **Delete account**.
- **Files** stays as it is: Export, and bringing in a folder from a computer.
- The foot of the drawer keeps only the version.

## The migration (0.101.0)

- `render`, `deliver_to`, `keep_mp3` and `cloud_max_chars` move from `settings.toml` to `me/this-computer.toml`.
  `./harmonicfitness migrate` moves them as a folder step. `context` reads each from `this-computer.toml` first, then
  from `settings.toml`, so a folder the web app sends with them still in `settings.toml` reads correctly, and the
  schema doesn't change. `check` notes a computer-only setting left in `settings.toml`.
- A `deliver_to` written as a list for several computers keeps working; migrate leaves it as it is.
- `me/.gitignore` adds `this-computer.toml` (migrate adds the line to an existing file, as it does for `web/`).
- The site: a `computers` table (migration), the key's sign-in alongside sessions, scoped to the sync routes.
- `this-computer.toml` also holds `name`, the computer's name for `built_on`.
- Conflicts flip: with an account, the web app's copy wins and the computer's is saved aside (0.100.1 did the
  reverse).
- Nothing changes for a listener on one computer except where four settings live.

### For forks

- **`settings.toml`** no longer holds `render`, `deliver_to`, `keep_mp3` or `cloud_max_chars`: they're in
  `me/this-computer.toml`. Run `./harmonicfitness migrate`.
- **`sync`** takes `HARMONIC_COMPUTER_KEY` from `me/.env`; `HARMONIC_USERNAME` and `HARMONIC_PASSWORD` still work where
  the app has passwords. A setting changed on both sides now takes the web app's copy, the computer's saved aside.
- **Build records and log lines** carry `built_on`; a reader of either should expect the new field.

## Tests

As the suite's rules say, these guard what must never break:

- **Safety:** a `health.md` changed on both sides stops the brief, and no merge ever drops a limit.
- **Integrity:** no line from either side is lost when logs are merged. A conflict always keeps both copies. A
  folder rename keeps every file and record of the workout. A failed sync leaves the folder as it was.
- **Privacy and keys:** `.env`, `this-computer.toml`, MP3s, caches and `me/web/` are never sent. A computer key
  works only on the sync routes and stops when revoked. The site keeps only its hash.
- **The two modes:** an unlinked computer's `sync --if-linked` makes no request.

## Decided

- **Logs shows where each workout was built** (`built_on`), which costing needs too.
- **With an account, sync goes through the web app alone, and the web app wins a conflict.** `health.md` is the one exception: it's settled by the listener.
- **Each computer keeps as many recordings as the listener likes** (`keep_mp3`, up to `"all"`). The web app keeps the
  newest five. Logs says so and offers each workout's script and MP3 to download.

## Not decided

- More than five recordings kept on the web app: that's the Fly media bucket and a quota (`ROADMAP.md`, Later).
