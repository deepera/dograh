-- Recall harness for the knowledge base indexing bug (Round 0004).
--
-- Run against a scratch database, never production:
--   docker exec <pg> psql -U postgres -c "CREATE DATABASE kbtest;"
--   docker exec <pg> psql -U postgres -d kbtest -c "CREATE EXTENSION vector;"
--   docker exec -i <pg> psql -U postgres -d kbtest -At -f - < recall-harness.sql
--
-- Generates 10k clustered 1536-d vectors, builds the three index variants, and
-- measures recall@5 against exact search with the index path forced. Data
-- generation takes ~3 minutes; the correlated subqueries are deliberate — a
-- LATERAL without correlation is hoisted and yields 10,000 identical vectors.
-- Drop the database when finished.

DROP TABLE IF EXISTS src; DROP TABLE IF EXISTS centers;
CREATE TABLE centers (cid int, vec vector(1536));
INSERT INTO centers
SELECT g.cid,
       (SELECT array_agg(x)::vector FROM (SELECT (random() + 0*g.cid)::real AS x FROM generate_series(1,1536)) e)
FROM generate_series(1,200) AS g(cid);
SELECT 'distinct centres: ' || count(DISTINCT vec::text) FROM centers;

CREATE TABLE src (id serial primary key, organization_id int, embedding vector(1536));
INSERT INTO src (organization_id, embedding)
SELECT s.i % 50 + 1,
       (SELECT array_agg(x)::vector FROM (SELECT (c.arr[d] + random()*0.4 - 0.2)::real AS x FROM generate_series(1,1536) AS d) e)
FROM generate_series(1,10000) AS s(i)
JOIN LATERAL (SELECT vec::real[] AS arr FROM centers WHERE cid = (s.i % 200) + 1) c ON true;
SELECT 'rows: ' || count(*) || ', distinct: ' || count(DISTINCT embedding::text) || ', size: ' || pg_size_pretty(pg_total_relation_size('src')) FROM src;
\timing on
-- A: IVFFlat created on an EMPTY table, then filled — exactly what the migration does
CREATE TABLE kb_ivf_empty (id int primary key, organization_id int, embedding vector(1536));
CREATE INDEX ON kb_ivf_empty USING ivfflat (embedding vector_cosine_ops) WITH (lists=100);
INSERT INTO kb_ivf_empty SELECT id, organization_id, embedding FROM src;

-- B: same data, IVFFlat built AFTER the rows exist — centroids trained on real data
CREATE TABLE kb_ivf_trained (id int primary key, organization_id int, embedding vector(1536));
INSERT INTO kb_ivf_trained SELECT id, organization_id, embedding FROM src;
CREATE INDEX ON kb_ivf_trained USING ivfflat (embedding vector_cosine_ops) WITH (lists=100);

-- C: HNSW created on an EMPTY table, then filled — the proposed fix
CREATE TABLE kb_hnsw (id int primary key, organization_id int, embedding vector(1536));
CREATE INDEX ON kb_hnsw USING hnsw (embedding vector_cosine_ops);
INSERT INTO kb_hnsw SELECT id, organization_id, embedding FROM src;

ANALYZE kb_ivf_empty; ANALYZE kb_ivf_trained; ANALYZE kb_hnsw;
CREATE TABLE qs AS SELECT id, embedding FROM src ORDER BY id LIMIT 50;
SET enable_indexscan = off; SET enable_bitmapscan = off;
CREATE TABLE exact AS SELECT q.id qid, t.id hit FROM qs q,
  LATERAL (SELECT c.id FROM src c ORDER BY c.embedding <=> q.embedding LIMIT 5) t;
RESET enable_indexscan; RESET enable_bitmapscan;
SET enable_seqscan = off;   -- force the index path so we measure the index, not exact search

SET ivfflat.probes = 1;
CREATE TABLE r_ivf_empty AS SELECT q.id qid, t.id hit FROM qs q,
  LATERAL (SELECT c.id FROM kb_ivf_empty c ORDER BY c.embedding <=> q.embedding LIMIT 5) t;
CREATE TABLE r_ivf_trained AS SELECT q.id qid, t.id hit FROM qs q,
  LATERAL (SELECT c.id FROM kb_ivf_trained c ORDER BY c.embedding <=> q.embedding LIMIT 5) t;
