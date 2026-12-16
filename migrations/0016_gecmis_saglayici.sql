-- Fırsat #5: geçmiş dizinini sağlayıcıdan bağımsızlaştır (Claude + Codex + OpenCode).
-- `sessions.provider` sütunu 0004_history.sql'den beri vardır; eski satırlar varsayılan 'claude' değerini taşır.
-- Sağlayıcı filtresi ve oturum listesi sorguları için bileşik dizin eklenir.
-- Bu dosya bir kez yazılır, değişmez.

CREATE INDEX IF NOT EXISTS sessions_provider_ended ON sessions(provider, ended);
