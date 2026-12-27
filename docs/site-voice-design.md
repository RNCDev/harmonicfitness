# The site's voices: HeyGen, with Qwen behind it, and Phonon on a listener's computer

**Since 0.121.0 (2026-12-27):** HeyGen Voice 1 Turbo is the site's first voice. The maintainer ranked it best and Qwen
last in a blind 90-second test (Simba 3.5 between them). Qwen stays as the backup for a recording HeyGen fails, and as a
switch (`HARMONICFITNESS_SITE_VOICE`). The coaches are ten again.

| Coach | HeyGen voice | Qwen voice |
|---|---|---|
| Amy | Jocelyn | Ava |
| Zoey | Felicity (English) | Abby |
| Tina | Meredith | Donna |
| Harper | Noelle | Annie |
| Paige | Sabrina | Betty |
| Danny | Jonah | Brian |
| Chris | Vincent | Andy |
| Mike | Weston | David |
| Russell | Simon | Eric (English) |
| Ollie | Ewan (English) | Luca (English) |

- **Cost:** $4 a million characters, about 8 cents a 30-minute workout, against about 3 for Qwen.
- **Pace:** HeyGen speaks 13.7 to 14.9 weighted characters a second, up to a fifth faster than Qwen. A block script is
  refitted to the voice that records it, so a backup recording may lose a sentence or two.
- **Speed:** about 550 lines in a minute, twelve or so at once, with no refusal.
- **Open:** whether HeyGen's terms cover a paid app that buys through OpenRouter, and how long a script is kept. Its
  terms let it train on paid customers' content unless they opt out; every request asks OpenRouter for hosts that don't
  (`data_collection: deny`), and HeyGen is allowed under that. It isn't on OpenRouter's zero-retention list.

What follows is the design Qwen was built to, as it stood.

## Phonon on a listener's computer, Qwen on the site

**Status:** 2026-12-25. Steps 1a to 3 are released in 0.116.0 with the switch off, so the site still speaks Phonon.
Step 4, turning it on, is next.

**Decided (2026-12-25):**

- A listener's own computer keeps Phonon. The hosted site moves to Qwen-Audio 3.1 TTS Flash ("Qwen" below).
- Sending scripts to Alibaba Cloud is acceptable. The site says so.
- Qwen comes through OpenRouter, on the key the site already has, with requests slowed to fit.
- The ten coaches become eight, the same eight on computers and on the site: Jake and Jess go.
- Eric, a British voice, is the fourth man, beside Brian, David and Andy.
- The site's pages name the model that is really speaking, so they change with the switch.

## The design in short

- **A coach stays one person with two voices.** Coach Mike keeps his name, his character and his folder,
  `coach-mike-local`. On a computer he speaks from his Phonon file; on the site, in a Qwen voice named in his persona.
  Logs and `sync` keep working.
- **The site reuses the engine's web voice route** (`render.render_cloud`: requests in parallel, no charge repeated,
  clips cached). It spoke the site until 0.96.0 and still speaks every web coach.
- **One setting chooses the site's voice,** `HARMONICFITNESS_SITE_VOICE` (`phonon` or `qwen`), so going back is a
  change of one secret, not a deploy. Phonon's voice service stays until Qwen has proved itself, then goes.
- **Never two voices in one workout.** If Qwen fails partway, the recording stops and the minutes are handed back, as
  now.

## What we know

| | Phonon on Fly, now | Qwen |
|---|---|---|
| Voice cost, 30 minutes | about 3.5 cents (1.4 speaking, the rest loading and idle) | about 2.5 to 3 cents, from two clips as billed |
| Time to record 30 minutes | 267 s, plus 38 s cold | about 90 to 120 s at two requests a second |
| Requests | about 24 clips a batch | one a clip: 172 to 232 in the five ready-made workouts |
| Dropped words | checked, up to four takes | not checked; no cue lost in 2,072 clips tested |
| American voices | four men, four women | three men, eight women |
| Where the script goes | our own machine | Alibaba Cloud |

The cost is about the same. The gains are the voice, the recording time and one less service to run. The losses are
the take check and keeping the script on our own machine.

