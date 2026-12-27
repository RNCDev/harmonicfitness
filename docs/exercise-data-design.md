# The exercise data carries the safety answer

Status: approved (2026-12-26). Steps 1 and 2 (the stored answers and the switch to them) shipped in 0.118.0, with two labels this design didn't have: `kinds` and `main`. An answer that is the same delicate and off limits is written once (`knee = "no"`). The `why` that would let an answer be looser than the rule isn't built: until step 5 needs it, a looser answer is refused. **The swaps (step 3) were dropped on 2026-12-27 [asked]:** listeners ask for a kind of session, not for exercises, and the planner only ever sees what's safe for them, so nothing ruled out needs replacing. What this page says of swaps below is kept as the record. The adapted lines and the review of the answers (steps 4 and 5) wait until real workouts show a need. Points marked **[asked]** are what the maintainer asked for; **[call]** marks a choice made here for them to correct. Built after the script clock's first listening gate, as its own project.

## What we want

**[asked]** Picking safe exercises should be easier, and the way exercises are stored should carry most of the logic. Today the catalog stores ingredients and code works out the answer. Afterwards the catalog stores the answer, code looks it up, and code's other job is to check that the stored answers make sense.

Goals:
1. For any exercise, body area and injury level, one stored answer that a person can read in the file: yes, the healthy side only, or no.
2. When the answer is no, what to do instead. When it's yes with care, what to do differently.
3. No exercise becomes easier to pick than today without someone deciding so, with the reason written down.

Not goals: new exercises, new body areas or injury levels, medical advice beyond what we have, and changes to `health.md`. A clinician's rules still win over everything here.

## How it works today

The catalog holds 346 exercises. Each has a load score, 0 to 3, for each of 13 body areas (`loads`), and for a one-sided exercise a second set for the resting side (`support`). `catalog.select` turns those into an answer:

- A delicate area rules out a load of 2 or more; an off-limits one rules out any load.
- Then come special cases that live only in code: all impact work is out under any limit; fast work is out if it loads the area, with foot, ankle and calf counted as one; an off-limits foot or ankle rules out standing, kneeling and all fours; an off-limits low back rules out bending and twisting; a one-sided exercise done lying on one side is dropped, not offered on the healthy side.

What that costs us:

- **The answer can't be read in the file.** To know whether a sore knee allows a split squat you need the scores and the code.
- **The scores do two jobs.** They describe the exercise and they decide, so correcting one to describe it better can change who is offered it.
- **No swaps for an injury.** Exercises list easier and harder versions. Of the 3,143 combinations where the answer is no, only 675 have an easier version that is allowed.
- **Setups assume a healthy body.** Injury advice is stored by body area, so the writer has to fit a general line to a particular exercise while writing.
- **The words are reread to find the side.** Much of `tools/menu.py` works out from the script's sentences which exercise and side is meant. The new block drafts state both.

The numbers, counted on 2026-12-26 with all equipment and the advanced level, over 346 exercises, 13 areas and 2 levels (8,996 combinations): 5,563 yes, 290 healthy side only, 3,143 no.

## Ways to do it

- **A. Keep the scores, move the special cases into the data.** The smallest change. The answer still has to be worked out, so it still can't be read.
- **B. Store the answer with each exercise, and keep the scores as its evidence. Chosen [asked].** Choosing is a lookup. The scores stop deciding and become a check on the answer.
- **C. Tag each exercise with who it suits ("knee-friendly").** Easy to read, but tags are loose: they don't say which side or how sore, and a missing tag looks the same as an unsafe exercise.

## What an exercise would hold

```toml
[[movement]]
id = "reverse-lunge"
# name, equipment, muscles, setup, cues and loads as today
swaps = ["glute-bridge", "hip-thrust"]

[movement.limits]
fine = ["rib", "elbow", "wrist", "neck"]
knee = { delicate = "no", off-limits = "no" }
hip = { delicate = "healthy-side", off-limits = "no" }
# ...every other area, once

[movement.adapt]
hip = "Take a shorter step, and stay a little higher than usual."
```

The answers shown are the ones today's rules give. The knee is a "no" even on the healthy side, because the resting leg's knee takes weight too. The swaps and the adapted line only show the form; they haven't been reviewed.

