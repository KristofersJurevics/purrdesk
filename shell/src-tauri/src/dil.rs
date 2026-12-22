//! Kabuğun kendi metinlerinin (tepsi menüsü, yerel iletişim kutuları) dili.
//! İlk açılışta Windows arayüz dili; arayüz yüklenince `kabuk_dili` ile kendi dilini bildirir (tercih yalnız arayüzde saklanır).
use std::sync::atomic::{AtomicBool, Ordering};

use tauri::Webview;

use crate::browser::ensure_main_webview;

static ENGLISH: AtomicBool = AtomicBool::new(false);

#[link(name = "kernel32")]
extern "system" {
    fn GetUserDefaultUILanguage() -> u16;
}

/// Windows LANGID'inin birincil dili Türkçe (0x1F) değilse İngilizce.
fn langid_english(langid: u16) -> bool {
    langid & 0x3FF != 0x1F
}

pub(crate) fn init() {
    // SAFETY: parametresiz, yan etkisiz Windows çağrısı.
    ENGLISH.store(langid_english(unsafe { GetUserDefaultUILanguage() }), Ordering::Relaxed);
}

pub(crate) fn is_english() -> bool {
    ENGLISH.load(Ordering::Relaxed)
}

pub(crate) fn pick(english: bool, tr: &'static str, en: &'static str) -> &'static str {
    if english {
        en
    } else {
        tr
    }
}

fn parse_lang(raw: &str) -> Result<bool, String> {
    match raw {
        "tr" => Ok(false),
        "en" => Ok(true),
        _ => Err("geçersiz dil".into()),
    }
}

/// Arayüz açılışta (dil değişince sayfa yenilendiği için o zaman da) çözülmüş dilini bildirir.
#[tauri::command]
pub(crate) fn kabuk_dili(caller: Webview, lang: String) -> Result<(), String> {
    ensure_main_webview(caller.label())?;
    ENGLISH.store(parse_lang(&lang)?, Ordering::Relaxed);
    crate::tray::refresh_labels();
    Ok(())
}

#[cfg(test)]
pub(crate) fn set_english_for_test(v: bool) {
    ENGLISH.store(v, Ordering::Relaxed);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn windows_dili_turkce_degilse_ingilizce() {
        assert!(!langid_english(0x041F)); // tr-TR
        assert!(langid_english(0x0409)); // en-US
        assert!(langid_english(0x0407)); // de-DE
    }

    #[test]
    fn yalniz_tr_ve_en_kabul_edilir() {
        assert_eq!(parse_lang("tr"), Ok(false));
        assert_eq!(parse_lang("en"), Ok(true));
        for bad in ["", "TR", "system", "de"] {
            assert!(parse_lang(bad).is_err(), "{bad}");
        }
    }
}
