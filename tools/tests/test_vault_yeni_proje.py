"""araclar/yeni_proje.py: klasör adındaki "#", "[", "]" vault bağlantılarını kırmamalı; "." / ".." ad olmamalı.

0.6.3'te "C# Oyun" klasörü eklenince karttaki [[C# Oyun - bağlam]] bağlantıları Obsidian'da "C" notunun
başlığına gidiyordu; vault_denetim 18 kırık bağlantı sayıyordu.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SABLON = ROOT / "kurulum" / "vault-sablon"
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_WIKI = re.compile(r"\[\[([^\]|]+)")


def _vault(tmp_path: Path) -> Path:
    vault = tmp_path / "vault"
    shutil.copytree(SABLON, vault, ignore=shutil.ignore_patterns("_en", "__pycache__", "*.pyc"))
    return vault


def _calistir(vault: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", "-B", str(vault / "araclar" / "yeni_proje.py"), *args],
        cwd=vault, capture_output=True, text=True, encoding="utf-8", timeout=120, creationflags=_NOWIN,
    )


def test_diyez_ve_koseli_parantezli_klasor_baglantilari_kirmaz(tmp_path: Path) -> None:
    vault = _vault(tmp_path)
    kod = tmp_path / "kod" / "C# Oyun [eski]"
    kod.mkdir(parents=True)
    sonuc = _calistir(vault, "--yol", str(kod))
    assert sonuc.returncode == 0, sonuc.stderr[-2000:]
    klasorler = [p for p in (vault / "projeler").iterdir() if p.is_dir() and p.name.startswith("C")]
    assert len(klasorler) == 1
    ad = klasorler[0].name
    assert not set(ad) & set("#[]^|"), ad
    adlar = {p.stem for p in vault.rglob("*.md")}
    hedefler = set()
    for md in [*klasorler[0].glob("*.md"), vault / "Dizin.md"]:
        hedefler |= {m.group(1).split("#")[0].strip() for m in _WIKI.finditer(md.read_text(encoding="utf-8")) if ad in m.group(1)}
    assert hedefler and hedefler <= adlar, sorted(hedefler - adlar)


def test_nokta_ad_reddedilir_ve_vault_kokune_yazilmaz(tmp_path: Path) -> None:
    vault = _vault(tmp_path)
    once = sorted(p.name for p in vault.iterdir())
    sonuc = _calistir(vault, "--yol", str(tmp_path), "--ad", "..")
    assert sonuc.returncode == 2 and "kullanılamaz" in sonuc.stderr
    assert sorted(p.name for p in vault.iterdir()) == once
