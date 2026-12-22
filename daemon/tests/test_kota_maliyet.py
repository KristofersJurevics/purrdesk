"""0.5.0 Fırsat #4: birleşik kota + maliyet şeridi — yerel kullanım toplayıcı ve normalize katmanı."""

import asyncio
import json
import logging
import os
import sqlite3
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI

from masa_daemon import auth, local_usage, protocol as p, quota
from masa_daemon.db.register import MIGRATIONS_DIR
from masa_daemon.db.store import Database
from masa_daemon.ws_control import ControlHub

NOW = 1_800_000_000_000
H = 3600 * 1000
D = 24 * H


def iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def touch(path: Path, at: int = NOW) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text("", encoding="utf-8")
    sec = at / 1000
    os.utime(path, (sec, sec))


def write_jsonl(path: Path, lines: list[dict | str], at: int = NOW) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for line in lines:
            f.write((line if isinstance(line, str) else json.dumps(line, ensure_ascii=False)) + "\n")
    touch(path, at)
    return path


def append_jsonl(path: Path, lines: list[dict | str], at: int = NOW) -> None:
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        for line in lines:
            f.write((line if isinstance(line, str) else json.dumps(line, ensure_ascii=False)) + "\n")
    touch(path, at)


def claude_line(ts_ms: int, *, rid: str = "req1", tin: int = 100, cache_read: int = 200,
                cache_create: int = 30, tout: int = 50, model: str = "claude-sonnet-x",
                cwd: str = "C:/work/proje", text: str = "GIZLI-ISTEM-METNI") -> dict:
    return {"type": "assistant", "timestamp": iso(ts_ms), "cwd": cwd, "requestId": rid,
            "uuid": "u-" + rid, "message": {"id": "m-" + rid, "model": model, "role": "assistant",
            "content": [{"type": "text", "text": text}],
            "usage": {"input_tokens": tin, "cache_read_input_tokens": cache_read,
                      "cache_creation_input_tokens": cache_create, "output_tokens": tout}}}


def codex_meta(cwd: str = "C:/work/proje") -> dict:
    return {"timestamp": iso(NOW - 5 * H), "type": "session_meta", "payload": {"id": "s1", "cwd": cwd}}


def codex_model(model: str = "gpt-5") -> dict:
    return {"timestamp": iso(NOW - 5 * H), "type": "turn_context", "payload": {"model": model}}


def codex_tokens(ts_ms: int, tin: int, tout: int, *, last: bool = True, total: tuple[int, int] | None = None) -> dict:
    info: dict = {}
    if last:
        info["last_token_usage"] = {"input_tokens": tin, "output_tokens": tout}
    if total is not None:
        info["total_token_usage"] = {"input_tokens": total[0], "output_tokens": total[1]}
    if not last and total is None:
        info["total_token_usage"] = {"input_tokens": tin, "output_tokens": tout}
    return {"timestamp": iso(ts_ms), "type": "event_msg", "payload": {"type": "token_count", "info": info}}


