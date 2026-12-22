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
        hub.register("settings.get", yavas, blocking=True)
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


# --- Bulgu 7: lifespan kapanışı hub kapanış kancalarını çalıştırır; restore clean doğru ---

def test_lifespan_kapanisi_hub_kancalarini_ve_db_kapatmayi_calistirir(tmp_path):
    from starlette.testclient import TestClient

    from masa_daemon import config
    from masa_daemon.app import create_app

    app = create_app(config.load_config(tmp_path, 8770), "tok")
    seen: list[bool] = []
    app.state.hub.shutdown_hooks.insert(0, lambda kill: seen.append(kill))
    with TestClient(app, base_url="http://127.0.0.1:8770"):
        pass
    assert seen == [False]
    with pytest.raises(sqlite3.ProgrammingError):
        app.state.db._conn.execute("SELECT 1")


def test_restore_temiz_isareti_yalniz_nazik_kapanista():
    from masa_daemon.restore import LayoutKeeper

    class _DB:
        def __init__(self) -> None:
            self.saved: list[bool] = []

        def settings(self):
            return {}

        def save_layout(self, slot, saved_at, clean, terminals_json, layout_json):
            self.saved.append(clean)

        def delete_layout(self, slot):
            pass

    class _Terms:
        def __init__(self, running: bool) -> None:
            sess = SimpleNamespace(exited=not running, exit_code=None, last_activity_at=0)
            term = SimpleNamespace(id="t1", profile="claude", project_id=None, worktree_id=None,
                                   account_id=None, account_label=None, title="x", hidden=False,
                                   cwd=Path("."), last_session_id=None, started_at=1000, seal=None,
                                   session=sess)
            self.terminals = {"t1": term}

    import asyncio

    cfg = SimpleNamespace(profiles={"claude": {}})
    db1 = _DB()
    asyncio.run(LayoutKeeper(SimpleNamespace(), db1, _Terms(running=True), cfg, dict).stop())
    assert db1.saved == [False]
    db2 = _DB()
    LayoutKeeper(SimpleNamespace(), db2, _Terms(running=True), cfg, dict).shutdown(True)
    assert db2.saved == [True]


# --- Bulgu 15: sihirbaz sonrası yeniden başlatma yanıtı tamamlanmadan tetiklenmez ---

def test_sihirbaz_restart_yanit_tamamlanmadan_tetiklenmez(tmp_path):
    import asyncio

    from masa_daemon.config import load_config
    from masa_daemon.protocol import SetupWizardSubmitParams
    from masa_daemon.setup.service import SetupService

    (tmp_path / "masa.toml").write_text('[paths]\nvault_root = "vault"\ncode_root = "code"\n', encoding="utf-8")
    cfg = load_config(tmp_path, port=1)
    vault_dir = tmp_path / "vault"
    vault_dir.mkdir()
    code_dir = tmp_path / "code"
    code_dir.mkdir()
    exits: list[int] = []
    hub = SimpleNamespace(managed=True, request_exit=lambda: exits.append(1), publish=lambda *a, **k: None)
    svc = SetupService(hub, tmp_path / "data",
                       detect=lambda _t: {"state": "yok", "version": None, "path": None}, config=cfg)
    svc.terminals_running = lambda: False
    real_status = svc.status

    def slow_status():
        time.sleep(1.2)
        return real_status()

    svc.status = slow_status  # type: ignore[method-assign]
    params = SetupWizardSubmitParams(
        lang="tr", user_name="Test", vault_root=str(vault_dir), code_root=str(code_dir),
        selected_tools=[], skill_profile="minimal", link_instructions=False, agent_isolation=False,
    )

    async def run():
        st = await svc.cmd_wizard_submit(params)
        at_return = list(exits)
        await asyncio.sleep(0.05)
        return st, at_return

    st, at_return = asyncio.run(run())
    assert at_return == []
    assert exits == []
    assert st.config is not None and st.config.restart_needed is False


# --- Bulgu 13: eski migration yedeği silinemezse daemon güvenli kipe düşmez ---

