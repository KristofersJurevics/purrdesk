"""araclar/durum_ozeti.py ve haftalik_rapor.py: `[[Not|ad]]` takma adlı bağlantı üretilen özette kırılmamalı.

0.6.3'te kart alanındaki her "|" "/" yapılıyordu; `[[Dizin|giriş]]` özet tablosunda `[[Dizin/giriş]]` olup
vault_denetim'de kırık bağlantı sayılıyordu (doktor bunu hata sayar).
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
_WIKI = re.compile(r"\[\[([^\]|#\n]+)(?:#[^\]|\n]*)?(?:\|[^\]\n]*)?\]\]")


def _calistir(vault: Path, betik: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", "-B", str(vault / "araclar" / betik), *args],
        cwd=vault, capture_output=True, text=True, encoding="utf-8", timeout=120, creationflags=_NOWIN,
    )


def _hedefler(metin: str) -> set[str]:
    return {m.group(1).strip() for m in _WIKI.finditer(metin)}


def test_takma_adli_baglanti_ozetlerde_kirilmaz(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    shutil.copytree(SABLON, vault, ignore=shutil.ignore_patterns("_en", "__pycache__", "*.pyc"))
    kart = vault / "projeler" / "Deneme" / "Deneme.md"
    kart.parent.mkdir(parents=True)
    kart.write_text(
        "---\nid: deneme\ntype: proje\ntags: [proje]\nstatus: active\ndurum: aktif\nfaz: Başlangıç\n"
        "sonraki_eylem: \"[[Dizin|giriş notu]] | sonra kontrol\"\nsensitivity: E2\nguncelleme: 2026-12-18\n---\n"
        "# Deneme\n", encoding="utf-8")
    (kart.parent / "Deneme - bağlam.md").write_text(  # bağlam notu olan kart "aktif" tabloya girer
        "---\nid: deneme-baglam\ntype: proje\nsensitivity: E2\nguncelleme: 2026-12-18\n---\n# Deneme - bağlam\n\n[[Deneme]]\n",
        encoding="utf-8")
    with (vault / "log.md").open("a", encoding="utf-8") as f:
        f.write("\n## [2026-12-18] karar | [[Dizin|giriş notu]] güncellendi\n")

    adlar = {p.stem for p in vault.rglob("*.md")}
    for betik, cikti in (("durum_ozeti.py", "Proje durumu.md"), ("haftalik_rapor.py", "Haftalık rapor.md")):
        sonuc = _calistir(vault, betik)
        assert sonuc.returncode == 0, sonuc.stderr[-2000:]
        metin = (vault / "00-ozet" / cikti).read_text(encoding="utf-8")
        assert "Dizin/" not in metin, betik
        assert not {h for h in _hedefler(metin) if "Dizin" in h or "giriş" in h} - adlar, betik
    satir = next(s for s in (vault / "00-ozet" / "Proje durumu.md").read_text(encoding="utf-8").splitlines()
                 if "[[Deneme]]" in s)
    assert satir.count("|") == 5, satir  # takma ad borusu tablo sütununu bölmez
