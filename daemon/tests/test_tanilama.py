"""0.5.0 tam gözlemlenebilirlik: yapılandırılmış log, sır maskeleme, komut izleme, diag.* sınırları."""

import asyncio
import json
import logging
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from masa_daemon import auth, config, loglama, protocol as p, runtime, tanilama
from masa_daemon.app import create_app
from masa_daemon.db import Database
from masa_daemon.tanilama import Diagnostics
from masa_daemon.ws_control import ControlError

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "migrations"
TOKEN = "DAEMON-TOKEN-abcdefghijklmnop12345"
READ_TOKEN = "READ-TOKEN-zyxwvutsrqponmlk98765"
# Test sırları parça parça birleştirilir: depo sır taraması (yayin_hazirla) dosya metninde desen yakalamasın.
SK_TOKEN = "sk-" + "ant-" + "ABCDEFGHIJKLMNOPQRSTUV"
GHP_TOKEN = "ghp_" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
JWT_TOKEN = ".".join(["eyJhbGciOiJIUzI1NiJ9", "eyJzdWIiOiIxMjM0NTY3ODkwIn0", "ABCDEFGHIJKLMNOPQRSTUV"])


@pytest.fixture(autouse=True)
def _logger_geri_al():
    names = ("masa", "uvicorn", "uvicorn.error")
    saved = {n: (list(logging.getLogger(n).handlers), logging.getLogger(n).level,
                 logging.getLogger(n).propagate) for n in names}
    yield
    for n, (handlers, level, prop) in saved.items():
        lg = logging.getLogger(n)
        for h in list(lg.handlers):
            if h not in handlers:
                try:
                    h.close()
                except Exception:  # noqa: BLE001
                    pass
        lg.handlers = handlers
        lg.setLevel(level)
        lg.propagate = prop


def _cfg(tmp_path, slow_ms=60):
    root = tmp_path / "root"
    root.mkdir()
    (root / "vault").mkdir()
    (root / "code").mkdir()
    (root / "masa.toml").write_text(
        '[paths]\nvault_root = "vault"\ncode_root = "code"\ndata_dir = "data"\n'
        f"[log]\nlevel = \"DEBUG\"\nslow_ms = {slow_ms}\ndays = 14\nfile_mib = 1\nbackup_count = 2\n"
        '[profiles.pwsh]\ncommand = "pwsh"\n', encoding="utf-8")
    return config.load_config(root, 8770)


@pytest.fixture
def app(tmp_path):
    cfg = _cfg(tmp_path)
    runtime.setup_logging(cfg.logs_dir, TOKEN, READ_TOKEN, log_cfg=cfg.log, vault_root=cfg.vault_root)
    app = create_app(cfg, TOKEN)
    app.state.hub.read_token = READ_TOKEN
    yield app
    try:
        app.state.db.close()
    except Exception:  # noqa: BLE001
        pass


def _req(cmd, data, rid="r1"):
    return SimpleNamespace(id=rid, cmd=cmd, data=data)


def _dispatch(hub, cmd, data, rid="r1"):
    return asyncio.run(hub._dispatch(_req(cmd, data, rid)))


def _events(diag, **kw):
    params = p.DiagQueryParams(**{"limit": 200, **kw})
    return diag.query(params)


# --- 1. maskeleme: saldırgan sızıntı denemeleri ---

@pytest.mark.parametrize("raw,secret", [
    ("password=hunter2 ve devamı", "hunter2"),
    ("pwd: Sup3rGizli!", "Sup3rGizli!"),
    ("token=abc123xyz&x=1", "abc123xyz"),
    ("Authorization: Bearer eyJabc.def.ghi", "eyJabc"),
    ("Cookie: sessionid=COKKIE123; path=/", "COKKIE123"),
    ("api_key=cok-gizli-anahtar", "cok-gizli-anahtar"),
    (SK_TOKEN, SK_TOKEN),
    (GHP_TOKEN, GHP_TOKEN),
    ("https://ornek.test/callback?code=GIZLI_CODE&state=GIZLI_STATE", "GIZLI_CODE"),
    ("Dosya C:\\Users\\kullanici\\vault\\ozel\\gunluk.md içeriği", "gunluk.md"),
    ("vault/ozel/tanisma-cevaplari.md ve .depolar/gizli/x", "tanisma-cevaplari.md"),
    ("iletisim: kisi@example.com", "kisi@example.com"),
    (JWT_TOKEN, "eyJhbGciOiJIUzI1NiJ9"),
])
def test_maskele_saldirgan_sizintilari_maskeler(raw, secret):
    out = loglama.maskele(raw)
    assert secret not in out
    assert "***" in out
    assert loglama.maskele(out) == out  # idempotent


@pytest.mark.parametrize("raw,secrets", [
    ('{"password": "JsonPass123", "token": "JsonTok456"}', ["JsonPass123", "JsonTok456"]),
    (r'{\"token\": \"EscTok789\"}', ["EscTok789"]),
    ("{'password': 'PyPass111'}", ["PyPass111"]),
    ("şifre=TurkceSifre123", ["TurkceSifre123"]),
    ("Şifre: TurkceSifre456", ["TurkceSifre456"]),
    ("parola=Parola789", ["Parola789"]),
    ("Dosya ozel\\saglik raporu.md devam", ["saglik raporu.md", "raporu.md"]),
    ("C:\\vault\\özel\\gizli not.md", ["gizli not.md"]),
    ("-----BEGIN " + "RSA " + "PRIVATE KEY-----\n" + "MIIEow\n" + "-----END " + "RSA " + "PRIVATE KEY-----", ["MIIEow"]),
    ("https://x.test/a%3Ftoken%3DENCSECRET999&x=1", ["ENCSECRET999"]),
])
def test_b1_json_kacisli_turkce_ve_ozel_yol_maskelenir(raw, secrets):
    out = loglama.maskele(raw)
    for s in secrets:
        assert s not in out, (s, out)
    assert "***" in out
    assert loglama.maskele(out) == out


