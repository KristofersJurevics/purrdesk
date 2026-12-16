-- 0.6.0 #11: Dış MCP sunucu kayıt defteri (stdio / yerel SSE).
-- Yalnız üst veri saklanır: ortam değişkeni DEĞERİ, token ya da anahtar yazılmaz;
-- `env_keys_json` yalnızca alt sürece geçirilmesine izin verilen anahtar adlarıdır.
-- `allowed_tools_json` boşsa hiçbir araç izinli sayılmaz (fail-closed).
-- Bu dosya bir kez yazılır, değişmez.

CREATE TABLE mcp_external_servers (
    id                 TEXT PRIMARY KEY,
    name               TEXT NOT NULL,
    transport          TEXT NOT NULL DEFAULT 'stdio' CHECK (transport IN ('stdio', 'sse')),
    command            TEXT NOT NULL DEFAULT '',
    args_json          TEXT NOT NULL DEFAULT '[]',
    url                TEXT NOT NULL DEFAULT '',
    enabled            INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
    allowed_tools_json TEXT NOT NULL DEFAULT '[]',
    env_keys_json      TEXT NOT NULL DEFAULT '[]',
    created_at         INTEGER NOT NULL,
    updated_at         INTEGER NOT NULL
);

CREATE UNIQUE INDEX mcp_external_servers_name ON mcp_external_servers(name COLLATE NOCASE);
