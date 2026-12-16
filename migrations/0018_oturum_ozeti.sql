-- 0.6.0 #13: Otomatik oturum özeti ve devir kartı.
-- Yerel ve deterministik çıkarıcı son turlardan Hedef / Yapılanlar / Dokunulan Dosyalar /
-- Açık Karar / Sonraki Adım üretir; özet satırı gizli oturum kapatılınca silinir.
-- source_turns + source_sig: kaynak turlar değişince özet otomatik tazelenir.
-- Bu dosya bir kez yazılır, değişmez.

CREATE TABLE session_summaries (
    session_id    TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
    goal          TEXT NOT NULL DEFAULT '',
    done_json     TEXT NOT NULL DEFAULT '[]',
    files_json    TEXT NOT NULL DEFAULT '[]',
    open_decision TEXT NOT NULL DEFAULT '',
    next_step     TEXT NOT NULL DEFAULT '',
    source_turns  INTEGER NOT NULL DEFAULT 0,
    source_sig    TEXT NOT NULL DEFAULT '',
    generated_at  INTEGER NOT NULL
);

CREATE INDEX session_summaries_generated ON session_summaries(generated_at);