- **`limits`: every one of the 13 areas appears once**, in `fine` (yes at both levels) or with an answer for each level. The answers are `yes`, `healthy-side` and `no`. **A missing area is an error, never a yes.** A finished exercise with one missing doesn't load.
- **`adapt`: what to do differently** for an area where the answer is yes or healthy side only. One spoken line, only where the general line for that area doesn't fit this exercise. When there is none, the area's general line is used as today.
- **`swaps`: what to do instead, best first.** One list for each exercise, not one for each injury: the first swap whose own answer is yes today, with the kit on hand, is the one offered. Two or three entries cover most cases, and every swap is checked by its own stored answers.

The sides need no extra storage. An injury on both sides turns `healthy-side` into `no`. That rule gives exactly today's result for every one of the 8,996 combinations.

## How choosing works afterwards

1. Drop what the kit, the level, the listener's dislikes and the clinician's `Avoid:` lines rule out, as today.
2. For each injury, read the exercise's stored answer. With several injuries the strictest answer wins. Healthy side only for the left and for the right together means no.
3. The planner gets a menu with each exercise's answer, its adapted line and its side. Something the listener asked for or did recently that is out today is listed with its swap: "reverse lunge is out today, glute bridge instead".
4. The build's safety check looks up the block's exercise and side. It still reads the words for other exercises' names and for being sent to the wrong side, since a writer can still say either.

The special cases disappear from `catalog.select`. Their effect is in the stored answers, and the reasons move into the checker below.

A listener's own rows keep their extras: `flags` still rules out a kind of work, and `rehab` still lets in a named drill that a clinician allows.

## Keeping the answers right

Stored answers can go wrong one at a time, so code checks them all in the tests:

- **The rule of thumb.** Today's scores and special cases become the checker's own rule. A stored answer stricter than the rule is fine. **An answer looser than the rule fails**, unless the entry gives a `why` with a source.
- **Never looser when more hurt.** An off-limits answer can't be looser than the delicate one.
- **Swaps lead somewhere.** Each swap exists, and the tests list the combinations where no swap is allowed, so gaps are visible.
- **Words a voice can read,** for the new lines, as for setups now.

A command shows one exercise's answers, or one injury's whole list, so a person can review them: `./harmonicfitness movements --limit knee=delicate:left`.

## Getting there

1. **Generate, don't retype.** A script writes `limits` for all 346 exercises from today's rules. A test compares old and new choices for every combination. The two must be identical before anything switches over.
2. **Switch** `catalog.select`, `screen.healthy_side`, the brief and the menu check to the stored answers. Nothing changes for listeners at this point.
3. **Write the swaps.** Dropped (see Status). Drafted from the exercises' main movement pattern, then reviewed. In 2,609 of the 3,143 combinations where the answer is no, another exercise with the same main pattern is allowed. The other 534 need judgment, or an honest "nothing like it today".
4. **Write the adapted lines.** At most 933 combinations across 275 exercises could want one, but most are covered by the area's general line. Start with the most used exercises and the most common injuries: knee, low back and shoulder.
5. **Review the answers themselves,** one body area at a time, with today's strict edges looked at first. Impact work is ruled out for a sore wrist, for example. Each loosening is the maintainer's decision, with its source.

Steps 1 and 2 are code and can ship together. Steps 3 to 5 are content and can follow in batches.

A listener's private exercises (`me/movements.toml`) have no stored answers. Until they do, the answers are worked out by the checker's rule, which is what happens today, and `check` notes it. **[call]**

The catalog's format goes from 3 to 4. Workouts already made keep their saved menus. Because a build re-screens a menu against today's rules, step 1's comparison also protects workouts waiting to be recorded.

## Risks

- **A wrong answer is one word in a long file.** The checker catches every answer looser than the rule, and the review command shows them side by side.
- **An AI drafting swaps and lines can sound right and be wrong.** Nothing drafted is used until it has been reviewed.
- **The file grows,** by roughly 8 to 12 lines an exercise. That's an estimate. The answers stay beside the exercise they're about, which is the point.

## Decided

1. **[asked]** The answers are stored, and the scores stay as their evidence (option B).
2. **[asked]** No swaps (2026-12-27). The maintainer reviews any adapted lines before they're used **[call]**.
