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
