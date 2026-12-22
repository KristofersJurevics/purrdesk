"""0.6.0 #13: otomatik oturum özeti / devir kartı — çıkarım, komutlar, gizlilik ve otomatik kapanış."""

import asyncio
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

from masa_daemon import protocol as p
from masa_daemon.config import AccountConfig
from masa_daemon.db.register import MIGRATIONS_DIR
from masa_daemon.db.store import Database
from masa_daemon.history.ingest import Indexer, Root
from masa_daemon.history.ozet import SummaryTurn, ozet_cikar
from masa_daemon.history.service import HistoryStore, setup_history
from masa_daemon.ws_control import ControlError

SID = "11111111-2222-3333-4444-555555555555"
SID2 = "66666666-2222-3333-4444-555555555555"
VAULT = "ornek-vault"


def _l(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False) + "\n"


def _user(text: str, cwd: str = "C:\\code\\alfa", ts: str = "2026-11-17T10:00:00Z") -> str:
    return _l({"type": "user", "cwd": cwd, "timestamp": ts, "message": {"role": "user", "content": text}})


def _assistant(text: str = "", tools: list[tuple[str, dict]] | None = None,
               ts: str = "2026-11-17T10:01:00Z") -> str:
    content = [{"type": "text", "text": text}] if text else []
    content += [{"type": "tool_use", "id": f"tu{i}", "name": n, "input": inp} for i, (n, inp) in enumerate(tools or [])]
    return _l({"type": "assistant", "timestamp": ts, "message": {"content": content,
                                                                "usage": {"input_tokens": 10}}})


@pytest.fixture
def db(tmp_path: Path):
    d = Database(tmp_path / "masa.db", MIGRATIONS_DIR)
    yield d
    d.close()


def _session_file(cfg_dir: Path, sid: str, body: str, folder: str = "C--code-alfa") -> Path:
    f = cfg_dir / "projects" / folder / f"{sid}.jsonl"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(body, encoding="utf-8", newline="\n")
    return f


def _index(db: Database, roots: list[Root]) -> None:
    idx = Indexer(db.path, lambda c: "alfa" if "alfa" in c else None, vault_name=VAULT)
    try:
        idx.run(roots)
    finally:
        idx.close()


def _work_app(tmp_path: Path, db: Database, handlers: dict) -> SimpleNamespace:
    cfg = SimpleNamespace(accounts=(), vault_root=tmp_path / "ornek-vault")
    proj = tmp_path / "code" / "alfa"
    proj.mkdir(parents=True, exist_ok=True)

    class _Hub:
        def register(self, name: str, fn) -> None:
            handlers[name] = fn

    app = SimpleNamespace(
        state=SimpleNamespace(
            config=cfg, db=db, terminals=SimpleNamespace(terminals={}),
            vault=SimpleNamespace(folders=lambda: {"alfa": proj}, hidden_folders=lambda: ()),
            hub=_Hub(),
        ),
        router=SimpleNamespace(add_event_handler=lambda *_a: None),
    )
    return app


def test_ozet_alanlari_deterministik_ve_saklanir(db, tmp_path):
    cfg = tmp_path / "claude"
    body = (
        _user("Islak zemin testini yaz ve raporla")
        + _assistant("Önce dosyalara baktım.", [("Read", {"file_path": "daemon/a.py"}),
                                                ("Edit", {"file_path": "daemon/b.py"})])
        + _user("Testleri çalıştır; eksik kalan bir şey var mı?")
        + _assistant("Testler geçti.", [("Bash", {"command": "pytest"}),
                                         ("Edit", {"file_path": "daemon/a.py"})],
                     ts="2026-11-17T10:05:00Z")
    )
    _session_file(cfg, SID, body)
    _index(db, [Root(cfg, None)])
    store = HistoryStore(db.path, vault_name=VAULT)
    try:
        got = store.summarize(SID)
        assert got is not None
        assert got.session_id == SID
        assert got.goal == "Islak zemin testini yaz ve raporla"
        assert got.files == ["daemon/a.py", "daemon/b.py"]
        assert "Testler geçti." in got.done
        assert any(x.startswith("Araçlar:") and "Edit×2" in x for x in got.done)
        assert got.open_decision == "Testleri çalıştır; eksik kalan bir şey var mı?"
        assert got.next_step == "Testler geçti."
        assert got.turn_count == 2 and got.generated_at > 0

        # saklı özet aynen döner (yeniden üretmeden)
        again = store.summary_get(SID)
        assert again == got
        with sqlite3.connect(db.path) as c:
            row = c.execute("SELECT goal, done_json, files_json FROM session_summaries WHERE session_id=?",
                            (SID,)).fetchone()
        assert row is not None and row[0] == got.goal and json.loads(row[2]) == got.files
        det = store.session(SID)
        assert det is not None and det.session.summary == got
        lst = store.sessions(p.HistorySessionsParams())
        assert [s.summary for s in lst.sessions] == [got]
    finally:
        store.close()

    # yeni tur gelince özet otomatik tazelenir
    with open(cfg / "projects" / "C--code-alfa" / f"{SID}.jsonl", "a", encoding="utf-8", newline="\n") as fh:
        fh.write(_user("Üçüncü tur") + _assistant("Yeni yanıt."))
    _index(db, [Root(cfg, None)])
    store = HistoryStore(db.path, vault_name=VAULT)
    try:
        refreshed = store.summary_get(SID)
        assert refreshed is not None and refreshed.turn_count == 3 and refreshed.generated_at >= got.generated_at
    finally:
        store.close()


