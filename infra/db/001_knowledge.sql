-- Knowledge base with row-level security (ADR-0011, docs/knowledge-base.md).
--
-- Run as the database owner (on Neon: neondb_owner, in the SQL Editor). Safe to run again.
-- The app connects as ra_app, which owns nothing and has no BYPASSRLS, so these policies
-- always apply to it. The app checks this at start-up and refuses to run otherwise.
--
-- The app sets these values at the start of each transaction with set_config(..., true),
-- which is SET LOCAL: they vanish when the transaction ends.
--   app.tenant_id   the caller's Clerk organization id, or 'default'
--   app.clearance   highest access level index the caller may read (0 public, 1 internal, 2 confidential)
--   app.roles       the caller's role and every role it inherits, comma separated
--   app.can_ingest  'on' only for callers with kb:ingest (shared documents)
--   app.user_id     the caller's user id: finds their own private uploads (step 5b)
--   app.can_upload  'on' only for callers with kb:upload
--   app.moderate    'on' only when a kb:moderate caller lists or deletes uploads, never for a search
-- With none of them set, every policy below is false: no rows, not all rows.
--
-- Step 5b added the `private` column and the upload policies. On a database made before
-- that, run this file again: every statement is safe to repeat.

CREATE EXTENSION IF NOT EXISTS vector;

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'ra_app') THEN
    -- No password here: set one with ALTER ROLE ra_app WITH LOGIN PASSWORD '...'.
    CREATE ROLE ra_app NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
  END IF;
END
$$;

CREATE TABLE IF NOT EXISTS kb_chunks (
  chunk_id      text NOT NULL,
  doc_id        text NOT NULL,
  tenant_id     text NOT NULL CHECK (tenant_id <> ''),
  access_level  smallint NOT NULL CHECK (access_level BETWEEN 0 AND 2),
  allowed_roles text[] NOT NULL DEFAULT '{}',
  owner_id      text NOT NULL,
  source        text NOT NULL,
  title         text NOT NULL,
  body          text NOT NULL,
  embedding     vector(256) NOT NULL,
  ingested_at   timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, chunk_id)  -- two tenants may use the same document id
);

-- A user's own upload (step 5b). Only its owner finds it; moderators may list and delete it.
ALTER TABLE kb_chunks ADD COLUMN IF NOT EXISTS private boolean NOT NULL DEFAULT false;

CREATE INDEX IF NOT EXISTS kb_chunks_embedding_hnsw
  ON kb_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS kb_chunks_tenant_level ON kb_chunks (tenant_id, access_level);
CREATE INDEX IF NOT EXISTS kb_chunks_doc ON kb_chunks (tenant_id, doc_id);
CREATE INDEX IF NOT EXISTS kb_chunks_uploads ON kb_chunks (tenant_id, owner_id) WHERE private;

ALTER TABLE kb_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE kb_chunks FORCE ROW LEVEL SECURITY;  -- applies to the owner too (superusers still bypass)

-- One rule for reading, used by SELECT and DELETE.
CREATE OR REPLACE FUNCTION kb_can_read(row_tenant text, row_level smallint, row_roles text[])
RETURNS boolean
LANGUAGE sql STABLE
AS $$
  SELECT row_tenant = current_setting('app.tenant_id', true)
     AND row_level <= coalesce(nullif(current_setting('app.clearance', true), '')::int, -1)
     AND (cardinality(row_roles) = 0
          OR row_roles && string_to_array(nullif(current_setting('app.roles', true), ''), ','))
$$;

-- A private row is visible to its owner, and to a moderator only while app.moderate is on.
CREATE OR REPLACE FUNCTION kb_owner_or_moderator(row_owner text)
RETURNS boolean
LANGUAGE sql STABLE
AS $$
  SELECT row_owner = nullif(current_setting('app.user_id', true), '')
      OR current_setting('app.moderate', true) = 'on'
$$;

DROP POLICY IF EXISTS kb_read ON kb_chunks;
CREATE POLICY kb_read ON kb_chunks FOR SELECT
  USING (
    kb_can_read(tenant_id, access_level, allowed_roles)
    AND (NOT private OR kb_owner_or_moderator(owner_id))
  );

-- Shared documents: kb:ingest, own tenant, up to the caller's level. Never private.
DROP POLICY IF EXISTS kb_insert ON kb_chunks;
CREATE POLICY kb_insert ON kb_chunks FOR INSERT
  WITH CHECK (
    NOT private
    AND current_setting('app.can_ingest', true) = 'on'
    AND tenant_id = current_setting('app.tenant_id', true)
    AND access_level <= coalesce(nullif(current_setting('app.clearance', true), '')::int, -1)
  );

-- Uploads: kb:upload, own tenant, owned by the caller, lowest level. Policies of the same
-- command are OR-ed, so a row passes if either INSERT policy allows it.
DROP POLICY IF EXISTS kb_upload ON kb_chunks;
CREATE POLICY kb_upload ON kb_chunks FOR INSERT
  WITH CHECK (
    private
    AND current_setting('app.can_upload', true) = 'on'
    AND tenant_id = current_setting('app.tenant_id', true)
    AND owner_id = nullif(current_setting('app.user_id', true), '')
    AND access_level = 0
  );

DROP POLICY IF EXISTS kb_delete ON kb_chunks;
CREATE POLICY kb_delete ON kb_chunks FOR DELETE
  USING (
    NOT private
    AND current_setting('app.can_ingest', true) = 'on'
    AND kb_can_read(tenant_id, access_level, allowed_roles)
  );

-- Deleting an upload removes its rows, so its text and embeddings are gone with it.
DROP POLICY IF EXISTS kb_delete_upload ON kb_chunks;
CREATE POLICY kb_delete_upload ON kb_chunks FOR DELETE
  USING (
    private
    AND tenant_id = current_setting('app.tenant_id', true)
    AND kb_owner_or_moderator(owner_id)
  );

REVOKE ALL ON kb_chunks FROM PUBLIC;
GRANT SELECT, INSERT, DELETE ON kb_chunks TO ra_app;
GRANT EXECUTE ON FUNCTION kb_can_read(text, smallint, text[]) TO ra_app;
GRANT EXECUTE ON FUNCTION kb_owner_or_moderator(text) TO ra_app;