def make_opencode_db(path: Path, rows: list[tuple[str, int, str, dict]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    with sqlite3.connect(path) as c:
        c.execute("CREATE TABLE session_v2 (id TEXT PRIMARY KEY, directory TEXT NOT NULL)")
        c.execute("CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, "
                  "time_created INTEGER, data TEXT)")
        for i, (session_id, created, directory, data) in enumerate(rows):
            c.execute("INSERT OR IGNORE INTO session_v2(id, directory) VALUES (?, ?)", (session_id, directory))
            c.execute("INSERT INTO session_message(id, session_id, type, time_created, data) VALUES (?,?,?,?,?)",
                      (f"m{i}", session_id, "assistant", created, json.dumps(data)))
    touch(path)


def oc_data(ts_ms: int, tin: int = 10, tout: int = 5, cache_read: int = 90, cache_write: int = 10,
            cost: float | None = 0.5, model: str = "deepseek-x", provider: str = "deepseek") -> dict:
    d: dict = {"time": {"created": ts_ms}, "model": {"id": model, "providerID": provider},
               "tokens": {"input": tin, "output": tout, "reasoning": 2, "cache": {"read": cache_read, "write": cache_write}}}
    if cost is not None:
        d["cost"] = cost
    return d


def write_prices(root: Path) -> None:
    p = root / "tools" / "api_fiyat.toml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('[anthropic."claude-sonnet"]\ninput = 2.0\noutput = 10.0\n\n'
                 '[openai."gpt-5"]\ninput = 1.0\noutput = 4.0\n', encoding="utf-8")


@pytest.fixture
def home(tmp_path: Path) -> Path:
    return tmp_path / "home"


def by_key(rows: list[p.LocalUsage]) -> dict[tuple[str, str], p.LocalUsage]:
    return {(r.provider, r.window): r for r in rows}


# --- temel normalize ---

def test_uclu_kaynaktan_token_maliyet_yuzde_ve_kesinlik(home: Path, tmp_path: Path):
    root = tmp_path / "root"
    write_prices(root)
    write_jsonl(home / ".claude" / "projects" / "C--work-proje" / "s1.jsonl", [
        {"type": "user", "timestamp": iso(NOW - H), "message": {"content": "gizli"}},
        claude_line(NOW - H, rid="req1"),
        claude_line(NOW - H + 1000, rid="req1"),  # aynı istek ikinci satır: tek sayılır
        claude_line(NOW - 8 * H, rid="req2", tin=10, cache_read=0, cache_create=0, tout=5, text="ESKI-GIZLI"),
    ])
    write_jsonl(home / ".codex" / "sessions" / "2026" / "rollout.jsonl", [
        codex_meta(), codex_model("gpt-5"), codex_tokens(NOW - 2 * H, 500, 100)])
    make_opencode_db(home / ".local" / "share" / "opencode" / "opencode.db",
                     [("s1", NOW - 3 * H, "C:/work/proje", oc_data(NOW - 3 * H))])
    col = local_usage.LocalUsageCollector(home, (), root=root, now_fn=lambda: NOW)
    rows, note = col.scan()
    assert note is None
    k = by_key(rows)
    assert set(k) == {(prov, win) for prov in ("claude", "codex", "opencode") for win in ("5h", "7d", "30d")}
    c5 = k[("claude", "5h")]
    assert (c5.tokens_in, c5.tokens_out) == (330, 50)  # req1: input 100 + cache 200 + 30; ikinci satır sayılmadı
    assert c5.certainty == "measured" and c5.cost_certainty == "estimated"
    # önbellekten okunan 200 token onda bire, yazılan 30 token 1,25 katına fiyatlanır
    assert c5.cost_usd == pytest.approx(((100 + 200 * 0.1 + 30 * 1.25) * 2.0 + 50 * 10.0) / 1_000_000)
    assert c5.measured_at == NOW - H
    # 8 saat önceki istek 5 saatlik pencerede yok, haftalık ve 30 günde var
    assert k[("claude", "7d")].tokens_in == 340 and k[("claude", "7d")].tokens_out == 55
    assert k[("claude", "30d")].tokens_in == 340
    x5 = k[("codex", "5h")]
    assert (x5.tokens_in, x5.tokens_out) == (500, 100)
    assert x5.cost_usd == pytest.approx((500 * 1.0 + 100 * 4.0) / 1_000_000)
    o5 = k[("opencode", "5h")]
    assert (o5.tokens_in, o5.tokens_out) == (110, 5) and o5.cost_usd == pytest.approx(0.5)
    # aynı pencerede token payı toplamı 100
    total = sum(r.pct for r in rows if r.window == "5h")
    assert total == pytest.approx(100.0, abs=0.2)
    # içerik hiçbir yerde yok
    dumped = json.dumps([r.model_dump() for r in rows], ensure_ascii=False)
    assert "GIZLI" not in dumped


def test_gizli_ozel_klasorler_ve_icerik_okunmaz(home: Path, tmp_path: Path):
    root = tmp_path / "root"
    write_prices(root)
    write_jsonl(home / ".claude" / "projects" / "C--vault-ozel" / "s.jsonl", [claude_line(NOW - H, rid="o1")])
    write_jsonl(home / ".claude" / "projects" / ".gizli" / "s.jsonl", [claude_line(NOW - H, rid="h1")])
    write_jsonl(home / ".claude" / "projects" / "C--work-normal" / "s.jsonl", [
        claude_line(NOW - H, rid="badcwd", cwd="C:/vault/ozel/gizli"),
        claude_line(NOW - H, rid="ok1", tin=7, cache_read=0, cache_create=0, tout=3),
    ])
    write_jsonl(home / ".codex" / "sessions" / "ozel" / "r.jsonl", [
        codex_meta(), codex_tokens(NOW - H, 999, 99)])
    write_jsonl(home / ".codex" / "sessions" / "normal" / "r.jsonl", [
        codex_meta(cwd="C:/vault/ozel/x"), codex_tokens(NOW - H, 888, 88)])
    make_opencode_db(home / ".local" / "share" / "opencode" / "opencode.db", [
        ("a", NOW - H, "C:/vault/ozel/x", oc_data(NOW - H)),
        ("b", NOW - H, "C:/vault/.depolar/y", oc_data(NOW - H)),
        ("c", NOW - H, "C:/work/ok", oc_data(NOW - H, tin=4, cache_read=0, cache_write=0, tout=2, cost=0.1)),
    ])
    rows, _ = local_usage.LocalUsageCollector(home, (), root=root, now_fn=lambda: NOW).scan()
    k = by_key(rows)
    assert ("claude", "5h") in k and (k[("claude", "5h")].tokens_in, k[("claude", "5h")].tokens_out) == (7, 3)
    assert ("opencode", "5h") in k and k[("opencode", "5h")].tokens_in == 4
    assert "codex" not in {r.provider for r in rows}


def test_codex_total_farki_ve_artimli_ekleme(home: Path, tmp_path: Path):
    root = tmp_path / "root"
    write_prices(root)
    f = write_jsonl(home / ".codex" / "sessions" / "r.jsonl", [
        codex_meta(), codex_model("gpt-5"),
        codex_tokens(NOW - 3 * H, 100, 20, last=False, total=(100, 20)),
        codex_tokens(NOW - 2 * H, 150, 30, last=False, total=(150, 30)),
        codex_tokens(NOW - 2 * H, 150, 30, last=False, total=(150, 30)),  # aynı toplam: 0 ek
    ])
    col = local_usage.LocalUsageCollector(home, (), root=root, now_fn=lambda: NOW)
    rows, _ = col.scan()
    k = by_key(rows)
    assert (k[("codex", "5h")].tokens_in, k[("codex", "5h")].tokens_out) == (150, 30)
    assert col.scan() == (rows, None)  # değişmeyen dosya yeniden sayılmaz
    append_jsonl(f, [codex_tokens(NOW - H, 220, 45, last=False, total=(220, 45))])
    rows2, _ = col.scan()
    k2 = by_key(rows2)
    assert (k2[("codex", "5h")].tokens_in, k2[("codex", "5h")].tokens_out) == (220, 45)
    # dosya kısalır/yeniden yazılırsa eski olaylar düşer
    write_jsonl(f, [codex_meta(), codex_model("gpt-5"), codex_tokens(NOW - H, 11, 2)])
    rows3, _ = col.scan()
    k3 = by_key(rows3)
    assert (k3[("codex", "5h")].tokens_in, k3[("codex", "5h")].tokens_out) == (11, 2)


def test_codex_ayni_token_count_tekrari_iki_kez_sayilmaz(home: Path, tmp_path: Path):
    """Codex aynı `token_count` olayını (ör. hız sınırı güncellemesinde) aynı `info` ile yeniden yazar."""
    root = tmp_path / "root"
    write_prices(root)
    f = write_jsonl(home / ".codex" / "sessions" / "r.jsonl", [
        codex_meta(), codex_model("gpt-5"),
        codex_tokens(NOW - 3 * H, 100, 20, total=(100, 20)),
        codex_tokens(NOW - 3 * H, 100, 20, total=(100, 20)),  # tekrar
        codex_tokens(NOW - 2 * H, 50, 10, total=(150, 30)),
        codex_tokens(NOW - 2 * H, 50, 10, total=(150, 30)),  # tekrar
        codex_tokens(NOW - 2 * H, 7, 1),  # toplamsız olay
        codex_tokens(NOW - 2 * H, 7, 1),  # toplamsız birebir tekrar
    ])
    col = local_usage.LocalUsageCollector(home, (), root=root, now_fn=lambda: NOW)
    k = by_key(col.scan()[0])
    assert (k[("codex", "5h")].tokens_in, k[("codex", "5h")].tokens_out) == (157, 31)
    append_jsonl(f, [codex_tokens(NOW - H, 50, 10, total=(150, 30)),  # eklemede de aynı toplam sayılmaz
                     codex_tokens(NOW - H, 30, 5, total=(180, 35))])
    k = by_key(col.scan()[0])
    assert (k[("codex", "5h")].tokens_in, k[("codex", "5h")].tokens_out) == (187, 36)


def test_codex_catal_oturumun_kopyaladigi_gecmis_iki_kez_sayilmaz(home: Path, tmp_path: Path):
    """Fork edilen Codex oturumu üst oturumun token_count olaylarını özgün zamanlarıyla yeni dosyaya kopyalar."""
    root = tmp_path / "root"
    write_prices(root)
    ust = [codex_tokens(NOW - 3 * H, 100, 20, total=(100, 20)), codex_tokens(NOW - 2 * H, 50, 10, total=(150, 30))]
    write_jsonl(home / ".codex" / "sessions" / "ust.jsonl", [codex_meta(), codex_model("gpt-5"), *ust])
    write_jsonl(home / ".codex" / "sessions" / "catal.jsonl", [
        codex_meta(), codex_model("gpt-5"), *ust, codex_tokens(NOW - H, 30, 5, total=(180, 35))])
    k = by_key(local_usage.LocalUsageCollector(home, (), root=root, now_fn=lambda: NOW).scan()[0])
    assert (k[("codex", "5h")].tokens_in, k[("codex", "5h")].tokens_out) == (180, 35)


def test_claude_artimli_ve_kisalan_dosya(home: Path, tmp_path: Path):
    root = tmp_path / "root"
    write_prices(root)
    f = write_jsonl(home / ".claude" / "projects" / "p" / "s.jsonl", [
        claude_line(NOW - 2 * H, rid="a", tin=10, cache_read=0, cache_create=0, tout=1)])
    col = local_usage.LocalUsageCollector(home, (), root=root, now_fn=lambda: NOW)
    k = by_key(col.scan()[0])
    assert (k[("claude", "5h")].tokens_in, k[("claude", "5h")].tokens_out) == (10, 1)
    append_jsonl(f, [claude_line(NOW - H, rid="b", tin=20, cache_read=0, cache_create=0, tout=2)])
    k = by_key(col.scan()[0])
    assert (k[("claude", "5h")].tokens_in, k[("claude", "5h")].tokens_out) == (30, 3)
    write_jsonl(f, [claude_line(NOW - H, rid="c", tin=5, cache_read=0, cache_create=0, tout=1)])
    k = by_key(col.scan()[0])
    assert (k[("claude", "5h")].tokens_in, k[("claude", "5h")].tokens_out) == (5, 1)


def test_pencere_sinirlari_ve_fiyatsiz_maliyet_uydurulmaz(home: Path, tmp_path: Path):
    root = tmp_path / "root"
    write_prices(root)
    write_jsonl(home / ".claude" / "projects" / "p" / "s.jsonl", [
        claude_line(NOW - 5 * H + 1, rid="in5", tin=1, cache_read=0, cache_create=0, tout=1),
        claude_line(NOW - 5 * H - 1, rid="out5", tin=2, cache_read=0, cache_create=0, tout=2),
        claude_line(NOW - 7 * D - 1, rid="old7", tin=4, cache_read=0, cache_create=0, tout=4),
        claude_line(NOW - 31 * D, rid="old30", tin=8, cache_read=0, cache_create=0, tout=8),
        claude_line(NOW - H, rid="unknown", tin=100, cache_read=0, cache_create=0, tout=10,
                    model="tanimsiz-model"),
    ])
    rows, _ = local_usage.LocalUsageCollector(home, (), root=root, now_fn=lambda: NOW).scan()
    k = by_key(rows)
    assert k[("claude", "5h")].tokens_in == 101  # in5 + unknown; out5 dışarıda
    assert k[("claude", "7d")].tokens_in == 103  # out5 dahil; old7 dışarıda
    assert k[("claude", "30d")].tokens_in == 107 and k[("claude", "30d")].tokens_out == 17
    assert k[("claude", "5h")].cost_usd is None  # fiyatı olmayan model varken toplam maliyet bilinmiyor
    assert k[("claude", "5h")].cost_certainty == "estimated"


def test_kaynak_yoksa_ve_bozuk_opencode_durust_not(home: Path, tmp_path: Path):
    rows, note = local_usage.LocalUsageCollector(home, (), now_fn=lambda: NOW).scan()
    assert rows == [] and note and "kaynağı yok" in note
    db = home / ".local" / "share" / "opencode" / "opencode.db"
    db.parent.mkdir(parents=True, exist_ok=True)
    db.write_bytes(b"sqlite degil" * 20)
    touch(db)
    rows, note = local_usage.LocalUsageCollector(home, (), now_fn=lambda: NOW).scan()
    assert rows == [] and note and "opencode" in note


def test_opencode_eski_mesaj_ve_gelecek_atlanir(home: Path, tmp_path: Path):
    make_opencode_db(home / ".local" / "share" / "opencode" / "opencode.db", [
        ("s", NOW - 40 * D, "C:/ok", oc_data(NOW - 40 * D)),
        ("s", NOW + 2 * H, "C:/ok", oc_data(NOW + 2 * H)),
        ("s", NOW - H, "C:/ok", oc_data(NOW - H, tin=3, cache_read=0, cache_write=0, tout=1, cost=0.25)),
    ])
    rows, _ = local_usage.LocalUsageCollector(home, (), now_fn=lambda: NOW).scan()
    k = by_key(rows)
    assert ("opencode", "5h") in k and k[("opencode", "5h")].tokens_in == 3
    assert k[("opencode", "5h")].cost_usd == pytest.approx(0.25)


# --- denetim tur 1: gizlilik, fail-closed, tasma ---

def _junction(link: Path, target: Path) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                       check=True, capture_output=True)
    else:
        link.symlink_to(target, target_is_directory=True)