def test_komutlar_ve_gizli_oturum_reddi(db, tmp_path):
    cfg = tmp_path / "claude"
    _session_file(cfg, SID, _user("Komut Özeti") + _assistant("Bitti."))
    _index(db, [Root(cfg, None)])
    handlers: dict = {}
    app = _work_app(tmp_path, db, handlers)
    svc = setup_history(app, home=tmp_path)
    try:
        assert "session.summarize" in handlers and "session.summary.get" in handlers
        assert set(p.COMMANDS) >= {"session.summarize", "session.summary.get"}
        res = asyncio.run(handlers["session.summarize"](p.SessionSummarizeParams(id=SID)))
        assert res.summary.goal == "Komut Özeti" and res.summary.turn_count == 1
        got = asyncio.run(handlers["session.summary.get"](p.SessionSummaryGetParams(id=SID)))
        assert got.summary == res.summary
        with pytest.raises(ControlError) as exc:
            asyncio.run(handlers["session.summary.get"](p.SessionSummaryGetParams(id="yok")))
        assert exc.value.code == "not_found"
        svc.store.hide(SID)
        for cmd, params in (("session.summarize", p.SessionSummarizeParams(id=SID)),
                            ("session.summary.get", p.SessionSummaryGetParams(id=SID))):
            with pytest.raises(ControlError) as exc2:
                asyncio.run(handlers[cmd](params))
            assert exc2.value.code == "not_found"
        with sqlite3.connect(db.path) as c:
            assert c.execute("SELECT COUNT(*) FROM session_summaries WHERE session_id=?", (SID,)).fetchone()[0] == 0
    finally:
        asyncio.run(svc.stop())


def test_gizlilik_sir_maskeleme_ve_ozel_dosyalar(db, tmp_path):
    cfg = tmp_path / "claude"
    prompt = "API anahtarım sk-ant-" "abcdefghijklmnopqrstuvwx ve password=SUPERSIR123 dosyada"
    reply = "ghp_" "abcdefghijklmnopqrstuvwxyz123456 kullanıldı."
    body = (prompt and _user(prompt)
            + _assistant(reply, [("Read", {"file_path": "ozel/gizli.txt"}),
                                 ("Edit", {"file_path": "C:\\Users\\kullanici\\ornek-vault\\.depolar\\not.txt"}),
                                 ("Edit", {"file_path": "gunluk.txt"})]))
    _session_file(cfg, SID, body)
    _index(db, [Root(cfg, None)])
    store = HistoryStore(db.path, vault_name=VAULT)
    try:
        got = store.summarize(SID)
        assert got is not None
        blob = json.dumps(got.model_dump(), ensure_ascii=False)
        for secret in ("SUPERSIR123", "sk-ant-" "abcdefghijklmnopqrstuvwx",
                       "ghp_" "abcdefghijklmnopqrstuvwxyz123456", "ozel", ".depolar"):
            assert secret not in blob, secret
        assert "***" in got.goal and got.files == ["gunluk.txt"]
        with sqlite3.connect(db.path) as c:
            stored = " ".join(str(x) for row in c.execute("SELECT * FROM session_summaries") for x in row)
        for secret in ("SUPERSIR123", "sk-ant-" "abcdefghijklmnopqrstuvwx",
                       "ghp_" "abcdefghijklmnopqrstuvwxyz123456", "ozel", ".depolar"):
            assert secret not in stored, secret
    finally:
        store.close()

    # doğrudan özel/.depolar klasöründeki (normalde dizinlenmeyen) oturum da fail-closed
    for cwd, sid in (("C:\\Users\\kullanici\\ornek-vault\\ozel\\saglik", SID2),
                     ("C:\\Users\\kullanici\\ornek-vault\\.depolar\\not", "77777777-2222-3333-4444-555555555555")):
        db.with_conn(lambda c, cwd=cwd, sid=sid: (
            c.execute("INSERT OR REPLACE INTO sessions(id, transcript_path, cwd, title, turns, hidden)"
                      " VALUES (?, '', ?, 'x', 1, 0)", (sid, cwd)),
            c.execute("INSERT OR REPLACE INTO turns(session_id, seq, prompt, tools_json, files_json, reply_head, norm)"
                      " VALUES (?, 0, 'gizli', '[]', '[]', '', 'gizli')", (sid,)),
        ), write=True)
        store = HistoryStore(db.path, vault_name=VAULT)
        try:
            assert store.summarize(sid) is None
            assert store.summary_get(sid) is None
        finally:
            store.close()

    # özel dosya süzgeci ve hata fail-closed (doğrudan çıkarıcı/filtre hatası)
    out = ozet_cikar([SummaryTurn("hedef", (), ("ozel/a.txt", ".depolar/b.txt", "ok.txt"), "yanıt")], vault_name=VAULT)
    assert out.files == ("ok.txt",)
    broken = HistoryStore(db.path, vault_name=VAULT,
                          hidden_folders=lambda: (_ for _ in ()).throw(RuntimeError("hata")))
    try:
        assert broken.sessions(p.HistorySessionsParams()).sessions == []
        assert broken.summary_get(SID) is None
        assert broken.summarize(SID) is None
    finally:
        broken.close()


