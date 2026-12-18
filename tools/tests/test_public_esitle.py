"""public_esitle: kaynakta silinen dosyalar public kopyada bulunur; public'e özgü dosyalar korunur."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import public_esitle  # noqa: E402


def _yaz(kok: Path, yol: str, metin: str = "x") -> None:
    p = kok / yol
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(metin, encoding="utf-8")


def _public_kopya(tmp_path: Path, dosyalar: list[str]) -> Path:
    pub = tmp_path / "public"
    pub.mkdir()
    subprocess.run(["git", "init", "-q", str(pub)], check=True)
    for d in dosyalar:
        _yaz(pub, d)
    subprocess.run(["git", "-C", str(pub), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(pub), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    "commit", "-q", "-m", "ilk"], check=True)
    return pub


def test_kaynakta_silinen_dosya_listelenir_public_ozel_korunur(tmp_path):
    kaynak = tmp_path / "kaynak"
    for d in ["daemon/src/masa_daemon/app.py", "protocol/fixtures/valid/request.ping.json", "docs/adr/0001.md"]:
        _yaz(kaynak, d)
    pub = _public_kopya(tmp_path, [
        "daemon/src/masa_daemon/app.py",
        "daemon/src/masa_daemon/notes.py",
        "protocol/fixtures/valid/request.ping.json",
        "protocol/fixtures/valid/request.note.add.json",
        "docs/adr/0001.md",
        "docs/gelistirici/adr/0001.md",
        "docs/index.html",
        "docs/assets/img/logo.png",
        "CONTRIBUTING.md",
        ".github/ISSUE_TEMPLATE/bug_report.yml",
        "Türkçe ğ klasör/not.md",
    ])
    assert public_esitle.eski_dosyalar(kaynak, pub) == [
        "Türkçe ğ klasör/not.md",
        "daemon/src/masa_daemon/notes.py",
        "docs/gelistirici/adr/0001.md",
        "protocol/fixtures/valid/request.note.add.json",
    ]


def test_varsayilan_yalniz_listeler_uygula_git_rm_eder(tmp_path, capsys):
    kaynak = tmp_path / "kaynak"
    _yaz(kaynak, "a.txt")
    pub = _public_kopya(tmp_path, ["a.txt", "eski.txt"])
    assert public_esitle.main(["--kaynak", str(kaynak), "--public", str(pub)]) == 1
    assert (pub / "eski.txt").exists()
    assert "eski.txt" in capsys.readouterr().out
    assert public_esitle.main(["--kaynak", str(kaynak), "--public", str(pub), "--uygula"]) == 0
    assert not (pub / "eski.txt").exists()
    assert public_esitle.main(["--kaynak", str(kaynak), "--public", str(pub)]) == 0


def test_ayni_klasor_ve_git_olmayan_public_reddedilir(tmp_path):
    kaynak = tmp_path / "kaynak"
    kaynak.mkdir()
    assert public_esitle.main(["--kaynak", str(kaynak), "--public", str(kaynak)]) == 2
    pub = _public_kopya(tmp_path, ["a.txt"])
    assert public_esitle.main(["--kaynak", str(pub), "--public", str(pub)]) == 2


def test_eski_vault_sablon_gitkeep_public_yalniz_sayilmaz() -> None:
    # 0.4.1'den kalan skills/.gitkeep kaynakta yok; public'te kalırsa yeni vault'a fazladan dosya
    # kopyalanır ve test_vault_init beklenen dosya sayısını tutturamaz.
    assert not public_esitle.public_yalniz_mi("kurulum/vault-sablon/skills/.gitkeep")


def test_kalici_kaldirilacaklar_kaynakta_olsa_da_listelenir(tmp_path):
    kaynak = tmp_path / "kaynak"
    for d in ["a.txt", "README.tr.md", "docs/gelistirici/not.md"]:
        _yaz(kaynak, d)
    pub = _public_kopya(tmp_path, ["a.txt", "README.tr.md", "docs/gelistirici/not.md", "GELISTIRME.md"])
    assert public_esitle.eski_dosyalar(kaynak, pub) == ["README.tr.md", "docs/gelistirici/not.md"]