def test_migration_yedek_temizligi_oserror_guvenli_kipe_dusurmez(tmp_path, monkeypatch):
    mig = tmp_path / "mig"
    mig.mkdir()
    (mig / "0001_a.sql").write_text("CREATE TABLE a (id INTEGER);", encoding="utf-8")
    db_file = tmp_path / "masa.db"
    backups = tmp_path / "backups"
    Database(db_file, mig, backups).close()
    backups.mkdir(exist_ok=True)
    for i in range(7):
        (backups / f"masa.db.v1.{i}.bak").write_text("eski", encoding="utf-8")
    (mig / "0002_b.sql").write_text("CREATE TABLE b (id INTEGER);", encoding="utf-8")
    real_unlink = Path.unlink

    def fake_unlink(self, *args, **kwargs):
        if self.name == "masa.db.v1.0.bak":
            raise PermissionError("dosya başka süreçte açık")
        return real_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", fake_unlink)
    db = Database(db_file, mig, backups)
    try:
        assert db.safe_mode is None, db.safe_mode
        with sqlite3.connect(db_file) as c:
            assert c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='b'").fetchone()
    finally:
        db.close()
    assert (backups / "masa.db.v1.0.bak").exists()


# --- Bulgu 14: kontrol soketine ikili çerçeve protokol hatasıyla reddedilir ---

def test_kontrol_ws_ikili_cerceve_bad_request_ve_1008(tmp_path):
    from starlette.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect

    from masa_daemon import config
    from masa_daemon.app import create_app

    app = create_app(config.load_config(tmp_path, 8770), "tok")
    client = TestClient(app, base_url="http://127.0.0.1:8770")
    try:
        with client.websocket_connect("/ws/control", headers={"host": "127.0.0.1:8770"}) as ws:
            ws.send_text(json.dumps({"v": 1, "id": "h", "cmd": "hello",
                                     "data": {"token": "tok", "protocol_version": 1}}))
            assert ws.receive_json()["ok"] is True
            ws.send_bytes(b"\x00\x01")
            err = ws.receive_json()
            assert err["ok"] is False and err["error"]["code"] == "bad_request", err
            with pytest.raises(WebSocketDisconnect) as exc:
                ws.receive_json()
            assert exc.value.code == 1008, exc.value.code
        with client.websocket_connect("/ws/control", headers={"host": "127.0.0.1:8770"}) as ws:
            ws.send_bytes(b"\x00\x01")
            err = ws.receive_json()
            assert err["ok"] is False and err["error"]["code"] == "bad_request", err
            with pytest.raises(WebSocketDisconnect) as exc:
                ws.receive_json()
            assert exc.value.code == 1008, exc.value.code
    finally:
        app.state.db.close()


# --- Bulgu 12: çıkmış terminal sınırı en eski çıkanı siler (açılış sırasını değil) ---

def test_exited_terminal_siniri_en_eski_cikani_siler(monkeypatch):
    import masa_daemon.terminal.manager as mgr_mod

    clock = [0]

    def fake_now():
        return clock[0]

    monkeypatch.setattr(mgr_mod, "now_ms", fake_now)
    cfg = SimpleNamespace(host="127.0.0.1", port=1, max_exited=8)
    hub = SimpleNamespace(publish=lambda *a, **k: None)
    mgr = TerminalManager(cfg, hub)
    sessions = {}
    for tid in "ABCDEFGHI":
        sess = SimpleNamespace(exited=False, exit_code=0, last_activity_at=0)
        sessions[tid] = sess
        mgr.terminals[tid] = Terminal(tid, "l" + tid, None, "claude", Path("."), sess)
    # B..I sırayla çıkar, A en son çıkar
    for tid in "BCDEFGHI":
        clock[0] += 10
        sessions[tid].exited = True
        mgr._exited(sessions[tid])
    clock[0] += 10
    sessions["A"].exited = True
    mgr._exited(sessions["A"])
    assert len(mgr.terminals) == 8
    assert "A" in mgr.terminals and "B" not in mgr.terminals


# --- Bulgu 11: TermLog.close zaman aşımında ikinci yazıcı başlatılmaz ---