SET ivfflat.probes = 100;
CREATE TABLE r_ivf_empty100 AS SELECT q.id qid, t.id hit FROM qs q,
  LATERAL (SELECT c.id FROM kb_ivf_empty c ORDER BY c.embedding <=> q.embedding LIMIT 5) t;

SET hnsw.ef_search = 40;
CREATE TABLE r_hnsw40 AS SELECT q.id qid, t.id hit FROM qs q,
  LATERAL (SELECT c.id FROM kb_hnsw c ORDER BY c.embedding <=> q.embedding LIMIT 5) t;
SET hnsw.ef_search = 100;
CREATE TABLE r_hnsw100 AS SELECT q.id qid, t.id hit FROM qs q,
  LATERAL (SELECT c.id FROM kb_hnsw c ORDER BY c.embedding <=> q.embedding LIMIT 5) t;

SELECT rpad(name,42) || round(100.0*hits/250.0,1) || '%' FROM (
  SELECT 'IVFFlat built on empty table, probes=1' AS name,
         (SELECT count(*) FROM exact e JOIN r_ivf_empty a ON a.qid=e.qid AND a.hit=e.hit) AS hits
  UNION ALL SELECT 'IVFFlat trained on data, probes=1',
         (SELECT count(*) FROM exact e JOIN r_ivf_trained a ON a.qid=e.qid AND a.hit=e.hit)
  UNION ALL SELECT 'IVFFlat built on empty table, probes=100',
         (SELECT count(*) FROM exact e JOIN r_ivf_empty100 a ON a.qid=e.qid AND a.hit=e.hit)
  UNION ALL SELECT 'HNSW built on empty table, ef_search=40',
         (SELECT count(*) FROM exact e JOIN r_hnsw40 a ON a.qid=e.qid AND a.hit=e.hit)
  UNION ALL SELECT 'HNSW built on empty table, ef_search=100',
         (SELECT count(*) FROM exact e JOIN r_hnsw100 a ON a.qid=e.qid AND a.hit=e.hit)
) t;
-- exact filtered top-5 per query (org filter = 2% of rows, like one tenant among many)
SET enable_indexscan = off; SET enable_bitmapscan = off;
CREATE TABLE fexact AS SELECT q.id qid, t.id hit FROM qs q,
  LATERAL (SELECT c.id FROM kb_hnsw c WHERE c.organization_id = 7 ORDER BY c.embedding <=> q.embedding LIMIT 5) t;
RESET enable_indexscan; RESET enable_bitmapscan;
SET enable_seqscan = off;
SET hnsw.ef_search = 40;

SET hnsw.iterative_scan = off;
CREATE TABLE foff AS SELECT q.id qid, t.id hit FROM qs q,
  LATERAL (SELECT c.id FROM kb_hnsw c WHERE c.organization_id = 7 ORDER BY c.embedding <=> q.embedding LIMIT 5) t;
SET hnsw.iterative_scan = 'strict_order';
CREATE TABLE fstrict AS SELECT q.id qid, t.id hit FROM qs q,
  LATERAL (SELECT c.id FROM kb_hnsw c WHERE c.organization_id = 7 ORDER BY c.embedding <=> q.embedding LIMIT 5) t;

SELECT 'exact filtered rows returned      : ' || count(*) || ' / 250' FROM fexact;
SELECT 'iterative_scan=off  rows returned : ' || count(*) || ' / 250, recall ' ||
       round(100.0*(SELECT count(*) FROM fexact e JOIN foff a ON a.qid=e.qid AND a.hit=e.hit)/250.0,1) || '%' FROM foff;
SELECT 'iterative_scan=strict rows returned: ' || count(*) || ' / 250, recall ' ||
       round(100.0*(SELECT count(*) FROM fexact e JOIN fstrict a ON a.qid=e.qid AND a.hit=e.hit)/250.0,1) || '%' FROM fstrict;
SET hnsw.iterative_scan = off;
EXPLAIN (COSTS OFF) SELECT c.id FROM kb_hnsw c WHERE c.organization_id = 7
  ORDER BY c.embedding <=> (SELECT embedding FROM qs LIMIT 1) LIMIT 5;
