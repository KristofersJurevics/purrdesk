-- 0.5.0 düzeltme turu 1: tanılama tablosu için bitiş zamanı + indeksler.
-- expires_at = ts + retention * 86400000: budama tek eşikle indeksli aranır (tam tablo taraması yok).
-- diagnostic_events_slow: yavaş işlemler sorgusu (duration_ms DESC, ts DESC) kısmi indeksle sıralanır.
-- diagnostic_events_command_ts: son 24 saat / en çok 5000 komut istatistiği için kısmi indeks.

ALTER TABLE diagnostic_events ADD COLUMN expires_at INTEGER;

UPDATE diagnostic_events SET expires_at = ts + retention * 86400000;

CREATE INDEX diagnostic_events_expires ON diagnostic_events (expires_at);
CREATE INDEX diagnostic_events_slow ON diagnostic_events (duration_ms DESC, ts DESC)
    WHERE duration_ms IS NOT NULL;
CREATE INDEX diagnostic_events_command_ts ON diagnostic_events (ts DESC)
    WHERE category = 'command' AND duration_ms IS NOT NULL;