def test_gizlilik_fold_part_ile_fail_closed(home: Path, tmp_path: Path):
    from masa_daemon.history.ingest import is_private

    vault = "ornek-vault"
    for path in (
        "C:/Users/kullanici/ornek-vault/özel/a",
        "C:/Users/kullanici/ornek-vault/o\u200bzel/a",
        "C--Users-kullanici-ornek-vault-özel-a",
        "C--Users-kullanici-ornek-vault-o\u200bzel",
        "C:/Users/kullanici/ornek-vault/özel.",
        "C:/Users/kullanici/ornek-vault/．ｄｅｐｏｌａｒ/a",
    ):
        assert is_private(path, vault), path
    assert not is_private("C:/Users/kullanici/ornek-vault/projeler/a", vault)


def test_gizlilik_uclu_kaynakta_unicode_ozel_dislanir(home: Path, tmp_path: Path):
    root = tmp_path / "root"
    write_prices(root)
    vault = "ornek-vault"
    write_jsonl(home / ".claude" / "projects" / "özel" / "s1.jsonl", [
        claude_line(NOW - H, rid="c-ozel", tin=200)])
    write_jsonl(home / ".claude" / "projects" / "o\u200bzel" / "s2.jsonl", [
        claude_line(NOW - H, rid="c-ozel2", tin=200)])
    write_jsonl(home / ".claude" / "projects" / "normal" / "s3.jsonl", [
        claude_line(NOW - H, rid="c-bad1", tin=200, cwd="C:/Users/kullanici/ornek-vault/özel/x"),
        claude_line(NOW - H, rid="c-bad2", tin=200, cwd="C:/Users/kullanici/ornek-vault/o\u200bzel/x"),
        claude_line(NOW - H, rid="c-ok", tin=7, cache_read=0, cache_create=0, tout=3),
    ])
    write_jsonl(home / ".codex" / "sessions" / "normal" / "r1.jsonl", [
        codex_meta(cwd="C:/Users/kullanici/ornek-vault/özel/x"), codex_tokens(NOW - H, 500, 100)])
    write_jsonl(home / ".codex" / "sessions" / "normal" / "r2.jsonl", [
        codex_meta(cwd="C:/Users/kullanici/ornek-vault/o\u200bzel/x"), codex_tokens(NOW - H, 500, 100)])
    write_jsonl(home / ".codex" / "sessions" / "normal" / "r3.jsonl", [
        codex_meta(cwd="C:/work/ok"), codex_model("gpt-5"), codex_tokens(NOW - H, 11, 2)])
    make_opencode_db(home / ".local" / "share" / "opencode" / "opencode.db", [
        ("a", NOW - H, "C:/Users/kullanici/ornek-vault/özel/x", oc_data(NOW - H, tin=200, cost=0.5)),
        ("b", NOW - H, "C:/Users/kullanici/ornek-vault/o\u200bzel/y", oc_data(NOW - H, tin=200, cost=0.5)),
        ("c", NOW - H, "C:/work/ok", oc_data(NOW - H, tin=4, cache_read=0, cache_write=0, tout=2, cost=0.1)),
    ])
    rows, _ = local_usage.LocalUsageCollector(
        home, (), root=root, now_fn=lambda: NOW, vault_name=vault).scan()
    k = by_key(rows)
    assert (k[("claude", "5h")].tokens_in, k[("claude", "5h")].tokens_out) == (7, 3)
    assert (k[("codex", "5h")].tokens_in, k[("codex", "5h")].tokens_out) == (11, 2)
    assert (k[("opencode", "5h")].tokens_in, k[("opencode", "5h")].tokens_out) == (4, 2)


