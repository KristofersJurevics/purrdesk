"""kurulum/*.cmd: parantezli blok içindeki `echo` metninde kaçışsız `(`/`)` olmamalı.

cmd.exe blok içindeki ilk kaçışsız `)` karakterini bloğun sonu sayar. 0.6.3 kur.cmd'de hata bloğundaki
`echo ... (kod: %ERRORLEVEL%).` satırı bloğu erken kapatıyordu: hata iletisi yarım kalıyor, başarılı kurulumda
da bloğun kalan `pause` / `exit /b` satırları koşulsuz çalışıyordu. Kaçış `^(` / `^)` ile yapılır.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

KURULUM = Path(__file__).resolve().parents[1]
CMD_DOSYALARI = sorted(KURULUM.glob("*.cmd"))


def _kacissiz_parantezli_echo(metin: str) -> list[str]:
    bulunan, derinlik = [], 0
    for satir in metin.splitlines():
        s = satir.strip()
        if derinlik and re.match(r"(?i)^echo[\s.]", s):
            temiz = s.replace("^(", "").replace("^)", "")
            if "(" in temiz or ")" in temiz:
                bulunan.append(s)
            continue
        if s.startswith(")"):
            derinlik = max(0, derinlik - 1)
        if s.endswith("("):
            derinlik += 1
    return bulunan


def test_cmd_dosyalari_var() -> None:
    assert {p.name for p in CMD_DOSYALARI} >= {"kur.cmd", "kaldir.cmd"}


@pytest.mark.parametrize("yol", CMD_DOSYALARI, ids=lambda p: p.name)
def test_blok_icindeki_echo_parantezleri_kacisli(yol: Path) -> None:
    assert _kacissiz_parantezli_echo(yol.read_text(encoding="utf-8")) == []


def test_denetci_hatali_ornegi_yakalar() -> None:
    hatali = "if %ERRORLEVEL% NEQ 0 (\n    echo Hata (kod: 1).\n    pause\n)\n"
    assert _kacissiz_parantezli_echo(hatali) == ["echo Hata (kod: 1)."]
    assert _kacissiz_parantezli_echo(hatali.replace("(kod: 1)", "^(kod: 1^)")) == []


@pytest.mark.skipif(sys.platform != "win32", reason="kur.cmd yalnız Windows")
@pytest.mark.parametrize("kod", [0, 3])
def test_kur_cmd_cikis_kodu_ve_hata_iletisi(tmp_path: Path, kod: int) -> None:
    (tmp_path / "kur.cmd").write_bytes((KURULUM / "kur.cmd").read_bytes())
    (tmp_path / "kur.ps1").write_text(f"exit {kod}\n", encoding="utf-8")
    sonuc = subprocess.run(["cmd", "/c", str(tmp_path / "kur.cmd")], input="\n\n", capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
    assert sonuc.returncode == kod, sonuc.stdout
    assert ("(kod: 3)." in sonuc.stdout) is (kod == 3), sonuc.stdout