def test_onekli_env_anahtarlari_ozet_alanlarinda_maske():
    out = ozet_cikar([SummaryTurn(
        "DB_PASSWORD=hunter2 ve GITHUB_TOKEN=abcd1234 kullan",
        (),
        ("a.py", "secrets/MY_API_KEY=key12345.env"),
        "my_token: supersecretval bitti; db_sifre=sifre123",
    )], vault_name=VAULT)
    blob = json.dumps(
        {"goal": out.goal, "done": out.done, "files": out.files,
         "open_decision": out.open_decision, "next_step": out.next_step},
        ensure_ascii=False,
    )
    for secret in ("hunter2", "abcd1234", "key12345", "supersecretval", "sifre123"):
        assert secret not in blob, secret
    assert "***" in out.goal and "***" in out.next_step
    assert all("DB_PASSWORD" not in f and "MY_API_KEY" not in f for f in out.files)


def test_kodlu_ozel_yollari_serbest_metinde_sizmaz():
    gizli = (
        f"-Users-x-{VAULT}--zel-gizli.txt",
        f"-Users-x-{VAULT}-o-zel-not.txt",
        f"-Users-x-{VAULT}--depolar-sir.txt",
    )
    out = ozet_cikar([SummaryTurn(
        f"{gizli[0]} dosyasini oku",
        (),
        (gizli[0], "normal.py"),
        f"{gizli[1]} ve {gizli[2]} okundu mu?",
    )], vault_name=VAULT)
    blob = json.dumps(
        {"goal": out.goal, "done": out.done, "files": out.files,
         "open_decision": out.open_decision, "next_step": out.next_step},
        ensure_ascii=False,
    )
    for item in (*gizli, "gizli.txt", "not.txt", "sir.txt"):
        assert item not in blob, item
    assert out.files == ("normal.py",)
    assert "***" in out.goal


def test_oturum_kapaninca_otomatik_ozet_uretilir(tmp_path):
    db = Database(tmp_path / "masa.db", MIGRATIONS_DIR)
    try:
        handlers: dict = {}
        app = _work_app(tmp_path, db, handlers)
        home = tmp_path / "home"
        body = _user("Kapanışta özetle") + _assistant("Tamamlandı.", [("Edit", {"file_path": "x.py"})])
        _session_file(home / ".claude", SID, body)
        cfg = app.state.config
        cfg.accounts = (AccountConfig("claude-ana", "Claude Ana", "claude", {}),)
        cfg.vault_root = tmp_path / "ornek-vault"
        svc = setup_history(app, home=home)
        term = SimpleNamespace(hidden=False, session_ids={SID}, last_session_id=SID)

        async def run() -> None:
            app.state.terminals.on_close(term)
            if svc._summary_tasks:
                await asyncio.gather(*list(svc._summary_tasks), return_exceptions=True)

        try:
            asyncio.run(run())
            with sqlite3.connect(db.path) as c:
                row = c.execute("SELECT goal, files_json FROM session_summaries WHERE session_id=?", (SID,)).fetchone()
            assert row is not None and row[0] == "Kapanışta özetle" and json.loads(row[1]) == ["x.py"]
        finally:
            asyncio.run(svc.stop())
    finally:
        db.close()