def test_junction_cwd_ozel_hedefe_gidiyorsa_dislanir(home: Path, tmp_path: Path):
    root = tmp_path / "root"
    write_prices(root)
    private = tmp_path / "ornek-vault" / "ozel" / "gizli"
    private.mkdir(parents=True)
    link = tmp_path / "normal-gorunen"
    _junction(link, private)
    try:
        line = claude_line(NOW - H, rid="j1", cwd=str(link))
        assert local_usage.parse_claude_line(json.dumps(line), "ornek-vault") is None

        parser = local_usage.CodexParser("ornek-vault")
        parser.line(json.dumps(codex_meta(cwd=str(link))))
        assert parser.private is True
        assert parser.line(json.dumps(codex_tokens(NOW - H, 70, 7))) is None

        write_jsonl(home / ".claude" / "projects" / "normal" / "s.jsonl", [line])
        write_jsonl(home / ".codex" / "sessions" / "normal" / "r.jsonl", [
            codex_meta(cwd=str(link)), codex_tokens(NOW - H, 70, 7)])
        make_opencode_db(home / ".local" / "share" / "opencode" / "opencode.db", [
            ("a", NOW - H, str(link), oc_data(NOW - H, tin=70, cost=0.5))])
        rows, _ = local_usage.LocalUsageCollector(
            home, (), root=root, now_fn=lambda: NOW, vault_name="ornek-vault").scan()
        assert rows == []
    finally:
        if os.path.lexists(link):
            os.rmdir(link)


