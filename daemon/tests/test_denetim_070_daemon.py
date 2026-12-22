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


# --- Bulgu 3: _finish içindeki pty.close olay döngüsünü bloklamaz ---

def test_pty_close_olay_dongusunu_bloklamaz():
    import asyncio

    from masa_daemon.terminal.session import Session

    class _SlowPty:
        pid = 1
        exit_code = 0

        def __init__(self) -> None:
            self.close_thread: int | None = None
            self.closed = threading.Event()
            self.gate = threading.Event()

        def read(self):
            self.gate.wait(2.0)
            raise EOFError

        def write(self, _t):
            pass

        def resize(self, _c, _r):
            pass

        def wait(self, _t):
            return 0

        def close(self):
            self.close_thread = threading.get_ident()
            time.sleep(0.3)
            self.closed.set()

    class _Job:
        def close(self):
            pass

    loop_thread_holder: dict[str, int] = {}

    async def _run():
        loop = asyncio.get_running_loop()
        loop_thread_holder["id"] = threading.get_ident()
        pty = _SlowPty()
        sess = Session(pty, _Job(), loop, lambda _s: None, 80, 24)
        loop.call_soon(sess._finish, 0)
        t0 = time.monotonic()
        await asyncio.sleep(0.02)
        elapsed = time.monotonic() - t0
        assert elapsed < 0.15, f"olay döngüsü pty.close yüzünden {elapsed:.2f}s bloklandı"
        assert sess.exited is True
        pty.gate.set()
        assert pty.closed.wait(1.0)
        assert pty.close_thread is not None and pty.close_thread != loop_thread_holder["id"]

    asyncio.run(_run())


# --- Bulgu 4: senkron hub komutları ve tanılama günlüğü olay döngüsünü bloklamaz ---

def test_senkron_hub_komutu_olay_dongusunu_bloklamaz():
    import asyncio

    from masa_daemon.ws_control import ControlHub

    async def _run():
        hub = ControlHub("t", frozenset({"127.0.0.1:8770"}), "0")
        hub.diag = None

        def yavas(_params):
            time.sleep(0.25)
            return {"ok": True}
        hub.register("settings.get", yavas)
        ticks = 0

        async def ticker():
            nonlocal ticks
            for _ in range(20):
                await asyncio.sleep(0.02)
                ticks += 1

        task = asyncio.create_task(ticker())
        await asyncio.sleep(0.01)
        resp = await hub._dispatch(SimpleNamespace(id="1", cmd="settings.get", data=p.Empty()))
        task.cancel()
        assert resp["ok"] is True
        assert ticks >= 5, f"olay döngüsü komut sırasında yalnız {ticks} kez döndü"

    asyncio.run(_run())


def test_diag_log_handler_emit_bloke_etmez(tmp_path):
    import logging

    from masa_daemon import config as cfgmod
    from masa_daemon import tanilama

    cfg = SimpleNamespace(log=cfgmod.LogConfig(), data_dir=tmp_path, vault_root=tmp_path / "v")
    diag = tanilama.Diagnostics(None, cfg, tmp_path / "logs")
    started = threading.Event()
    release = threading.Event()

    def slow(**kw):
        started.set()
        release.wait(2.0)
        return 0

    diag.record = slow  # type: ignore[method-assign]
    handler = tanilama.DiagLogHandler(diag)
    rec = logging.LogRecord("masa.test", logging.WARNING, __file__, 1, "uyari", None, None)
    try:
        t0 = time.monotonic()
        handler.emit(rec)
        assert time.monotonic() - t0 < 0.1
        assert started.wait(1.0)
    finally:
        release.set()
        diag.close()


# --- Bulgu 5: oturum özeti yazma kilidini hesaplama boyunca tutmaz ---

