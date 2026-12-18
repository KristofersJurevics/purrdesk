"""araclar/yedek.py: Purrdesk şablonundan kurulan vault'ta yedek ve geri yükleme testi çalışmalı.

0.6.3'te `dene` her zaman BAŞARISIZ diyordu: şablonda olmayan skills/scripts/install_skills.py'yi
çalıştırıyor ve yetim not gibi bakım uyarılarını da hata sayıyordu. Git deposu olmayan vault'ta
`yedekle` ham hata izi basıp boş yedek klasörü bırakıyordu.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SABLON = ROOT / "kurulum" / "vault-sablon"
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_GIT_ORTAM = {"GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
              "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git yok")


def _calistir(vault: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", "-B", str(vault / "araclar" / "yedek.py"), *args],
        cwd=vault, capture_output=True, text=True, encoding="utf-8", timeout=300, creationflags=_NOWIN,
        env={**os.environ, **_GIT_ORTAM},
    )


def _git(vault: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=vault, check=True, capture_output=True, creationflags=_NOWIN,
                   env={**os.environ, **_GIT_ORTAM})


def _vault(tmp_path: Path) -> Path:
    vault = tmp_path / "vault"
    shutil.copytree(SABLON, vault, ignore=shutil.ignore_patterns("_en", "__pycache__", "*.pyc"))
    return vault


def test_git_olmayan_vaultta_anlasilir_hata_ve_bos_klasor_yok(tmp_path: Path) -> None:
    vault = _vault(tmp_path)
    hedef = tmp_path / "yedekler"
    sonuc = _calistir(vault, "yedekle", "--hedef", str(hedef))
    assert sonuc.returncode == 2
    assert "git init" in sonuc.stderr and "Traceback" not in sonuc.stderr
    assert not hedef.exists() or not any(hedef.iterdir())


def test_sablon_vaultunda_skill_kurucu_yoksa_atlanir_ve_uyarilar_hata_sayilmaz(tmp_path: Path) -> None:
    vault = _vault(tmp_path)
    _git(vault, "init", "-q")
    _git(vault, "add", "-A")
    _git(vault, "commit", "-qm", "ilk")
    hedef = vault / "yedekler"  # vault içindeki hedef anlık zip'e girmemeli
    sonuc = _calistir(vault, "yedekle", "--hedef", str(hedef))
    assert sonuc.returncode == 0, sonuc.stderr[-2000:]
    yedek = next(hedef.iterdir())
    sonuc = _calistir(vault, "dene", "--yedek", str(yedek))
    cikti = sonuc.stdout
    assert "ATLA skill installer" in cikti and "FAIL skill installer" not in cikti, cikti
    assert "FAIL izlenen dosyalar" not in cikti and "FAIL zip dosya" not in cikti, cikti
    basarisiz = [s for s in cikti.splitlines() if s.startswith("FAIL")]
    # Kalan tek olası hata şablonun kendi kırık bağlantılarıdır (ayrı düzeltme); bakım uyarıları hata değildir.
    assert all("kırık bağlantı" in s for s in basarisiz), basarisiz
