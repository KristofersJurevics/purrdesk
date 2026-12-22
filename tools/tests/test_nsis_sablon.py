"""Özelleştirilmiş NSIS şablonu (windows/installer.nsi) Tauri CLI'ın gömülü şablonundan yalnız eklemelerle ayrılır.

Tauri CLI yükseltilip gömülü şablon değişirse ilk test düşer: şablon yeni sürümden yeniden türetilmelidir.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
TAURI = KOK / "shell" / "src-tauri"
SABLON = TAURI / "windows" / "installer.nsi"
CLI = KOK / "ui" / "node_modules" / "@tauri-apps" / "cli-win32-x64-msvc"
BLOK = re.compile(r"; PURRDESK-BAS\n(.*?); PURRDESK-SON\n", re.S)


def _sablon() -> str:
    return SABLON.read_text(encoding="utf-8").replace("\r\n", "\n")


def _gomulu_sablon() -> str:
    """CLI ikilisindeki installer.nsi: `ManifestDPIAware true` çevresindeki kesintisiz metin."""
    ham = (CLI / "cli.win32-x64-msvc.node").read_bytes()
    i = ham.index(b"ManifestDPIAware true")
    metin_mi = lambda b: b >= 32 or b in (9, 10, 13)  # noqa: E731
    bas, son = i, i
    while metin_mi(ham[bas - 1]):
        bas -= 1
    while metin_mi(ham[son]):
        son += 1
    metin = ham[bas:son].decode("utf-8").replace("\r\n", "\n")
    return metin[metin.index("Unicode true"):]


def test_sablon_bloklar_cikarilinca_tauri_ozgunuyle_birebir_ayni():
    surum = json.loads((CLI / "package.json").read_text(encoding="utf-8"))["version"]
    assert f"Tauri CLI {surum}" in _sablon(), f"Tauri CLI {surum}: windows/installer.nsi yeni gömülü şablondan türetilmeli"
    ozgun, beklenen = BLOK.sub("", _sablon()), _gomulu_sablon()
    assert beklenen.startswith(ozgun), "şablon Tauri özgününden işaretli bloklar dışında ayrılıyor"
    # İkilide şablonun ardından başka sabit gelebilir; kesilen kısımda NSIS kodu kalmamalı
    assert ozgun.rstrip().endswith("FunctionEnd")
    kalan = beklenen[len(ozgun):]
    assert "Function " not in kalan and "Section" not in kalan


def test_yapilandirma_sablonu_ve_kancalari_kullanir():
    nsis = json.loads((TAURI / "tauri.conf.json").read_text(encoding="utf-8"))["bundle"]["windows"]["nsis"]
    assert nsis["template"] == "windows/installer.nsi" and nsis["installerHooks"] == "windows/hooks.nsh"
    assert nsis["displayLanguageSelector"] is True
    conf = json.loads((TAURI / "tauri.conf.json").read_text(encoding="utf-8"))
    assert conf["bundle"]["shortDescription"] == "Purrdesk local agent desk"


def test_yeni_setup_eski_kaldiriciyi_cagirmaz():
    """Kaldırıcıyı çağıran tek yer PageLeaveReinstall; ona giden tek sayfa da ilk komutunda iptal edilir."""
    metin = _sablon()
    govde = metin[metin.index("Function PageReinstall\n"):]
    komutlar = [s.strip() for s in govde.splitlines()[1:] if s.strip() and not s.strip().startswith(";")]
    assert komutlar[0] == "Abort"
    kod = [s.strip() for s in metin.splitlines() if not s.strip().startswith(";")]
    leave = metin.index("Function PageLeaveReinstall\n")
    leave_son = metin.index("FunctionEnd", leave)
    for m in re.finditer(r"ExecWait '\$R1'", metin):
        assert leave < m.start() < leave_son
    sayfa = metin.index("Function PageReinstall\n")
    cagrilar = [m.start() for m in re.finditer(r"Call PageLeaveReinstall", metin)]
    assert cagrilar and all(sayfa < c < metin.index("FunctionEnd", sayfa) for c in cagrilar)
    assert kod.count("Page custom PageReinstall PageLeaveReinstall") == 1


def test_dizin_sayfasi_ve_webview2_iletisi_ekleri():
    metin = _sablon()
    assert "!insertmacro MASA_DIZIN_SAYFASI\n; PURRDESK-SON\n!insertmacro MUI_PAGE_DIRECTORY\n" in metin
    assert metin.count('Abort "$(webview2AbortError)"') == metin.count("!insertmacro MASA_WEBVIEW2_ILETI") == 2
