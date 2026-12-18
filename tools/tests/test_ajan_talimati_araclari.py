"""AGENTS.md ve CLAUDE.md'nin ajanlara çalıştırmasını söylediği tools/ betikleri depoda olmalı.

0.6.x'te not kuyruğu kaldırılmıştı ama iki dosya ajanlara hâlâ `tools/notlar.py` çalıştırmasını söylüyordu.
Kaldırılmış bir araçtan söz eden satır bunu açıkça ("kaldırıldı") belirtmeli.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARAC = re.compile(r"tools[\\/]([A-Za-z0-9_]+\.(?:py|ps1|cmd))")


def test_talimat_dosyalarindaki_araclar_var() -> None:
    eksik: list[str] = []
    for ad in ("AGENTS.md", "CLAUDE.md"):
        yol = ROOT / ad
        if not yol.is_file():
            continue
        for no, satir in enumerate(yol.read_text(encoding="utf-8").splitlines(), 1):
            for m in ARAC.finditer(satir):
                if not (ROOT / "tools" / m.group(1)).is_file() and "kaldırıldı" not in satir:
                    eksik.append(f"{ad}:{no}: tools/{m.group(1)}")
    assert eksik == []
