"""araclar/graf.py: E4 (gizli) kararlar dosyasının başlıkları grafa, `hatirla` çıktısına ve hook'a girmemeli.

0.6.3'te graf.py proje kartının yanındaki `<Ad> - kararlar.md` dosyasını hassasiyetine bakmadan okuyordu;
E4 karar başlıkları `graf.py hatirla` ve `hook claude-prompt` ile ajana aktarılıyordu.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SABLON = ROOT / "kurulum" / "vault-sablon"
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
GIZLI = "GIZLIKARAR maaş pazarlığı"


def _calistir(vault: Path, *args: str, girdi: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", "-B", str(vault / "araclar" / "graf.py"), *args],
        cwd=vault, input=girdi, capture_output=True, text=True, encoding="utf-8", timeout=120,
        creationflags=_NOWIN,
    )


@pytest.mark.parametrize(("seviye", "gorunur"), [("E2", True), ("E4", False)])
def test_kararlar_dosyasinin_hassasiyetine_uyulur(tmp_path: Path, seviye: str, gorunur: bool) -> None:
    vault = tmp_path / "vault"
    shutil.copytree(SABLON, vault, ignore=shutil.ignore_patterns("_en", "__pycache__", "*.pyc"))
    klasor = vault / "projeler" / "Deneme"
    klasor.mkdir(parents=True)
    (klasor / "Deneme.md").write_text(
        "---\nid: deneme\ntype: proje\ntags: [proje]\nstatus: active\ndurum: aktif\nsensitivity: E2\n"
        "guncelleme: 2026-12-18\n---\n# Deneme\n", encoding="utf-8")
    (klasor / "Deneme - kararlar.md").write_text(
        f"---\nid: deneme-kararlar\ntype: karar\nsensitivity: {seviye}\nguncelleme: 2026-12-18\n---\n"
        f"# Deneme - kararlar\n\n## 2026-12-18 · {GIZLI}\n\nAyrıntı.\n", encoding="utf-8")

    kur = _calistir(vault, "kur")
    assert kur.returncode == 0, kur.stderr[-2000:]
    hatirla = _calistir(vault, "hatirla", "Deneme projesinde ne karar verdik")
    assert hatirla.returncode == 0, hatirla.stderr[-2000:]
    kanca = _calistir(vault, "hook", "claude-prompt",
                      girdi=json.dumps({"prompt": "Deneme projesi kararları ne", "cwd": str(vault)}))
    assert kanca.returncode == 0, kanca.stderr[-2000:]
    assert (GIZLI in hatirla.stdout) is gorunur, hatirla.stdout
    if not gorunur:
        assert GIZLI not in kanca.stdout