## What the cue test showed (2026-12-25)

The five ready-made workouts' own lines, at two requests a second through OpenRouter, each heard by the take checker:
2,072 clips, 177 minutes of speech, in Brian's and Ava's voices.

- **Cues:** none lost. The checker flagged four lines, all of them its own spelling ("ninety-ninety" heard as "9090",
  "two" as "too"). 121 word differences in 31,578 words, and no clip that sounded broken.
- **Rate limits:** no refusal for speed. With a second job running beside it, about four requests a second, OpenRouter
  asked for a two-minute wait. So two recordings must never run at once on this pace. On 2026-12-26, 866 lines at two
  a second met 18 requests to slow down, each cleared by a wait of 5 to 10 seconds.
- **Credit:** 25 requests refused with a 402, "would exceed your available credits given your current in-flight
  requests", 9 of them after the top-up. Each went through on a retry five seconds later or so. The engine now waits
  5 seconds, not whatever the refusal asks.

## How a countdown is sent (2026-12-26)

Each request starts its intonation from nothing, and Qwen takes no text from before or after it. "Three, two, one, go."
was a request of its own, and the maintainer heard it as another recording. Now it goes with the words before it in its
line (`counts.inlined`). Tried by ear the same day and not kept: longer requests and a gentle delivery instruction (no
difference heard), and a script of long, flowing sentences spread evenly over each block (flat, with awkward pauses).

## The eight coaches

| Coach | Qwen voice | Pace, weighted characters a second |
|---|---|---|
| Amy | Ava | 11.6 |
| Zoey | Abby | 12.9 |
| Tina | Donna | 11.8 |
| Harper | Annie | 11.5 |
| Danny | Brian | 14.3 |
| Chris | Andy | 13.4 |
| Mike | David | 13.0 |
| Russell | Eric | 12.0 |

Eric for the fourth man is decided. Who gets which voice is a proposal, by pitch and character, until the maintainer
has listened. To change one: `site_voice` in `coaches/roster.toml`, then `tools/coachmaker/persona.py` and
`site_voice.py`.

## Still open

- **Terms.** Alibaba says it never trains on the data; no page read says how long it keeps a request. The Record
  card names Alibaba Cloud and OpenRouter.
- **The samples** in the Qwen voices are on the media bucket (2026-12-25), listed in `coaches/samples.json`.

## The work

### Step 1a: ten coaches become eight, everywhere (built)

- **`coaches/roster.toml`:** the two retired coaches go. Their names and folder names become aliases of the closest
  coach of the same gender, as the ten before them did in 0.95.0, so an old log still finds a coach.
- **`hosted.RETIRED` and a migration** move a saved choice on the site, as 028 did.
- **Everything that says ten:** `CLAUDE.md`, `README.md`, `SHARE-HARMONIC.md`, `knowledge/voices.md`, the style guide,
  the setup and demos skills (then `harness sync`), `docs/demos/demos.toml` where a demo uses one of the two, and
  `tests/test_stock.py`.
- This can ship first, on its own.

### Step 1b: the engine learns a coach's second voice (built)

- **`coaches/roster.toml` and each `persona.md`:** a `[site]` table with `service`, `voice_id`, `model`. A coach without
  one doesn't speak on the site. The coachmaker writes it, as it writes the rest.
- **`tools/paths.py`:** `SITE_QWEN` (`SITE_VOICE` since 0.121.0), read only in web mode. On a listener's computer it is ignored.
- **`tools/personas.py`, `_local`:** the one place the choice is made. It turns a local coach into the `remote` voice
  today; it will return a web voice from `[site]` when the site's voice is Qwen. That voice keeps the coach's slug, has
  no recorded counts (so counts are said in words) and has a cache key of its own.
- **`tools/cloud.py`:** `voice_for` and `web_key` take that table, not only a web coach.
- **`tools/routes.py`, `coachpick.py`, `cost.py`, `coaches.py`, `records.py`:** each asks "is the voice service set?".
  They ask one shared question instead: what speaks this coach here?
- **`pace.json`:** each coach's measured Qwen pace beside the Phonon one. The lint's five percent depends on it: in the
  test, the same script ran 4:51 to 5:45 by voice.