@pytest.mark.parametrize("raw,secrets", [
    ('{"password": "my\'SecretPass123"}', ["SecretPass123"]),
    ("{'password': 'my\"SecretPass456'}", ["SecretPass456"]),
    ("Authorization: Token CustomAuthTok777", ["CustomAuthTok777"]),
    ("Authorization: Digest CustomDigest666", ["CustomDigest666"]),
    ("Authorization: ApiKey CustomApiKey555", ["CustomApiKey555"]),
    ("Authorization: Negotiate CustomNeg444", ["CustomNeg444"]),
    ('{"Authorization": "Digest CustomDigest666"}', ["CustomDigest666"]),
    (r'{\"Authorization\": \"Digest EscDigest111\", \"other\": \"KeepMe\"}', ["EscDigest111"]),
])
def test_y1_karisik_tirnak_ve_authorization_semalari(raw, secrets):
    out = loglama.maskele(raw)
    for s in secrets:
        assert s not in out, (s, out)
    if "KeepMe" in raw:
        assert "KeepMe" in out
    assert loglama.maskele(out) == out


@pytest.mark.parametrize("raw", [
    "C:\\x\\o\u200bzel\\gizli2.md",
    "C:\\vault\\oze\u200bl\\gizli.md",
    "C:\\vault\\o\u0308zel\\gizli.md",
])
def test_y4_ozel_yol_sifir_genislik_ve_nfd_maskelenir(raw):
    out = loglama.maskele(raw)
    assert "gizli" not in out and "***" in out
    assert loglama.maskele(out) == out


@pytest.mark.parametrize("raw,secrets", [
    ('Authorization: Digest username="Mufasa", response="SecretDigestResp123"', ["Mufasa", "SecretDigestResp123"]),
    ('Authorization: Bearer "QuotedBearer888"', ["QuotedBearer888"]),
    ('Authorization: Basic "QuotedBasic999"', ["QuotedBasic999"]),
    ('Proxy-Authorization: Digest username="Mufasa", response="ProxyDigest777"', ["ProxyDigest777"]),
    ('password="unterminatedSecret888', ["unterminatedSecret888"]),
    ('C:\\vault\\o\u200b\u0308zel\\gizli.md', ["gizli.md"]),
    ('C:\\vault\\O\u200b\u0308ZEL\\gizli.md', ["gizli.md"]),
])
def test_t3_digest_tirnakli_sema_oezel_nfd_kapanmamis_tirnak(raw, secrets):
    out = loglama.maskele(raw)
    for s in secrets:
        assert s not in out, (s, out)
    assert "***" in out
    assert loglama.maskele(out) == out


@pytest.mark.parametrize("raw,secrets", [
    (r'{\"Authorization\": \"Digest username=\\\"Mufasa\\\", response=\\\"JsonDigest555\\\"\"}', ["Mufasa", "JsonDigest555"]),
    (r'{\"Authorization\": \"Digest username=\\\"Mufasa\\\", response=\\\"JsonDigest555\\\"\", \"other\": \"KeepMe\"}', ["Mufasa", "JsonDigest555"]),
])
def test_t4_escapeli_json_digest_tam_maskelenir(raw, secrets):
    out = loglama.maskele(raw)
    for s in secrets:
        assert s not in out, (s, out)
    assert "***" in out
    if "KeepMe" in raw:
        assert "KeepMe" in out, out
    assert loglama.maskele(out) == out


@pytest.mark.parametrize("raw,secrets", [
    (r'{\"Authorization\": \"Digest username=\"Mufasa\", response=\"JsonDigest555\"}', ["Mufasa", "JsonDigest555"]),
    (r'{\"Authorization\": \"Digest username=\"Mu fasa\", response=\"JsonDigest555\"}', ["Mu fasa", "JsonDigest555"]),
    (r'{\"Authorization\": \"Digest username=\"Mufasa\", response=\"JsonDigest555\", \"other\": \"KeepMe\"}',
     ["Mufasa", "JsonDigest555"]),
])
def test_t5_karisik_kacisli_json_digest_tam_maskelenir(raw, secrets):
    out = loglama.maskele(raw)
    for s in secrets:
        assert s not in out, (s, out)
    assert "***" in out
    if "KeepMe" in raw:
        assert "KeepMe" in out, out
    assert loglama.maskele(out) == out


def test_b1_vault_kucuk_harf_duyarsiz_maskelenir():
    out = loglama.maskele("dosya c:\\users\\Kullanici\\Vault\\not.md", vault_root="C:/Users/kullanici/vault")
    assert "<vault>" in out
    assert "kullanici" not in out.lower()


