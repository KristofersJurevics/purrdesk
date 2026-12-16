-- 0.5.0: kalıcı tanılama olayları (komut süreleri, hatalar, uyarılar, UI/kabuk hata raporları).
-- Yalnız üst veri: mesaj sır süzgecinden geçirilerek yazılır; istek gövdesi/argüman, sayfa metni, not/vault içeriği yok.
-- retention: satırın kaç gün saklanacağı (gün); varsayılan 14.
-- Bu dosya bir kez yazılır, değişmez.

CREATE TABLE diagnostic_events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          INTEGER NOT NULL,
    level       TEXT NOT NULL CHECK (level IN ('DEBUG', 'INFO', 'WARNING', 'ERROR')),
    category    TEXT NOT NULL DEFAULT '',
    name        TEXT NOT NULL DEFAULT '',
    duration_ms INTEGER,
    ok          INTEGER NOT NULL DEFAULT 1,
    error_class TEXT,
    message     TEXT NOT NULL DEFAULT '',
    detail_json TEXT NOT NULL DEFAULT '{}',
    retention   INTEGER NOT NULL DEFAULT 14
);

CREATE INDEX diagnostic_events_ts ON diagnostic_events (ts DESC);
CREATE INDEX diagnostic_events_level_ts ON diagnostic_events (level, ts DESC);
CREATE INDEX diagnostic_events_category_name_ts ON diagnostic_events (category, name, ts DESC);
CREATE INDEX diagnostic_events_ok_ts ON diagnostic_events (ok, ts DESC);
