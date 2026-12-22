"""İmza anahtarı (TAURI_SIGNING_PRIVATE_KEY) yokken release iş akışı düşmemeli, imzasız önizleme üretmeli.

0.6.3 ve 0.6.4'te `build-windows` işi anahtar yoksa `exit 1` ile kırmızı kalıyordu; yerel `tools/derle.py`
ise aynı durumda `createUpdaterArtifacts=false` ile imzasız kurulum üretir. İş akışı artık aynı yolu izler.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "release.yml"


def _adimlar() -> list[dict]:
    veri = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return veri["jobs"]["build-windows"]["steps"]


def _adim(adimlar: list[dict], parca: str) -> dict:
    bulunan = [a for a in adimlar if parca in a.get("name", "")]
    assert len(bulunan) == 1, f"'{parca}' adlı tek adım beklenirdi: {[a.get('name') for a in bulunan]}"
    return bulunan[0]


def test_imza_denetimi_isi_dusurmez_ve_cikti_verir():
    adim = _adim(_adimlar(), "Check signing secret")
    assert adim.get("id") == "imza"
    betik = adim["run"]
    assert "exit 1" not in betik and "Write-Error" not in betik
    assert "imzali=false" in betik and "imzali=true" in betik
    assert "createUpdaterArtifacts\":false" in betik.replace(" ", "")


def test_imzali_ve_imzasiz_derleme_birbirini_disliyor():
    adimlar = _adimlar()
    imzali = _adim(adimlar, "Build signed")
    imzasiz = _adim(adimlar, "Build unsigned")
    assert imzali["if"].replace(" ", "") == "steps.imza.outputs.imzali=='true'"
    assert imzasiz["if"].replace(" ", "") == "steps.imza.outputs.imzali!='true'"
    assert "TAURI_SIGNING_PRIVATE_KEY" in imzali["env"]
    assert "TAURI_SIGNING_PRIVATE_KEY" not in imzasiz.get("env", {})
    assert imzali["with"]["includeUpdaterJson"] is True
    assert imzasiz["with"]["includeUpdaterJson"] is False
    assert imzasiz["with"]["releaseDraft"] is True
    assert "data/tauri-imzasiz.json" in imzasiz["with"]["args"]
    assert "data/tauri-release-overlay.json" in imzasiz["with"]["args"]


def test_imza_denetimi_derlemeden_once():
    adlar = [a.get("name", "") for a in _adimlar()]
    denetim = next(i for i, ad in enumerate(adlar) if "Check signing secret" in ad)
    derleme = next(i for i, ad in enumerate(adlar) if "Build signed" in ad)
    assert denetim < derleme


def _gate() -> list[dict]:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["gate"]["steps"]


def test_anahtar_varken_guncelleyici_yer_tutucuysa_derleme_duser():
    """Anahtar eklenip pubkey boş/OWNER kalırsa imzalı kurulum çıkar ama uygulama hiç güncelleme denetlemez."""
    adimlar = _adimlar()
    kapi = _adim(adimlar, "Check updater config")
    assert kapi["if"].replace(" ", "") == "steps.imza.outputs.imzali=='true'"
    assert "--guncelleyici-denetle" in kapi["run"]
    adlar = [a.get("name", "") for a in adimlar]
    assert adlar.index(kapi["name"]) < next(i for i, ad in enumerate(adlar) if "Build signed" in ad)


def test_sha256sums_taslak_surume_eklenir():
    """Sürüm notu kullanıcıyı SHA256SUMS.txt'e yönlendiriyor: dosya sürüm varlıkları arasında olmalı."""
    adimlar = _adimlar()
    adim = _adim(adimlar, "Attach SHA256SUMS")
    assert "gh release upload" in adim["run"] and "data/SHA256SUMS.txt" in adim["run"]
    assert "GH_TOKEN" in adim["env"] and "if" not in adim
    adlar = [a.get("name", "") for a in adimlar]
    assert adlar.index("Generate SHA256SUMS") < adlar.index(adim["name"])


def test_kapi_kurulum_ve_kabuk_testlerini_kosar():
    betik = "\n".join(a.get("run", "") for a in _gate())
    for parca in ("test_hooks_nsis.py", "test_nsis_sablon.py", "test_kaldir.py", "test_kurulum_adim.py", "test_release_imza.py",
                  "test_derle_kurulum.py", "test_guncelleme_koruma.py", "kurulum/tests", "cargo clippy", "cargo test"):
        assert parca in betik, f"gate işinde eksik: {parca}"
    kok = WORKFLOW.parents[2]
    for yol in re.findall(r"(?:tools|daemon)/tests/\w+\.py", betik):
        assert (kok / yol).is_file(), f"gate olmayan test dosyasını çağırıyor: {yol}"


def test_onizleme_kanali_yayin_aninda_guncellenir():
    """Kabuk preview kanalında `releases/download/preview/latest.json` okur; taslak yayımlanınca oraya kopyalanmalı."""
    veri = yaml.safe_load((WORKFLOW.parent / "preview-channel.yml").read_text(encoding="utf-8"))
    olay = veri.get("on", veri.get(True))  # YAML 1.1: `on` anahtarı True okunur
    assert olay == {"release": {"types": ["published"]}}
    is_ = veri["jobs"]["preview"]
    assert is_["permissions"] == {"contents": "write"} and "startsWith(github.event.release.tag_name, 'v')" in is_["if"]
    betik = "\n".join(a.get("run", "") for a in is_["steps"])
    assert "gh release upload preview" in betik and "latest.json" in betik
    assert "${{" not in betik  # olay verisi betiğe yalnız ortam değişkeniyle geçer
    rust = (WORKFLOW.parents[2] / "shell" / "src-tauri" / "src" / "updater.rs").read_text(encoding="utf-8")
    assert "/releases/download/preview/" in rust