def test_oturum_ozeti_yazma_kilidini_hesap_boyunca_tutmaz(tmp_path, monkeypatch):
    import masa_daemon.history.service as hs

    sid = "11111111-2222-3333-4444-555555555555"
    db = Database(tmp_path / "masa.db", MIGRATIONS)
    db.with_conn(lambda c: (
        c.execute("INSERT INTO sessions(id, provider, transcript_path, cwd, title, turns, hidden) "
                  "VALUES (?, 'claude', '', 'C:\\\\code\\\\alfa', 'Baslik', 1, 0)", (sid,)),
        c.execute("INSERT INTO turns(session_id, seq, ts, prompt, tools_json, files_json, reply_head, norm) "
                  "VALUES (?, 0, 0, 'istek', '[]', '[]', 'cevap', 'istek')", (sid,)),
    ), write=True)
    inside = threading.Event()
    allow = threading.Event()
    real_ozet = hs.ozet_cikar

    def slow_ozet(turns, **kw):
        inside.set()
        allow.wait(3.0)
        return real_ozet(turns, **kw)

    monkeypatch.setattr(hs, "ozet_cikar", slow_ozet)
    store = hs.HistoryStore(db.path, vault_name="ornek-vault")
    out: dict = {}
    th = threading.Thread(target=lambda: out.setdefault("res", store.summarize(sid)))
    wrote = False
    err = ""
    try:
        th.start()
        assert inside.wait(3.0)
        try:
            con = sqlite3.connect(db.path, timeout=0.3)
            try:
                con.execute("BEGIN IMMEDIATE")
                con.execute("INSERT OR REPLACE INTO settings(key, value_json) VALUES ('probe', '1')")
                con.commit()
                wrote = True
            finally:
                con.close()
        except sqlite3.OperationalError as e:
            err = str(e)
        allow.set()
        th.join(5.0)
    finally:
        allow.set()
        store.close()
        db.close()
    assert wrote, f"özet hesabı sırasında yazma kilidi tutuluyor: {err}"
    assert not th.is_alive() and out.get("res") is not None and out["res"].goal


# --- Bulgu 6: snapshot yanıtı, hazırlanırken yayınlanan olaylardan önce teslim edilir ---

def test_snapshot_yaniti_hesap_sirasinda_yayinlanan_olaydan_once_gider():
    import asyncio
    from collections import deque

    from starlette.websockets import WebSocketDisconnect

    from masa_daemon.ws_control import ControlHub

    class _FakeWS:
        def __init__(self, messages):
            self.headers = {"host": "127.0.0.1:8770"}
            self._messages = deque(messages)
            self.sent: list[dict] = []

        async def accept(self):
            pass

        async def receive(self):
            if not self._messages:
                await asyncio.Event().wait()
            item = self._messages.popleft()
            if isinstance(item, Exception):
                raise item
            return item

        async def receive_text(self):
            item = await self.receive()
            if item["type"] == "websocket.disconnect":
                raise WebSocketDisconnect(item.get("code", 1000))
            return item["text"]

        async def send_json(self, msg):
            self.sent.append(msg)

        async def close(self, code=1000):
            pass

    async def _run():
        hub = ControlHub("tok", frozenset({"127.0.0.1:8770"}), "v")
        started = asyncio.Event()
        release = asyncio.Event()

        async def provider():
            started.set()
            await release.wait()
            return {}

        hub.register_snapshot("settings", provider)
        hello = json.dumps({"v": 1, "id": "h", "cmd": "hello",
                            "data": {"token": "tok", "protocol_version": 1}})
        snap = json.dumps({"v": 1, "id": "s", "cmd": "snapshot", "data": {}})
        ws = _FakeWS([{"type": "websocket.receive", "text": hello},
                      {"type": "websocket.receive", "text": snap}])
        task = asyncio.create_task(hub.serve(ws))
        try:
            await asyncio.wait_for(started.wait(), 2.0)
            hub.publish("limit.updated", p.Limit(five_hour_pct=1.0, weekly_pct=2.0, measured_at=1, stale=False))
            release.set()
            deadline = time.monotonic() + 2.0
            while len(ws.sent) < 3 and time.monotonic() < deadline:
                await asyncio.sleep(0.01)
            assert len(ws.sent) >= 3, ws.sent
            assert ws.sent[0].get("id") == "h"
            assert ws.sent[1].get("id") == "s" and ws.sent[1].get("ok") is True, ws.sent
            assert ws.sent[2].get("event") == "limit.updated", ws.sent
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    asyncio.run(_run())
