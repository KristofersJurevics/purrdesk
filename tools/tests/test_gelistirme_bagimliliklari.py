"""daemon/tests/conftest.py'nin içe aktardığı üçüncü taraf paketler, CI'ın kurduğu bağımlılıklarda olmalı.

Yayın kapısı `pip install -e ".\\daemon[dev]" pywinpty` kurar; conftest'in istediği bir paket bu listede
yoksa daemon testleri toplama aşamasında düşer (0.6.3 sürüm akışı httpx yüzünden böyle kırmızı kaldı).
"""
from __future__ import annotations

import ast
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Dağıtım adı -> içe aktarma adı farklı olanlar
_ICE_AKTARMA_ADI = {"pywinpty": "winpty", "pyyaml": "yaml"}


def _kurulu_modul_adlari() -> set[str]:
    veri = tomllib.loads((ROOT / "daemon" / "pyproject.toml").read_text(encoding="utf-8"))
    proje = veri["project"]
    gereksinimler = list(proje.get("dependencies", [])) + list(proje.get("optional-dependencies", {}).get("dev", []))
    gereksinimler.append("pywinpty")  # release.yml bunu ayrıca kurar
    adlar = set()
    for g in gereksinimler:
        ad = re.split(r"[<>=!~\[; ]", g, maxsplit=1)[0].strip().lower()
        adlar.add(_ICE_AKTARMA_ADI.get(ad, ad.replace("-", "_")))
    return adlar


def _ucuncu_taraf_ice_aktarmalar(dosya: Path) -> set[str]:
    agac = ast.parse(dosya.read_text(encoding="utf-8"))
    adlar: set[str] = set()
    for dugum in agac.body:
        if isinstance(dugum, ast.Import):
            adlar.update(a.name.split(".")[0] for a in dugum.names)
        elif isinstance(dugum, ast.ImportFrom) and dugum.level == 0 and dugum.module:
            adlar.add(dugum.module.split(".")[0])
    return {a for a in adlar if a not in sys.stdlib_module_names and a not in {"masa_daemon", "masa_collectors"}}


def test_daemon_conftest_ice_aktarmalari_dev_bagimliliklarinda():
    eksik = _ucuncu_taraf_ice_aktarmalar(ROOT / "daemon" / "tests" / "conftest.py") - _kurulu_modul_adlari()
    assert not eksik, f"daemon[dev] bağımlılıklarında olmayan paketler: {sorted(eksik)}"


def test_httpx_dev_bagimliliginda():
    assert "httpx" in _kurulu_modul_adlari()
