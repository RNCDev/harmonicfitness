# Scheduling straight from the page

Status: built in 0.117.0 (2026-12-25).

## Why

A listener who picks a time on the web app's first screen and presses the button waits for a background job and a model before **Schedule it** appears: 33 seconds on a measured run, about 15 (estimated) once the clip cache no longer loads first. The page has already filled in every blank, sides included, so there is usually nothing to ask. The card should appear in about a second.

## What changes for the listener

1. They press the button on the first screen with a time picked, as now.
2. The Schedule it card appears at once, under a line that repeats the plan: "A 30-minute strength workout at home. I'll go easy on your left knee and keep off your right shoulder."
3. Schedule it, Cancel and the workout itself work as they do today. They can still change the plan by typing.

## When code answers

All of these must hold; otherwise the request goes to the model exactly as it does now.

- The request came from the first screen's own button with a time picked. Typed messages never qualify.
- The listener is set up: a level is set, and setup isn't still quick.
- A script of theirs has gone to the voice service before. If not, the model says the privacy line.
- `health.md` reads cleanly: no bad `[[limits]]` row, and no injury in the prose without a row.
- No feedback from the last 14 days uses a pain word (pain, sore, hurt, ache, twinge, sharp, tweaked, pulled, strain, swollen, numb, tingling and their forms). Undated feedback counts as recent. A false match only costs the wait.
- The coach picked can speak on the site, and every pick is one the page offers.

If a check can't be made, the request goes to the model.

## How it works

- **The page** sends its picks as data beside the sentence: coach, minutes, type, place, and each marked area with its side and level.
- **The server** builds the sentence's meaning from the picks, never from the words. The listener's side of the checks is worked out with the first screen's own data (`start.gather`), which is cached until their files change, so the press itself is quick.
- **The conversation** is created idle, with the estimate and ceiling `schedule_workout` would set. No job is queued. The same balance and daily limits apply.
- **Its first turn** (the writing turn, or a typed change) is given the original request and the plan line, with step 1's files sized to the request, since no model has read either yet.

## Safety

- No limit is decided here. The writing turn reads `health.md` fresh and the brief, the menu gate and the build's checks run as they do today, with the page's limits passed as `--limit`.
- A pick can add care for the day, never remove a limit in `health.md`.
- Pain worded in a way the list misses isn't asked about. The writing turn still reads that feedback, but the listener isn't there to answer.

## Approaches

- **Answer from the page's picks, in the request (chosen).** Fastest that keeps the approval; needs a small change to the page and the API.
- **Keep the job, skip the model.** No page change, but code would read the picks back out of a sentence, and the job's start still takes a few seconds.
- **Schedule on the first press, with no card.** Fastest, but the listener no longer sees the minutes and approves them.

## Not included

Workouts for right now, typed requests, and changes to the card or the approval.

## Tests

One per rule above that sends a request to the model; the balance and daily limits still refusing; a pick never loosening a limit in `health.md`; the writing turn and a typed change both seeing the original request.
