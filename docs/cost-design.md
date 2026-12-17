# What a workout costs, from the first message to the MP3

**Status:** built in 0.105.0 (2026-12-17). This page is the design as it shipped; the code is the final word.

## The question

What did it cost to make this MP3, counting everything from the listener's first message, and where did the money
go? Before changing the writing harness we need to answer that for real workouts on the site, not only for bench runs.

## What there was before 0.105.0

- **One writing total per job.** `costs.Metered` wraps the job's model. Every writer's own model is counted
  `beside` it, so the agent, researcher, trainer, host, review and enricher are all included. Each reply adds
  OpenRouter's own charge, and the job writes one `costs` row of kind `write` as it ends.
- **One voice total per job:** the voice service's busy seconds times its list price, from the `builds.jsonl` lines
  the job's renders added. This is an estimate.
- **OpenRouter's own daily count** (`provider_spend`), which the books compared with the jobs' rows.
- **The bench** (`web/bench/`) logs every request with who asked, the phase, tokens and cost. This happens only for
  bench runs.

What that couldn't tell us:

1. **What a workout cost.** A cost row named only its job and listener. A workout takes several jobs (the check-in,
   the plan, Record, sometimes a revision), and a sealed `jobs.args` holds the conversation, so the jobs couldn't be
   joined in a query.
2. **Where the money went.** In production there was one number per job: nothing per writer, per phase or per token.
3. **What went missing.** A request that failed or was cut off reported no cost and left no trace in the job. A reply
   without OpenRouter's `cost` field looked the same as a free one.
4. **The reconciliation was off.** The books took the writing and the voice away from OpenRouter's daily count to
   find spend no job claimed. Since 0.96.0, though, the voice is Fly machine time, not OpenRouter, so a day's lost
   writing cost was hidden up to the size of its voice estimate.

## The design

### One row per request, and one per render (`cost_items`)

Each job keeps a line item for every model request in memory (`costs.Metered.items`). As the job ends, however it
ends, the items are written in the same transaction as its `costs` rows (`worker._record_costs`), in a savepoint of
their own, so items that can't be written never cost the books their totals. A writing item
holds:

| field | what it is |
|---|---|
| `who` | the agent, or the writer asking: `research`, `trainer`, `host`, `review`, the `enrich` job |
| `phase` | the agent's phase when it asked (`Deps.phase`): `working`, `brief`, `skeleton`, `draft`, `linted`, `priced`, `recorded`, and so on |
| `model` | the model that answered |
| `tokens_in`, `tokens_cached`, `tokens_cache_write`, `tokens_out`, `tokens_thinking` | as the provider reported them (thinking is billed as output, and is part of `tokens_out`) |
| `searches` | web searches the reply made |
| `seconds` | how long the request took |
| `usd` | OpenRouter's own charge |
| `reported` | whether OpenRouter's charge came back at all |
| `error` | the kind of error and its HTTP status, when the request raised (cut off, refused, timed out): never its words, which may echo the prompt. It may still have been billed |

Each `builds.jsonl` line a job's renders add (an MP3 or a failed render) becomes a `voice` item, with its `build_id`,
`busy_s` and estimated `usd`.

`who` is carried by a context variable (`costs.WHO`) that `writers._ask` and the enricher set, as the bench's own
does. `phase` is read from the turn's state when the request is made. The fields are named after pydantic-ai's usage
fields, the shape the bench's `requests.jsonl` keeps, so production and bench numbers line up.

The items hold numbers, model names and ids only, never a prompt or a listener's words. They are kept when an account
is deleted, as sales and costs are.

### Linking jobs to the workout

`costs` and `cost_items` gain `conversation_id` and `build_id` columns:

- A turn job stamps its conversation on every row.
- A voice item carries the `build_id` of the MP3 it made.
- An enrich job (feedback on a workout) carries the `build_id` of the workout it read.

"What did this MP3 cost?" is then the conversation's items, plus the enrich items for its build.

### Invariants the audit checks

- A job's writing items add up to its `write` row; its voice items add up to its `voice` row.
- Every reply that used tokens reported a charge. Those that didn't, and every request that raised, are listed.
- Each day, OpenRouter's own count minus the jobs' writing is the spend no job claimed. The voice is subtracted only
  for days before 0.96.0 (`books.VOICE_ON_FLY`), when it was OpenRouter's. Bench runs made with the site's own key
  land here too, so a bench day reads as unclaimed spend.

### The audit tool (`python -m webapp.costaudit`)

It runs from `web/` wherever the site's `DATABASE_URL` is set: on the site,
`fly ssh console -a harmonicfitness -C "sh -c 'cd /app/web && python -m webapp.costaudit recent'"`, or against a
local copy.

- `workout <conversation id | build id>`: the workout's items grouped by writer and phase, with each render, the
  totals, how much is reported and how much estimated, and what's left out.
- `recent [--days N] [--limit N]`: one line per workout that made an MP3, with writing, voice and total, the requests
  made, and any requests with no reported charge. It counts the conversation only; `workout` adds the feedback on its
  builds. A conversation that recorded twice (a revision) is one line, with both MP3s.
- `check [--days N]`: the invariants above, day by day. It exits 1 when one fails.
- `--json` on each prints the same facts as one object.

The admin routes `GET /api/admin/costs/workout/{ref}`, `/recent` and `/check` return the same reports as JSON, for
the admin screen later. There is no new screen in this release.

## Still not counted

These are named in every report as not tracked, never counted as zero:

- **The voice machine's idle time.** Fly bills the six or seven minutes before it stops an idle machine, and the
  model load a `coaches warm` starts (about 38 s). Neither is part of a render's busy seconds. The workout report
  shows an upper-bound estimate on a line of its own, outside the total.
- **The site's own machines** (web and worker). The books estimate them by the month from Fly's machine list; no
  single workout is charged for them.
- **A listener's own computer.** There, Claude Code or Codex writes the script on the listener's own plan, which the
  engine can't see. Only a web coach's voice estimate is in `builds.jsonl`.
- **Stripe's fee:** in the books, at its standard rate.