def test_opencode_eski_sema_ve_bilinmeyen_dizin_fail_closed(home: Path, tmp_path: Path):
    db = home / ".local" / "share" / "opencode" / "opencode.db"
    db.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db) as c:
        c.execute("CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, "
                  "time_created INTEGER, data TEXT)")
        c.execute("INSERT INTO session_message VALUES (?,?,?,?,?)",
                  ("m0", "s0", "assistant", NOW - H, json.dumps(oc_data(NOW - H, tin=10))))
    touch(db)
    rows, _ = local_usage.LocalUsageCollector(home, (), now_fn=lambda: NOW).scan()
    assert rows == []

    with sqlite3.connect(db) as c:
        c.execute("DROP TABLE session_message")
        c.execute("CREATE TABLE session_v2 (id TEXT PRIMARY KEY, directory TEXT)")
        c.execute("CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, "
                  "time_created INTEGER, data TEXT)")
        c.execute("INSERT INTO session_message VALUES (?,?,?,?,?)",
                  ("m1", "bilinmeyen", "assistant", NOW - H, json.dumps(oc_data(NOW - H, tin=10))))
    touch(db)
    rows, _ = local_usage.LocalUsageCollector(home, (), now_fn=lambda: NOW).scan()
    assert rows == []


def test_opencode_db_ve_ust_dizini_symlink_junction_ise_okunmaz(home: Path, tmp_path: Path):
    real_dir = tmp_path / "gercek_opencode"
    make_opencode_db(real_dir / "opencode.db", [
        ("s", NOW - H, "C:/work/ok", oc_data(NOW - H, tin=50, cost=0.5))])
    link = home / ".local" / "share" / "opencode"
    link.parent.mkdir(parents=True, exist_ok=True)
    _junction(link, real_dir)
    try:
        rows, _ = local_usage.LocalUsageCollector(home, (), now_fn=lambda: NOW).scan()
        assert rows == []
    finally:
        if os.path.lexists(link):
            os.rmdir(link)


