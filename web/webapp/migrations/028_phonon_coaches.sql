-- The site's coaches are the ten Phonon coaches (0.96.0), so a listener's saved coach (users.coach, a coach's folder
-- name) that is no longer hosted moves to its match among the ten. The match is the same gender, then the closest
-- [voice] energy, then [character] tone, read from coaches/roster.toml:
--
--   coach-cole-openrouter   Steady and unhurried, plain-spoken     -> coach-russell-local  Focused, steady and calm
--   coach-hank-openrouter   Gruff and warm, unhurried              -> coach-mike-local     Upbeat and warm, light humor
--   coach-dev-openrouter    Energetic and quick, never frantic     -> coach-jake-local     Young, punchy and quick
--   coach-ben-openrouter    Relaxed and patient                    -> coach-mike-local     Upbeat and warm, light humor
--   coach-drew-openrouter   Direct and focused, calm under effort  -> coach-chris-local    Resonant and decisive
--   coach-paul-openrouter   Calm and steady, quietly encouraging   -> coach-russell-local  Focused, steady and calm
--   coach-ana-openrouter    Encouraging and calm, never rushed     -> coach-zoey-local     Settled, kind and unhurried
--   coach-zoe-openrouter    Energetic and sunny, never frantic     -> coach-jess-local     Cheerful and personable
--   coach-ruth-openrouter   Wise and unhurried, kindly firm        -> coach-zoey-local     Settled, kind and unhurried
--   coach-lena-openrouter   Composed and direct                    -> coach-tina-local     Grounded, sincere, quick to the point
--   coach-elise-openrouter  Gentle and patient, unhurried          -> coach-harper-local   Soft, easy and relaxed
--   coach-jo-openrouter     Driving and direct, a competitor's edge-> coach-amy-local      Confident and friendly
--
-- The old local coaches' folder names (their names are aliases of the new ten) follow their new coach, in case one
-- was ever saved. Any other coach that is not one of the ten (the six MAI-Voice coaches of 0.85.0, the
-- Gemini-service and other web coaches) becomes null, which is the default, Coach Mike.
update users set coach = case coach
    when 'coach-cole-openrouter'   then 'coach-russell-local'
    when 'coach-hank-openrouter'   then 'coach-mike-local'
    when 'coach-dev-openrouter'    then 'coach-jake-local'
    when 'coach-ben-openrouter'    then 'coach-mike-local'
    when 'coach-drew-openrouter'   then 'coach-chris-local'
    when 'coach-paul-openrouter'   then 'coach-russell-local'
    when 'coach-ana-openrouter'    then 'coach-zoey-local'
    when 'coach-zoe-openrouter'    then 'coach-jess-local'
    when 'coach-ruth-openrouter'   then 'coach-zoey-local'
    when 'coach-lena-openrouter'   then 'coach-tina-local'
    when 'coach-elise-openrouter'  then 'coach-harper-local'
    when 'coach-jo-openrouter'     then 'coach-amy-local'
    when 'coach-maya-local'        then 'coach-jess-local'
    when 'coach-kate-local'        then 'coach-amy-local'
    when 'coach-helen-local'       then 'coach-zoey-local'
    when 'coach-claire-local'      then 'coach-tina-local'
    when 'coach-rosa-local'        then 'coach-harper-local'
    when 'coach-theo-local'        then 'coach-jake-local'
    when 'coach-marcus-local'      then 'coach-danny-local'
    when 'coach-callum-local'      then 'coach-chris-local'
    when 'coach-andy-local'        then 'coach-mike-local'
    when 'coach-demo-local'        then 'coach-mike-local'
    when 'coach-sam-local'         then 'coach-russell-local'
    else null
end
where coach is not null
  and coach not in ('coach-jess-local', 'coach-amy-local', 'coach-zoey-local', 'coach-tina-local',
                    'coach-harper-local', 'coach-jake-local', 'coach-danny-local', 'coach-chris-local',
                    'coach-mike-local', 'coach-russell-local');
