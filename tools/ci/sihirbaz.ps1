# Purrdesk Setup duman sınamasının arayüz adımları (kurulum_duman.py çağırır; yalnız GitHub Actions).
#   kur   : Setup'ı bayraksız açar, sihirbazda dil penceresini ve her sayfayı varsayılanlarla geçer. Çıkış: Setup'ınki, 90 beklenmeyen ileti, 91 süre doldu.
#   tepsi : çalışan masa.exe'nin tepsi menüsünü açıp Quit/Çık öğesini seçer. Çıkış: 0, 92 tepsi penceresi yok, 93 menü öğesi yok.
#   ekran : ekran görüntüsü alır.
param(
    [Parameter(Mandatory)][ValidateSet("kur", "tepsi", "ekran")][string]$Kip,
    [string]$Hedef, [string]$Dosya, [string]$Surum, [int]$SureSn = 1080
)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Windows.Forms, System.Drawing
Add-Type @"
using System; using System.Collections.Generic; using System.Runtime.InteropServices; using System.Text;
public static class Pencere {
    delegate bool Geri(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumWindows(Geri g, IntPtr l);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] public static extern bool IsWindowEnabled(IntPtr h);
    [DllImport("user32.dll")] public static extern IntPtr GetDlgItem(IntPtr h, int id);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
    public static List<IntPtr> Bul(int pid, string sinif) {
        var o = new List<IntPtr>();
        EnumWindows((h, l) => {
            uint p; GetWindowThreadProcessId(h, out p);
            var s = new StringBuilder(256); GetClassName(h, s, 256);
            if (p == pid && s.ToString() == sinif) o.Add(h);
            return true;
        }, IntPtr.Zero);
        return o;
    }
}
"@
$Oge = [System.Windows.Automation.AutomationElement]
$Kapsam = [System.Windows.Automation.TreeScope]
$Hepsi = [System.Windows.Automation.Condition]::TrueCondition

function Save-Screen([string]$Yol) {
    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
    $r = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    $g = [System.Drawing.Graphics]::FromImage($r)
    $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
    $r.Save($Yol, [System.Drawing.Imaging.ImageFormat]::Png)
}
function Get-Texts([IntPtr]$H) {
    ($Oge::FromHandle($H).FindAll($Kapsam::Descendants, $Hepsi) | ForEach-Object { $_.Current.Name } | Where-Object { $_ }) -join " | "
}
function Invoke-Element($E) {
    $E.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
}

if ($Kip -eq "ekran") { Save-Screen $Dosya; exit 0 }

if ($Kip -eq "kur") {
    $p = Start-Process -FilePath $Hedef -PassThru
    $null = $p.Handle # ExitCode okunabilsin
    $son = (Get-Date).AddSeconds($SureSn); $sayfa = 0; $gorulen = ""; $onay = [IntPtr]::Zero
    while (-not $p.HasExited) {
        if ((Get-Date) -gt $son) { Save-Screen "$Dosya\sihirbaz-sure.png"; Write-Host "süre doldu"; $p.Kill(); exit 91 }
        Start-Sleep -Milliseconds 700
        try {
            $acik = @([Pencere]::Bul($p.Id, "#32770") | Where-Object { [Pencere]::IsWindowVisible($_) -and [Pencere]::IsWindowEnabled($_) })
            foreach ($h in $acik) {
                if ($h -eq $onay) { continue } # onaylandı, kapanıyor
                $ileri = [Pencere]::GetDlgItem($h, 1)
                $ana = [Pencere]::GetDlgItem($h, 3) -ne [IntPtr]::Zero # sihirbaz penceresinde Geri (3) vardır, ileti kutusunda yok
                $metin = Get-Texts $h
                $dil = [Pencere]::GetDlgItem($h, 1002) -ne [IntPtr]::Zero # LangDLL dil penceresinde liste kutusu (1002), Geri düğmesi yok
                if (-not $ana -and $dil) {
                    Save-Screen "$Dosya\sihirbaz-dil.png"
                    Write-Host "dil seçimi: $metin"
                    if ($ileri -eq [IntPtr]::Zero) { $p.Kill(); exit 90 }
                    # LangDLL penceresinin OK düğmesi BM_CLICK ile tıklanır (UIA Invoke bu pencerede desteklenmeyebilir).
                    $null = [Pencere]::PostMessage($ileri, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero)
                } elseif (-not $ana) {
                    Save-Screen "$Dosya\sihirbaz-ileti.png"
                    Write-Host "ileti: $metin"
                    # Tek beklenen ileti yerinde güncelleme onayıdır: iki sürümü de yazar, varsayılan düğmesi Tamam/OK.
                    if ($onay -ne [IntPtr]::Zero -or $ileri -eq [IntPtr]::Zero -or -not $metin.Contains($Surum) -or -not $metin.Contains("0.6.11")) {
                        $p.Kill(); exit 90
                    }
                    Invoke-Element ($Oge::FromHandle($ileri))
                    $onay = $h
                } elseif ($ileri -ne [IntPtr]::Zero -and [Pencere]::IsWindowVisible($ileri) -and [Pencere]::IsWindowEnabled($ileri)) {
                    if ($metin -ne $gorulen) {
                        $sayfa++; $gorulen = $metin
                        Save-Screen "$Dosya\sihirbaz-$sayfa.png"
                        Write-Host "sayfa ${sayfa}: $metin"
                    }
                    Invoke-Element ($Oge::FromHandle($ileri))
                }
            }
        } catch { Write-Host "yeniden denenecek: $($_.Exception.Message)" } # sayfa değişirken öğe kaybolabilir
    }
    if ($onay -eq [IntPtr]::Zero) { Write-Host "yerinde güncelleme onayı hiç görünmedi"; exit 90 }
    exit $p.ExitCode
}

# tepsi: tray-icon 0.25.1 gizli penceresi (sınıf tray_icon_app), geri çağrı iletisi 6002; sağ tuş bırakma (0x0205) menüyü açar
$masa = Get-Process masa -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $Hedef } | Select-Object -First 1
$tepsi = if ($masa) { [Pencere]::Bul($masa.Id, "tray_icon_app") | Select-Object -First 1 }
if (-not $tepsi) { Write-Host "tepsi penceresi bulunamadı"; exit 92 }
# Menü konumu görev çubuğundan sorulur: explorer çalışmıyorsa tray-icon menüyü hiç açmaz.
if (-not (Get-Process explorer -ErrorAction SilentlyContinue)) { Start-Process explorer.exe; Start-Sleep 10 }
$adlar = "Quit", "Çık"
foreach ($deneme in 1..5) {
    $null = [Pencere]::PostMessage($tepsi, 6002, [IntPtr]::Zero, [IntPtr]0x0205)
    Start-Sleep 2
    foreach ($m in [Pencere]::Bul($masa.Id, "#32768")) {
        $ogeler = @($Oge::FromHandle($m).FindAll($Kapsam::Descendants, $Hepsi))
        Write-Host "menü: $(($ogeler | ForEach-Object { $_.Current.Name }) -join ' | ')"
        $cik = $ogeler | Where-Object { $adlar -ccontains $_.Current.Name } | Select-Object -First 1
        if ($cik) { Invoke-Element $cik; exit 0 }
    }
}
exit 93
