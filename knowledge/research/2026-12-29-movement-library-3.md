# The movement library build-out, third round

Covers the 64 movements added on 2026-12-29 (346 to 410), for a listener with only their body, a towel or a chair, dumbbells and perhaps a bench. It doesn't cover session dosing, and it doesn't revisit the movements added before.

Prompted by a count of what bodyweight and dumbbells alone reach: 196 of the 346, but only one rotation, one vertical pull, five vertical pushes and four carries. Mobility and cardio were already well covered, so none was added.

These are how-to sources: exercise libraries (ACE, PureGym, Physitrack) and trainers' pages, not trials. The pages gave the setup, the steps and most of the faults. Two entries, the scaption raise and the side-lying external rotation, were chosen on a study read only as an abstract, which describes no steps. The joint loads are the catalog's own ratings, not measured.

## Decisions (not from a source)

- **Safety answers are generated.** `limits` was written by `catalog.rule` from each entry's loads, flags and position, none by hand. In a one-sided movement the low back, neck and ribs are rated on the resting side as on the working one: the back and neck have no resting side, and an off-limits rib rules out lifting with either arm.
- **Ribs are rated up.** `limits.toml` allows no twisting, lifting, pushing or pulling with a rib off limits, and only small, slow twists with a delicate one. So every new push, pull, carry, twist and dumbbell movement rates the rib 1, and five with a large or loaded twist rate it 2. Older entries don't all do this.
- **Levels follow the source where it gives one, with these exceptions.** Set easier than ACE: the staggered-hand push-up and the dumbbell woodchop (ACE advanced, here experienced, as the catalog's push-up and its cable or band woodchop are). Set harder than the source: the Russian twist, advanced, for its low-back load.
- **Names avoid ordinary coaching words,** since the build reads every name in a script. "Knee push-up" matched "a hand on your front knee, push up to standing", so the entry is "modified knee push-up", and "knee push-ups" finds it.
- **Tempo, pause and pulse versions aren't movements.** They are ways to dose one the catalog has.

## Left out

- Pistol and sissy squats, dumbbell cleans and snatches, upright rows: refused in October for a listener coached by ear with no one watching, and still refused.
- Wall walks, handstand work and feet-on-a-chair pike push-ups: upside down, with no one watching.
- A row under a table or in a doorframe: the furniture or the frame can give way. Without a bar, that leaves few honest vertical pulls, so only one was added.
- A dumbbell swing: the kettlebell swing covers it, and a dumbbell's handle is easier to lose.
- Diamond and wide push-ups: too close to the close-grip push-up and the push-up.
- A palm-press hold, a towel curl, a towel wring, a squat to calf raise, a reverse lunge to knee drive and a cross-body mountain climber: no page describing them could be opened, or none was looked for.

## The page opened for each movement

- dumbbell-front-squat (experienced): https://www.acefitness.org/resources/everyone/exercise-library/22/front-squat/
- suitcase-squat (novice): https://www.puregym.com/exercises/legs/quad-exercises/squats/suitcase-squat/
- skater-squat (advanced): https://fitnessvolt.com/skater-squats/
- single-leg-wall-sit (advanced): https://www.puregym.com/exercises/legs/quad-exercises/wall-sits/single-wall-sit/
- curtsy-lunge (experienced): https://www.puregym.com/exercises/legs/quad-exercises/lunges/curtsy-lunges/
- lunge-and-press (advanced): https://www.acefitness.org/resources/everyone/exercise-library/143/lunge-with-overhead-press/
- frog-pump (novice): https://www.strengthlog.com/frog-pumps
- feet-elevated-glute-bridge (experienced): https://www.tomsguide.com/wellness/fitness/i-did-the-elevated-glute-bridge-every-day-for-two-weeks-heres-what-happened
- hamstring-walkout (experienced): https://au.physitrack.com/home-exercise-video/hamstring-walkout
- single-leg-hip-thrust (experienced): https://www.puregym.com/exercises/glutes/hip-thrusts/single-leg-hip-thrust/
- superman-hold (novice): https://www.puregym.com/exercises/abs/supermans/
- reverse-tabletop (novice): https://barbend.com/reverse-plank/
- reverse-plank (experienced): https://www.healthline.com/healthy/reverse-planks-how-to/ and https://barbend.com/reverse-plank/
- wall-hip-hinge (novice): https://www.acefitness.org/resources/everyone/exercise-library/33/hip-hinge/
- fire-hydrant (novice): https://www.acefitness.org/resources/everyone/exercise-library/109/dirty-dog/
- knee-push-up (novice): https://www.acefitness.org/resources/everyone/exercise-library/13/bent-knee-push-up/
- hand-release-push-up (experienced): https://fitnessvolt.com/hand-release-pushup/
- staggered-push-up (experienced): https://www.acefitness.org/resources/everyone/exercise-library/327/push-up-with-staggered-hands/
- archer-push-up (advanced): https://www.puregym.com/exercises/chest/press-up/archer-push-ups/
- spiderman-push-up (advanced): https://www.puregym.com/exercises/chest/press-up/spiderman-push-ups/
- t-push-up (advanced): https://www.onepeloton.com/blog/t-push-ups
- dumbbell-squeeze-press (novice): https://barbend.com/hex-press/
- bridge-floor-press (experienced): https://www.coachweb.com/exercises/shoulder-exercises/4321/the-glute-bridge-floor-press
- dumbbell-bench-fly (experienced): https://www.acefitness.org/resources/everyone/exercise-library/21/lying-chest-fly/
- single-arm-bench-press (experienced): https://www.puregym.com/exercises/chest/bench-press/single-arm-chest-press/
- dumbbell-push-press (advanced): https://www.acefitness.org/resources/everyone/exercise-library/384/double-push-press/
- z-press (advanced): https://www.puregym.com/exercises/arms-and-shoulders/shoulder-press/z-press/
- single-arm-overhead-press (experienced): https://www.acefitness.org/resources/everyone/exercise-library/395/single-arm-overhead-press/
- see-saw-press (experienced): https://www.tomsguide.com/wellness/fitness/kettlebell-seesaw-press-how-to-do-it-and-the-benefits-for-sculpting-stronger-shoulders
- tall-kneeling-press (experienced): https://us.physitrack.com/home-exercise-video/overhead-press---tall-kneeling-with-dumbbells
- scaption-raise (novice): https://pubmed.ncbi.nlm.nih.gov/26577128/ (abstract only, read through Europe PMC): the thumbs-up version hurt less than the thumbs-down one in 28 people with shoulder impingement
- gorilla-row (experienced): https://www.puregym.com/exercises/back/rows/gorilla-rows/
- dead-stop-row (experienced): https://www.puregym.com/exercises/back/rows/pendlay-row/
- rear-delt-row (experienced): https://catalystathletics.com/exercise/832/Dumbbell-Rear-Delt-Row
- bird-dog-row (advanced): https://experiencelife.lifetime.life/article/how-to-do-the-bird-dog-row/
- chest-supported-reverse-fly (novice): https://www.acefitness.org/resources/everyone/exercise-library/34/incline-reverse-fly/
- seated-towel-row-hold (novice): https://nfpt.com/blog/the-isometric-towel-workout
- towel-pull-apart-hold (novice): https://nfpt.com/blog/the-isometric-towel-workout
- standing-shoulder-blade-squeeze (novice): https://www.acefitness.org/resources/everyone/exercise-library/205/shoulder-packing/
- floor-pullover (experienced): https://experiencelife.lifetime.life/article/the-dumbbell-pullover (bench version)
- russian-twist (advanced): https://www.puregym.com/exercises/abs/russian-twists/
- seated-torso-rotation (novice): https://www.acefitness.org/resources/everyone/exercise-library/47/seated-medicine-ball-trunk-rotations/
- standing-torso-rotation (novice): https://www.acefitness.org/resources/everyone/exercise-library/106/standing-trunk-rotation/
- dumbbell-woodchop (experienced): https://www.acefitness.org/resources/everyone/exercise-library/108/standing-wood-chop/
- half-kneeling-dumbbell-lift (experienced): https://www.acefitness.org/resources/everyone/exercise-library/97/half-kneeling-hay-baler/
- lying-windshield-wiper (experienced): https://www.strengthlog.com/?p=6170
- side-plank-reach-through (experienced): https://www.ucalgary.ca/shred-injuries/all-sports/field-hockey/side-plank-torso-rotation
- lying-heel-touch (novice): https://www.onepeloton.com/blog/heel-touches
- high-plank-rotation (advanced): https://www.acefitness.org/resources/everyone/exercise-library/330/high-plank-t-spine-rotation/
- crab-toe-touch (experienced): https://workoutlabs.com/exercise-guide/crab-toe-touches/
- half-get-up (experienced): https://www.acefitness.org/resources/everyone/exercise-library/381/half-turkish-get-up/
- reverse-lunge-twist (advanced): https://www.acefitness.org/resources/everyone/exercise-library/360/reverse-lunge-with-rotation/
- suitcase-march (novice): https://strongmadesimple.squarespace.com/blog/marching-exercise-with-weights
- farmer-march (novice): https://strongmadesimple.squarespace.com/blog/marching-exercise-with-weights (the page opens on taking the farmer walk into a small space; the two-weight march itself was read only in a search result for the Prehab Guys library)
- goblet-march (novice): https://www.tomsguide.com/features/i-did-this-standing-ab-exercise-every-day-for-a-week-and-was-surprised-by-the-results
- overhead-march (experienced): https://strongmadesimple.squarespace.com/blog/marching-exercise-with-weights
- cross-body-carry (advanced): https://www.tomsguide.com/how-to/offset-overhead-farmers-carry-how-to-do-it-and-the-benefits-for-your-core-and-shoulders
- zottman-curl (experienced): https://www.puregym.com/exercises/arms-and-shoulders/bicep-curl/zottman-curls/
- concentration-curl (novice): https://www.puregym.com/exercises/arms-and-shoulders/bicep-curl/concentration-curls/
- reverse-dumbbell-curl (novice): https://www.puregym.com/exercises/arms-and-shoulders/bicep-curl/pronated-bicep-curls/
- incline-dumbbell-curl (experienced): https://www.puregym.com/exercises/arms-and-shoulders/bicep-curl/incline-bicep-curls/
- plank-up-down (experienced): https://www.acefitness.org/resources/everyone/exercise-library/320/plank-ups/ and https://www.puregym.com/exercises/abs/plank-to-press-ups/
- side-lying-external-rotation (novice): https://pubmed.ncbi.nlm.nih.gov/15296366/ (Reinold and colleagues 2004, abstract only, read through Europe PMC): of seven exercises in ten healthy people, the side-lying one worked the infraspinatus and teres minor most
- wall-triceps-press (novice): https://us.physitrack.com/home-exercise-video/elbow-tricep-wall-press

## Not confirmed

- Joint loads for every entry: no source gives them on the catalog's scale.
- Levels where the source gives none: chosen by the catalog's rules and by the nearest existing entry.
- The wall in the wall hip hinge is a common teaching drill, but the two pages describing it wouldn't open; ACE's page teaches the hinge with a stick along the back.
- The curtsy lunge's steps: PureGym's page describes the curtsy, but its how-to section prints another lunge's steps, so ours are house coaching.
- The steps of the scaption raise and the side-lying external rotation: the abstracts give none. ACE's diagonal raise (exercise 371, https://www.acefitness.org/resources/everyone/exercise-library/371/diagonal-raise/) is the nearest page opened for the first; the second is house coaching.
- Moved to dumbbells or bodyweight from a page showing other equipment: the woodchop, the half-kneeling lift and both torso rotations (medicine ball), the dead-stop row (a barbell Pendlay row), the see-saw press (kettlebells).
- The floor squeeze press and the floor pullover: the pages opened show the bench version. The floor shortens the range.
- The wall triceps press: Physitrack's page brings the chest toward the wall. The close hands and elbows pointing down are house coaching.
- The half get-up stops at the hand. ACE's version goes on to a bridge.
- FitWill's library refused automated reads, so it isn't cited.
