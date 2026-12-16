-- 0.6.0 / #12: zamanlanmış rutinler (otomasyonlar).
-- Rutinler yerel SQLite'ta tutulur; çalışma geçmişi routine_runs'ta saklanır.
-- Tekil çalışma kilidi: bir rutinin aynı anda en çok bir 'running' kaydı olabilir (kısmi benzersiz indeks).
-- Bu dosya bir kez yazılır, değişmez.

CREATE TABLE routines (
    id             TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    description    TEXT NOT NULL DEFAULT '',
    schedule       TEXT NOT NULL CHECK (schedule IN ('interval', 'cron', 'once')),
    interval_s     INTEGER,
    cron           TEXT,
    run_at         INTEGER,
    action         TEXT NOT NULL DEFAULT 'command' CHECK (action IN ('command', 'agent')),
    command        TEXT,
    args_json      TEXT NOT NULL DEFAULT '[]',
    profile        TEXT,
    prompt         TEXT,
    cwd            TEXT,
    timeout_s      INTEGER NOT NULL DEFAULT 300 CHECK (timeout_s BETWEEN 1 AND 86400),
    enabled        INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
    failure_count  INTEGER NOT NULL DEFAULT 0 CHECK (failure_count >= 0),
    max_failures   INTEGER NOT NULL DEFAULT 3 CHECK (max_failures BETWEEN 1 AND 20),
    next_run_at    INTEGER,
    last_run_at    INTEGER,
    last_status    TEXT,
    last_error     TEXT,
    created_at     INTEGER NOT NULL,
    updated_at     INTEGER NOT NULL
);

CREATE INDEX routines_due ON routines (enabled, next_run_at);

CREATE TABLE routine_runs (
    id              TEXT PRIMARY KEY,
    routine_id      TEXT NOT NULL REFERENCES routines (id) ON DELETE CASCADE,
    trigger_kind    TEXT NOT NULL CHECK (trigger_kind IN ('schedule', 'manual')),
    status          TEXT NOT NULL CHECK (status IN ('running', 'ok', 'error', 'timeout', 'cancelled', 'overlap')),
    started_at      INTEGER NOT NULL,
    finished_at     INTEGER,
    exit_code       INTEGER,
    duration_ms     INTEGER,
    output_summary  TEXT NOT NULL DEFAULT '',
    error           TEXT
);

CREATE INDEX routine_runs_routine ON routine_runs (routine_id, started_at DESC);

CREATE UNIQUE INDEX routine_runs_single_active ON routine_runs (routine_id) WHERE status = 'running';
