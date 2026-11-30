-- A key for each computer that syncs (0.101.0, docs/sync-design.md): made in Settings > Account > Computers, shown
-- once, saved in the computer's me/.env, and good only for ./harmonicfitness sync. Only its sha256 finds the account;
-- its name ("Kitchen Mac") is sealed with the user's data key. Revoking a computer deletes its row, so its key stops
-- at once. Deleting the account deletes its computers.
create table computers (
  id uuid primary key,
  user_id uuid not null references users (id) on delete cascade,
  key_hash bytea not null unique,
  name bytea not null,
  created_at timestamptz not null default now(),
  last_seen_at timestamptz,
  last_version text
);
create index computers_user on computers (user_id);
