+++
schema = 6
# Movements you enjoy (ids or names from ./harmonicfitness movements); sessions favour them.
likes = []
# Movements to leave out (ids or names); the brief's menu never lists them.
dislikes = []
# The most sets of any one movement in a session: 1 (each movement once), 2 or 3 (the default). Fewer sets means more different movements.
max_sets = 3

# Equipment kits a session can be planned with: a name and the equipment ids you have there (./harmonicfitness movements lists them); the first is the default. For free weights, add the weights you have, lightest to heaviest, and their unit, such as weights = { dumbbells = [10, 15, 20] } and unit = "lb".

# Until setup asks what you have, home is bodyweight only: a session never plans around equipment you may not own.
[[kits]]
name = "home"
equipment = []
+++
# Training

How you train: your kits and weights, the movements you like and dislike (the settings above), and your usual session. Every workout reads this; update it when your equipment or preferences change.

## Default session
- Usual length: twenty-five minutes
- Time of day: varies. Go by the time of the request: in the morning, preview the day ahead; in the evening, recap it.
- Preferred format: mix it up. Rotate paired sets, circuits, intervals and the odd flow session.
- Intensity: moderate, about six out of ten, leaving a couple of reps in the tank, and progress gradually across sessions.
## Equipment kits
The kits themselves are in the settings above; write here only what they can't hold.
- Notes: [for example, no mat, so floor work goes on a towel; the hotel gym's dumbbells stop at fifty]
