"""24.11 paket D: hava konumu seçimi (arama, kalıcı yazım, toplayıcı yenileme), genel tablo yazıcısı, havuz durumu."""

import asyncio
import threading
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

from masa_collectors import runner
from masa_collectors.panel import load_spec
from masa_daemon.panels import PanelService
from masa_daemon.quota import QuotaService
from masa_daemon.setup import localcfg

from test_f3_toplayici import _cfg, make_panel


def _toml(root: Path) -> dict:
    return tomllib.loads((root / "masa.local.toml").read_text("utf-8"))


# ---------------- kalıcı yazım ve toplayıcı yenileme ----------------

def test_eszamanli_secimler_kayipsiz_ve_gecerli_toml(tmp_path):
    cfg = _cfg(tmp_path, '[[accounts]]\nid = "a"\nlabel = "Ana"\ntool = "claude"\n')

    def one(i):
        localcfg.write_table(tmp_path, "panels.hava", {"location": f"Şehir {i}", "latitude": float(i), "longitude": 1.0})

    ths = [threading.Thread(target=one, args=(i,)) for i in range(12)]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    data = _toml(tmp_path)
    assert data["accounts"][0]["id"] == "a" and data["panels"]["hava"]["location"].startswith("Şehir ")
    assert not list(tmp_path.glob("masa.local.*.tmp"))
    assert cfg is not None


def test_dizi_tablosu_sonrasi_anahtar_yanlis_tabloya_sayilmaz(tmp_path):
    (tmp_path / "masa.local.toml").write_text(
        '[paths]\nvault_root = "C:/v"\n\n[[accounts]]\nid = "a"\nvault_root = "hesaba-ait"\n', "utf-8")
    localcfg.write_table(tmp_path, "paths", {"vault_root": "D:/yeni"}, prepend=True)
    data = _toml(tmp_path)
    assert data["paths"]["vault_root"] == "D:/yeni" and data["accounts"][0]["vault_root"] == "hesaba-ait"


def test_deger_kacisi_ve_denetim_karakteri(tmp_path):
    localcfg.write_table(tmp_path, "panels.hava", {"location": 'Tırnak " ve \\ ters'})
    assert _toml(tmp_path)["panels"]["hava"]["location"] == 'Tırnak " ve \\ ters'
    with pytest.raises(localcfg.LocalConfigError):
        localcfg.write_table(tmp_path, "panels.hava", {"location": "a\nb"})
    with pytest.raises(localcfg.LocalConfigError):
        localcfg.write_table(tmp_path, "panels.hava", {"latitude": float("inf")})


# ---------------- toplayıcı: yenileme ----------------

def test_yenileme_istenen_panel_taze_veri_olsa_da_hemen_kosar(tmp_path):
    panels, out = tmp_path / "panels", tmp_path / "out"
    out.mkdir()
    spec = load_spec(make_panel(panels, "hava", "", interval_s=600), panels)
    runner.atomic_write(out / "hava.json", {"panel": "hava", "generated_at": runner.now_ms(), "data": {}})
    assert runner.Scheduler(panels, out, {}, lambda: True)._first_delay(spec) > 500
    assert runner.Scheduler(panels, out, {}, lambda: True, refresh=frozenset({"hava"}))._first_delay(spec) == 0


def test_servis_yeniden_baslatma_sureci_oldurur_sayaci_sifirlar_ve_yenilemeyi_iletir(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    svc = PanelService(cfg, SimpleNamespace(publish=lambda *a: None), spawn=False)
    killed = []
    monkeypatch.setattr("masa_daemon.panels.kill_tree", lambda proc: killed.append(proc))
    proc = SimpleNamespace(poll=lambda: None)
    svc.proc, svc.restarts, svc._next_spawn = proc, 4, 1e12
    svc.restart({"hava", "../kötü"})
    assert killed == [proc] and svc.proc is None and svc.restarts == 0 and svc._next_spawn == 0.0
    assert svc._refresh == {"hava"}


def test_spawn_isi_yenileme_listesini_tasir_ve_bir_kez_kullanir(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    svc = PanelService(cfg, SimpleNamespace(publish=lambda *a: None), spawn=True)
    jobs = []

    class P:
        pid = 1

        def __init__(self, *a, **k):
            self.stdin = SimpleNamespace(write=lambda b: jobs.append(b), close=lambda: None)

    monkeypatch.setattr("masa_daemon.panels.subprocess.Popen", P)
    svc._refresh = {"hava"}
    svc._spawn()
    svc._spawn()
    import json
    assert json.loads(jobs[0])["refresh"] == ["hava"] and json.loads(jobs[1])["refresh"] == []


# ---------------- havuz durumu ----------------

def test_havuz_yapilandirma_bayragi(tmp_path):
    db = SimpleNamespace(with_conn=lambda fn, write=False: [])
    hub = SimpleNamespace(publish=lambda *a: None)
    off = QuotaService(db, hub, SimpleNamespace(accounts=(), quota_pool_file=None)).view()
    assert off.pool is None and off.pool_configured is False
    on = QuotaService(db, hub, SimpleNamespace(accounts=(), quota_pool_file=tmp_path / "yok.json")).view()
    assert on.pool is None and on.pool_configured is True


# ---------------- küçük işler (pano DÜŞÜK bulguları) ----------------

def test_surucu_koku_vault_olamaz(tmp_path):
    root = Path(tmp_path.anchor)
    with pytest.raises(localcfg.LocalConfigError) as e:
        localcfg.write_paths(tmp_path, str(root))
    assert "sürücü kökü" in str(e.value)
    assert not (tmp_path / "masa.local.toml").exists()


def test_crlf_dosya_crlf_kalir(tmp_path):
    (tmp_path / "masa.local.toml").write_bytes(b'[[accounts]]\r\nid = "a"\r\n')
    localcfg.write_table(tmp_path, "panels.hava", {"location": "Van"})
    raw = (tmp_path / "masa.local.toml").read_bytes()
    assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")
    assert _toml(tmp_path)["panels"]["hava"]["location"] == "Van"


# ---------------- denetim 1 düzeltmeleri ----------------


@pytest.mark.parametrize("sub", ["ozel", "Ozel.", ".depolar", "OZEL"])
def test_havuz_dosyasi_kapali_klasorde_okunmaz(tmp_path, sub):
    d = tmp_path / sub
    d.mkdir(exist_ok=True)
    f = d / "havuz.json"
    f.write_text('{"used_pct": 40, "updated": 1795549724}', "utf-8")
    db = SimpleNamespace(with_conn=lambda fn, write=False: [])
    svc = QuotaService(db, SimpleNamespace(publish=lambda *a: None), SimpleNamespace(accounts=(), quota_pool_file=f))
    assert svc.pool() is None and svc.view().pool_configured is True


def test_havuz_dosyasi_normal_klasorde_okunur_zaman_yoksa_none(tmp_path):
    f = tmp_path / "havuz.json"
    f.write_text('{"used_pct": 40}', "utf-8")
    db = SimpleNamespace(with_conn=lambda fn, write=False: [])
    pool = QuotaService(db, SimpleNamespace(publish=lambda *a: None), SimpleNamespace(accounts=(), quota_pool_file=f)).pool()
    assert pool is not None and pool.pct == 40 and pool.measured_at is None