def test_opencode_inf_nan_ve_tasan_zaman_damgasi_cokmez(home: Path, tmp_path: Path):
    raw = json.loads('{"time":{"created":9e999},"tokens":{"input":10,"output":5},"cost":0.1}')
    assert local_usage.parse_opencode_data(raw, float("inf")) is None
    assert local_usage.parse_opencode_data({"tokens": {"input": 10, "output": 5}}, 10 ** 400) is None

    db = home / ".local" / "share" / "opencode" / "opencode.db"
    db.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db) as c:
        c.execute("CREATE TABLE session_v2 (id TEXT PRIMARY KEY, directory TEXT)")
        c.execute("CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, "
                  "time_created REAL, data TEXT)")
        c.execute("INSERT INTO session_v2 VALUES ('s', 'C:/work/ok')")
        c.execute("INSERT INTO session_message VALUES (?,?,?,?,?)",
                  ("m-inf", "s", "assistant", float("inf"),
                   '{"time":{"created":9e999},"tokens":{"input":80,"output":20},"cost":0.5}'))
        c.execute("INSERT INTO session_message VALUES (?,?,?,?,?)",
                  ("m-nan", "s", "assistant", float("-inf"),
                   '{"tokens":{"input":80,"output":20},"cost":0.5}'))
    touch(db)
    rows, note = local_usage.LocalUsageCollector(home, (), now_fn=lambda: NOW).scan()
    assert rows == []
    assert note is None or "kaydı yok" in note or "okunamadı" in note


def test_gizlilik_claude_kodlamasi_ozel_ve_depolar_fail_closed(home: Path, tmp_path: Path):
    from masa_daemon.history.ingest import is_private

    vault = "ornek-vault"
    for path in (
        "C--Users-x-ornek-vault--zel",
        "C--Users-x-ornek-vault-o-zel",
        "C--Users-x-ornek-vault-ozel",
        "C--Users-x-ornek-vault--depolar",
        "C--Users-x-ornek-vault-depolar",
    ):
        assert is_private(path, vault), path
    assert not is_private("C--Users-x-ornek-vault-projeler", vault)

    root = tmp_path / "root"
    write_prices(root)
    line = claude_line(NOW - H, rid="c-enc", tin=100, cache_read=0, cache_create=0, tout=1)
    line.pop("cwd", None)
    write_jsonl(home / ".claude" / "projects" / "C--Users-x-ornek-vault--zel" / "s.jsonl", [line])
    write_jsonl(home / ".claude" / "projects" / "C--Users-x-ornek-vault-o-zel" / "s.jsonl", [line])
    rows, _ = local_usage.LocalUsageCollector(
        home, (), root=root, now_fn=lambda: NOW, vault_name=vault).scan()
    assert rows == []


