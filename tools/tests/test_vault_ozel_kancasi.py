"""araclar/kancalar/ozel_koruma.py: göreli ve `.`/`..` içeren yollar ozel/ kilidini aşmamalı.

0.6.3'te ajan vault kökünde `Grep(path=".")` ya da `Glob("**/*.md", path=".")` çağırınca kanca bunu dar arama
sanıp geçiriyordu (ozel/ de taranıyordu); `vault/02-notlar/../ozel/x.md` okuması da engellenmiyordu.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
KANCA = ROOT / "kurulum" / "vault-sablon" / "araclar" / "kancalar" / "ozel_koruma.py"
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _calistir(kanca: Path, *args: str, girdi: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-I", "-B", str(kanca), *args], input=girdi, capture_output=True,
                          text=True, encoding="utf-8", timeout=60, creationflags=_NOWIN)


def test_kanca_kendi_denemesi_gecer() -> None:
    sonuc = _calistir(KANCA, "--selftest")
    assert sonuc.returncode == 0, sonuc.stdout[-3000:]
    assert "HATA" not in sonuc.stdout


@pytest.mark.parametrize(("arac", "girdi", "cwd_alt"), [
    ("Grep", {"pattern": "x", "path": "."}, ""),
    ("Glob", {"pattern": "**/*.md", "path": "."}, ""),
    ("Grep", {"pattern": "x", "path": "02-notlar/../ozel"}, ""),
    ("Read", {"file_path": "../ozel/a.md"}, "02-notlar"),
    ("Bash", {"command": "cat 02-notlar/../ozel/a.md"}, ""),
    ("Bash", {"command": "cat ../ozel/a.md"}, "02-notlar"),
    ("Bash", {"command": "ls -la \"../ozel\""}, "02-notlar"),
    ("Bash", {"command": "cd ozel; ls"}, ""),
    ("Bash", {"command": "cd ozel&&ls"}, ""),
    ("Bash", {"command": "cd ozel|x"}, ""),
    ("Bash", {"command": "(cd ozel)"}, ""),
    ("Bash", {"command": "ls;cat ozel\necho x"}, ""),
])
def test_goreli_yol_ozel_kilidini_asmaz(tmp_path: Path, arac: str, girdi: dict, cwd_alt: str) -> None:
    vault = tmp_path / "vault"
    (vault / "araclar" / "kancalar").mkdir(parents=True)
    (vault / "02-notlar").mkdir()
    kanca = vault / "araclar" / "kancalar" / KANCA.name
    shutil.copy2(KANCA, kanca)
    olay = {"tool_name": arac, "tool_input": girdi, "cwd": str(vault / cwd_alt) if cwd_alt else str(vault)}
    sonuc = _calistir(kanca, girdi=json.dumps(olay))
    assert sonuc.returncode == 2, (sonuc.returncode, sonuc.stderr)


@pytest.mark.parametrize(("komut", "cwd_alt"), [
    ("cat ../README.md", "02-notlar"),
    ("ls ../02-notlar/ozel_ders.md", "02-notlar"),
    ("grep ozellik notlar.md; ls", ""),
    ("cat kisisel-ozel-not.md&&ls", ""),
    ("python araclar/kancalar/ozel_koruma.py --selftest; echo", ""),
])
def test_bash_goreli_yol_ozel_disinda_engellenmez(tmp_path: Path, komut: str, cwd_alt: str) -> None:
    vault = tmp_path / "vault"
    (vault / "araclar" / "kancalar").mkdir(parents=True)
    (vault / "02-notlar").mkdir()
    kanca = vault / "araclar" / "kancalar" / KANCA.name
    shutil.copy2(KANCA, kanca)
    olay = {"tool_name": "Bash", "tool_input": {"command": komut}, "cwd": str(vault / cwd_alt) if cwd_alt else str(vault)}
    sonuc = _calistir(kanca, girdi=json.dumps(olay))
    assert sonuc.returncode == 0, (sonuc.returncode, sonuc.stderr)
