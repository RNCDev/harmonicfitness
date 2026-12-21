-- A hold handed back is marked released (0.111.0), so the worker's minute sweep reads only holds still open: before,
-- a released hold stayed "not kept" for good, and every sweep, once a minute, checked every one ever handed back.
-- The ledger is never trimmed (its sum is the balance), so the flag is the only way out of the sweep's index.
alter table minute_ledger add column released boolean not null default false;
update minute_ledger h set released = true
 where h.kind = 'record' and not h.kept
   and exists (select 1 from minute_ledger r where r.user_id = h.user_id and r.kind = 'release' and r.ref = h.ref);
drop index minute_ledger_open;
create index minute_ledger_open on minute_ledger (at) where kind = 'record' and not kept and not released;

-- The day's turns (every chat message counts them) and the admin books' sums, by kind and time.
create index if not exists jobs_user_kind_created on jobs (user_id, kind, created_at);
create index if not exists minute_ledger_kind_at on minute_ledger (kind, at);