def test_termlog_close_zaman_asiminda_ikinci_yazici_baslatmaz(tmp_path):
    from masa_daemon.terminal.recorder import TermLog

    log = TermLog(tmp_path / "log", flush_s=0.0)
    gate = threading.Event()
    orig_flush = log._flush_term

    def blocked_flush(t):
        gate.wait(3.0)
        return orig_flush(t)

    log._flush_term = blocked_flush  # type: ignore[method-assign]
    log.feed("t1", b"veri")
    deadline = time.monotonic() + 2.0
    while log._thread is None and time.monotonic() < deadline:
        time.sleep(0.01)
    old = log._thread
    assert old is not None and old.is_alive()
    time.sleep(0.05)
    try:
        log.close(timeout=0.02)
        assert log._thread is old  # zaman aşımında referans temizlenmez
        q_before = log._q.qsize()
        log.feed("t2", b"yeni")
        assert log._thread is old
        assert log._q.qsize() == q_before
        assert not any(t is not old and t.name == "termlog" and t.is_alive() for t in threading.enumerate())
    finally:
        gate.set()
        old.join(2.0)
    log.close(timeout=1.0)
    assert log._thread is None


# --- Bulgu 10: alt ajanın tool.end olayı ana ajanın permission beklemesini silmez ---

def test_alt_ajan_tool_end_ana_ajanin_izin_beklemesini_silmez():
    from masa_daemon.agents import AgentRegistry, claude
    from masa_daemon.ws_control import ControlHub

    reg = AgentRegistry(ControlHub("t", frozenset({"127.0.0.1:8770"}), "0"))

    def send(payload: dict, ts: int):
        ev = claude.to_event(payload, ts)
        assert ev is not None
        return reg.apply(ev)

    send({"session_id": "s1", "hook_event_name": "SessionStart"}, 1)
    send({"session_id": "s1", "hook_event_name": "UserPromptSubmit"}, 2)
    send({"session_id": "s1", "hook_event_name": "PermissionRequest", "tool_name": "Bash"}, 3)
    agent = next(a for a in reg.list() if a.session_id == "s1")
    assert agent.state == "permission" and len(reg.attention()) == 1
    send({"session_id": "s1", "hook_event_name": "SubagentStart", "agent_id": "sub1"}, 4)
    send({"session_id": "s1", "hook_event_name": "PostToolUse", "agent_id": "sub1",
          "tool_name": "Read", "tool_use_id": "tu1"}, 5)
    agent = next(a for a in reg.list() if a.session_id == "s1")
    assert agent.state == "permission"
    assert agent.attention is True and len(reg.attention()) == 1


# --- Bulgu 9: terminal girdisi zaman aşımı ve kuyruk sınırı; mühürleme yazımı takılmaz ---

def test_girdi_yazimi_zaman_asimi_ve_kuyruk_siniri():
    import asyncio

    from masa_daemon.terminal.session import Session

    class _BlockingPty:
        pid = 1
        exit_code = 0

        def __init__(self) -> None:
            self.write_gate = threading.Event()
            self.read_gate = threading.Event()

        def read(self):
            self.read_gate.wait(3.0)
            raise EOFError

        def write(self, _t):
            self.write_gate.wait(3.0)

        def resize(self, _c, _r):
            pass

        def wait(self, _t):
            return 0

        def close(self):
            pass

    class _Job:
        def close(self):
            pass

    async def _run():
        loop = asyncio.get_running_loop()
        pty = _BlockingPty()
        sess = Session(pty, _Job(), loop, lambda _s: None, 80, 24)
        sess.write_timeout_s = 0.1
        sess.max_write_queue = 1
        try:
            t0 = time.monotonic()
            results = await asyncio.gather(*(sess.write("x") for _ in range(3)), return_exceptions=True)
            elapsed = time.monotonic() - t0
            assert elapsed < 0.8, elapsed
            assert sum(isinstance(r, TimeoutError) for r in results) >= 2, results
        finally:
            pty.write_gate.set()
            pty.read_gate.set()
            await asyncio.wait_for(sess._done.wait(), 2.0)

    asyncio.run(_run())


def test_muhurleme_yazimi_zaman_asiminda_takilmaz():
    import asyncio

    from masa_daemon.terminal.manager import TerminalManager

    cfg = SimpleNamespace(profiles={"claude": {"command": "pwsh"}}, accounts=(), seal_prompt="Devir.",
                          seal_timeout_s=300.0, host="127.0.0.1", port=1, max_exited=8)
    mgr = TerminalManager(cfg, SimpleNamespace(publish=lambda *a, **k: None))

    class _TimeoutSession:
        exited, exit_code, last_activity_at = False, None, 0

        async def write(self, _text):
            raise TimeoutError("yazılamadı")

    term = Terminal("t1", "l1", None, "claude", Path("."), _TimeoutSession())
    mgr.terminals["t1"] = term

    async def _run():
        return await mgr.seal(p.TerminalSealParams(id="t1"))

    out = asyncio.run(_run())
    assert out.seal == "timeout" and term.seal == "timeout"


