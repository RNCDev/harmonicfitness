-- 0.111.1: an MP3 kept in chunks (media_chunks, since 0.77.0) no longer keeps a second whole copy in media.body.
-- Nothing has read that copy since 0.77.0 and 0.111.0 stopped writing it; this clears the rows saved before. A row
-- from before 0.77.0, kept whole (chunk_bytes null), keeps its body: it is the only copy. Autovacuum hands the space
-- back for reuse.
update media set body = null where chunk_bytes is not null and body is not null;
