"""Kurulumla gelen vault şablonu kendi denetiminden kırık bağlantısız geçmeli.

0.6.3'te yeni kurulan vault'ta `araclar/doktor.py` hemen "HATA" veriyordu: denetim şablon klasörünü
(sistem/sablonlar/) taramadığı için [[_Proje]] bağlantısını, ilk üretimden önce de [[Proje durumu]]
bağlantısını kırık sayıyordu.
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
# vault_init'in bağlantı hedefi üreten yer tutucuları (TR değerleri); kopya kurulumdaki gibi doldurulur.
_BAGLANTI_YER_TUTUCULARI = {"{{GIRIS}}": "Dizin"}


def _yer_tutuculari_doldur(vault: Path) -> None:
    for md in vault.rglob("*.md"):
        metin = md.read_text(encoding="utf-8")
        yeni = metin
        for anahtar, deger in _BAGLANTI_YER_TUTUCULARI.items():
            yeni = yeni.replace(anahtar, deger)
        if yeni != metin:
            md.write_text(yeni, encoding="utf-8")


def test_tr_sablonunda_kirik_baglanti_yok(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    shutil.copytree(SABLON, vault, ignore=shutil.ignore_patterns("_en", "__pycache__", "*.pyc"))
    _yer_tutuculari_doldur(vault)
    sonuc = subprocess.run(
        [sys.executable, "-I", "-B", str(vault / "araclar" / "vault_denetim.py")],
        cwd=vault, capture_output=True, text=True, encoding="utf-8", timeout=120, creationflags=_NOWIN,
    )
    m = re.search(r"^## Kırık bağlantı \((\d+)\)", sonuc.stdout, re.M)
    assert m, sonuc.stdout[-2000:] + sonuc.stderr[-2000:]
    blok = sonuc.stdout[m.end():].split("\n## ", 1)[0]
    assert m.group(1) == "0", blok
