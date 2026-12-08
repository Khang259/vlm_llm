CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Phiên hội thoại
CREATE TABLE IF NOT EXISTS sessions (
  session_id  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     TEXT NOT NULL,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 2. Toàn bộ tin nhắn (source of truth)
CREATE TABLE IF NOT EXISTS messages (
  message_id  BIGSERIAL PRIMARY KEY,
  session_id  UUID NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
  seq         INT  NOT NULL,
  role        TEXT NOT NULL CHECK (role IN ('user','assistant','system','tool')),
  content     TEXT NOT NULL,
  status      TEXT NOT NULL DEFAULT 'ok' CHECK (status IN ('ok','error')),
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (session_id, seq)
);

-- 3. Embedding của tin nhắn, tách riêng khỏi messages
CREATE TABLE IF NOT EXISTS message_embeddings (
  message_id  BIGINT PRIMARY KEY REFERENCES messages(message_id) ON DELETE CASCADE,
  embedding   VECTOR(1536) NOT NULL,
  model       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS message_embeddings_embedding_hnsw_idx
  ON message_embeddings USING hnsw (embedding vector_cosine_ops);

-- 4. Bản tóm tắt cuộn, có phiên bản
CREATE TABLE IF NOT EXISTS session_summaries (
  session_id        UUID NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
  version           INT  NOT NULL,
  covers_up_to_seq  INT  NOT NULL,
  content           TEXT NOT NULL,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (session_id, version)
);

-- 5. Fact store: dữ kiện ổn định của người dùng
CREATE TABLE IF NOT EXISTS facts (
  fact_id            BIGSERIAL PRIMARY KEY,
  user_id            TEXT NOT NULL,
  key                TEXT NOT NULL,
  value              TEXT NOT NULL,
  source_message_id  BIGINT REFERENCES messages(message_id) ON DELETE SET NULL,
  is_active          BOOLEAN NOT NULL DEFAULT true,
  updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS facts_user_id_key_active_uidx
  ON facts (user_id, key) WHERE is_active;
