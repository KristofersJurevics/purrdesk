"""Bildirim/istem kuyruğu alanları: tamamlanan tur sayısı ve kullanıcının verdiği terminal adı."""

import asyncio
from pathlib import Path
from types import SimpleNamespace

from masa_daemon import config, protocol as p
from masa_daemon.agents import AgentRegistry
from masa_daemon.db import store
from masa_daemon.db.register import MIGRATIONS_DIR
from masa_daemon.restore import LayoutKeeper
from masa_daemon.terminal.manager import Terminal, TerminalManager
from masa_daemon.ws_control import ControlHub


def _hub() -> ControlHub:
    return ControlHub("akis-token", {"127.0.0.1:8770"}, "0.1.0")


def _ev(kind: str, ts: int, **detail: object) -> p.AgentEvent:
    return p.AgentEvent(provider="claude", session_id="s1", kind=kind, ts=ts, source="hook", confidence="certain", detail=detail)


def test_tur_sayisi_yalniz_ana_turun_bitisinde_artar():
    reg = AgentRegistry(_hub())
    seen: list[int] = []

    def send(kind: str, ts: int, **detail: object) -> int:
        reg.apply(_ev(kind, ts, **detail))
        seen.append(reg.list()[0].turns_done)
        return seen[-1]

    send("session.start", 1)
    send("prompt", 2)
    assert send("waiting.user", 3) == 0  # diyalog yanıt bekliyor: tur bitmedi
    send("prompt", 4)
    assert send("turn.end", 5, agent_id="alt") == 0
    assert send("turn.end", 6) == 1
    assert send("turn.end", 7) == 1  # yinelenen Stop
    send("prompt", 8)
    send("turn.error", 9)
    assert send("turn.end", 10) == 1


def test_yoklamali_saglayicida_tur_sayisi_calisirken_siraya_gecince_artar():
    reg = AgentRegistry(_hub())
    for i, target in enumerate(["running", "your_turn", "your_turn", "running", "error", "your_turn"]):
        reg.apply_polled("codex", "c1", target, ts=1000 + i)
    assert reg.list()[0].turns_done == 1


def test_kullanici_adi_yalniz_rename_ile_yazilir_ve_duzen_kaydina_girer(tmp_path: Path):
    mgr = TerminalManager(config.load_config(tmp_path, 8770), _hub())
    sess = SimpleNamespace(exited=False, exit_code=None, last_activity_at=1, pty=SimpleNamespace(pid=1))
    term = Terminal("t1", "l1", None, "claude", tmp_path, sess, title="Otomatik: istemden başlık")
    mgr.terminals["t1"] = term
    assert term.model().user_title is None

    db = store.Database(tmp_path / "masa.db", MIGRATIONS_DIR)
    keeper = LayoutKeeper(_hub(), db, mgr, mgr.cfg, lambda: {}, home=tmp_path)
    assert keeper.capture()[0]["user_title"] is None

    asyncio.run(mgr.rename(p.TerminalRenameParams(id="t1", title="Ödev sunucusu")))
    assert term.model().user_title == "Ödev sunucusu"
    raw = keeper.capture()[0]
    assert raw["user_title"] == "Ödev sunucusu"
    item, _ = keeper._check(raw, set())
    assert item.user_title == "Ödev sunucusu"
    assert keeper._check({**raw, "hidden": True}, set())[0].user_title is None

    term.hidden = True
    assert keeper.capture()[0]["user_title"] is None
    db.close()
