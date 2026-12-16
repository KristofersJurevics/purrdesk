-- 0.6.0 #14: küresel arama (tur / oturum / şablon / dosya / çalışma alanı).
-- Arama mevcut FTS5 indekslerini (turns_fts + archive_messages_fts) birleşik sorgular; bu migration
-- küresel süzgeçlerin (sağlayıcı, tarih, gizli bayrağı) sayfalı taramaları için yardımcı dizinleri ekler.
-- Bu dosya bir kez yazılır, değişmez.

CREATE INDEX IF NOT EXISTS turns_session_ts ON turns(session_id, ts);
CREATE INDEX IF NOT EXISTS sessions_hidden_ended ON sessions(hidden, ended);
CREATE INDEX IF NOT EXISTS archive_messages_session_ts ON archive_messages(session_id, ts);
