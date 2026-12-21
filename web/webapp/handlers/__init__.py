"""The worker's job kinds, one module each: brief, enrich and turn. worker.HANDLERS names them; each takes a Ctx
(jobctx.py) and returns the job's result, or raises JobFailed."""