### Step 2: Qwen through OpenRouter (built)

- **`tools/services/openrouter.py`:** a Qwen family of voices beside ElevenLabs, MAI and Gemini, and its price in
  `knowledge/services.toml` (about $1.60 a million characters as billed). Used by the site's coaches only, so choosing
  a coach on a computer doesn't change.
- **A pacer:** at most two requests a second for this model, whatever the parallel setting. The worker records one
  workout at a time, so it can live in the render. A second worker machine would need a shared one.
- **A refusal for speed** waits and tries again, up to six times; only a line refused every time counts towards the
  three failures in a row that stop a render.
- **The 402 for in-flight requests** is already retried (`cloud._settling`). A true empty balance stops the recording,
  hands the minutes back and tells the maintainer.

### Step 3: the site (built)

- **`web/webapp/hosted.py`:** which coaches speak, the voice's name and page, and the match for a coach with no site
  voice. `VOICE_ROUTE` stops being fixed to the voice service.
- **`agent/tools.py`, `_record`:** the money rule ("only the voice service records here") becomes "only the site's own
  voice". Approval, the character cap and one approval for one recording don't change.
- **Failures:** "the service is down" is recognized today by the voice service's own words. It must also cover OpenRouter's
  outage, refused key and empty balance, so a listener never sees key talk and always gets the minutes back.
- **`config.py`, `jobctx.py`:** the new setting, handed to the engine. The key is the one the site already hands it.
- **`agent/__init__.py`:** `coaches warm` and the writers' joining of short lines are for Phonon only.
- **`books.py`, `costaudit.py`:** the voice is on OpenRouter's bill again, as before 0.96.0, so the daily
  reconciliation takes it away again. Each voice item says which it was (machine seconds, or none), so there's no
  switch date to set. No idle time is added.
- **Samples:** each site coach's 45-second sample in the Qwen voice, on the media bucket beside the Phonon one. The
  Coaches page plays the voice a listener will get.
- **Client:** the privacy note, and any test that names Phonon.

### Step 4: switch over (next)

1. Upload the samples, turn on OpenRouter's automatic top-up, and release with the setting on `phonon`. Nothing changes for listeners.
2. Turn on `qwen` for the maintainer's account alone, if a per-account switch is cheap to add, else on a staging app.
   Record 10, 30 and 40 minutes, and listen to all three.
3. Set `qwen` for everyone, and tell listeners the coaches sound different.
4. Watch for two weeks: failed recordings, waits, cost a workout, run time against plan, and ratings.

**Go back** by setting `phonon`: any failed recording that a retry doesn't fix, or a lost cue a listener reports.

### Step 5: remove Phonon from the site

Only after two good weeks, and only if the take check isn't using the machine:

- Delete `web/voiceservice/`, `Dockerfile.voice`, `fly.voice.toml`, `tools/voiceclient.py`, the `remote` backend and
  their tests: about 1,700 lines, less the tests of the take check, which stays.
- Delete CI's voice deploy, its three secrets and the Fly app.
- Keep Phonon, the take check and recorded counts for listeners' computers, untouched.

## Tests

- **Local stays local:** with no site setting, or with one set outside web mode, a stock coach resolves to Phonon and
  no request is sent.
- **Money:** a speech request is repeated at most once after a server error; the character cap holds; an unapproved
  build sends nothing; a failed recording releases its minutes.
- **Privacy:** the site's key never appears in what the engine prints.
- **Pacing:** a workout's worth of clips never goes faster than the limit, and refusals for speed don't end the render.
- **Coaches:** every site coach has a voice, a pace and a sample; a retired coach's name, saved or in a log, finds its match.

## Releases

- **Step 1a:** a release of its own, on computers and the site.
- **Steps 1b to 3:** one release that changes nothing until the setting does.
- **Step 5:** a minor release. A fork that runs the voice service must move to Qwen or stay on the version before, and
  "For forks" says so.
- `CLAUDE.md`, `web/README.md`, `README.md`, `knowledge/voices.md`, `docs/index.html` and roadmap item 7 change with
  the release that makes each true.
