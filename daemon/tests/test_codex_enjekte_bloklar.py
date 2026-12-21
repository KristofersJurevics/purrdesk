"""Codex'in kullanıcı rolüyle yazdığı enjekte bloklar (AGENTS.md metni, ortam bilgisi) istem sayılmamalı.

Önce oturum başlığı `<user_instructions> AGENTS.md kuralları…` oluyor, tur sayısı şişiyor ve arama
AGENTS.md metnine isabet ediyordu.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from masa_daemon.db.register import MIGRATIONS_DIR
from masa_daemon.db.store import Database
from masa_daemon.history.ingest import Indexer, Root

TS = "2026-12-19T10:00:00Z"


def _satir(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False) + "\n"


def _kullanici(text: str) -> str:
    return _satir({"timestamp": TS, "type": "response_item", "payload": {
        "type": "message", "role": "user", "content": [{"type": "input_text", "text": text}]}})


def _indeksle(tmp_path: Path, istemler: list[str]) -> sqlite3.Connection:
    db_yolu = tmp_path / "masa.db"
    Database(db_yolu, MIGRATIONS_DIR).close()
    home = tmp_path / "codex"
    gun = home / "sessions" / "2026" / "12" / "19"
    gun.mkdir(parents=True)
    govde = _satir({"timestamp": TS, "type": "session_meta",
                    "payload": {"id": "abc-123", "cwd": str(tmp_path / "alfa"), "timestamp": TS}})
    govde += "".join(_kullanici(t) for t in istemler)
    govde += _satir({"timestamp": TS, "type": "response_item", "payload": {
        "type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "Düzelttim."}]}})
    (gun / "rollout-2026-12-19T10-00-00-abc-123.jsonl").write_text(govde, encoding="utf-8")
    idx = Indexer(db_yolu)
    idx.run([Root(home, None, "codex")])
    idx.close()
    return sqlite3.connect(db_yolu)


def test_enjekte_bloklar_baslik_ve_tur_olmaz(tmp_path: Path):
    c = _indeksle(tmp_path, [
        "<user_instructions>\nAGENTS.md kuralları: hep Türkçe yaz\n</user_instructions>",
        "<environment_context>\n  <cwd>/code/alfa</cwd>\n</environment_context>",
        "# AGENTS.md instructions for /code/alfa\n\n<INSTRUCTIONS>\nkurallar\n</INSTRUCTIONS>",
        "Giriş sayfasındaki hatayı düzelt",
    ])
    try:
        assert c.execute("SELECT title, turns FROM sessions").fetchall() == [("Giriş sayfasındaki hatayı düzelt", 1)]
        assert [r[0] for r in c.execute("SELECT prompt FROM turns ORDER BY seq")] == ["Giriş sayfasındaki hatayı düzelt"]
    finally:
        c.close()


def test_etiketle_baslamayan_gercek_istem_korunur(tmp_path: Path):
    c = _indeksle(tmp_path, ["Bu dosyadaki <environment_context> etiketini neden yazıyor?"])
    try:
        assert c.execute("SELECT turns FROM sessions").fetchone() == (1,)
    finally:
        c.close()


def _dosya(tmp_path: Path, ad: str) -> Path:
    gun = tmp_path / "codex" / "sessions" / "2026" / "12" / "19"
    gun.mkdir(parents=True, exist_ok=True)
    return gun / f"rollout-2026-12-19T10-00-00-{ad}.jsonl"


def _tara(tmp_path: Path) -> dict[str, int]:
    db_yolu = tmp_path / "masa.db"
    Database(db_yolu, MIGRATIONS_DIR).close()
    idx = Indexer(db_yolu)
    idx.run([Root(tmp_path / "codex", None, "codex")])
    idx.close()
    c = sqlite3.connect(db_yolu)
    try:
        return dict(c.execute("SELECT id, turns FROM sessions").fetchall())
    finally:
        c.close()


def _meta(tmp_path: Path, sid: str) -> str:
    return _satir({"timestamp": TS, "type": "session_meta", "payload": {"id": sid, "cwd": str(tmp_path / "alfa")}})


def test_ilk_satiri_yarim_dosya_kalici_atlanmaz(tmp_path: Path):
    f = _dosya(tmp_path, "abc-1")
    f.write_text("", encoding="utf-8")
    assert _tara(tmp_path) == {}
    f.write_text(_meta(tmp_path, "abc-1")[:30], encoding="utf-8")
    assert _tara(tmp_path) == {}
    f.write_text(_meta(tmp_path, "abc-1") + _kullanici("merhaba"), encoding="utf-8")
    assert _tara(tmp_path) == {"abc-1": 1}


def test_catal_oturum_ust_oturumun_yerine_gecmez(tmp_path: Path):
    ust = _meta(tmp_path, "ust-1") + _kullanici("ilk istem")
    _dosya(tmp_path, "ust-1").write_text(ust, encoding="utf-8")
    _dosya(tmp_path, "catal-1").write_text(_meta(tmp_path, "catal-1") + ust + _kullanici("çatal istemi"), encoding="utf-8")
    assert _tara(tmp_path) == {"ust-1": 1, "catal-1": 2}