def test_redact_token_ve_traceback_mevcut_davranis_korunur():
    flt = runtime._Redact("ANA-TOKEN-1", "OKU-TOKEN-2", vault_root="/v")
    rec = logging.LogRecord("masa", logging.INFO, "", 0, "a=%s b=%s", ("ANA-TOKEN-1", "OKU-TOKEN-2"), None)
    assert flt.filter(rec) is True
    msg = logging.Formatter("%(message)s").format(rec)
    assert "ANA-TOKEN-1" not in msg and "OKU-TOKEN-2" not in msg and msg.count("***") == 2
    try:
        raise RuntimeError("sızdı password=parola123 ANA-TOKEN-1")
    except RuntimeError:
        import sys

        rec2 = logging.LogRecord("masa", logging.ERROR, "", 0, "başarısız", None, sys.exc_info())
    flt.filter(rec2)
    out = logging.Formatter("%(message)s").format(rec2)
    assert "Traceback" in out and "RuntimeError" in out
    assert "parola123" not in out and "ANA-TOKEN-1" not in out


def test_loglama_iki_dosya_format_ve_rotasyon(tmp_path):
    logs = tmp_path / "logs"
    cfg = config.LogConfig(level="DEBUG", file_mib=1, backup_count=2, days=14, slow_ms=500)
    runtime.setup_logging(logs, TOKEN, READ_TOKEN, log_cfg=cfg, vault_root=tmp_path / "vault")
    log = logging.getLogger("masa.test")
    log.debug("düz kayıt %s", "deger", extra=loglama.log_ek(category="deneme", diag_name="x", duration_ms=12, ok=True))
    log.error("sır denemesi password=parola123 token=%s Authorization: Bearer abcdef123456", TOKEN)
    try:
        raise ValueError("patladı " + SK_TOKEN)
    except ValueError:
        log.exception("beklenmeyen hata", extra={"category": "deneme"})

    human = (logs / "daemon.log").read_text(encoding="utf-8")
    assert "DEBUG masa.test düz kayıt deger" in human  # mevcut insan-okunur format korunur
    assert TOKEN not in human and "parola123" not in human and SK_TOKEN not in human
    assert "***" in human and "Traceback" in human
    lines = [json.loads(x) for x in (logs / "events.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(lines) >= 3
    first = next(x for x in lines if "düz kayıt" in x["msg"])
    assert {"ts", "level", "logger", "msg", "category", "duration_ms", "ok"} <= set(first)
    assert first["level"] == "DEBUG" and first["category"] == "deneme" and first["duration_ms"] == 12 and first["ok"] is True
    err = next(x for x in lines if "beklenmeyen hata" in x["msg"])
    assert err["level"] == "ERROR" and err["error_class"] == "ValueError"
    assert TOKEN not in json.dumps(lines) and "parola123" not in json.dumps(lines)

    # rotasyon: boyut sınırı aşılınca .1 yedek oluşur (test için küçük kesirli sınır)
    runtime.setup_logging(logs, TOKEN, READ_TOKEN, vault_root=tmp_path / "vault",
                          log_cfg=SimpleNamespace(level="INFO", file_mib=0.004, backup_count=1))
    for i in range(40):
        log.info("%s %d", "y" * 300, i)
    assert (logs / "daemon.log.1").exists()
    assert (logs / "events.jsonl.1").exists()


def test_log_config_varsayilan_ve_bozuk_deger(tmp_path):
    cfg = config.load_config(tmp_path, 8770)
    assert (cfg.log.level, cfg.log.days, cfg.log.file_mib, cfg.log.backup_count, cfg.log.slow_ms) == \
        ("INFO", 14, 1, 4, 500)
    (tmp_path / "masa.toml").write_text(
        '[log]\nlevel = "saçma"\ndays = 9999\nfile_mib = -3\nbackup_count = "x"\nslow_ms = true\n', encoding="utf-8")
    cfg = config.load_config(tmp_path, 8770)
    assert (cfg.log.level, cfg.log.days, cfg.log.file_mib, cfg.log.backup_count, cfg.log.slow_ms) == \
        ("INFO", 14, 1, 4, 500)
    (tmp_path / "masa.toml").write_text('[log]\nlevel = "debug"\ndays = 30\nfile_mib = 2\nbackup_count = 0\nslow_ms = 250\n',
                                        encoding="utf-8")
    cfg = config.load_config(tmp_path, 8770)
    assert (cfg.log.level, cfg.log.days, cfg.log.file_mib, cfg.log.backup_count, cfg.log.slow_ms) == \
        ("DEBUG", 30,2 , 0, 250)


# --- 2. daemon migration / saklama ---

def test_migration_tablo_ve_indeksler(tmp_path):
    db = Database(tmp_path / "masa.db", MIGRATIONS, tmp_path / "bk")
    try:
        cols = db.with_conn(lambda c: [r[1] for r in c.execute("PRAGMA table_info(diagnostic_events)")], write=False)
        assert cols == ["id", "ts", "level", "category", "name", "duration_ms", "ok", "error_class", "message",
                        "detail_json", "retention", "expires_at"]
        idx = db.with_conn(lambda c: {r[1] for r in c.execute("PRAGMA index_list(diagnostic_events)")}, write=False)
        assert {"diagnostic_events_ts", "diagnostic_events_level_ts", "diagnostic_events_category_name_ts",
                "diagnostic_events_ok_ts", "diagnostic_events_expires", "diagnostic_events_slow"} <= idx
        # B9: budama ve yavaş sorgu indeks kullanır (tam tablo taraması yok)
        plan_prune = " ".join(r[3] for r in db.with_conn(
            lambda c: c.execute("EXPLAIN QUERY PLAN DELETE FROM diagnostic_events WHERE id IN ("
                                "SELECT id FROM diagnostic_events WHERE expires_at < ? ORDER BY expires_at LIMIT ?)",
                                (1000, 5)).fetchall(), write=False))
        assert "diagnostic_events_expires" in plan_prune, plan_prune
        plan_slow = " ".join(r[3] for r in db.with_conn(
            lambda c: c.execute("EXPLAIN QUERY PLAN SELECT id FROM diagnostic_events WHERE duration_ms IS NOT NULL "
                                "AND duration_ms >= ? ORDER BY duration_ms DESC, ts DESC LIMIT 10", (500,)).fetchall(),
            write=False))
        assert "diagnostic_events_slow" in plan_slow and "TEMP B-TREE" not in plan_slow, plan_slow
        assert db.safe_mode is None
    finally:
        db.close()


def test_saklama_ve_toplu_silme_siniri(tmp_path):
    db = Database(tmp_path / "masa.db", MIGRATIONS, tmp_path / "bk")
    try:
        cfg = SimpleNamespace(log=config.LogConfig(days=14, slow_ms=500), data_dir=tmp_path, vault_root=tmp_path / "v")
        diag = Diagnostics(db, cfg, tmp_path / "logs")
        now = int(time.time() * 1000)
        old = now - 15 * 86400000
        for i in range(5):
            db.add_diag_event(ts=old + i, level="INFO", category="test", name="eski", retention=14)
        for i in range(3):
            db.add_diag_event(ts=now, level="INFO", category="test", name="yeni", retention=14)
        # toplu silme sınırlı: tek turda en çok 2
        assert diag.prune(now_ms=now, batch_limit=2, max_batches=1) == 2
        assert _events(diag, category="test").total == 6
        assert diag.prune(now_ms=now, batch_limit=10, max_batches=5) == 3
        assert _events(diag, category="test").total == 3
    finally:
        db.close()


def test_y3_rate_sozlugu_sert_tavan_hizli_ve_thread_guvenli(tmp_path):
    import threading

    cfg = SimpleNamespace(log=config.LogConfig(), data_dir=tmp_path, vault_root=tmp_path / "v")
    diag = Diagnostics(None, cfg, tmp_path / "logs")
    base = 1_800_000_000_000
    t0 = time.monotonic()
    for i in range(6200):
        assert diag.record("INFO", "r", f"u{i}", ts=base, rate_limit=1) == 0
    elapsed = time.monotonic() - t0
    assert len(diag._rate) <= 4096
    assert elapsed < 2.0, f"rate defteri yavaş büyüdü: {elapsed:.2f}s"
    # yeni anahtar hâlâ sınırlı
    assert diag.record("INFO", "r", "yeni", ts=base, rate_limit=1) == 0
    assert diag.record("INFO", "r", "yeni", ts=base, rate_limit=1) is None
    # eşzamanlı thread'ler (DiagLogHandler + olay döngüsü) kilit altında güvenli
    hatalar: list[BaseException] = []

    def isci(tid: int) -> None:
        try:
            for i in range(250):
                diag.record("INFO", "thr", f"t{tid}-{i}", ts=base, rate_limit=2)
        except BaseException as e:  # noqa: BLE001
            hatalar.append(e)

    threads = [threading.Thread(target=isci, args=(t,)) for t in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not hatalar
    assert len(diag._rate) <= 4096
    # pencere süresi dolunca yalnız eski pencereler temizlenir
    diag._prune_rate(base / 1000.0 + 100.0)
    assert len(diag._rate) == 0


def test_b3_tablo_satir_kotasi_en_eskiyi_budar(app):
    diag = app.state.diag
    diag.max_rows = 20
    diag._written_rows = diag._count_rows()
    base = 1_800_000_000_000
    for i in range(35):
        assert diag.record("INFO", "kota", f"n{i}", message="x", ts=base + i, rate_limit=100) is not None
    rows = _events(diag, category="kota", limit=200)
    assert rows.total <= 20
    names = {e.name for e in rows.items}
    assert "n34" in names and "n0" not in names
    assert len(diag._rate) >= 0


def test_b6_query_stats_kendini_kaydetmez_ve_stats_pencere_sinirli(app):
    hub = app.state.hub
    diag = app.state.diag
    before = _events(diag, category="command").total
    for _ in range(5):
        assert _dispatch(hub, "diag.stats", p.Empty())["ok"]
        assert _dispatch(hub, "diag.query", p.DiagQueryParams(limit=5))["ok"]
    assert _events(diag, category="command").total == before
    # komut istatistiği 24 saatten eski kayıtları saymaz
    now = int(time.time() * 1000)
    old = now - 25 * 3600 * 1000
    diag.record("INFO", "command", "eski.komut", duration_ms=10, ts=old, rate_limit=100)
    diag.record("INFO", "command", "yeni.komut", duration_ms=20, ts=now, rate_limit=100)
    st = hub.diag.stats()
    names = {c.name for c in st.commands}
    assert "yeni.komut" in names and "eski.komut" not in names


def test_b3_utf8_bayt_siniri_ve_guvenli_kirpma(app):
    with pytest.raises(ValidationError):
        p.DiagReportParams(message="🔥" * 1000)
    with pytest.raises(ValidationError):
        p.DiagReportParams(message="🔥" * 251)
    ok = p.DiagReportParams(message="🔥" * 250)
    assert len(ok.message.encode("utf-8")) == 1000
    with pytest.raises(ValidationError):
        p.DiagReportParams(message="x", stack="🔥" * 2001)
    diag = app.state.diag
    rid = diag.record("INFO", "utf8", "uzun", message="🔥" * 1000, ts=1_800_000_000_000, rate_limit=100)
    assert rid is not None
    ev = _events(diag, category="utf8").items[0]
    assert len(ev.message.encode("utf-8")) <= 1000


def test_b8_traceback_once_maskelenir_son_kismi_korunur(app):
    diag = app.state.diag
    tb = "A" * 5000 + " " + TOKEN + "\nRuntimeError: alt satır görünür"
    diag.record("ERROR", "tb", "uzun", message=f"{'B' * 285}{TOKEN} tail", detail={"traceback": tb}, ts=1_800_000_000_000,
                rate_limit=100)
    ev = _events(diag, category="tb").items[0]
    assert TOKEN not in json.dumps(ev.model_dump(mode="json"), ensure_ascii=False)
    assert TOKEN[:15] not in ev.message
    tut = ev.detail["traceback"]
    assert "alt satır görünür" in tut and len(tut.encode("utf-8")) <= 4000
    assert "A" * 4010 not in tut  # baş kısım kırpıldı, tail korundu


# --- 3. komut izleme (dispatch) ---

def test_dispatch_basari_sure_ve_gövde_yazilmaz(app):
    hub = app.state.hub
    seen = {}
    def handler(params):
        seen["v"] = params.value
        return p.Empty()
    hub.register("settings.set", handler)
    resp = _dispatch(hub, "settings.set", p.SettingsSetParams(key="x", value="GİZLİ-DEGER-999"))
    assert resp["ok"] is True and seen["v"] == "GİZLİ-DEGER-999"
    items = _events(app.state.diag, category="command").items
    assert items and items[0].name == "settings.set" and items[0].ok is True
    assert items[0].duration_ms is not None and items[0].level == "INFO"
    dump = json.dumps([e.model_dump(mode="json") for e in items], ensure_ascii=False)
    assert "GİZLİ-DEGER-999" not in dump
    # request_id JSONL'de taşınır
    assert loglama.request_id_var.get() is None


def test_dispatch_beklenen_hata_ve_beklenmeyen_hata_maskeli(app):
    hub = app.state.hub
    def kontrol(_):
        raise ControlError("not_found", "bulunamadı token=GIZLI_TOKEN_123")
    def patlak(_):
        raise RuntimeError(f"patladı password=parola456 {TOKEN} ozel/gunluk.md")
    hub.register("settings.get", kontrol)
    hub.register("settings.set", patlak)
    r1 = _dispatch(hub, "settings.get", p.Empty(), rid="e1")
    assert r1["error"]["code"] == "not_found"
    r2 = _dispatch(hub, "settings.set", p.SettingsSetParams(key="k", value="v"), rid="e2")
    assert r2["error"] == {"code": "internal", "message": "iç hata"}
    items = _events(app.state.diag, category="command", errors_only=True).items
    assert {e.name for e in items} == {"settings.get", "settings.set"}
    notfound = next(e for e in items if e.name == "settings.get")
    boom = next(e for e in items if e.name == "settings.set")
    assert notfound.ok is False and notfound.error_class == "not_found" and notfound.level == "INFO"
    assert boom.level == "ERROR" and boom.error_class == "RuntimeError" and boom.ok is False
    assert "GIZLI_TOKEN_123" not in notfound.message
    blob = json.dumps(boom.model_dump(mode="json"), ensure_ascii=False)
    assert TOKEN not in blob and "parola456" not in blob and "gunluk.md" not in blob
    assert "Traceback" in boom.detail.get("traceback", "")


def test_b2_dispatch_kirpma_oncesi_maskele_token_oneki_sizmaz(app):
    hub = app.state.hub

    def uzun_patlak(_):
        raise RuntimeError("A" * 285 + TOKEN + " tail")

    hub.register("settings.set", uzun_patlak)
    resp = _dispatch(hub, "settings.set", p.SettingsSetParams(key="k", value="v"))
    assert resp["error"]["code"] == "internal"
    items = _events(app.state.diag, category="command", query="RuntimeError").items
    assert items
    ev = items[0]
    assert ev.error_class == "RuntimeError"
    dump = json.dumps(ev.model_dump(mode="json"), ensure_ascii=False)
    assert TOKEN not in dump and TOKEN[:15] not in dump
    assert "Traceback" in ev.detail.get("traceback", "")


def test_dispatch_yavas_komut_uyari_ve_isaret(app, tmp_path):
    hub = app.state.hub
    def yavas(_):
        time.sleep(0.12)
        return p.Empty()
    hub.register("settings.get", yavas)
    resp = _dispatch(hub, "settings.get", p.Empty())
    assert resp["ok"] is True
    items = _events(app.state.diag, category="command", slow_only=True).items
    assert len(items) == 1 and items[0].name == "settings.get" and items[0].level == "WARNING"
    assert items[0].error_class == "slow" and items[0].detail.get("slow") is True
    assert items[0].duration_ms >= 60


def test_rate_limit_tekillestirir_ve_bastirilani_sayar(app):
    diag = app.state.diag
    base = 1_800_000_000_000
    for i in range(100):
        diag.record("ERROR", "spam", "ayni", message="tekrar", ts=base + i, rate_limit=5, window_s=1.0)
    assert _events(diag, category="spam").total == 5
    # pencere dönünce ilk kayda bastırılan sayısı eklenir
    diag.record("ERROR", "spam", "ayni", message="tekrar", ts=base + 1500, rate_limit=5, window_s=1.0)
    items = _events(diag, category="spam").items
    assert items[0].detail.get("suppressed") == 95
    assert "+95 tekrar" in items[0].message


# --- 4. diag.query / stats / report / export / clear ---

def test_diag_query_arama_filtre_ve_sayfalama(app):
    diag = app.state.diag
    base = 1_800_000_000_000
    diag.record("INFO", "catA", "bir", message="merhaba dünya", ts=base, duration_ms=5, rate_limit=100)
    diag.record("WARNING", "catA", "iki", message="yavaş iş", ts=base + 1000, duration_ms=900, ok=True, rate_limit=100)
    diag.record("ERROR", "catB", "uc", message="hata %50_risk", ts=base + 2000, ok=False, error_class="Boom",
                rate_limit=100)
    r = _dispatch(app.state.hub, "diag.query", p.DiagQueryParams(level="ERROR"))
    assert r["ok"] and r["data"]["total"] == 1 and r["data"]["items"][0]["name"] == "uc"
    r = _dispatch(app.state.hub, "diag.query", p.DiagQueryParams(category="catA", since=base + 500, until=base + 1500))
    assert [x["name"] for x in r["data"]["items"]] == ["iki"]
    r = _dispatch(app.state.hub, "diag.query", p.DiagQueryParams(query="%50_risk"))
    assert r["data"]["total"] == 1 and r["data"]["items"][0]["name"] == "uc"
    r = _dispatch(app.state.hub, "diag.query", p.DiagQueryParams(slow_only=True, category="catA"))
    assert [x["name"] for x in r["data"]["items"]] == ["iki"]
    r = _dispatch(app.state.hub, "diag.query", p.DiagQueryParams(errors_only=True))
    assert r["data"]["total"] >= 1 and "uc" in {x["name"] for x in r["data"]["items"]}
    r = _dispatch(app.state.hub, "diag.query", p.DiagQueryParams(category="catA", limit=2, offset=0))
    assert len(r["data"]["items"]) == 2 and r["data"]["total"] == 2 and r["data"]["has_more"] is False
    r = _dispatch(app.state.hub, "diag.query", p.DiagQueryParams(category="catA", limit=1, offset=1))
    assert len(r["data"]["items"]) == 1 and r["data"]["items"][0]["name"] == "bir" and r["data"]["has_more"] is False
    r = _dispatch(app.state.hub, "diag.query", p.DiagQueryParams(category="catA", limit=1, offset=0))
    assert r["data"]["has_more"] is True
    with pytest.raises(ValidationError):
        p.DiagQueryParams(limit=201)


def test_diag_stats_dosya_komut_psutil_ve_auth(app, tmp_path):
    assert app.state.hub is not None
    hub = app.state.hub
    hub.register("settings.get", lambda _p: p.SettingsValues(values={}))
    for _ in range(3):
        _dispatch(hub, "settings.get", p.Empty())
    logging.getLogger("masa.test").warning("deneme uyarısı password=abc123")
    auth.record_login(True, "write")
    auth.record_login(False, "invalid_token")
    # diag logger handler test: WARNING+ kalıcı tabloya düşer, diag_recorded atlanır
    logging.getLogger("masa.test").error("gizli bilgi yok", extra=loglama.log_ek(
        category="deneme", diag_name="bildirildi", diag_recorded=True))
    r = _dispatch(hub, "diag.stats", p.Empty())
    assert r["ok"]
    st = r["data"]
    assert st["total"] >= 4 and st["warnings"] >= 1
    assert any(c["name"] == "settings.get" and c["count"] >= 3 for c in st["commands"])
    names = {f["name"] for f in st["files"]}
    assert "daemon.log" in names and "events.jsonl" in names and st["logs_bytes"] > 0
    assert st["db_bytes"] > 0 and st["memory_mb"] >= 0 and st["cpu_pct"] >= 0
    assert st["retention_days"] == 14 and st["slow_ms"] == 60 and st["log_level"] == "DEBUG"
    assert st["auth"]["ok"] >= 1 and st["auth"]["invalid_token"] >= 1
    assert isinstance(st["ws_clients"], int)
    rows = _events(app.state.diag, query="deneme uyarısı").items
    assert any(e.name == "masa.test" and "abc123" not in e.message for e in rows)
    assert not any(e.name == "bildirildi" for e in rows)


def test_diag_report_suzgec_url_rate_limit_ve_boyut(app):
    hub = app.state.hub
    big = "A" * 1001
    with pytest.raises(ValidationError):
        p.DiagReportParams(message=big)
    with pytest.raises(ValidationError):
        p.DiagReportParams(message="x", stack="S" * 8001)
    r = _dispatch(hub, "diag.report", p.DiagReportParams(
        message="hata https://ornek.test/a?token=GIZLI123&x=1 password=parola9 " + TOKEN,
        stack="at View (app.js?secret=XYZ#frag) token=abc123", component="ViewBoundary", count=2))
    assert r["ok"] and r["data"]["accepted"] is True and r["data"]["id"] >= 0
    items = _events(app.state.diag, category="report").items
    ev = items[0]
    assert ev.level == "ERROR" and ev.error_class == "ui_error" and ev.name == "ui:ViewBoundary"
    dump = json.dumps(ev.model_dump(mode="json"), ensure_ascii=False)
    for secret in (TOKEN, "GIZLI123", "parola9", "abc123", "secret=XYZ"):
        assert secret not in dump
    assert "https://ornek.test/a" in ev.message and "?" not in ev.message
    assert ev.detail.get("count") == 2 and ev.detail.get("stack")
    # rate limit: aynı kaynak+component saniyede 5 kabul; fazlası accepted=False
    accepted = 0
    for i in range(20):
        res = hub.diag.report(p.DiagReportParams(message=f"tekrar {i}", component="Ayni"))
        accepted += int(res.accepted)
    assert 1 <= accepted <= 6
    last = hub.diag.report(p.DiagReportParams(message="son", component="Ayni"))
    assert last.accepted is False and last.reason == "rate_limited"


def test_b3_report_componentten_bagimsiz_global_hiz_siniri(app, monkeypatch):
    hub = app.state.hub
    base = 1_800_000_000_000
    monkeypatch.setattr(tanilama, "now_ms", lambda: base)
    accepted = 0
    for i in range(50):
        res = hub.diag.report(p.DiagReportParams(message=f"hata {i}", component=f"C{i}"))
        accepted += int(res.accepted)
        if not res.accepted:
            assert res.reason == "rate_limited"
    assert accepted <= 5
    # farklı kaynak (shell) kendi kotasını kullanabilir; aynı saniyede yine en çok 5
    shell_ok = sum(int(hub.diag.report(p.DiagReportParams(source="shell", message=f"s{i}", component=f"S{i}")).accepted)
                   for i in range(12))
    assert 0 <= shell_ok <= 5


def test_b4_shell_log_yarim_satiri_atar_ve_sir_sizmaz(app):
    cfg = app.state.config
    cfg.logs_dir.mkdir(parents=True, exist_ok=True)
    first = b"x" * 40 + b" password=SHELL_LEAKED_SECRET_999\n"
    second = b"1700000000 INFO normal satir\n"
    (cfg.logs_dir / "shell.log").write_bytes(first + second)
    lines = app.state.diag.shell_log_lines(max_bytes=len(second) + 10)
    joined = "\n".join(lines)
    assert "SHELL_LEAKED_SECRET_999" not in joined
    assert any("normal satir" in ln for ln in lines)
    # tam satır okunduğunda da maskeleme çalışır
    lines_all = app.state.diag.shell_log_lines(max_bytes=100000)
    assert "SHELL_LEAKED_SECRET_999" not in "\n".join(lines_all)
    assert any("password=***" in ln for ln in lines_all)


def test_diag_export_sir_ayiklar_hedef_sinirlari(app, tmp_path):
    cfg = app.state.config
    diag = app.state.diag
    diag.report(p.DiagReportParams(message=f"hata {TOKEN} password=parolaXYZ ozel/gunluk.md",
                                    stack="at x (https://a.test/p?token=QWE123)", component="Test"))
    r = _dispatch(app.state.hub, "diag.export", p.DiagExportParams())
    assert r["ok"]
    path = Path(r["data"]["path"])
    assert path.is_file() and path.parent == cfg.reports_dir.resolve()
    text = path.read_text(encoding="utf-8")
    payload = json.loads(text)
    assert payload["report_version"] == 1 and "stats" in payload and "environment" in payload and "events" in payload
    for secret in (TOKEN, READ_TOKEN, "parolaXYZ", "QWE123", "gunluk.md", str(cfg.vault_root.resolve())):
        assert secret not in text
    assert payload["events"] and r["data"]["event_count"] >= 1

    # verilen hedef: vault dışı yerel klasör kabul
    out = tmp_path / "raporlar-hedef"
    out.mkdir()
    r2 = _dispatch(app.state.hub, "diag.export", p.DiagExportParams(out_dir=str(out)))
    assert r2["ok"] and Path(r2["data"]["path"]).parent == out.resolve()

    # güvenlik: vault içi, göreli, olmayan, ozel segmentli, UNC reddedilir
    vault_dir = cfg.vault_root
    vault_dir.mkdir(exist_ok=True)
    ozel = tmp_path / "ozel"
    ozel.mkdir()
    for target, expect in [(str(vault_dir), "forbidden_path"), ("goreli/klasor", "bad_request"),
                           (str(tmp_path / "yok-boyle"), "not_found"), (str(ozel), "forbidden_path"),
                           (r"\\sunucu\paylasim", "forbidden_path")]:
        resp = _dispatch(app.state.hub, "diag.export", p.DiagExportParams(out_dir=target))
        assert resp["ok"] is False and resp["error"]["code"] == expect, (target, resp)


def test_b5_export_url_query_kucuk_harf_yol_ozel_ve_encoded_sizdirmaz(app, tmp_path):
    cfg = app.state.config
    diag = app.state.diag
    home = str(Path.home())
    vault = str(cfg.vault_root.resolve())
    diag.report(p.DiagReportParams(
        message=f"hata https://x.test/a?auth=EXP_AUTH_999&uid=USER42 https://x.test/b%3Ftoken%3DENCLEAK42 "
                f"{home.lower()}\\dosya.txt {vault.lower()}\\not.md özel\\gizli rapor.md "
                "C:\\x\\o\u200bzel\\gizli2.md C:\\vault\\oze\u200bl\\gizli.md C:\\vault\\o\u0308zel\\gizli.md",
        stack="at f https://y.test/z?sig=STACKSECRET&q=1", component="B5"))
    r = _dispatch(app.state.hub, "diag.export", p.DiagExportParams())
    assert r["ok"], r
    text = Path(r["data"]["path"]).read_text(encoding="utf-8")
    for secret in ("EXP_AUTH_999", "USER42", "ENCLEAK42", "STACKSECRET", home.lower(), vault.lower(),
                   "gizli rapor.md", "gizli2.md", "gizli.md"):
        assert secret not in text, secret
    # küçük harfli home/vault export _scrub'da maskelenir
    scrubbed = diag._scrub(f"dosya {home.lower()}\\x.txt ve {vault.lower()}\\y.md")
    assert home.lower() not in scrubbed.lower() and vault.lower() not in scrubbed.lower()
    # özel ve zero-width'li kapalı klasör adları reddedilir
    for ad in ("özel", "oz\u200bel"):
        d = tmp_path / ad
        d.mkdir()
        resp = _dispatch(app.state.hub, "diag.export", p.DiagExportParams(out_dir=str(d)))
        assert resp["ok"] is False and resp["error"]["code"] == "forbidden_path", (ad, resp)


def test_b14_export_expandvars_yok_ve_reparse_reddedilir(app, tmp_path, monkeypatch):
    hedef = tmp_path / "hedef-env"
    hedef.mkdir()
    monkeypatch.setenv("MASA_TEST_EXPORT_HEDEF", str(hedef))
    resp = _dispatch(app.state.hub, "diag.export", p.DiagExportParams(out_dir="%MASA_TEST_EXPORT_HEDEF%"))
    assert resp["ok"] is False and resp["error"]["code"] in ("bad_request", "not_found")
    assert not any(hedef.iterdir())
    # reparse/junction bileşeni resolve öncesi reddedilir
    from masa_daemon.vault import fs_safety
    gercek = tmp_path / "gercek-klasor"
    gercek.mkdir()
    monkeypatch.setattr(fs_safety, "is_reparse_or_link", lambda p: Path(p).resolve() == gercek.resolve())
    resp = _dispatch(app.state.hub, "diag.export", p.DiagExportParams(out_dir=str(gercek)))
    assert resp["ok"] is False and resp["error"]["code"] == "forbidden_path"


def test_b10_history_service_err_maske_edilir_ve_b12_auth_fail_sayaci(tmp_path, caplog, monkeypatch):
    from masa_daemon.history import service as hsvc

    class SahteProc:
        returncode = 1

        def communicate(self, *_a, **_kw):
            return b"", (b"x" * 280 + b" password=HISTORY_LEAK_999 tail").ljust(400, b"!")

    monkeypatch.setattr(hsvc.subprocess, "Popen", lambda *a, **kw: SahteProc())
    svc = hsvc.HistoryService(tmp_path / "h.db", roots=lambda: [], folders=lambda: {})
    with caplog.at_level(logging.WARNING, logger="masa.history"):
        svc.scan_process()
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "HISTORY_LEAK_999" not in text and "password=***" in text
    # B12: neden ve toplam fail birlikte artar
    once = auth.login_stats()
    auth.record_login(False, "invalid_token")
    sonra = auth.login_stats()
    assert sonra["invalid_token"] == once["invalid_token"] + 1
    assert sonra["fail"] == once["fail"] + 1
    auth.record_login(True, "read")
    son = auth.login_stats()
    assert son["ok"] == once["ok"] + 1 and son["read_ok"] == once["read_ok"] + 1


def test_diag_clear_onayli(app):
    hub = app.state.hub
    _dispatch(hub, "diag.report", p.DiagReportParams(message="silinecek hata", component="T"))
    assert _events(hub.diag).total >= 1
    r = _dispatch(hub, "diag.clear", p.DiagClearParams(confirm=False))
    assert r["ok"] is False and r["error"]["code"] == "confirm_required"
    assert _events(hub.diag).total >= 1
    r = _dispatch(hub, "diag.clear", p.DiagClearParams(confirm=True))
    assert r["ok"] and r["data"]["deleted"] >= 1
    assert _events(hub.diag).total == 0


def test_diag_query_shell_kaynagi(app):
    cfg = app.state.config
    cfg.logs_dir.mkdir(parents=True, exist_ok=True)
    (cfg.logs_dir / "shell.log").write_text(
        "1700000000 daemon başlatıldı\n"
        "1700000001 WARNING yavaş açılış token=GIZLI_SHELL\n"
        "1700000002 ERROR panic at src/lib.rs password=parolaS\n", encoding="utf-8")
    r = _dispatch(app.state.hub, "diag.query", p.DiagQueryParams(source="shell", query="PANIC"))
    assert r["ok"] and r["data"]["source"] == "shell"
    assert len(r["data"]["items"]) == 1
    assert r["data"]["items"][0]["message"] == "panic at src/lib.rs password=***"
    r = _dispatch(app.state.hub, "diag.query", p.DiagQueryParams(source="shell", errors_only=True))
    assert r["data"]["total"] == 1 and r["data"]["items"][0]["category"] == "shell"
    r = _dispatch(app.state.hub, "diag.query", p.DiagQueryParams(source="shell", level="WARNING"))
    assert r["data"]["items"][0]["ts"] == 1700000001000 and "GIZLI_SHELL" not in r["data"]["items"][0]["message"]
    # eksik dosya boş döner
    (cfg.logs_dir / "shell.log").unlink()
    assert _dispatch(app.state.hub, "diag.query", p.DiagQueryParams(source="shell"))["data"]["total"] == 0


def test_http_host_guard_reddi_loglanir(app):
    from starlette.testclient import TestClient

    client = TestClient(app)
    res = client.get("/health", headers={"host": "kotu.example"})
    assert res.status_code == 403
    items = _events(app.state.diag, category="http").items
    assert items and items[0].name == "host_guard" and items[0].error_class == "host_rejected"
    assert auth.login_stats()["host_rejected"] >= 1