def test_opencode_ata_dizin_junction_ise_db_okunmaz(home: Path, tmp_path: Path, monkeypatch):
    real_share = tmp_path / "gercek_share"
    make_opencode_db(real_share / "opencode" / "opencode.db", [
        ("s", NOW - H, "C:/work/ok", oc_data(NOW - H, tin=50, cost=0.5))])
    share = home / ".local" / "share"
    share.parent.mkdir(parents=True, exist_ok=True)
    _junction(share, real_share)
    opened = {"n": 0}

    def boom(*args, **kwargs):
        opened["n"] += 1
        raise AssertionError("DB açılmamalıydı")

    try:
        db = share / "opencode" / "opencode.db"
        monkeypatch.setattr(local_usage.sqlite3, "connect", boom)
        assert local_usage._opencode_db_gate(db, "") == (False, False)
        rows, note = local_usage.LocalUsageCollector(home, (), now_fn=lambda: NOW).scan()
        assert rows == []
        assert opened["n"] == 0
        assert note is not None and "okunamadı" in note
    finally:
        if os.path.lexists(share):
            os.rmdir(share)


# --- migration ve servis ---

def test_migration_0015_tablo_ve_kisitlar(tmp_path: Path):
    db = Database(tmp_path / "m.db", MIGRATIONS_DIR)
    c = db._conn
    c.execute("INSERT INTO local_usage_samples(ts, provider, window, pct, certainty) VALUES (1,'claude','5h',50,'measured')")
    for bad in ("(1,'claude','5h',101,'measured')", "(1,'claude','5h',-1,'measured')",
                "(1,'claude','1h',5,'measured')", "(1,'codex','5h',5,'gercek')",
                "(1,'claude','5h',5,'measured',-1)"):
        cols = "ts, provider, window, pct, certainty" + (", cost_usd" if bad.count(",") == 5 else "")
        with pytest.raises(sqlite3.IntegrityError):
            c.execute(f"INSERT INTO local_usage_samples({cols}) VALUES {bad}")
    db.close()


def test_protokol_modeli_sinirlari_ve_komut():
    ok = p.LocalUsage(provider="claude", window="5h", pct=12.5, cost_usd=1.0, tokens_in=10, tokens_out=2)
    assert ok.certainty == "measured" and ok.cost_certainty == "estimated"
    for bad in ({"pct": 101}, {"pct": -1}, {"cost_usd": -1}, {"provider": "baska"}, {"window": "1h"}):
        with pytest.raises(ValueError):
            p.LocalUsage(**{"provider": "claude", "window": "5h", **bad})
    assert "quota.local" in p.COMMANDS and "quota.local" in auth.READ_COMMANDS


def _mkdirs_and_secret(home: Path, root: Path, at: int = NOW) -> Path:
    write_prices(root)
    return write_jsonl(home / ".claude" / "projects" / "p" / "s.jsonl", [
        claude_line(at - H, rid="r1", tin=1000, cache_read=0, cache_create=0, tout=200,
                    text="COK-GIZLI-PROMPT-METNI")], at=at)


def test_quota_service_tarama_kalici_ve_gorunum(home: Path, tmp_path: Path, caplog):
    root = tmp_path / "root"
    f = _mkdirs_and_secret(home, root)
    db = Database(tmp_path / "m.db", MIGRATIONS_DIR)
    clock = {"now": NOW}
    cfg = SimpleNamespace(accounts=(), quota_pool_file=None, root=root, vault_root=tmp_path / "vault")
    hub = SimpleNamespace(publish=lambda *a: None)
    svc = quota.QuotaService(db, hub, cfg, home, now_fn=lambda: clock["now"])
    assert svc.view().local_usage == [] and svc.view().local_usage_note is None
    with caplog.at_level(logging.DEBUG):
        res = svc.refresh_local()
    assert [(r.provider, r.window) for r in res.local_usage] == [("claude", "5h"), ("claude", "7d"), ("claude", "30d")]
    assert res.scanned_at == NOW
    v = svc.view()
    assert v.local_usage == res.local_usage and v.local_usage_note is None
    stored = db.with_conn(lambda c: c.execute(
        "SELECT provider, window, tokens_in, tokens_out, certainty, cost_certainty FROM local_usage_samples "
        "ORDER BY id").fetchall())
    assert len(stored) == 3 and stored[0] == ("claude", "5h", 1000, 200, "measured", "estimated")
    assert "COK-GIZLI-PROMPT-METNI" not in caplog.text
    # 5 sn içindeki ikinci istek tarama yapmaz, önbelleği döner
    append_jsonl(f, [claude_line(NOW - H + 1000, rid="r2", tin=9, cache_read=0, cache_create=0, tout=1)])
    assert svc.refresh_local().local_usage == res.local_usage
    clock["now"] = NOW + 6000
    res2 = svc.refresh_local()
    assert by_key(res2.local_usage)[("claude", "5h")].tokens_in == 1009
    # yeni servis açılışta DB'den son örnekleri geri yükler
    svc2 = quota.QuotaService(db, hub, cfg, home, now_fn=lambda: clock["now"])
    k = by_key(svc2.view().local_usage)
    assert k[("claude", "5h")].tokens_in == 1009 and k[("claude", "5h")].cost_usd is not None
    db.close()


