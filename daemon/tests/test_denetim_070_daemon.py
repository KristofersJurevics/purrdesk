"""Purrdesk 0.6.11 daemon denetim raporu (070) regresyon testleri."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from masa_daemon import protocol as p
from masa_daemon.db.store import Database
from masa_daemon.terminal.manager import Terminal, TerminalManager

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


# --- Bulgu 1: çökme sonrası açık kalan gizli pencere ---

def test_cokme_sonrasi_acik_gizli_pencere_kapanir(tmp_path):
    db = Database(tmp_path / "masa.db", MIGRATIONS)
    db.set_hidden_window("t1", "C--code-alfa", time.time() - 100, None)
    db.close()
    t0 = time.time()
    db = Database(tmp_path / "masa.db", MIGRATIONS)
    try:
        row = db.with_conn(lambda c: c.execute(
            "SELECT until FROM hidden_windows WHERE terminal_id='t1'").fetchone())
        assert row is not None and row[0] is not None and row[0] >= t0 - 2
    finally:
        db.close()


def test_close_runs_gizli_pencereyi_kapatir():
    cfg = SimpleNamespace(host="127.0.0.1", port=1, max_exited=8)
    hub = SimpleNamespace(publish=lambda *a, **k: None)
    mgr = TerminalManager(cfg, hub)
    wins: list[tuple] = []
    mgr.on_window = lambda *a: wins.append(a)
    sess = SimpleNamespace(exited=False, exit_code=None, last_activity_at=0)
    term = Terminal("t1", "l1", None, "claude", Path("."), sess)
    mgr.terminals["t1"] = term
    mgr._windows["t1"] = ("C--code-alfa", 1000.0)
    mgr.close_runs()
    assert wins and wins[0][0] == "t1" and wins[0][2] == 1000.0 and wins[0][3] is not None


def test_sohbet_acik_karantina_penceresi_kalici_tombstone_uretmez(tmp_path):
    from masa_daemon.sohbet.ingest import ArchiveIndexer, archive_id

    db = Database(tmp_path / "masa.db", MIGRATIONS)
    home = tmp_path / "home"
    proj = home / ".claude" / "projects" / "C--code-alfa"
    proj.mkdir(parents=True)
    sid = "11111111-2222-3333-4444-555555555555"
    f = proj / f"{sid}.jsonl"
    f.write_text(json.dumps({"type": "user", "cwd": "C:\\code\\alfa",
                             "message": {"role": "user", "content": "karantina"}}) + "\n", encoding="utf-8")
    now = time.time()
    db.with_conn(lambda c: c.execute(
        "INSERT INTO hidden_windows(terminal_id, dir, since, until) VALUES (?,?,?,?)",
        ("tq", "C--code-alfa", now - 60, None)), write=True)
    cfg = SimpleNamespace(accounts=(), data_dir=tmp_path / "data", vault_root=tmp_path / "vault")
    idx = ArchiveIndexer(db.path, tmp_path / "archive", lambda c: "alfa", "ornek-vault")
    try:
        idx.run(cfg, home, full=True)
    finally:
        idx.close()
    try:
        row = db.with_conn(lambda c: c.execute(
            "SELECT skip FROM archive_cursors WHERE provider='claude' AND session_id=?",
            (archive_id("claude", sid),)).fetchone())
        assert row is not None and row[0] == 2
        tombstones = db.with_conn(lambda c: c.execute(
            "SELECT COUNT(*) FROM archive_cursors WHERE source_key LIKE 'tombstone:%'").fetchone())[0]
        assert tombstones == 0
    finally:
        db.close()


# --- Bulgu 2: gizlilik işaretinin bellek içi fail-closed ve yeniden denemesi ---

def test_gizlilik_isareti_yazilamazsa_bellekte_kalir_ve_sonra_yazilir(tmp_path, monkeypatch):
    db = Database(tmp_path / "masa.db", MIGRATIONS)
    real_exec = db._exec
    fail = {"on": True}

    def flaky(sql, args=(), **kw):
        if fail["on"] and "hidden_marks" in sql and sql.lstrip().upper().startswith("INSERT"):
            raise sqlite3.OperationalError("database is locked")
        return real_exec(sql, args, **kw)

    monkeypatch.setattr(db, "_exec", flaky)
    try:
        with pytest.raises(sqlite3.OperationalError):
            db.add_hidden_mark("session", "s-gizli")
        assert "s-gizli" in db.hidden_marks("session")  # fail-closed bellek kümesi
        raw = db.with_conn(lambda c: c.execute(
            "SELECT COUNT(*) FROM hidden_marks WHERE kind='session' AND id='s-gizli'").fetchone())[0]
        assert raw == 0
        fail["on"] = False
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            raw = db.with_conn(lambda c: c.execute(
                "SELECT COUNT(*) FROM hidden_marks WHERE kind='session' AND id='s-gizli'").fetchone())[0]
            if raw == 1:
                break
            time.sleep(0.05)
        assert raw == 1  # arka plan yeniden denemesi kalıcı yazdı
    finally:
        db.close()