def test_uzun_ayni_yanit_yapilanlar_listesinde_iki_kez_cikmaz():
    uzun = "Giriş sayfasındaki doğrulama hatası düzeltildi " * 10  # MAX_LINE'dan uzun
    out = ozet_cikar([SummaryTurn("hedef", (), (), uzun), SummaryTurn("tekrar", (), (), uzun)], vault_name=VAULT)
    assert len(out.done) == len(set(out.done))
    assert sum(1 for d in out.done if d.startswith("Giriş sayfasındaki")) == 1


def test_gizli_terminal_kapanista_ozet_uretilmez(tmp_path):
    """#4: term.hidden=True ise kapanış kancası özet kuyruklamaz; görünür terminal kuyruklar."""
    db = Database(tmp_path / "masa.db", MIGRATIONS_DIR)
    try:
        handlers: dict = {}
        app = _work_app(tmp_path, db, handlers)
        home = tmp_path / "home"
        body = _user("Gizli kapanış") + _assistant("Tamamlandı.", [("Edit", {"file_path": "gizli.py"})])
        _session_file(home / ".claude", SID, body)
        cfg = app.state.config
        cfg.accounts = (AccountConfig("claude-ana", "Claude Ana", "claude", {}),)
        cfg.vault_root = tmp_path / "ornek-vault"
        svc = setup_history(app, home=home)
        try:
            cagirildi: list[set[str]] = []
            svc.schedule_summaries = lambda sids: cagirildi.append(set(sids))
            term = SimpleNamespace(hidden=True, session_ids={SID}, last_session_id=SID)
            app.state.terminals.on_close(term)
            assert cagirildi == []
            with sqlite3.connect(db.path) as c:
                assert c.execute("SELECT COUNT(*) FROM session_summaries WHERE session_id=?",
                                 (SID,)).fetchone()[0] == 0
            # pozitif kontrol: aynı terminal görünür olunca özet kuyruklanır
            term.hidden = False
            app.state.terminals.on_close(term)
            assert cagirildi == [{SID}]
        finally:
            asyncio.run(svc.stop())
    finally:
        db.close()


def test_session_ozet_komutlari_salt_okuma_tokenina_kapali(tmp_path):
    """#4: summarize yazma, summary.get serbest metin; ikisi de read-token ACL dışında (fail-closed).

    Karar: özet metni salt-okuma süzgecinde özel işlem görmüyor; aynı içerik süzülmüş
    `history.session` üzerinden zaten okunabiliyor. Yeni bir okuma ucu açmaya gerek yok.
    """
    from starlette.testclient import TestClient

    from masa_daemon import auth, config
    from masa_daemon.app import create_app

    token, read = "y-token-p4", "o-token-p4"
    host = "127.0.0.1:8770"
    app = create_app(config.load_config(tmp_path, 8770), token)
    app.state.hub.read_token = read
    assert "session.summarize" not in auth.READ_COMMANDS
    assert "session.summary.get" not in auth.READ_COMMANDS
    with TestClient(app, base_url=f"http://{host}") as client:
        ws = client.websocket_connect("/ws/control", headers={"host": host})
        ws.__enter__()
        try:
            ws.send_text(json.dumps({"v": 1, "id": "hello", "cmd": "hello",
                                     "data": {"token": read, "protocol_version": 1}}))
            assert ws.receive_json()["ok"] is True

            def call(rid: str, cmd: str, data: dict) -> dict:
                ws.send_text(json.dumps({"v": 1, "id": rid, "cmd": cmd, "data": data}))
                while True:
                    msg = ws.receive_json()
                    if msg.get("id") == rid:
                        return msg

            for i, cmd in enumerate(("session.summarize", "session.summary.get")):
                got = call(f"r{i}", cmd, {"id": SID})
                assert got["ok"] is False and got["error"]["code"] == "unauthorized", (cmd, got)
            # kontrol pozitifi: history.session salt-okuma kapsamında (handler'a ulaşır, not_found döner)
            got = call("r2", "history.session", {"id": SID})
            assert got["ok"] is False and got["error"]["code"] == "not_found", got
        finally:
            ws.__exit__(None, None, None)
