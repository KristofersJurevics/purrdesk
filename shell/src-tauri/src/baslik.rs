//! Yerel başlık çubuğunu arayüzün çerçeve rengine boyar (Windows 11 22000+). Çubuk yerel kalır: Snap Layouts,
//! sürükleme ve çift tık bozulmaz. Windows 10 bu öznitelikleri tanımaz; çağrı hata döner ve yok sayılır.
use tauri::{AppHandle, Webview};

use crate::browser::ensure_main_webview;
use crate::window_state::main_window;

/// [r, g, b] -> COLORREF (0x00BBGGRR).
fn colorref([r, g, b]: [u8; 3]) -> u32 {
    u32::from(r) | (u32::from(g) << 8) | (u32::from(b) << 16)
}

#[tauri::command]
pub fn baslik_rengi(caller: Webview, app: AppHandle, zemin: [u8; 3], metin: [u8; 3]) -> Result<(), String> {
    ensure_main_webview(caller.label())?;
    #[cfg(windows)]
    if let Some(hwnd) = main_window(&app).and_then(|w| w.hwnd().ok()) {
        boya(hwnd.0 as *mut std::ffi::c_void, colorref(zemin), colorref(metin));
    }
    #[cfg(not(windows))]
    let _ = (app, colorref(zemin), colorref(metin));
    Ok(())
}

#[cfg(windows)]
fn boya(hwnd: *mut std::ffi::c_void, zemin: u32, metin: u32) {
    use windows::Win32::Foundation::HWND;
    use windows::Win32::Graphics::Dwm::{DwmSetWindowAttribute, DWMWA_BORDER_COLOR, DWMWA_CAPTION_COLOR, DWMWA_TEXT_COLOR};
    for (oz, renk) in [(DWMWA_CAPTION_COLOR, zemin), (DWMWA_TEXT_COLOR, metin), (DWMWA_BORDER_COLOR, zemin)] {
        // SAFETY: `hwnd` yaşayan ana pencerenin tutamacı; öznitelik değeri çağrı boyunca geçerli 4 baytlık COLORREF.
        let _ = unsafe { DwmSetWindowAttribute(HWND(hwnd), oz, (&raw const renk).cast(), size_of::<u32>() as u32) };
    }
}

#[cfg(test)]
mod tests {
    use super::colorref;

    #[test]
    fn colorref_bgr_sirasi() {
        assert_eq!(colorref([0x11, 0x22, 0x33]), 0x0033_2211);
        assert_eq!(colorref([0xeb, 0xeb, 0xeb]), 0x00eb_ebeb);
        assert_eq!(colorref([0, 0, 0]), 0);
    }
}
