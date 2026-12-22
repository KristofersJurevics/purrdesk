"""Kurulum dil seçici: /S, /P (uygulama içi güncelleme), /UPDATE sessizdir; kayıtlı dil korunur.

installer.nsi'deki Purrdesk dil işlevi (MasaDilSec) gerçek makensis ile küçük bir sınama kurulumcusuna
gömülür. HKCU'ya yazılmaz; yalnız okunur (kayıtlı dil sınamasında var olan bir HKCU değeri kullanılır).
"""

from __future__ import annotations

import os
import re
import subprocess
import uuid
import winreg
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TAURI = REPO / "shell" / "src-tauri"
SABLON = TAURI / "windows" / "installer.nsi"
MAKENSIS = Path(os.environ.get("LOCALAPPDATA", "")) / "tauri" / "NSIS" / "makensis.exe"
GIZLI = 0x08000000


def _masa_dil_sec() -> str:
    metin = SABLON.read_text(encoding="utf-8").replace("\r\n", "\n")
    bas = metin.find("Function MasaDilSec\n")
    assert bas != -1, "installer.nsi içinde MasaDilSec işlevi yok"
    son = metin.find("FunctionEnd", bas)
    assert son != -1
    return metin[bas:son + len("FunctionEnd")]


def test_sablon_dil_secici_ozgun_blok_icinde_ve_kosullu():
    metin = SABLON.read_text(encoding="utf-8").replace("\r\n", "\n")
    # .onInit: Purrdesk bloğu özgün MUI_LANGDLL_DISPLAY'i devre dışı bırakıp kendi işlevini çağırır.
    on_init = metin[metin.index("Function .onInit"):]
    on_init = on_init[:on_init.index("FunctionEnd")]
    assert "Call MasaDilSec" in on_init
    assert '!define /redef DISPLAYLANGUAGESELECTOR "false"' in on_init
    # İşlev: önce kayıtlı dili okur, /S (Silent), /P (passive) ve /UPDATE kiplerinde pencere açmaz.
    islev = _masa_dil_sec()
    for parca in (
        'ReadRegStr $R0 HKCU "${MANUPRODUCTKEY}" "${MUI_LANGDLL_REGISTRY_VALUENAME}"',
        'ReadRegStr $R0 HKCU "${MASA_ESKI_KAYIT}" "${MUI_LANGDLL_REGISTRY_VALUENAME}"',
        "${If} ${Silent}",
        "${If} $PassiveMode = 1",
        "${If} $UpdateMode = 1",
        'LangDLL::LangDialog "Installer Language" "Please select a language." AC ${MUI_LANGDLL_LANGUAGES_CP} ""',
    ):
        assert parca in islev, f"MasaDilSec eksik: {parca}"
    # Kayıtlı dil pencere açılmadan önce $LANGUAGE'a konur ve boş değilse pencere hiç açılmaz.
    assert islev.index("StrCpy $LANGUAGE $R0") < islev.index("LangDLL::LangDialog")
    assert islev.index('${If} $R0 != ""') < islev.index("LangDLL::LangDialog")


def _derle(tmp: Path, kayit: str, deger_adi: str) -> Path:
    if not MAKENSIS.is_file():
        pytest.fail(f"makensis yok ({MAKENSIS}); önce tools/derle.py --kurulum (Tauri NSIS'i indirir)")
    nsi, exe = tmp / "dil-sinama.nsi", tmp / "dil-sinama.exe"
    nsi.write_text(rf"""
Unicode true
!include MUI2.nsh
!include FileFunc.nsh
!include LogicLib.nsh
!define MUI_DISABLE_INSERT_LANGUAGE_AFTER_PAGES_WARNING
!define VERSION "0.0.0"
!define MANUPRODUCTKEY "{kayit}"
!define MASA_ESKI_KAYIT "Software\PurrdeskSinama-{uuid.uuid4().hex}\Masa"
!define MUI_LANGDLL_REGISTRY_VALUENAME "{deger_adi}"
Var PassiveMode
Var UpdateMode
Name "nsis-dil-sinama"
OutFile "{exe}"
RequestExecutionLevel user
InstallDir "$TEMP\nsis-dil-sinama"
AutoCloseWindow true
Page instfiles
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "Turkish"
!insertmacro MUI_RESERVEFILE_LANGDLL
{_masa_dil_sec()}
Function .onInit
  ${{GetOptions}} $CMDLINE "/P" $PassiveMode
  ${{IfNot}} ${{Errors}}
    StrCpy $PassiveMode 1
  ${{EndIf}}
  ${{GetOptions}} $CMDLINE "/UPDATE" $UpdateMode
  ${{IfNot}} ${{Errors}}
    StrCpy $UpdateMode 1
  ${{EndIf}}
  Call MasaDilSec
  ReadEnvStr $0 MASA_SINAMA_IZ
  FileOpen $1 $0 w
  FileWriteUTF16LE $1 "$PassiveMode|$UpdateMode|$LANGUAGE"
  FileClose $1
FunctionEnd
Section
  SetAutoClose true
SectionEnd
""", encoding="utf-8-sig")
    r = subprocess.run([str(MAKENSIS), "/V2", str(nsi)], capture_output=True, text=True, errors="replace",
                       creationflags=GIZLI, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]
    return exe


def _kos(exe: Path, bayraklar: str, iz: Path) -> str:
    env = dict(os.environ, MASA_SINAMA_IZ=str(iz))
    # Pencere açılırsa süre dolar: /S, /P ve /UPDATE kiplerinde dil penceresi çıkmamalı.
    r = subprocess.run(f'"{exe}" {bayraklar} /D={iz.parent / "hedef"}'.strip(), env=env, creationflags=GIZLI, timeout=20)
    assert r.returncode == 0
    return iz.read_bytes().decode("utf-16-le")


@pytest.mark.parametrize("bayraklar", ["/S", "/P", "/UPDATE", "/P /UPDATE"],
                         ids=["sessiz", "passive", "UPDATE", "uygulama_ici"])
def test_dil_penceresi_sessiz_ve_guncellemede_cikmaz(tmp_path: Path, bayraklar: str):
    kayit = rf"Software\PurrdeskSinama-{uuid.uuid4().hex}\Purrdesk"
    exe = _derle(tmp_path, kayit, "Installer Language")
    iz = tmp_path / "iz.txt"
    sonuc = _kos(exe, bayraklar, iz)
    passive, update, _dil = sonuc.split("|")
    assert ("1" if "/P" in bayraklar else "") == passive
    assert ("1" if "/UPDATE" in bayraklar else "") == update


def test_kayitli_dil_korunur_ve_pencere_yerine_kullanilir(tmp_path: Path):
    # HKCU'da var olan bir metin değeri (yazılmaz): MasaDilSec kayıtlı dili $LANGUAGE'a kopyalar, pencere açmaz.
    kayit, deger_adi = r"Control Panel\International", "Locale"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, kayit) as h:
        beklenen = str(winreg.QueryValueEx(h, deger_adi)[0])
    exe = _derle(tmp_path, kayit, deger_adi)
    iz = tmp_path / "iz.txt"
    for bayraklar in ("/S", "/P /UPDATE", "/UPDATE"):
        iz.unlink(missing_ok=True)
        sonuc = _kos(exe, bayraklar, iz)
        assert sonuc.split("|")[2] == beklenen, f"{bayraklar}: kayıtlı dil korunmadı ({sonuc})"
