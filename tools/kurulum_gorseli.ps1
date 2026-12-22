# Setup sihirbazının görsellerini depodaki beyaz kedi logosundan üretir (yalnız siyah, beyaz ve gri; dış kaynak yok).
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\kurulum_gorseli.ps1
# Çıktı: shell\src-tauri\windows\setup-yan.bmp (164x314) ve setup-ust.bmp (150x57), 24 bit BMP (NSIS yalnız BMP alır).
param([string]$Cikti = (Join-Path $PSScriptRoot "..\shell\src-tauri\windows"))
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing
$Cikti = (Resolve-Path $Cikti).Path
$logo = [System.Drawing.Image]::FromFile((Resolve-Path (Join-Path $PSScriptRoot "..\docs\assets\img\logo-white.png")).Path)

# Logonun sağ kenarı düz kesiktir: kedi görselin sağ kenarının ardından bakar.
function New-Gorsel([string]$Ad, [int]$En, [int]$Boy, [int]$Kedi, [int]$Ust) {
    $b = New-Object System.Drawing.Bitmap $En, $Boy, ([System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
    $g = [System.Drawing.Graphics]::FromImage($b)
    $g.Clear([System.Drawing.Color]::FromArgb(7, 7, 7)) # tokens.css --bg
    $g.InterpolationMode = "HighQualityBicubic"; $g.PixelOffsetMode = "HighQuality"; $g.CompositingQuality = "HighQuality"
    $g.DrawImage($logo, ($En - $Kedi), $Ust, $Kedi, $Kedi)
    $g.Dispose()
    $b.Save((Join-Path $Cikti $Ad), [System.Drawing.Imaging.ImageFormat]::Bmp)
    $b.Dispose()
}
New-Gorsel "setup-yan.bmp" 164 314 150 96
New-Gorsel "setup-ust.bmp" 150 57 52 5
$logo.Dispose()
