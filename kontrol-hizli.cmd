@echo off
setlocal
cd /d "%~dp0"
set FAIL=0

rem Python arama sirasi: yerel .venv, MASA_PYTHON, ana calisma agacinin .venv'i
set PY=
if exist ".venv\Scripts\python.exe" set "PY=%CD%\.venv\Scripts\python.exe"
if not defined PY if defined MASA_PYTHON if exist "%MASA_PYTHON%" set "PY=%MASA_PYTHON%"
if not defined PY call :anadepo
if not defined PY (
  echo [kontrol-hizli] HATA: python bulunamadi ^(.venv, MASA_PYTHON, ana depo .venv^)
  echo [kontrol-hizli] KIRMIZI
  exit /b 1
)

rem Hizli kalite kapisi: daemon smoke pytest + ruff (varsa) + protokol/surum + iz kapisi + UI tsc.
rem Bu betik derleme, clippy, vitest ve e2e kosmaz; tam kapi icin kontrol.cmd kullanilir.
set PYTHONDONTWRITEBYTECODE=1

echo [kontrol-hizli] daemon: smoke pytest
if not exist "daemon\pyproject.toml" (
  echo [kontrol-hizli] daemon: henuz yok
) else (
  pushd daemon
  "%PY%" -m pytest -q -m smoke
  if errorlevel 1 set FAIL=1
  popd
)

echo [kontrol-hizli] ruff check
where ruff >nul 2>nul
if not errorlevel 1 goto :ruff_ok
"%PY%" -m ruff --version >nul 2>nul
if not errorlevel 1 goto :ruff_mod
echo [kontrol-hizli] UYARI: ruff bulunamadi; ruff check atlandi ^(global kurulum yapilmaz^)
goto :ruff_done

:ruff_ok
ruff check --config daemon\pyproject.toml daemon\src daemon\tests tools
if errorlevel 1 set FAIL=1
goto :ruff_done

:ruff_mod
"%PY%" -m ruff check --config daemon\pyproject.toml daemon\src daemon\tests tools
if errorlevel 1 set FAIL=1

:ruff_done
echo [kontrol-hizli] protokol uretimi guncel mi
if not exist "tools\gen_protocol.py" (
  echo [kontrol-hizli] protokol uretimi: henuz yok
) else (
  "%PY%" tools\gen_protocol.py --check
  if errorlevel 1 (set FAIL=1) else echo [kontrol-hizli] protokol uretimi: guncel
)

echo [kontrol-hizli] surum tutarliligi
if not exist "tools\surum.py" (
  echo [kontrol-hizli] surum: henuz yok
) else (
  "%PY%" tools\surum.py --check
  if errorlevel 1 set FAIL=1
)

echo [kontrol-hizli] iz kapisi
call :iz_kapisi
if errorlevel 1 set FAIL=1

echo [kontrol-hizli] ui: tsc --noEmit
if not exist "ui\package.json" (
  echo [kontrol-hizli] ui: henuz yok
  goto :ui_done
)
set "TSC="
set "GECICI_LINK=0"
if exist "ui\node_modules\.bin\tsc.cmd" for %%T in ("ui\node_modules\.bin\tsc.cmd") do set "TSC=%%~fT"
if defined TSC goto :ui_tsc
if not exist "..\masa\ui\node_modules\.bin\tsc.cmd" (
  echo [kontrol-hizli] HATA: ui\node_modules yok ^(ui klasorunde npm install^)
  set FAIL=1
  goto :ui_done
)
if exist "ui\node_modules" (
  echo [kontrol-hizli] HATA: ui\node_modules eksik ^(ui klasorunde npm install^)
  set FAIL=1
  goto :ui_done
)
rem TypeScript node_modules'u proje dizininden arar; dogrudan yol yetmez, gecici junction kur ve kaldir
for %%N in ("..\masa\ui\node_modules") do set "LINK_HEDEF=%%~fN"
cmd /c mklink /J "ui\node_modules" "%LINK_HEDEF%" >nul
if errorlevel 1 (
  echo [kontrol-hizli] HATA: gecici ui\node_modules bagi olusturulamadi
  set FAIL=1
  goto :ui_done
)
set "TSC=%CD%\ui\node_modules\.bin\tsc.cmd"
set "GECICI_LINK=1"

:ui_tsc
pushd ui
call "%TSC%" --noEmit
if errorlevel 1 set FAIL=1
popd
if "%GECICI_LINK%"=="1" cmd /c rmdir "ui\node_modules"

:ui_done

if "%FAIL%"=="0" (echo [kontrol-hizli] YESIL) else (echo [kontrol-hizli] KIRMIZI)
exit /b %FAIL%

:iz_kapisi
if not exist "tools\iz_kapisi.py" (
  echo [kontrol-hizli] iz kapisi: henuz yok
  exit /b 0
)
rem Git yollari UTF-8 yazar; ASCII disi adlar bozulmasin diye gecici olarak UTF-8 kod sayfasi
set "ONCEKI_CP="
for /f "tokens=2 delims=:" %%C in ('chcp 2^>nul') do set "ONCEKI_CP=%%C"
chcp 65001 >nul 2>nul
set "IZ_FILES="
for /f "delims=" %%F in ('git -c "core.quotepath=false" diff --name-only --diff-filter=ACMR master...HEAD 2^>nul') do call :ekle "%%F"
for /f "delims=" %%F in ('git -c "core.quotepath=false" diff --name-only --diff-filter=ACMR HEAD 2^>nul') do call :ekle "%%F"
for /f "delims=" %%F in ('git -c "core.quotepath=false" ls-files --others --exclude-standard 2^>nul') do call :ekle "%%F"
if not defined IZ_FILES (
  if defined ONCEKI_CP chcp%ONCEKI_CP% >nul 2>nul
  echo [kontrol-hizli] iz kapisi: degisen dosya yok, atlandi
  exit /b 0
)
"%PY%" tools\iz_kapisi.py %IZ_FILES%
set "IZ_EXIT=%errorlevel%"
if defined ONCEKI_CP chcp%ONCEKI_CP% >nul 2>nul
exit /b %IZ_EXIT%

:ekle
if "%~1"=="" exit /b 0
set IZ_FILES=%IZ_FILES% "%~1"
exit /b 0

:anadepo
for /f "delims=" %%G in ('git rev-parse --git-common-dir 2^>nul') do set "GC=%%~fG"
if not defined GC exit /b 0
set "GC=%GC:/=\%"
if exist "%GC%\..\.venv\Scripts\python.exe" for %%P in ("%GC%\..\.venv\Scripts\python.exe") do set "PY=%%~fP"
exit /b 0
