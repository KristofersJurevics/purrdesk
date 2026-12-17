---
name: opencode-fleet
description: "Kodlama, araştırma, paralel tarama ya da bağımsız çapraz denetim işlerini OpenCode CLI alt ajanına arka planda yaptırır. Kullanıcı 'OpenCode ile yap' deyince ya da yüksek hacimli/paralel alt ajan gerektiğinde kullan."
license: MIT
metadata:
  author: Purrdesk
  version: "1.1.0"
  source: personal
  sensitivity: E1
  network-access: bulut (yalnız açık istekle)
  status: approved
---
# opencode-fleet

Araç: `opencode` (PATH'te). Ön koşul: `opencode --version` ve `opencode auth list` çalışmalı; yoksa dur ve kullanıcıya söyle.

1. **Windows / etkileşimsiz kabuk:** `opencode run` açık stdin'den EOF bekleyip askıda kalabilir; arka planda her zaman stdin kapatılarak çağır: `cmd /c "opencode run ... < NUL"`.
2. **Şablonlar:**
   - Salt okuma / araştırma / denetim: `cmd /c "opencode run --auto -m <sağlayıcı/model> \"<brief>\" < NUL"`
   - Uzun brief: brief'i dosyaya yaz, `-f <brief.md>` ile ekle.
   - Kod yazma: önce ayrı `git worktree` aç; `cmd /c "cd /d <worktree> && opencode run --auto -m <sağlayıcı/model> \"<brief>\" < NUL"`.
3. **Model:** kurulu modelleri `opencode models` ile listele; adı uydurma. Bir model sağlayıcı ayarı yüzünden hata veriyorsa başka modele geç ve kullanıcıya bildir.
4. **Gizlilik:** `ozel/`, `.depolar/`, E4 içerik, `.env`, anahtar, şifre ve token brief'e girmez; her brief'e "`ozel/`, `.depolar/`, `.env` ve anahtar dosyalarını okuma" satırı eklenir. Üçüncü taraf/ücretsiz modele yalnız E0-E1 içerik (`sistem/ORKESTRASYON.md` §4).
5. **Kabul:** "bitti" beyanı kanıt değildir. Çıktı dosyasını ya da `git diff`'i oku, testleri bağımsız çalıştır.

Kök: `${VAULT_ROOT}` = vault klasörü. Kurallar: `skills/POLICIES.md`, `AGENTS.md`.
