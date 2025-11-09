-- documents table metadata
CREATE TABLE IF NOT EXISTS documents (
  doc_id TEXT PRIMARY KEY,
  source TEXT NOT NULL,
  uri TEXT NOT NULL,
  mime TEXT NOT NULL,
  checksum TEXT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  extra JSONB
);
CREATE INDEX IF NOT EXISTS idx_documents_uri ON documents(uri);