def test_quota_service_bos_tarama_eski_ornekleri_temizler(home: Path, tmp_path: Path):
    root = tmp_path / "root"
    f = _mkdirs_and_secret(home, root)
    db = Database(tmp_path / "m.db", MIGRATIONS_DIR)
    clock = {"now": NOW}
    cfg = SimpleNamespace(accounts=(), quota_pool_file=None, root=root)
    svc = quota.QuotaService(db, SimpleNamespace(publish=lambda *a: None), cfg, home, now_fn=lambda: clock["now"])
    assert svc.refresh_local().local_usage
    f.unlink()
    clock["now"] = NOW + 10_000
    res = svc.refresh_local()
    assert res.local_usage == [] and res.local_usage_note is not None
    assert db.with_conn(lambda c: c.execute("SELECT COUNT(*) FROM local_usage_samples").fetchone()[0]) == 0
    db.close()


def test_quota_local_komutu_kayitli_ve_yayinliyor(home: Path, tmp_path: Path):
    root = tmp_path / "root"
    _mkdirs_and_secret(home, root, at=int(time.time() * 1000))
    db = Database(tmp_path / "m.db", MIGRATIONS_DIR)
    app = FastAPI()
    app.state.db = db
    app.state.config = SimpleNamespace(accounts=(), quota_pool_file=None, root=root)
    hub = ControlHub("tok", frozenset({"127.0.0.1:8770"}), "0.5.0")
    events: list[tuple[str, object]] = []
    hub.publish = lambda event, data: events.append((event, data))  # type: ignore[method-assign]
    svc = quota.setup(app, hub, "tok", home)
    assert "quota.local" in hub.handlers
    res = asyncio.run(hub.handlers["quota.local"](p.QuotaLocalParams(refresh=True)))
    assert isinstance(res, p.QuotaLocalResult) and res.local_usage
    assert svc.view().local_usage == res.local_usage
    assert any(e == "quota.updated" for e, _ in events)
    cached = asyncio.run(hub.handlers["quota.local"](p.QuotaLocalParams(refresh=False)))
    assert cached.local_usage == res.local_usage
    db.close()


def test_yarim_yazilmis_satir_sonraki_taramada_bir_kez_sayilir(tmp_path):
    """Tarama satırın ortasına denk gelince ofset geri alınıp aynı baytlar iki kez ekleniyordu; satır bozulup
    hiç sayılmıyordu (kullanım eksik görünüyordu)."""
    from masa_daemon.local_usage import LocalUsageCollector, _JsonlState

    f = tmp_path / "a.jsonl"
    satir = json.dumps({"type": "assistant", "timestamp": "2026-12-19T10:00:00Z", "requestId": "r1",
                        "message": {"id": "m", "model": "x", "usage": {"input_tokens": 100, "output_tokens": 50}}})
    now = 1797674400000 + 60000
    c = LocalUsageCollector(home=tmp_path, now_fn=lambda: now)
    st = _JsonlState(provider="claude")
    f.write_bytes(satir[:30].encode())
    c._scan_jsonl(f, st, now, now - 30 * 86400000)
    assert st.events == []
    with open(f, "ab") as h:
        h.write((satir[30:] + "\n").encode())
    os.utime(f, (time.time() + 5, time.time() + 5))
    c._scan_jsonl(f, st, now, now - 30 * 86400000)
    assert len(st.events) == 1 and st.pending == b""


def test_onbellekten_okunan_giris_tam_fiyattan_sayilmaz():
    """Codex: önbellek girişin içindedir (ayrıca eklenmez); son tur alanı yoksa birikimli toplamın farkı alınır."""
    def olay(ts, **info):
        return json.dumps({"type": "event_msg", "timestamp": iso(ts), "payload": {"type": "token_count", "info": info}})

    par = local_usage.CodexParser()
    ev = par.line(olay(NOW - 3000, last_token_usage={"input_tokens": 1000, "cached_input_tokens": 900, "output_tokens": 5},
                       total_token_usage={"input_tokens": 1000, "cached_input_tokens": 900, "output_tokens": 5}))
    assert (ev.tokens_in, ev.billed_in) == (1000, pytest.approx(100 + 90))
    ev = par.line(olay(NOW - 2000, total_token_usage={"input_tokens": 3000, "cached_input_tokens": 2700, "output_tokens": 9}))
    assert (ev.tokens_in, ev.billed_in) == (2000, pytest.approx(200 + 180))
    ev = par.line(olay(NOW - 1000, last_token_usage={"input_tokens": 10, "cached_input_tokens": 99, "output_tokens": 1}))
    assert ev.billed_in == pytest.approx(1)  # tutarsız kayıt eksiye düşmez
    oc = local_usage.parse_opencode_data(oc_data(NOW, tin=10, cache_read=90, cache_write=10), NOW)
    assert (oc.tokens_in, oc.billed_in) == (110, pytest.approx(10 + 9 + 12.5))
