"""0.6.2 kritik bug paketi regresyon testleri (F-01, R08-F2, R02-B1, R02-B2, R03-B1)."""

from __future__ import annotations

import asyncio
import json
import sys
import threading
import time
from pathlib import Path

import pytest

TOOLS_DIR = Path(__file__).resolve().parents[2] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import masa_mcp as mcp  # noqa: E402
from masa_daemon.araclar import bul  # noqa: E402
from masa_daemon.terminal import pty as pty_mod  # noqa: E402
from masa_daemon.terminal.session import Client, Session  # noqa: E402


# --- F-01: bounded queue + drop accounting + invalid WS flood ---

def test_f01_client_queue_sinirli_ve_drop_sayaci():
    async def _run():
        c = Client(maxsize=4)
        assert c.queue.maxsize == 4
        for i in range(10):
            c.push(("text", f"msg-{i}"))
        assert c.queue.qsize() == 4
        assert c.dropped == 6
        # Exit çerçevesi dolu kuyrukta bile kaybolmaz
        c.push(("exit", 42))
        items = []
        while not c.queue.empty():
            items.append(await c.get())
        assert ("exit", 42) in items

    asyncio.run(_run())


def test_f01_ws_gecersiz_cerceve_tasmada_kapatilir(live):
    tid = live.open()
    s = live.attach(tid)
    # İlk geçersiz çerçeve error döndürür ama bağlantıyı açık tutar (mevcut sözleşme)
    s.ws.send("{bozuk")
    s.until(lambda sc: sc.frames)
    assert s.frames[0]["code"] == "bad_request"
    # Art arda geçersiz çerçeve seli bağlantıyı güvenli kapatır
    closed = False
    for _ in range(20):
        try:
            s.ws.send("{bozuk")
        except Exception:
            closed = True
            break
    if not closed:
        # Sunucu kapatma çerçevesini okuyucu tüketene kadar bekle
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            try:
                s.ws.send("{bozuk")
            except Exception:
                closed = True
                break
            time.sleep(0.02)
    assert closed


# --- R08-F2: MCP tool_ajanlar E4 gizli proje sızıntısı ---

def test_r08_f2_tool_ajanlar_gizli_projeyi_suzuyor(monkeypatch):
    monkeypatch.setattr(mcp, "_snapshot", lambda: {
        "vault_root": ".",
        "projects": [
            {"id": "p_pub", "name": "AcikProje"},
            {"id": "p_sec", "name": "GizliE4Proje"},
        ],
        "agents": [
            {"session_id": "s1", "state": "running", "attention": "", "project_id": "p_pub",
             "provider": "claude", "subagents": 0, "context_pct": 10},
            {"session_id": "s2", "state": "running", "attention": "", "project_id": "p_sec",
             "provider": "claude", "subagents": 0, "context_pct": 20},
            {"session_id": "s3", "state": "running", "attention": "", "project_id": "GizliYetimId",
             "provider": "agy", "subagents": 0, "context_pct": 30},
        ],
    })
    monkeypatch.setattr(
        mcp, "_proj_hidden",
        lambda _v, pr: pr.get("id") == "p_sec",
    )
    monkeypatch.setattr(
        mcp, "_project_card_e4",
        lambda _v, key: key == "GizliYetimId",
    )
    out = json.loads(mcp.tool_ajanlar({}))
    assert [a["oturum"] for a in out] == ["s1"]
    assert "GizliE4Proje" not in json.dumps(out)
    assert "GizliYetimId" not in json.dumps(out)


# --- R02-B1: PTY UTF-8 surrogate replace + okuyucu thread hatada _finish ---

def test_r02_b1_pty_surrogate_replace():
    class _FakeProc:
        pid = 123
        exitstatus = 0
        def read(self, _n):
            return "merhaba\udce9dünya"
        def write(self, _t): pass
        def setwinsize(self, _r, _c): pass
        def isalive(self): return False
        def close(self, force=True): pass

    p = pty_mod.Pty(_FakeProc())
    data = p.read()
    assert b"merhaba" in data and b"d\xc3\xbcnya" in data


def test_r02_b1_read_loop_beklenmeyen_hatada_oturum_kapanir():
    class _BoomPty:
        pid = 1
        def read(self):
            raise RuntimeError("beklenmeyen decode/pty hatasi")
        def write(self, _t): pass
        def resize(self, _c, _r): pass
        def wait(self, _t): return 1
        def close(self): pass

    class _FakeJob:
        def close(self): pass

    async def _run():
        loop = asyncio.get_running_loop()
        exited_sessions = []
        sess = Session(_BoomPty(), _FakeJob(), loop, exited_sessions.append, 80, 24)
        await asyncio.wait_for(sess._done.wait(), timeout=2.0)
        assert sess.exited is True
        assert len(exited_sessions) == 1

    asyncio.run(_run())


# --- R02-B2: Session.close() ikinci _done.wait() zaman aşımı garantisi ---

def test_r02_b2_close_takilan_okuyucuda_sonsuza_dek_asilmaz():
    gate = threading.Event()

    class _HungPty:
        pid = 2
        def read(self):
            gate.wait(timeout=10.0)
            raise EOFError
        def write(self, _t): pass
        def resize(self, _c, _r): pass
        def wait(self, _t): return 0
        def close(self):
            # Kasıtlı olarak gate'i açmıyoruz: EOF hiç gelmese bile close() dönmeli
            pass

    class _FakeJob:
        def close(self): pass

    async def _run():
        loop = asyncio.get_running_loop()
        sess = Session(_HungPty(), _FakeJob(), loop, lambda _s: None, 80, 24)
        try:
            await asyncio.wait_for(sess.close(force=True, finish_timeout=0.05), timeout=1.0)
            assert sess.exited is True
        finally:
            gate.set()
            sess._reader.join(timeout=1.0)

    asyncio.run(_run())


# --- R03-B1: scrub_env kapsamlı sır temizliği ---

def test_r03_b1_scrub_env_sir_degiskenlerini_temizler():
    env = {
        "PATH": "C:\\Windows\\System32",
        "ANTHROPIC_API_KEY": "sk-ant-api03-" + "0" * 20,
        "OPENAI_API_KEY": "sk-proj-" + "0" * 24,
        "GITHUB_TOKEN": "ghp_" + "0" * 36,
        "MY_CUSTOM_SECRET": "super-secret-value",
        "BENIGN_VAR": "hello",
        "MASA_TOKEN": "tok",
        "MASA_HOOK_URL": "http://127.0.0.1:9",
        "OBSCURA_ALLOW_PRIVATE_NETWORK": "1",
        "MASA_YALITIM_ENV": "0",
    }
    cleaned = bul.scrub_env(env)
    assert cleaned["PATH"] == "C:\\Windows\\System32"
    assert cleaned["BENIGN_VAR"] == "hello"
    for forbidden in (
        "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GITHUB_TOKEN",
        "MY_CUSTOM_SECRET", "MASA_TOKEN", "MASA_HOOK_URL",
        "OBSCURA_ALLOW_PRIVATE_NETWORK",
    ):
        assert forbidden not in cleaned
