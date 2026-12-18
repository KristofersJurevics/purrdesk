"""araclar/gate.py ve vault_denetim.py: E0/E1 notta önde simgeli ya da yazıyla tutar da hassas ifade sayılmalı.

0.6.3'te desen yalnız "500 TL" / "500₺" biçimini tanıyordu; "₺750", "$20", "60 dolara" uyarısız geçiyordu.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ARACLAR = Path(__file__).resolve().parents[2] / "kurulum" / "vault-sablon" / "araclar"
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def test_gate_selftest_gecer() -> None:
    sonuc = subprocess.run([sys.executable, "-I", "-B", str(ARACLAR / "gate.py"), "--selftest"], cwd=ARACLAR,
                           capture_output=True, text=True, encoding="utf-8", timeout=60, creationflags=_NOWIN)
    assert sonuc.returncode == 0, sonuc.stdout + sonuc.stderr


@pytest.mark.parametrize(("ifade", "beklenen"), [
    ("kira 750 TL", True), ("ödeme ₺750", True), ("abonelik $20", True), ("60 dolara aldım", True),
    ("12,5 €", True), ("3 TLS sürümü", False), ("$PATH değişkeni", False),
    ("USD 300 ödendi", True), ("TRY 500", True), ("EUR 20", True), ("TL 500", True), ("10k TL", True),
    ("500 try", True), ("elli dolar verdim", True), ("yüz lira", True), ("v0.6.4", False), ("%95 kota", False),
    ("%95, try again", False), ("try again", False), ("try 3 times", False), ("USD kuru", False),
    ("TLS 1.3", False), ("özellik listesi", False),
])
def test_vault_denetim_tutar_deseni(ifade: str, beklenen: bool) -> None:
    metin = (ARACLAR / "vault_denetim.py").read_text(encoding="utf-8")
    satirlar = [s for s in metin.splitlines() if s.startswith(("TUTAR = ", "HASSAS = re.compile("))]
    ad: dict = {}
    exec("import re\n" + "\n".join(satirlar), ad)  # yalnız desen satırları: betiğin kendisi vault kökü ister
    assert bool(ad["HASSAS"].search(ifade)) is beklenen


def test_tutar_deseni_uc_aracta_ayni() -> None:
    """gate.py, vault_denetim.py ve devir_paketi.py aynı tutar desenini taşımalı (biri sıkılaşıp öbürü kalmasın)."""
    satirlar = set()
    for ad in ("gate.py", "vault_denetim.py", "devir_paketi.py"):
        metin = (ARACLAR / ad).read_text(encoding="utf-8")
        bulunan = [s for s in metin.splitlines() if s.startswith("TUTAR = ")]
        assert len(bulunan) == 1, ad
        satirlar.add(bulunan[0])
    assert len(satirlar) == 1
