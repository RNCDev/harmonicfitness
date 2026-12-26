-- The ten stock coaches became eight: Coach Jess and Coach Jake are retired. A listener who had chosen one keeps a
-- coach of the same gender and the closest manner, the coach their names now find (aliases in coaches/roster.toml;
-- the same table is hosted.RETIRED):
--
--   coach-jess-local   Cheerful and personable     -> coach-amy-local     Confident and friendly
--   coach-jake-local   Young, punchy and quick     -> coach-danny-local   High-energy and encouraging
update users set coach = case coach
    when 'coach-jess-local' then 'coach-amy-local'
    when 'coach-jake-local' then 'coach-danny-local'
end
where coach in ('coach-jess-local', 'coach-jake-local');
