-- Saved chats per user with row-level security (ADR-0011, docs/saved-chats.md).
--
-- Run as the database owner after 001_knowledge.sql (on Neon: neondb_owner, in the SQL
-- Editor). Safe to run again. The app connects as ra_app, which owns nothing and has no
-- BYPASSRLS, so these policies always apply to it.
--
-- The app sets two values at the start of each transaction with set_config(..., true),
-- which is SET LOCAL: they vanish when the transaction ends.
--   app.tenant_id   the caller's Clerk organization id, or 'default'
--   app.user_id     the caller's Clerk user id (the token's sub)
-- A row is visible only when both match. With neither set: no rows, not all rows.
--
-- Soft delete (deleted_at) is the app's job: it hides deleted chats in its queries. Removing
-- them for good is the purge job's: it sets app.purge = 'on' and app.retention_days, and the
-- purge policy lets it delete only chats deleted longer ago than that.

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'ra_app') THEN
    CREATE ROLE ra_app NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
  END IF;
END
$$;

CREATE TABLE IF NOT EXISTS chat_conversations (
  id          uuid PRIMARY KEY,  -- random (uuid4), made by the app
  tenant_id   text NOT NULL CHECK (tenant_id <> ''),
  user_id     text NOT NULL CHECK (user_id <> ''),
  title       text NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  deleted_at  timestamptz,
  UNIQUE (id, tenant_id, user_id)  -- target of the messages' foreign key
);

CREATE INDEX IF NOT EXISTS chat_conversations_owner
  ON chat_conversations (tenant_id, user_id, updated_at DESC) WHERE deleted_at IS NULL;

CREATE TABLE IF NOT EXISTS chat_messages (
  conversation_id uuid NOT NULL,
  seq             integer NOT NULL CHECK (seq > 0),
  tenant_id       text NOT NULL,
  user_id         text NOT NULL,
  role            text NOT NULL CHECK (role IN ('user', 'assistant')),
  content         text NOT NULL,
  run_id          text,
  created_at      timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (conversation_id, seq),
  -- A message carries its chat's owner, and the key makes them agree: nobody can add a
  -- message under their own name to someone else's chat.
  FOREIGN KEY (conversation_id, tenant_id, user_id)
    REFERENCES chat_conversations (id, tenant_id, user_id) ON DELETE CASCADE
);

ALTER TABLE chat_conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_conversations FORCE ROW LEVEL SECURITY;
ALTER TABLE chat_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_messages FORCE ROW LEVEL SECURITY;

CREATE OR REPLACE FUNCTION chat_is_mine(row_tenant text, row_user text)
RETURNS boolean
LANGUAGE sql STABLE
AS $$
  SELECT row_tenant = current_setting('app.tenant_id', true)
     AND row_user = current_setting('app.user_id', true)
$$;

DROP POLICY IF EXISTS chat_conv_read ON chat_conversations;
CREATE POLICY chat_conv_read ON chat_conversations FOR SELECT
  USING (chat_is_mine(tenant_id, user_id));

DROP POLICY IF EXISTS chat_conv_insert ON chat_conversations;
CREATE POLICY chat_conv_insert ON chat_conversations FOR INSERT
  WITH CHECK (chat_is_mine(tenant_id, user_id));

DROP POLICY IF EXISTS chat_conv_update ON chat_conversations;
CREATE POLICY chat_conv_update ON chat_conversations FOR UPDATE
  USING (chat_is_mine(tenant_id, user_id))
  WITH CHECK (chat_is_mine(tenant_id, user_id));  -- cannot hand a chat to someone else

DROP POLICY IF EXISTS chat_conv_purge ON chat_conversations;
CREATE POLICY chat_conv_purge ON chat_conversations FOR DELETE
  USING (
    current_setting('app.purge', true) = 'on'
    AND deleted_at IS NOT NULL
    AND deleted_at < now() - make_interval(days => greatest(
      1, coalesce(nullif(current_setting('app.retention_days', true), '')::int, 90)))
  );

DROP POLICY IF EXISTS chat_msg_read ON chat_messages;
CREATE POLICY chat_msg_read ON chat_messages FOR SELECT
  USING (chat_is_mine(tenant_id, user_id));

DROP POLICY IF EXISTS chat_msg_insert ON chat_messages;
CREATE POLICY chat_msg_insert ON chat_messages FOR INSERT
  WITH CHECK (chat_is_mine(tenant_id, user_id));

REVOKE ALL ON chat_conversations, chat_messages FROM PUBLIC;
GRANT SELECT, INSERT, UPDATE, DELETE ON chat_conversations TO ra_app;
GRANT SELECT, INSERT ON chat_messages TO ra_app;  -- messages are never edited
GRANT EXECUTE ON FUNCTION chat_is_mine(text, text) TO ra_app;
