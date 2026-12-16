-- 0.5.0: sağlayıcıdan bağımsız sohbet arşivi (ham kopya + normalize mesajlar + FTS5).
-- Ham dosya data/archive/sessions/<sağlayıcı>/<kaynak>/<oturum>.jsonl|.json altında olduğu gibi korunur.
-- norm: Python fold() çıktısı (İ/I/ı -> i, sonra casefold); maskelenmiş metinden üretilir.
-- Bu dosya bir kez yazılır, değişmez.

CREATE TABLE archive_sessions (
    id            TEXT PRIMARY KEY,
    provider      TEXT NOT NULL,
    account_id    TEXT,
    project       TEXT,
    title         TEXT,
    started_at    INTEGER,
    ended_at      INTEGER,
    message_count INTEGER NOT NULL DEFAULT 0,
    tool_count    INTEGER NOT NULL DEFAULT 0,
    tokens_input  INTEGER NOT NULL DEFAULT 0,
    tokens_output INTEGER NOT NULL DEFAULT 0,
    cost_estimate REAL,
    source_path   TEXT,
    source_kind   TEXT NOT NULL DEFAULT 'file',
    raw_path      TEXT,
    raw_sha256    TEXT,
    ingested_at   INTEGER NOT NULL DEFAULT 0,
    hidden        INTEGER NOT NULL DEFAULT 0,
    deleted       INTEGER NOT NULL DEFAULT 0,
    meta_json     TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX archive_sessions_provider ON archive_sessions(provider, ended_at DESC);
CREATE INDEX archive_sessions_project ON archive_sessions(project, ended_at DESC);
CREATE INDEX archive_sessions_ended ON archive_sessions(ended_at DESC);
CREATE INDEX archive_sessions_started ON archive_sessions(started_at DESC);

CREATE TABLE archive_messages (
    id               INTEGER PRIMARY KEY,
    session_id       TEXT NOT NULL REFERENCES archive_sessions(id) ON DELETE CASCADE,
    idx              INTEGER NOT NULL,
    role             TEXT NOT NULL,
    ts               INTEGER,
    kind             TEXT NOT NULL CHECK (kind IN ('text', 'tool_call', 'tool_result', 'thinking')),
    text             TEXT NOT NULL DEFAULT '',
    tool_name        TEXT,
    tool_input_json  TEXT,
    tool_output_text TEXT,
    tokens           INTEGER,
    norm             TEXT NOT NULL DEFAULT '',
    UNIQUE (session_id, idx)
);
CREATE INDEX archive_messages_session ON archive_messages(session_id, idx);

CREATE VIRTUAL TABLE archive_messages_fts USING fts5(
    norm, content='archive_messages', content_rowid='id', tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER archive_messages_ai AFTER INSERT ON archive_messages BEGIN
    INSERT INTO archive_messages_fts(rowid, norm) VALUES (new.id, new.norm);
END;
CREATE TRIGGER archive_messages_ad AFTER DELETE ON archive_messages BEGIN
    INSERT INTO archive_messages_fts(archive_messages_fts, rowid, norm) VALUES ('delete', old.id, old.norm);
END;
CREATE TRIGGER archive_messages_au AFTER UPDATE OF norm ON archive_messages BEGIN
    INSERT INTO archive_messages_fts(archive_messages_fts, rowid, norm) VALUES ('delete', old.id, old.norm);
    INSERT INTO archive_messages_fts(rowid, norm) VALUES (new.id, new.norm);
END;

-- Kaynak başına artımlı imleç: dosyalar için kaynak yol anahtar, OpenCode DB için "opencode:<yol>".
CREATE TABLE archive_cursors (
    source_key TEXT PRIMARY KEY,
    provider   TEXT NOT NULL,
    path       TEXT NOT NULL,
    size       INTEGER NOT NULL DEFAULT 0,
    offset     INTEGER NOT NULL DEFAULT 0,
    mtime      INTEGER NOT NULL DEFAULT 0,
    head       TEXT,
    session_id TEXT,
    skip       INTEGER NOT NULL DEFAULT 0,
    state_json TEXT NOT NULL DEFAULT '{}',
    updated_at INTEGER NOT NULL DEFAULT 0
);
