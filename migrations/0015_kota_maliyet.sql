-- 0.5.0 Fırsat #4: birleşik kota + maliyet şeridi için yerel kullanım örnekleri.
-- Numaralar 0012-0014 paralel paketlerde rezerve: koşucu aradaki boşluğa izin verir.
-- Tek satır = sağlayıcı + pencere için toplu ölçüm. pct = yerel token payı (0-100).
-- cost_usd NULL = fiyat bilinmiyor (uydurulmaz). Certainty: token'lar dosyadan "measured", maliyet "estimated".
CREATE TABLE local_usage_samples (
    id            INTEGER PRIMARY KEY,
    ts            INTEGER NOT NULL,
    provider      TEXT NOT NULL,
    window        TEXT NOT NULL CHECK (window IN ('5h', '7d', '30d')),
    pct           REAL CHECK (pct IS NULL OR (pct >= 0 AND pct <= 100)),
    cost_usd      REAL CHECK (cost_usd IS NULL OR cost_usd >= 0),
    tokens_in     INTEGER NOT NULL DEFAULT 0 CHECK (tokens_in >= 0),
    tokens_out    INTEGER NOT NULL DEFAULT 0 CHECK (tokens_out >= 0),
    certainty     TEXT NOT NULL CHECK (certainty IN ('official', 'measured', 'estimated')),
    cost_certainty TEXT NOT NULL DEFAULT 'estimated' CHECK (cost_certainty IN ('official', 'measured', 'estimated')),
    measured_at   INTEGER
);
CREATE INDEX local_usage_samples_key ON local_usage_samples(provider, window, ts);
CREATE INDEX local_usage_samples_ts ON local_usage_samples(ts);
