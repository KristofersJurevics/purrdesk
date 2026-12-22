"""Dal kapısı (dal-kapisi.yml) yayın kapısıyla aynı adımları koşmalı.

0.7.0 etiketinde GitHub'ın Rust'ı 1.100'e geçmişti; yeni clippy kuralı ancak etiketten sonra görüldü ve kurulum dosyası
çıkmadı. Aynı kapı artık dallarda da koşuyor; iki dosya ayrışırsa dalın yeşili etiket için bir şey söylemez.
"""
from __future__ import annotations

import re
from pathlib import Path

AKISLAR = Path(__file__).resolve().parents[2] / ".github" / "workflows"
MANIFEST_ADIMI = "Verify version consistency and release manifest (denendi=true required)"


def _adimlar(dosya: str) -> dict[str, str]:
    metin = (AKISLAR / dosya).read_text(encoding="utf-8")
    govde = metin[metin.index("\n  gate:\n") + 1 :]
    sonraki = re.search(r"\n  [\w-]+:\n", govde[len("  gate:\n") :])
    if sonraki:
        govde = govde[: len("  gate:\n") + sonraki.start()]
    parcalar = re.split(r"\n(?=      - name: )", govde)[1:]
    return {p.split("- name: ", 1)[1].split("\n", 1)[0]: re.sub(r"\n\s*#[^\n]*", "", p).strip() for p in parcalar}


def test_dal_kapisi_yayin_kapisinin_adimlarini_kosar():
    yayin, dal = _adimlar("release.yml"), _adimlar("dal-kapisi.yml")
    assert MANIFEST_ADIMI in yayin
    eksik = [ad for ad in yayin if ad != MANIFEST_ADIMI and yayin[ad] != dal.get(ad)]
    assert eksik == []
    assert "tools/surum.py --check" in dal["Verify version consistency"]


def test_dal_kapisi_yayin_yapmaz_ve_sir_kullanmaz():
    metin = (AKISLAR / "dal-kapisi.yml").read_text(encoding="utf-8")
    assert "secrets." not in metin
    assert "contents: write" not in metin
    assert "tags:" not in metin


def test_arayuz_adimi_her_komutun_cikis_kodunu_denetler():
    for dosya in ("release.yml", "dal-kapisi.yml"):
        adim = _adimlar(dosya)["UI typecheck, lint and unit tests"]
        assert "if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }" in adim
        for betik in ("tsc", "lint", "test", "build"):
            assert f'"{betik}"' in adim
