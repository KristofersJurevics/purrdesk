"""Vault şablonu kancalar/kur.py: var olan pre-push kancası silinmez, origin denetiminden sonra çalışır."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
SABLON = KOK / "kurulum" / "vault-sablon" / "araclar"

pytestmark = pytest.mark.skipif(shutil.which("sh") is None, reason="sh yok")


def _kur(tmp_path: Path, *args: str) -> subprocess.CompletedProcess:
    vault = tmp_path / "vault"
    if not vault.exists():
        shutil.copytree(SABLON, vault / "araclar")
        (vault / ".git" / "hooks").mkdir(parents=True)
    return subprocess.run([sys.executable, str(vault / "araclar" / "kancalar" / "kur.py"), *args,
                           "--ayar", str(tmp_path / "claude" / "settings.json")],
                          capture_output=True, text=True, encoding="utf-8", check=True)


def test_onceki_kanca_zincirde_calisir_ve_kaldirinca_geri_gelir(tmp_path):
    kancalar = tmp_path / "vault" / ".git" / "hooks"
    _kur(tmp_path)  # yalnız klasörleri hazırlar (kuru çalıştırma)
    iz = tmp_path / "iz.txt"
    onceki = "#!/bin/sh\necho \"$1 $(cat)\" > '" + iz.as_posix() + "'\nexit 0\n"
    (kancalar / "pre-push").write_text(onceki, encoding="utf-8", newline="\n")
    os.chmod(kancalar / "pre-push", 0o755)

    _kur(tmp_path, "--uygula")
    shim = kancalar / "pre-push"
    assert "vault pre_push_origin" in shim.read_text(encoding="utf-8")

    def push(uzak: str, url: str) -> int:
        return subprocess.run(["sh", str(shim), uzak, url], input="refs/heads/main abc refs/heads/main def\n",
                              text=True, capture_output=True).returncode

    assert push("yedek", "https://gitlab.com/a/b") == 1
    assert not iz.exists()  # denetim düşünce eski kanca çalışmaz
    assert push("origin", "https://github.com/a/b") == 0
    assert iz.read_text(encoding="utf-8").strip() == "origin refs/heads/main abc refs/heads/main def"

    _kur(tmp_path, "--kaldir")
    assert shim.read_text(encoding="utf-8") == onceki
    assert not (kancalar / "pre-push.onceki").exists()


def test_onceki_kanca_yoksa_shim_yalniz_denetler(tmp_path):
    _kur(tmp_path)
    _kur(tmp_path, "--uygula")
    shim = tmp_path / "vault" / ".git" / "hooks" / "pre-push"
    ok = subprocess.run(["sh", str(shim), "origin", "https://github.com/a/b"], input="", text=True)
    assert ok.returncode == 0
    _kur(tmp_path, "--kaldir")
    assert not shim.exists()
