//! WebView2 Runtime yoksa ya da pencere kurulamazsa kabuk sessizce kapanmaz: neden ve resmî indirme adresi gösterilir.
use std::process::Command;

use windows::core::HSTRING;
use windows::Win32::UI::WindowsAndMessaging::{
    MessageBoxW, IDYES, MB_ICONERROR, MB_OK, MB_SETFOREGROUND, MB_YESNO,
};

use crate::daemon::log_hata;
use crate::dil;

const DOWNLOAD_URL: &str = "https://developer.microsoft.com/microsoft-edge/webview2/";

fn missing_text(english: bool) -> String {
    let body = dil::pick(
        english,
        "Purrdesk açılamadı: Microsoft Edge WebView2 Runtime bu bilgisayarda yok.\n\nKurup Purrdesk'i yeniden açın. Resmî indirme sayfası:",
        "Purrdesk could not start: the Microsoft Edge WebView2 Runtime is missing on this PC.\n\nInstall it, then open Purrdesk again. Official download page:",
    );
    let ask = dil::pick(english, "Sayfa şimdi açılsın mı?", "Open the page now?");
    format!("{body}\n{DOWNLOAD_URL}\n\n{ask}")
}

fn failed_text(english: bool, detail: &str) -> String {
    let body = dil::pick(
        english,
        "Purrdesk penceresi açılamadı. Bilgisayarı yeniden başlatıp tekrar deneyin; sürerse WebView2 Runtime'ı onarın:",
        "The Purrdesk window could not be opened. Restart the PC and try again; if it keeps happening, repair the WebView2 Runtime:",
    );
    format!("{body}\n{DOWNLOAD_URL}\n\n{detail}")
}

/// WebView2 kuruluysa true. Yoksa iletişim kutusu gösterir (istenirse indirme sayfasını açar) ve false döner.
pub(crate) fn ensure_available() -> bool {
    let Err(e) = tauri::webview_version() else { return true };
    log_hata(&format!("WebView2 Runtime bulunamadı: {e}"));
    let text = HSTRING::from(missing_text(dil::is_english()));
    // SAFETY: metinler çağrı boyunca yaşar; sahip pencere yok.
    let answer = unsafe { MessageBoxW(None, &text, &HSTRING::from("Purrdesk"), MB_YESNO | MB_ICONERROR | MB_SETFOREGROUND) };
    if answer == IDYES {
        let _ = Command::new("rundll32").arg("url.dll,FileProtocolHandler").arg(DOWNLOAD_URL).spawn();
    }
    false
}

pub(crate) fn report_start_failure(detail: &str) {
    log_hata(&format!("kabuk başlatılamadı: {detail}"));
    let text = HSTRING::from(failed_text(dil::is_english(), detail));
    // SAFETY: metinler çağrı boyunca yaşar; sahip pencere yok.
    unsafe { MessageBoxW(None, &text, &HSTRING::from("Purrdesk"), MB_OK | MB_ICONERROR | MB_SETFOREGROUND) };
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn iletiler_iki_dilde_ve_resmi_adresli() {
        for en in [false, true] {
            for t in [missing_text(en), failed_text(en, "0x80070002")] {
                assert!(t.contains("WebView2") && t.contains(DOWNLOAD_URL), "{t}");
            }
        }
        assert!(missing_text(false).contains("açılamadı") && missing_text(true).contains("could not start"));
        assert!(failed_text(true, "0x80070002").ends_with("0x80070002"));
    }

    #[test]
    fn kurulu_webview2_iletisimsiz_gecer() {
        if tauri::webview_version().is_ok() {
            assert!(ensure_available());
        }
    }
}
