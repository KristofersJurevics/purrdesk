"""Vault şablonundaki yazan araçlar --help ile yalnız yardım basmalı, hiçbir dosyaya dokunmamalı.

Bu betikler tanımadıkları seçeneği yok sayıyordu; `--help` deneyen kullanıcı ya da ajan farkında olmadan
özet notlarını yeniden yazıyor, dizini güncelliyor, doktor tüm denetimleri koşuyordu.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SABLON = ROOT / "kurulum" / "vault-sablon"
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BETIKLER = ["durum_ozeti", "indexer", "haftalik_rapor", "devir_paketi", "doktor", "vault_denetim", "kural_denetimi"]


def _agac(kok: Path) -> dict[str, str]:
    return {
        p.relative_to(kok).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(kok.rglob("*"))
        if p.is_file()
    }


@pytest.mark.parametrize("betik", BETIKLER)
@pytest.mark.parametrize("secenek", ["--help", "-h"])
def test_yardim_secenegi_dosya_yazmaz(tmp_path: Path, betik: str, secenek: str) -> None:
    vault = tmp_path / "vault"
    shutil.copytree(SABLON, vault, ignore=shutil.ignore_patterns("_en", "__pycache__", "*.pyc"))
    once = _agac(vault)
    sonuc = subprocess.run(
        [sys.executable, "-I", "-B", str(vault / "araclar" / f"{betik}.py"), secenek],
        cwd=vault, capture_output=True, text=True, encoding="utf-8", timeout=120, creationflags=_NOWIN,
    )
    assert sonuc.returncode == 0, sonuc.stderr[-2000:]
    assert "araclar/" in sonuc.stdout or "python" in sonuc.stdout  # modül belgesi basıldı
    assert _agac(vault) == once
