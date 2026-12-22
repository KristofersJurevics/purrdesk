//! Klasör/dosya seçme penceresi (Windows'un kendi penceresi). Yalnız seçilen yolu döndürür; dosyayı açmaz, okumaz,
//! kaydetmez. Yol loglanmaz. Kurulum sihirbazı, içe aktarma ve dışa aktarma yolları elle yazılmak zorunda kalmasın diye.
use std::sync::atomic::{AtomicBool, Ordering};

use tauri::{AppHandle, Webview};
use windows::core::HRESULT;
use windows::Win32::Foundation::HWND;
use windows::Win32::System::Com::{
    CoCreateInstance, CoInitializeEx, CoTaskMemFree, CoUninitialize, CLSCTX_INPROC_SERVER, COINIT_APARTMENTTHREADED,
};
use windows::Win32::UI::Shell::{
    FileOpenDialog, IFileOpenDialog, FOS_FILEMUSTEXIST, FOS_FORCEFILESYSTEM, FOS_NOCHANGEDIR, FOS_PATHMUSTEXIST,
    FOS_PICKFOLDERS, SIGDN_FILESYSPATH,
};

use crate::browser::ensure_main_webview;
use crate::daemon::log_hata;
use crate::window_state::main_window;

/// Vazgeçilince `Show` bu kodu döndürür: HRESULT_FROM_WIN32(ERROR_CANCELLED).
const VAZGECILDI: HRESULT = HRESULT(0x8007_04C7_u32 as i32);

/// Aynı anda tek pencere: düğmeye iki kez basılınca ikinci pencere açılmaz.
static ACIK: AtomicBool = AtomicBool::new(false);

fn goster(owner: usize, klasor: bool) -> windows::core::Result<Option<String>> {
    // SAFETY: COM bu iş parçacığında STA olarak açılıp kapatılıyor; dönen PWSTR bir kez okunup serbest bırakılıyor.
    unsafe {
        let pencere: IFileOpenDialog = CoCreateInstance(&FileOpenDialog, None, CLSCTX_INPROC_SERVER)?;
        let tur = if klasor { FOS_PICKFOLDERS } else { FOS_FILEMUSTEXIST };
        let secenek = pencere.GetOptions()?;
        pencere.SetOptions(secenek | tur | FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST | FOS_NOCHANGEDIR)?;
        let sahip = (owner != 0).then_some(HWND(owner as *mut core::ffi::c_void));
        if let Err(e) = pencere.Show(sahip) {
            return if e.code() == VAZGECILDI { Ok(None) } else { Err(e) };
        }
        let ham = pencere.GetResult()?.GetDisplayName(SIGDN_FILESYSPATH)?;
        let yol = ham.to_string();
        CoTaskMemFree(Some(ham.0 as *const core::ffi::c_void));
        Ok(yol.ok())
    }
}

fn sec(owner: usize, klasor: bool) -> Result<Option<String>, String> {
    // SAFETY: başarılı her CoInitializeEx tam bir CoUninitialize ile eşlenir; `goster` içindeki COM nesneleri öncesinde düşer.
    let com = unsafe { CoInitializeEx(None, COINIT_APARTMENTTHREADED) };
    if com.is_err() {
        return Err("secim_acilamadi".into());
    }
    let sonuc = goster(owner, klasor);
    unsafe { CoUninitialize() };
    sonuc.map_err(|e| {
        log_hata(&format!("seçim penceresi açılamadı ({:#010x})", e.code().0));
        "secim_acilamadi".to_string()
    })
}

/// `klasor`: true = klasör, false = var olan dosya. Vazgeçilirse `None`.
#[tauri::command]
pub(crate) async fn yol_sec(caller: Webview, app: AppHandle, klasor: bool) -> Result<Option<String>, String> {
    ensure_main_webview(caller.label())?;
    if ACIK.swap(true, Ordering::SeqCst) {
        return Ok(None);
    }
    let owner = main_window(&app).and_then(|w| w.hwnd().ok()).map_or(0, |h| h.0 as usize);
    // Ayrı iş parçacığı: STA başka işlerin paylaştığı bir havuz iş parçacığında açılmasın.
    let (tx, rx) = std::sync::mpsc::channel();
    let acildi = std::thread::Builder::new().name("yol-sec".into()).spawn(move || {
        let _ = tx.send(sec(owner, klasor));
    });
    let sonuc = match acildi {
        Ok(_) => tauri::async_runtime::spawn_blocking(move || rx.recv().map_err(|e| e.to_string()))
            .await
            .map_err(|e| e.to_string())
            .and_then(|r| r)
            .and_then(|r| r),
        Err(e) => Err(e.to_string()),
    };
    ACIK.store(false, Ordering::SeqCst);
    sonuc
}
