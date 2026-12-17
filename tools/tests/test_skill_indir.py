"""tools/skill_indir.py testleri: ağ mock'lu, gerçek internet yok, yalnız tmp_path kullanılır."""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import skill_indir as si  # noqa: E402


def _zip(uyeler: dict[str, bytes], *, symlink: str | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for ad, veri in uyeler.items():
            zf.writestr(ad, veri)
        if symlink:
            info = zipfile.ZipInfo(symlink)
            info.external_attr = (0o120777 << 16)
            zf.writestr(info, b"hedef")
    return buf.getvalue()


class _Yanit:
    def __init__(self, veri: bytes, url: str = "https://codeload.github.com/x/y/zip/HEAD"):
        self._veri = veri
        self._url = url
        self._pos = 0

    def read(self, n: int = -1) -> bytes:
        if n is None or n < 0:
            n = len(self._veri) - self._pos
        parca = self._veri[self._pos:self._pos + n]
        self._pos += len(parca)
        return parca

    def geturl(self) -> str:
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _sahte_ag(monkeypatch, veri: bytes):
    cagrilar: list[str] = []

    def urlopen(istek, timeout=None):
        cagrilar.append(istek.full_url if hasattr(istek, "full_url") else str(istek))
        return _Yanit(veri)

    monkeypatch.setattr(si.urllib.request, "urlopen", urlopen)
    return cagrilar


def test_liste_katalogu_yazar(capsys):
    assert si.main(["--liste"]) == 0
    c = capsys.readouterr().out
    assert f"({len(si.KATALOG)})" in c and "unslop" not in si.KATALOG
    assert "build-live-game" in c and "Unity-Companion" in c
    assert "doc-coauthoring" in c and "ponytail" in c
    assert len(si.KATALOG) == 23


def test_basarili_indirme_ve_cikarma(tmp_path, monkeypatch, capsys):
    veri = _zip({
        "repo-abc/skills/ponytail/SKILL.md": b"---\nname: ponytail\n---\n# ponytail\n",
        "repo-abc/skills/ponytail/LICENSE": b"Attribution 4.0 International\n",
        "repo-abc/skills/ponytail/alt/not.md": b"not\n",
        "repo-abc/skills/baska/SKILL.md": b"gizli\n",
    })
    cagrilar = _sahte_ag(monkeypatch, veri)
    hedef = tmp_path / "skills"
    assert si.main(["--skill", "ponytail", "--hedef", str(hedef), "--evet"]) == 0
    out = capsys.readouterr().out
    assert "lisans belirtilmemiş" in out and out.count("[lisans uyarısı]") >= 4  # önce + sonra
    assert len(cagrilar) == 1 and si.KATALOG["ponytail"]["commit"] in cagrilar[0]
    assert (hedef / "ponytail" / "SKILL.md").read_text(encoding="utf-8").startswith("---")
    assert (hedef / "ponytail" / "alt" / "not.md").is_file()
    assert not (hedef / "ponytail" / "baska").exists()
    assert not (hedef / "baska").exists()
    assert not list(hedef.glob(".*indir_tmp*"))


def test_zip_slip_reddedilir(tmp_path, monkeypatch):
    veri = _zip({
        "repo-abc/skills/ponytail/SKILL.md": b"x\n",
        "../kacis.txt": b"kotu\n",
    })
    _sahte_ag(monkeypatch, veri)
    hedef = tmp_path / "skills"
    assert si.main(["--skill", "ponytail", "--hedef", str(hedef), "--evet"]) == 1
    assert not (tmp_path / "kacis.txt").exists() and not (hedef / "ponytail").exists()


def test_zip_icindeki_gecis_reddedilir(tmp_path, monkeypatch):
    veri = _zip({
        "repo-abc/skills/ponytail/SKILL.md": b"x\n",
        "repo-abc/skills/ponytail/../../kacis.txt": b"kotu\n",
    })
    _sahte_ag(monkeypatch, veri)
    hedef = tmp_path / "skills"
    assert si.main(["--skill", "ponytail", "--hedef", str(hedef), "--evet"]) == 1
    assert not (tmp_path / "kacis.txt").exists() and not (hedef / "ponytail").exists()


def test_symlink_reddedilir(tmp_path, monkeypatch):
    veri = _zip({"repo-abc/skills/ponytail/SKILL.md": b"x\n"}, symlink="repo-abc/skills/ponytail/link")
    _sahte_ag(monkeypatch, veri)
    hedef = tmp_path / "skills"
    assert si.main(["--skill", "ponytail", "--hedef", str(hedef), "--evet"]) == 1
    assert not (hedef / "ponytail").exists()


def test_onaysiz_indirme_reddedilir(tmp_path, monkeypatch, capsys):
    def yasak(*a, **k):
        raise AssertionError("ağ çağrısı olmamalıydı")

    monkeypatch.setattr(si.urllib.request, "urlopen", yasak)
    monkeypatch.setattr("builtins.input", lambda *a: (_ for _ in ()).throw(EOFError()))
    hedef = tmp_path / "skills"
    assert si.main(["--skill", "ponytail", "--hedef", str(hedef)]) == 1
    assert not hedef.exists()
    assert "onay" in capsys.readouterr().err.lower()
    # açık "hayır" da reddedilir
    monkeypatch.setattr("builtins.input", lambda *a: "hayır")
    assert si.main(["--skill", "ponytail", "--hedef", str(hedef)]) == 1
    assert not hedef.exists()


def test_uzerine_yazma_korumasi(tmp_path, monkeypatch):
    veri = _zip({"repo-abc/skills/ponytail/SKILL.md": b"yeni\n"})
    _sahte_ag(monkeypatch, veri)
    hedef = tmp_path / "skills"
    eski = hedef / "ponytail"
    eski.mkdir(parents=True)
    (eski / "SKILL.md").write_text("eski\n", encoding="utf-8")
    assert si.main(["--skill", "ponytail", "--hedef", str(hedef), "--evet"]) == 1
    assert (eski / "SKILL.md").read_text(encoding="utf-8") == "eski\n"
    assert si.main(["--skill", "ponytail", "--hedef", str(hedef), "--evet", "--uzerine-yaz"]) == 0
    assert (eski / "SKILL.md").read_text(encoding="utf-8") == "yeni\n"


@pytest.mark.parametrize("ad", ["agent-reach", "ruflo", "../kacis", "olmayan-skill", "a/b"])
def test_yasakli_ve_bilinmeyen_ad_reddedilir(tmp_path, monkeypatch, ad):
    def yasak(*a, **k):
        raise AssertionError("ağ çağrısı olmamalıydı")

    monkeypatch.setattr(si.urllib.request, "urlopen", yasak)
    hedef = tmp_path / "skills"
    assert si.main(["--skill", ad, "--hedef", str(hedef), "--evet"]) == 1
    assert not hedef.exists()


def test_sabit_commit_ve_yol_kullanilir(tmp_path, monkeypatch):
    veri = _zip({
        "skills-abc/skills/engineering/tdd/SKILL.md": b"tdd\n",
        "skills-abc/skills/engineering/diagnosing-bugs/SKILL.md": b"db\n",
    })
    cagrilar = _sahte_ag(monkeypatch, veri)
    hedef = tmp_path / "skills"
    assert si.main(["--skill", "tdd", "--hedef", str(hedef), "--evet"]) == 0
    assert cagrilar[0].endswith("/zip/HEAD")  # commit yoksa varsayılan dal
    assert (hedef / "tdd" / "SKILL.md").is_file()
    assert not (hedef / "tdd" / "diagnosing-bugs").exists()


def test_gecersiz_depo_ve_bozuk_arsiv(tmp_path, monkeypatch):
    with pytest.raises(si.IndirmeHatasi):
        si._depo_url("http://github.com/a/b", "")
    with pytest.raises(si.IndirmeHatasi):
        si._depo_url("https://example.org/a/b", "")
    _sahte_ag(monkeypatch, b"zip degil")
    assert si.main(["--skill", "ponytail", "--hedef", str(tmp_path / "s"), "--evet"]) == 1
    assert not (tmp_path / "s" / "ponytail").exists()
