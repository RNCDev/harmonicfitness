-- What a workout costs, itemized (0.105.0, docs/cost-design.md): a row for each model request a job made (who asked,
-- in which phase, the tokens, what OpenRouter charged, whether it said, and any error) and for each render (its
-- build and the voice machine's seconds). Numbers, model names and ids only: never a prompt or a listener's words.
-- Kept when the account is deleted, as costs are.
create table cost_items (
    id bigserial primary key,
    at timestamptz not null default now(),
    user_id uuid references users (id) on delete set null,
    job_id bigint,
    conversation_id bigint,
    build_id text,
    kind text not null check (kind in ('write', 'voice')),
    who text not null,
    phase text,
    model text,
    tokens_in integer not null default 0,
    tokens_cached integer not null default 0,
    tokens_cache_write integer not null default 0,
    tokens_out integer not null default 0,
    tokens_thinking integer not null default 0,
    searches integer not null default 0,
    seconds numeric(10, 2),
    busy_s numeric(10, 1),
    usd numeric(12, 6) not null default 0 check (usd >= 0),
    reported boolean not null default false,
    estimated boolean not null default false,
    error text
);
create index cost_items_at on cost_items (at);
create index cost_items_job on cost_items (job_id);
create index cost_items_conversation on cost_items (conversation_id) where conversation_id is not null;
create index cost_items_build on cost_items (build_id) where build_id is not null;

-- a job's totals, joined to the workout they were spent on
alter table costs add column conversation_id bigint, add column build_id text;
create index costs_conversation on costs (conversation_id) where conversation_id is not null;
