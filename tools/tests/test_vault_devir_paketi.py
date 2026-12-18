"""araclar/devir_paketi.py: E1 devir paketine para tutarı girmemeli.

0.6.3'te süzgeç `(tl|₺|\\$|usd|eur)\\b` idi; simgeler sözcük karakteri olmadığı için `\\b` hiç eşleşmiyordu.
"750 ₺", "$20", "60 dolar" gibi tutarlar dışa açık pakete giriyordu.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BETIK = ROOT / "kurulum" / "vault-sablon" / "araclar" / "devir_paketi.py"
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def test_devir_paketi_kendi_denemesi_tutarlari_eler() -> None:
    sonuc = subprocess.run([sys.executable, "-I", "-B", str(BETIK), "--selftest"], capture_output=True, text=True,
                           encoding="utf-8", timeout=60, creationflags=_NOWIN)
    assert sonuc.returncode == 0, sonuc.stdout[-3000:]
    assert "simgeli tutar elendi" in sonuc.stdout
