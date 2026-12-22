"""tools/ci/kurulum_duman.py ve installer-smoke.yml: Setup çalıştırmadan söz dizimi ve saf yardımcı denetimi."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import py_compile
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
IS_AKISI = ROOT / ".github" / "workflows" / "installer-smoke.yml"
_spec = importlib.util.spec_from_file_location("kurulum_duman", ROOT / "tools" / "ci" / "kurulum_duman.py")
kd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kd)
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _yaz(yol: Path, metin: str = "x") -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(metin, encoding="utf-8")
    return yol


def test_github_disinda_hicbir_sey_yapmaz(monkeypatch, capsys, tmp_path):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(kd.subprocess, "run", lambda *a, **k: pytest.fail("süreç başlatıldı"))
    monkeypatch.setattr(kd.subprocess, "Popen", lambda *a, **k: pytest.fail("süreç başlatıldı"))
    assert kd.main(["--senaryo", "temiz", "--yeni", "x.exe", "--yeni-surum", "1", "--gunluk", str(tmp_path / "g")]) == 2
    assert "REDDEDİLDİ" in capsys.readouterr().err and not (tmp_path / "g").exists()


def test_ozeti_tutmayan_eski_setup_calistirilmaz(monkeypatch, tmp_path):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(kd.subprocess, "run", lambda *a, **k: pytest.fail("süreç başlatıldı"))
    sahte = _yaz(tmp_path / "eski.exe")
    for ek in (["--eski", str(sahte)], []):
        assert kd.main(["--senaryo", "sessiz", "--yeni", "x.exe", "--yeni-surum", "1", *ek]) == 2


def test_paket_sorunlari_yetim_fazla_ve_eksigi_ayirir(tmp_path):
    ozet = hashlib.sha256(b"x").hexdigest()
    yeni = {"files": {"tools/a.py": {"sha256": ozet}, "tools/yok.py": {"sha256": ozet}}, "managed_directories": ["tools", "paket"]}
    for d in ("tools/a.py", "tools/eski.py", "tools/fazla.py", "tools/__pycache__/eski.cpython-314.pyc", "data/masa.db", "kok-eski.txt",
              "paket/skills/kendi/duman-skill/SKILL.md"):
        _yaz(tmp_path / d)
    canli, bayat = "tools/__pycache__/a.cpython-314.pyc", "tools/__pycache__/eski.cpython-314.pyc"
    py_compile.compile(str(tmp_path / "tools/a.py"), cfile=str(tmp_path / canli), doraise=True,
                       invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
    eski = {"files": {canli: {}, bayat: {}, "tools/a.py": {}, "tools/eski.py": {}, "kok-eski.txt": {}, "tools/silinmis.py": {}}}
    assert kd.paket_sorunlari(tmp_path, eski, yeni) == {
        "yetim": ["kok-eski.txt", bayat, "tools/eski.py"], "fazla": ["tools/eski.py", "tools/fazla.py"], "eksik/farklı": ["tools/yok.py"], "pakette .pyc": []}
    _yaz(tmp_path / "tools/a.py", "bozuk")
    sorun = kd.paket_sorunlari(tmp_path, {}, yeni)
    assert sorun["eksik/farklı"] == ["tools/a.py", "tools/yok.py"]
    assert sorun["yetim"] == [canli, bayat]  # kaynak değişti: ikisi de artık güncel değil


def test_paket_sorunlari_pyc_yedegini_ve_paketlenmis_pycyi_yakalar(tmp_path):
    pyc, yedek = "tools/__pycache__/a.pyc", "tools/__pycache__/a.pyc.kullanici_20260101T000000Z_abcdef12.yedek"
    _yaz(tmp_path / pyc, "yeniden üretildi")
    _yaz(tmp_path / yedek)
    yeni = {"files": {pyc: {"sha256": "0" * 64}}, "managed_directories": ["tools"]}
    assert kd.paket_sorunlari(tmp_path, {}, yeni) == {"yetim": [pyc], "fazla": [yedek], "eksik/farklı": [pyc], "pakette .pyc": [pyc]}


def test_kaldirici_cagrisi_yalniz_gercek_kaldirmada_bulunur():
    def olay(exe: str, komut: str) -> str:
        return (f"<Event xmlns='x'><EventData><Data Name='NewProcessName'>{exe}</Data>"
                f"<Data Name='CommandLine'>{komut}</Data></EventData></Event>")
    temiz = olay(r"C:\t\Purrdesk_0.6.12_x64-setup.exe", "setup") + olay(r"C:\P\runtime\python\python.exe", "guncelle.py --hazirla")
    assert kd.kaldirici_cagrilari(temiz) == []
    for exe, komut in ((r"C:\P\uninstall.exe", "/S"), (r"C:\T\~nsuA.tmp\Un_A.exe", "/S"), (r"C:\T\~nsuA.tmp\Un.exe", "/S"),
                       (r"C:\P\runtime\python\python.exe", r"-c x C:\P\tools\kaldir.py --sessiz")):
        assert len(kd.kaldirici_cagrilari(temiz + olay(exe, komut))) == 1, exe


def test_kaldirma_kalanlari_kullanici_verisini_ve_bekleyeni_saymaz(tmp_path):
    for d in ("data/masa.db", "masa.local.toml", ".masa-kurulum", "vault/not.md", "tools/kaldir.py", "runtime/python.exe",
              "paket/skills/kendi/duman-skill/SKILL.md"):
        _yaz(tmp_path / d)
    bekleyen = {str(tmp_path / "runtime" / "python.exe").casefold()}
    assert kd.kaldirma_kalanlari(tmp_path, bekleyen) == ["tools/kaldir.py"]


def test_bag_durumu_urunun_kendi_araclariyla(tmp_path):
    ev, hedef = tmp_path / "ev ığş", tmp_path / "Kurulum ığş"
    for ad in ("masa_hook.py", "masa_statusline.py", "masa_mcp.py"):
        _yaz(hedef / "tools" / ad, (ROOT / "tools" / ad).read_text(encoding="utf-8"))
    ayar = _yaz(ev / ".claude" / "settings.json", json.dumps(kd.YABANCI_AYAR))
    assert not any(kd.bag_durumu(ev, hedef).values())
    # cp1252: Türkçe olmayan Windows'ta "kaldırıldı" iletisi yazılamayıp araç hata kodu dönüyordu
    ortam = {**os.environ, "USERPROFILE": str(ev), "HOME": str(ev), "PYTHONIOENCODING": "cp1252"}

    def arac(ad: str, *args: str) -> None:
        r = subprocess.run([sys.executable, str(hedef / "tools" / ad), *args], capture_output=True, text=True, encoding="utf-8",
                           env=ortam, creationflags=NOWIN)
        assert r.returncode == 0, r.stderr

    arac("masa_hook.py", "--install", "--settings", str(ayar))
    arac("masa_hook.py", "--install-agy", "--hooks", str(ev / ".gemini" / "config" / "hooks.json"))
    arac("masa_statusline.py", "--install", "--settings", str(ayar))
    _yaz(ev / ".claude.json", json.dumps({"mcpServers": {"masa": {"command": sys.executable, "args": [str(hedef / "tools" / "masa_mcp.py")]}}}))
    _yaz(ev / ".claude" / "skills" / "duman-skill" / "SKILL.md")
    assert all(kd.bag_durumu(ev, hedef).values()), kd.bag_durumu(ev, hedef)
    arac("masa_statusline.py", "--uninstall", "--settings", str(ayar))
    arac("masa_hook.py", "--uninstall", "--settings", str(ayar))
    assert kd.json_oku(ayar) == kd.YABANCI_AYAR


def test_is_akisi_izin_tetik_ve_sure():
    metin = IS_AKISI.read_text(encoding="utf-8")
    veri = yaml.safe_load(metin)
    assert veri["permissions"] == {"contents": "read"} and "secrets." not in metin
    assert veri[True] == {"workflow_dispatch": None, "push": {"branches": ["gece/**"]}}
    assert all(j["timeout-minutes"] for j in veri["jobs"].values()) and all("permissions" not in j for j in veri["jobs"].values())
    assert veri["jobs"]["smoke"]["strategy"]["matrix"]["senaryo"] == ["sessiz", "sihirbaz", "temiz"]
    assert all("${{" not in a.get("run", "") for j in veri["jobs"].values() for a in j["steps"])


def test_paket_hazirlama_adimi_release_ile_ayni():
    def betik(dosya: str, is_: str) -> str:
        veri = yaml.safe_load((IS_AKISI.parent / dosya).read_text(encoding="utf-8"))
        return next(a["run"] for a in veri["jobs"][is_]["steps"] if a["name"].startswith("Prepare embedded Python"))
    assert betik("installer-smoke.yml", "build") == betik("release.yml", "build-windows")


def test_sihirbaz_betigi_dil_penceresini_gecer():
    metin = (ROOT / "tools" / "ci" / "sihirbaz.ps1").read_text(encoding="utf-8-sig")
    # LangDLL dil penceresi: #32770, liste kutusu 1002, Tamam 1; ileti kutusu denetiminden önce geçilmeli.
    assert "[Pencere]::GetDlgItem($h, 1002)" in metin
    assert metin.index("sihirbaz-dil.png") < metin.index("sihirbaz-ileti.png")


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell gerekir")
def test_sihirbaz_betigi_ayristirilir():
    yol = ROOT / "tools" / "ci" / "sihirbaz.ps1"
    assert yol.read_bytes().startswith(b"\xef\xbb\xbf")  # Windows PowerShell 5.1 Türkçe metni BOM'la doğru okur
    komut = ("$h=$null; $null=[Management.Automation.Language.Parser]::ParseFile($env:DUMAN_PS1,[ref]$null,[ref]$h); "
             "$h | ForEach-Object { $_.Message }; exit $h.Count")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", komut], capture_output=True,
                       env={**os.environ, "DUMAN_PS1": str(yol)}, creationflags=NOWIN)
    assert r.returncode == 0, r.stdout.decode("utf-8", "replace")


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell gerekir")
def test_sihirbaz_betigi_yuklenir_ve_uygulama_yoksa_dokunmaz(tmp_path):
    """C# yardımcısı ve UI Automation derlenip yüklenir; hedef exe çalışmıyorsa 92 döner (hiçbir pencereye ileti gitmez)."""
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                        str(ROOT / "tools" / "ci" / "sihirbaz.ps1"), "-Kip", "tepsi", "-Hedef", str(tmp_path / "masa.exe")],
                       capture_output=True, creationflags=NOWIN)
    assert r.returncode == 92, r.stderr.decode("utf-8", "replace")
    assert "tepsi penceresi bulunamadı" in r.stdout.decode("utf-8", "replace")


@pytest.mark.skipif(os.name != "nt", reason="Windows API")
def test_salt_okur_windows_yardimcilari(tmp_path):
    assert kd.masa_pencereleri(tmp_path / "masa.exe") == []
    assert kd.kayit(r"Software\Purrdesk-duman-olmayan", "") is None
    assert isinstance(kd.yeniden_baslatmada_silinecekler(), set)
