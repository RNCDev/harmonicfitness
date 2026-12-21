-- A conversation's model history in a column of its own (0.111.0), sealed apart from what the page shows, so opening a
-- chat never opens its history. Filled only once conversations.HISTORY_APART is on (a later release): until then every
-- row keeps its history inside `body`, which this release and older ones both read.
alter table conversations add column history bytea;