# --- Bulgu 8: arka plan döngüleri hataları günlüksüz yutmaz ---

def test_gecmis_arka_plan_hatalari_loglanir(tmp_path, caplog):
    import asyncio
    import logging

    from masa_daemon.history.service import HistoryService

    svc = HistoryService(tmp_path / "h.db", roots=lambda: [], folders=lambda: {},
                         first_delay=0.0, interval=0.02, use_process=False)

    def boom():
        raise RuntimeError("tarama patladı")

    svc.scan_once = boom  # type: ignore[method-assign]

    async def run_loop():
        await svc.start()
        await asyncio.sleep(0.08)
        await svc.stop()

    with caplog.at_level(logging.WARNING, logger="masa.history"):
        asyncio.run(run_loop())
    assert any("tarama başarısız" in r.getMessage() and "RuntimeError" in r.getMessage()
               for r in caplog.records), [r.getMessage() for r in caplog.records]

    svc2 = HistoryService(tmp_path / "h2.db", roots=lambda: [], folders=lambda: {},
                          first_delay=0.0, interval=1.0, use_process=False)
    svc2.scan_once = lambda: None  # type: ignore[method-assign]

    def boom_sum(_sid):
        raise RuntimeError("özet patladı")

    svc2.store.summarize = boom_sum  # type: ignore[method-assign]
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="masa.history"):
        asyncio.run(svc2._summarize_closed({"sid-1"}))
    svc2.store.close()
    assert any("özet" in r.getMessage() and "RuntimeError" in r.getMessage()
               for r in caplog.records), [r.getMessage() for r in caplog.records]


def test_sohbet_arka_plan_ve_tarama_hatalari_loglanir(tmp_path, caplog):
    import asyncio
    import logging

    from masa_daemon.sohbet.service import SohbetService

    db = Database(tmp_path / "masa.db", MIGRATIONS)
    db.close()
    cfg = SimpleNamespace(data_dir=tmp_path, vault_root=tmp_path / "v",
                          accounts=(), profiles={})
    svc = SohbetService(tmp_path / "masa.db", cfg, lambda: {}, lambda: {},
                        first_delay=0.0, interval=0.02, vault_name="v")

    def boom_locked(_full=False):
        raise RuntimeError("tarama patladı")

    svc._scan_locked = boom_locked  # type: ignore[method-assign]
    with caplog.at_level(logging.WARNING, logger="masa.sohbet"):
        assert svc.scan_now() is True
    assert any("tarama başarısız" in r.getMessage() and "RuntimeError" in r.getMessage()
               for r in caplog.records), [r.getMessage() for r in caplog.records]

    def boom_scan(_full=False):
        raise RuntimeError("döngü patladı")

    svc.scan_now = boom_scan  # type: ignore[method-assign]
    caplog.clear()

    async def run_loop():
        await svc.start()
        await asyncio.sleep(0.08)
        await svc.stop()

    with caplog.at_level(logging.WARNING, logger="masa.sohbet"):
        asyncio.run(run_loop())
    assert any("tarama başarısız" in r.getMessage() and "RuntimeError" in r.getMessage()
               for r in caplog.records), [r.getMessage() for r in caplog.records]


def test_antigravity_ek_tarayici_hatasi_loglanir(tmp_path, caplog):
    import asyncio
    import logging

    from masa_daemon.agents import antigravity
    from masa_daemon.agents.registry import AgentRegistry
    from masa_daemon.ws_control import ControlHub

    reg = AgentRegistry(ControlHub("t", frozenset({"127.0.0.1:8770"}), "0"))

    def bozuk(_now):
        raise RuntimeError("codex okunamadı")

    watcher = antigravity.AntigravityWatcher(reg, root=tmp_path / "agy-yok", interval=1.0,
                                             proc_fn=lambda: False, extra=[bozuk])
    with caplog.at_level(logging.WARNING, logger="masa.agents.agy"):
        asyncio.run(watcher.poll_once())
    assert any("RuntimeError" in r.getMessage() for r in caplog.records), [r.getMessage() for r in caplog.records]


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
