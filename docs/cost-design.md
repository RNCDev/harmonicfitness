# What a workout costs, from the first message to the MP3

**Status:** built in 0.105.0 (2026-12-17). This page is the design as it shipped; the code is the final word.

## The question

What did it cost to make this MP3, counting everything from the listener's first message, and where did the money
go? Before changing the writing harness we need to answer that for real workouts on the site, not only for bench runs.

## What there was before 0.105.0

- **One writing total per job.** `costs.Metered` wraps the job's model. Every writer's own model is counted
  `beside` it, so the agent, researcher, host, review and enricher are all included. Each reply adds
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
| `who` | the agent, or the writer asking: `research`, `host`, `review` (`trainer` only with `writers.ONE_WRITER` off, a bench setting since 0.105.3), the `enrich` job |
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

## On the listener's own computer (`./harmonicfitness audit`, 0.105.1)

There the writing is done by the assistant the listener runs, so there's no OpenRouter charge to read. What there is
instead is the assistant's own session log. `tools/audit.py` reads it on the computer and gives the same picture
without dollars:

- **What it reports:** the time from the first message to the last step, split into model, tools and rendering.
  Then the requests by who made them (the session or a subagent) and by phase (the last engine command run before
  each, the check-in before any), with tokens (in, cached, out, thinking) and searches. Then the rounds: the
  listener's turns, the drafts written, the lints and the builds.
- **Claude Code:** `$CLAUDE_CONFIG_DIR/projects/<this checkout>/<session>.jsonl`, with each subagent's log beside its
  session. A request spans several lines that repeat its usage so far, so it's counted once at its last count.
  Only turns the listener typed (`origin.kind` is `human`) count as turns. Claude Code's own count for the session
  is shown beside it, its tokens and its dollars at API prices (not what a subscription paid). For a session that was
  all one workout, the audit also shows what that count holds beyond the log: its background requests (the
  permission check, the advisor, the title), which the log doesn't itemize. On a real workout the session's own
  requests matched Claude Code's count exactly, and the background was about a ninth of the tokens in.
- **Codex:** `$CODEX_HOME/sessions/**/rollout-*.jsonl` whose folder is this checkout. Each `token_count` event whose
  running total moved is one request. Its shell calls and `apply_patch` drafts give the commands and the rounds.
  Its token, model, folder and message fields were checked against Codex's source. It hasn't been run on a real
  Codex session yet, and the shell tools' argument names weren't confirmed, so it accepts each known form.
- **Which session counts:** one that ran a command that makes the workout (`brief`, `skeleton`, a lint, a build,
  `log-session`) or wrote its draft, naming its folder. A session that only looked at it afterwards doesn't count.
  Its share runs from the listener's first message after the workout before it (in that session) to their first
  message after the workout's last such command.
- **The workouts** come from `builds.jsonl`. One made on the web app (its draft in the site worker's `wt-job-`
  folder, or spoken by the voice service) says so and points to the site's audit.
- **The time** is each session's own span, added up. Model and tool time can overlap where a subagent works while
  the session waits.
- **Not read yet:** Antigravity's logs.
- **Privacy:** the logs hold the listener's words. The audit prints only numbers, model names, engine command names
  and workout folder names, and writes nothing. A test holds that.

## Still not counted

These are named in every report as not tracked, never counted as zero:

- **The voice machine's idle time.** Fly bills the six or seven minutes before it stops an idle machine, and the
  model load a `coaches warm` starts (about 38 s). Neither is part of a render's busy seconds. The workout report
  shows an upper-bound estimate on a line of its own, outside the total.
- **The site's own machines** (web and worker). The books estimate them by the month from Fly's machine list; no
  single workout is charged for them.
- **What a listener's own computer costs in money.** There, Claude Code or Codex writes on the listener's own plan.
  The local audit (below) gives the time, requests and tokens, but no bill.
- **Stripe's fee:** in the books, at its standard rate.
