"""K2 derle.py --kurulum yardımcıları: kişisel iz taraması, kaynak haritası, remap bayrakları, wheel listesi."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import derle  # noqa: E402
import iz_kapisi  # noqa: E402
import runtime_hazirla as rh  # noqa: E402


SAHTE = iz_kapisi.Kimlik(kullanicilar=("sahtekisi42",), vault_adlari=("sahte-kasa",), kaynak="test")


def test_kapi_ascii_utf16_ve_harf_duyarsiz_exe(tmp_path: Path):
    a = tmp_path / "a.exe"
    a.write_bytes(b"MZ\x00\x00C:/Users/SahteKisi42/.cargo/registry\x00")
    b = tmp_path / "b.exe"
    b.write_bytes(b"MZ\x00" + "D:/Sahte-Kasa/x".encode("utf-16-le"))
    c = tmp_path / "c.exe"
    c.write_bytes(b"MZ\x00/cargo/registry/src/index.crates.io\x00/masa/shell/src/main.rs")
    etiket = lambda p: {x.desen.split("(")[0] for x in iz_kapisi.tara([p], kimlik=SAHTE).engelleyici}  # noqa: E731
    assert "kimlik-kullanici" in etiket(a)
    assert "kimlik-vault" in etiket(b)
    assert etiket(c) == set()


def test_derle_modulunde_sabit_kisisel_iz_yok():
    kaynak = (Path(derle.__file__).read_text(encoding="utf-8") + (Path(derle.__file__).parent / "paketle.py").read_text(encoding="utf-8"))
    assert "AD_IZLERI" not in kaynak and "ad_izi_tara" not in kaynak


def test_remap_sirasi_ozelden_genele_son_kazanir():
    bay = derle.remap_bayraklari(Path("C:/E/u/code/masa"), Path("C:/E/u"), Path("C:/E/u/.cargo"))
    parcalar = bay.split()
    assert parcalar[0].startswith("--remap-path-prefix=") and parcalar[0].endswith("=/ev")
    assert parcalar[-1].endswith("=/masa")  # en özel kural en sonda (rustc son eşleşeni uygular)


def test_kurulum_kaynagi_yasakli_icerikte_reddeder(tmp_path: Path, monkeypatch):
    kok = tmp_path / "depo"
    for rel in derle.KURULUM_KLASORLERI:
        (kok / rel).mkdir(parents=True)
    (kok / "daemon" / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    (kok / "tools").mkdir()
    for ad in ("kurulum_adim.py", "masa_hook.py"):
        (kok / "tools" / ad).write_text("x = 1\n", encoding="utf-8")
    (kok / "daemon" / "src" / "m.py").write_text("YOL = 'C:/x/sahte-kasa'\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="kimlik-vault"):
        derle.kurulum_kaynagi_hazirla(kok, tmp_path / "kaynak", kimlik=SAHTE)

    (kok / "daemon" / "src" / "m.py").write_text("YOL = 'vault'\n", encoding="utf-8")
    (kok / "daemon" / "src" / "__pycache__").mkdir()
    (kok / "daemon" / "src" / "__pycache__" / "m.pyc").write_bytes(b"sahtekisi42")
    calisma = tmp_path / "kaynak" / "runtime" / "python"
    (calisma / "Lib" / "json" / "__pycache__").mkdir(parents=True)
    (calisma / "Lib" / "os.py").write_text("x = 1\n", encoding="utf-8")
    (calisma / "Lib" / "json" / "__pycache__" / "decoder.cpython-314.pyc").write_bytes(b"c")
    uyg = derle.kurulum_kaynagi_hazirla(kok, tmp_path / "kaynak", kimlik=SAHTE)
    # Hazır .pyc ne pakete (kaynak_haritasi klasörü olduğu gibi alır) ne manifest'e girer
    assert not list(calisma.rglob("*.pyc")) and (calisma / "Lib" / "os.py").is_file()
    dosyalar = json.loads((uyg / "manifest.json").read_text(encoding="utf-8"))["files"]
    assert "runtime/python/Lib/os.py" in dosyalar and not [d for d in dosyalar if ".pyc" in d]
    assert (uyg / "masa.toml").is_file()
    assert (uyg / "tools" / "kurulum_adim.py").is_file()
    assert not (uyg / "tools" / "kaldir.py").exists()  # K3 yoksa atlanır
    assert not (uyg / "daemon" / "src" / "__pycache__").exists()


def test_kurulum_kaynagi_kurulum_adim_yoksa_hata(tmp_path: Path):
    kok = tmp_path / "depo"
    for rel in derle.KURULUM_KLASORLERI:
        (kok / rel).mkdir(parents=True)
    (kok / "daemon" / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="kurulum_adim.py"):
        derle.kurulum_kaynagi_hazirla(kok, tmp_path / "kaynak", kimlik=SAHTE)


def test_kaynak_haritasi_goreli_ve_kisisel_yol_icermez(tmp_path: Path):
    kaynak = tmp_path / "sahtekisi42" / "data" / "kurulum-kaynak"
    (kaynak / "uygulama" / "daemon").mkdir(parents=True)
    (kaynak / "uygulama" / "masa.toml").write_text("", encoding="utf-8")
    tauri = tmp_path / "sahtekisi42" / "shell" / "src-tauri"
    tauri.mkdir(parents=True)
    h = derle.kaynak_haritasi(kaynak, tauri)
    assert h == {
        "../../data/kurulum-kaynak/uygulama/daemon/": "daemon/",
        "../../data/kurulum-kaynak/uygulama/masa.toml": "masa.toml",
        "../../data/kurulum-kaynak/runtime/python/": "runtime/python/",
        "../../data/kurulum-kaynak/wheels/": "wheels/",
    }


def test_gereksinim_hash_satirlari(tmp_path: Path):
    (tmp_path / "pydantic_core-2.50.4-cp314-cp314-win_amd64.whl").write_bytes(b"a")
    (tmp_path / "fastapi-0.162.0-py3-none-any.whl").write_bytes(b"b")
    metin = rh.gereksinim_yaz(tmp_path)
    satirlar = metin.splitlines()
    assert satirlar[0].startswith("fastapi==0.162.0 --hash=sha256:")
    ozet = rh.sha256_dosya(tmp_path / "pydantic_core-2.50.4-cp314-cp314-win_amd64.whl")
    assert satirlar[1] == f"pydantic-core==2.50.4 --hash=sha256:{ozet}"


def test_gereksinim_ayni_paket_iki_kez_hata(tmp_path: Path):
    (tmp_path / "psutil-7.2.2-cp37-abi3-win_amd64.whl").write_bytes(b"a")
    (tmp_path / "psutil-7.2.1-cp37-abi3-win_amd64.whl").write_bytes(b"b")
    with pytest.raises(rh.HazirlamaHatasi):
        rh.gereksinim_yaz(tmp_path)


def test_indir_sha_uyusmazsa_dosya_birakmaz(tmp_path: Path, monkeypatch):
    kaynak = tmp_path / "kaynak.bin"
    kaynak.write_bytes(b"yarim indirme")
    hedef = tmp_path / "onbellek" / "x.tar.gz"
    with pytest.raises(rh.HazirlamaHatasi, match="sha256"):
        rh.indir(kaynak.as_uri(), hedef, "0" * 64)
    assert not hedef.exists()
    assert not hedef.with_name("x.tar.gz.part").exists()
    assert rh.indir(kaynak.as_uri(), hedef, rh.sha256_dosya(kaynak)) == hedef


def test_indir_ag_hatasi_acik_mesaj(tmp_path: Path):
    with pytest.raises(rh.HazirlamaHatasi, match="indirilemedi"):
        rh.indir((tmp_path / "yok.bin").as_uri(), tmp_path / "x", "0" * 64)


def test_pyyaml_sabit_surumle_daemon_bagimliliklarinda():
    deps = rh.daemon_bagimliliklari(rh.ROOT)
    pyyaml = [d for d in deps if d.lower().startswith("pyyaml")]
    assert pyyaml == ["PyYAML==6.0.4"]


def test_gercek_depoda_sef_masasi_sablonu_ve_gorev_betigi_pakete_girer(tmp_path: Path, monkeypatch):
    """Temiz kurulumda sihirbaz `kurulum/sef-sablon`u okur (vault_init), belge install_daily_brief_task.ps1'i çalıştırır."""
    monkeypatch.setattr(derle.skill_disa_aktar, "kaynak_coz", lambda *a, **k: None)
    uyg = derle.kurulum_kaynagi_hazirla(derle.ROOT, tmp_path / "kaynak", kimlik=SAHTE)
    dosyalar = set(json.loads((uyg / "manifest.json").read_text(encoding="utf-8"))["files"])
    for rel in ("kurulum/sef-sablon/CLAUDE.md.sablon", "kurulum/sef-sablon/AGENTS.md.sablon",
                "tools/install_daily_brief_task.ps1"):
        assert (uyg / rel).is_file(), f"pakette eksik: {rel}"
        assert rel in dosyalar, f"manifestte eksik: {rel}"
    eksik = [ad for ad in derle.KURULUM_ARACLARI if not (uyg / "tools" / ad).is_file()]
    assert eksik == []
