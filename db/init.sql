-- Runs once, on first boot of an empty data volume.
-- Tables and the HNSW index are created by the API at startup (see app/db.py),
-- which keeps the schema in one place instead of two.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
